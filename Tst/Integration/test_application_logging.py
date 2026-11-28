import json
from pathlib import Path
from shutil import copyfile

from Tst.Integration.test_crud import CONFIG, client


def test_success_application_logs_homework_scenarios(client):
    """<summary>CRUD, склад, HTTP и изменение настроек создают короткий журнал приложения.</summary>"""
    # Подготовка
    from main import api, log_path, settings

    groups_url = "/api/entities/groups"
    transactions_url = "/api/entities/transactions"
    initial = client.get(transactions_url).json()[0]
    movement = {field: initial[field] for field in ("nomenclature", "storage", "range", "period")}

    # Действие
    created = client.post(groups_url, json={"name": "Группа для журнала"})
    group_url = f"{groups_url}/{created.json()['unique_code']}"
    read = client.get(group_url)
    updated = client.put(group_url, json={"name": "Изменённая группа"})
    deleted = client.delete(group_url)
    receipt = client.post(transactions_url, json={**movement, "value": 5})
    expense = client.post(transactions_url, json={**movement, "value": -2})
    turnover = client.post("/api/turnover", json={})
    invalid = client.post(groups_url, json=[])
    settings.convert({**CONFIG, "response_format": "CSV"})

    # Проверки
    responses = [created, read, updated, deleted, receipt, expense, turnover, invalid]
    assert [response.status_code for response in responses] == [201, 200, 200, 204, 201, 201, 200, 400]

    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    crud = [row["message"].split()[0] for row in records if row["subsystem"] == "crud"]
    assert crud == ["CREATE", "GET", "UPDATE", "DELETE"]
    warehouse = [row["message"] for row in records if row["subsystem"] == "warehouse"]
    assert any("приход количество=5" in message for message in warehouse)
    assert any("расход количество=2" in message for message in warehouse)
    assert "TURNOVER выполнено" in warehouse
    events = {(row["subsystem"], row["level"], row["message"]) for row in records}
    assert ("web", "ERROR", f"POST {groups_url} 400") in events
    assert ("settings", "INFO", "Изменены настройки: response_format") in events

    # Сохраняем только журнал этого сценария для просмотра после прогона.
    output = Path(api.app.root_path) / "logs" / "homework10.jsonl"
    output.parent.mkdir(exist_ok=True)
    copyfile(log_path, output)
