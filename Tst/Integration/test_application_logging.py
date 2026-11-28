import importlib
import json
from pathlib import Path
from shutil import copyfile
from unittest.mock import create_autospec

from Src.Core.abstract_observer import abstract_observer
from Src.Core.observable import observable
from Src.Dtos.report_type_dto import report_type_enum
from Src.Logics.settings_manager import settings_manager
from Tst.Integration.test_crud import CONFIG, client


def test_success_application_logs_homework_scenarios(client):
    """<summary>CRUD, склад, HTTP и изменение настроек создают короткий журнал приложения.</summary>"""
    # Подготовка
    from main import api, log_path, settings

    groups_url = "/api/entities/groups"
    transactions_url = "/api/entities/transactions"
    filter_url = f"{groups_url}/filter"
    report_url = "/api/get_default_report"
    output = Path(api.app.root_path) / "logs" / "homework10.jsonl"
    initial = client.get(transactions_url).json()[0]
    movement = {field: initial[field] for field in ("nomenclature", "storage", "range", "period")}

    # Действие
    created = client.post(groups_url, json={"name": "Группа для журнала"})
    group_code = created.json()["unique_code"]
    group_url = f"{groups_url}/{group_code}"
    read = client.get(group_url)
    updated = client.put(group_url, json={"name": "Изменённая группа"})
    selected = client.post(filter_url, json={"filters": [{"field": "unique_code", "value": group_code}]})
    rejected = client.post(filter_url, json={"filters": [{"field": "unknown_field", "value": "x"}]})
    params = {"type": "groups", "code": group_code}
    settings.convert({**CONFIG, "response_format": "CSV"})
    csv_report = client.get(report_url, params=params)
    settings.settings.response_format = report_type_enum.TXT
    text_report = client.get(report_url, params=params)
    settings.settings.response_format = report_type_enum.TXT
    deleted = client.delete(group_url)
    receipt = client.post(transactions_url, json={**movement, "value": 123.456789})
    expense = client.post(transactions_url, json={**movement, "value": -2})
    turnover = client.post("/api/turnover", json={})
    invalid = client.post(groups_url, json=[])

    output.parent.mkdir(exist_ok=True)
    copyfile(log_path, output)

    # Проверки
    responses = [created, read, updated, deleted, receipt, expense, turnover, invalid]
    assert [response.status_code for response in responses] == [201, 200, 200, 204, 201, 201, 200, 400]
    assert (selected.status_code, rejected.status_code) == (200, 400)
    assert selected.json() == [updated.json()]
    assert csv_report.status_code == text_report.status_code == 200
    assert csv_report.headers["content-type"].startswith("text/csv")
    assert text_report.headers["content-type"].startswith("text/plain")

    records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    crud = [row["message"].split()[0] for row in records if row["subsystem"] == "crud"]
    assert crud == ["CREATE", "GET", "UPDATE", "FILTER", "FILTER", "DELETE"]
    warehouse = [row["message"] for row in records if row["subsystem"] == "warehouse"]
    assert any(message.endswith("приход количество=123.456789") for message in warehouse)
    assert any(message.endswith("расход количество=2") for message in warehouse)
    assert "TURNOVER выполнено" in warehouse
    events = {(row["subsystem"], row["level"], row["message"]) for row in records}
    assert ("crud", "DEBUG", "FILTER groups выполнено") in events
    assert ("crud", "ERROR", "FILTER groups отклонено (ValueError)") in events
    assert ("web", "ERROR", f"POST {groups_url} 400") in events
    settings_events = [(row["level"], row["message"]) for row in records if row["subsystem"] == "settings"]
    assert settings_events == [("INFO", "Изменены настройки: response_format")] * 2


def test_equals_crud_observable_object_subscriptions_and_logger_detach(client):
    """<summary>CRUD уведомляет собственных наблюдателей; отписка логгера не отключает HTTP-журнал.</summary>"""
    # Подготовка
    from main import crud, logger, log_path

    subscriber = create_autospec(abstract_observer, instance=True)
    crud.attach(subscriber)
    crud.attach(logger)
    crud.attach(logger)

    # Действие
    created = client.post("/api/entities/groups", json={"name": "Под наблюдением"})
    crud.detach(logger)
    updated = client.put(f"/api/entities/groups/{created.json()['unique_code']}", json={"name": "Без логгера CRUD"})
    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]

    # Проверки
    assert isinstance(crud, observable)
    assert (created.status_code, updated.status_code) == (201, 200)
    assert updated.json()["name"] == "Без логгера CRUD"
    notifications = [invocation.args for invocation in subscriber.update.call_args_list]
    assert len(notifications) == 2 and all(event == "log" for event, data in notifications)
    assert [data["message"].split()[0] for event, data in notifications] == ["CREATE", "UPDATE"]
    assert [record["message"].split()[0] for record in records if record["subsystem"] == "crud"] == ["CREATE"]
    assert [record["message"].split()[0] for record in records if record["subsystem"] == "web"] == ["POST", "PUT"]


def test_equals_settings_observer_replacement_and_singleton_subscriptions(client):
    """<summary>Менеджер наблюдает активную модель, отписывается от заменённой и сохраняет подписки singleton.</summary>"""
    # Подготовка
    from main import settings

    subscriber = create_autospec(abstract_observer, instance=True)
    settings.attach(subscriber)
    previous = settings.settings

    # Действие
    same_manager = settings_manager()
    settings.convert({**CONFIG, "response_format": "CSV"})
    previous.response_format = report_type_enum.MARKDOWN
    settings.settings.response_format = report_type_enum.TXT
    settings.settings.response_format = report_type_enum.TXT

    # Проверки
    assert same_manager is settings
    assert isinstance(settings, abstract_observer) and isinstance(settings, observable)
    assert isinstance(settings.settings, observable)
    assert settings.settings is not previous
    expected = ("log", {"level": "INFO", "subsystem": "settings",
                        "message": "Изменены настройки: response_format"})
    assert [invocation.args for invocation in subscriber.update.call_args_list] == [expected, expected]


def test_equals_settings_observable_application_reload_without_duplicate_logs(client):
    """<summary>Пересборка приложения отписывает прежний логгер singleton и сохраняет других наблюдателей.</summary>"""
    # Подготовка
    import main

    previous_logger = main.logger
    subscriber = create_autospec(abstract_observer, instance=True)
    main.settings.attach(subscriber)

    # Действие
    application = importlib.reload(main)
    application.settings.settings.response_format = report_type_enum.CSV
    records = [json.loads(line) for line in application.log_path.read_text(encoding="utf-8").splitlines()]

    # Проверки
    assert application.logger is not previous_logger
    subscriber.update.assert_called_once_with("log", {
        "level": "INFO", "subsystem": "settings", "message": "Изменены настройки: response_format",
    })
    assert [record["message"] for record in records if record["subsystem"] == "settings"] == [
        "Изменены настройки: response_format",
    ]
