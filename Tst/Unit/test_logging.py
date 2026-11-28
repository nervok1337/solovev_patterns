import gc
import json
from datetime import datetime, timedelta
from unittest.mock import create_autospec
from weakref import ref

import pytest

from Src.Core.abstract_observer import abstract_observer
from Src.Core.observable import observable
from Src.Logics.logger_manager import logger_manager


def test_equals_observable_notify_appends_one_json_line_per_event(tmp_path):
    """<summary>Подписчики получают события, а журнал сохраняет их отдельными строками с временем UTC.</summary>"""
    # Подготовка
    path = tmp_path / "application.jsonl"
    source = observable()
    logger = logger_manager(path)
    subscriber = create_autospec(abstract_observer, instance=True)
    expected = [("INFO", "crud", "Создана группа"), ("DEBUG", "warehouse", "Проверка\nдвижения")]

    source.attach(logger)
    source.attach(logger)
    source.attach(subscriber)

    # Действие
    for level, subsystem, message in expected:
        source.notify("log", {"level": level, "subsystem": subsystem, "message": message})

    # Проверки
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    received = [invocation.args for invocation in subscriber.update.call_args_list]
    assert received == [("log", {"level": level, "subsystem": subsystem, "message": message})
                        for level, subsystem, message in expected]
    assert [(row["level"], row["subsystem"], row["message"]) for row in records] == expected
    assert all(set(row) == {"period", "level", "subsystem", "message"} for row in records)
    assert all(datetime.fromisoformat(row["period"]).utcoffset() == timedelta(0) for row in records)


def test_equals_observable_detach_and_independent_sources():
    """<summary>Отписка идемпотентна, а каждый источник управляет собственными объектами-наблюдателями.</summary>"""
    # Подготовка
    first, second = observable(), observable()
    subscriber = create_autospec(abstract_observer, instance=True)
    first.attach(subscriber)

    # Действие
    first.notify("before", {})
    second.notify("unsubscribed", {})
    first.detach(subscriber)
    first.detach(subscriber)
    first.notify("after", {})
    second.attach(subscriber)
    second.notify("second", {})

    # Проверки
    assert [invocation.args for invocation in subscriber.update.call_args_list] == [
        ("before", {}), ("second", {}),
    ]


def test_raises_observable_attach_callback_instead_of_observer():
    """<summary>Метод или функция не принимаются вместо объекта с абстрактным контрактом наблюдателя.</summary>"""
    # Подготовка
    source = observable()
    subscriber = create_autospec(abstract_observer, instance=True)

    # Действие
    with pytest.raises(TypeError, match="объект-наблюдатель"):
        source.attach(subscriber.update)

    # Проверки
    source.notify("event", {})
    subscriber.update.assert_not_called()


def test_not_raise_observable_notify_failed_subscriber(caplog):
    """<summary>Ошибка одного наблюдателя не прерывает уведомления других и работу источника.</summary>"""
    # Подготовка
    source = observable()
    failed = create_autospec(abstract_observer, instance=True)
    healthy = create_autospec(abstract_observer, instance=True)
    failed.update.side_effect = RuntimeError("Сбой наблюдателя")
    source.attach(failed)
    source.attach(healthy)

    # Действие
    source.notify("event", {"value": 1})

    # Проверки
    failed.update.assert_called_once_with("event", {"value": 1})
    healthy.update.assert_called_once_with("event", {"value": 1})
    assert "Сбой наблюдателя" in caplog.text


def test_equals_observable_notify_subscription_snapshot():
    """<summary>Отписка во время уведомления применяется со следующего события и не ломает текущий обход.</summary>"""
    # Подготовка
    source = observable()
    first = create_autospec(abstract_observer, instance=True)
    second = create_autospec(abstract_observer, instance=True)
    first.update.side_effect = lambda event, data: source.detach(second)
    source.attach(first)
    source.attach(second)

    # Действие
    source.notify("first", {})
    source.notify("next", {})

    # Проверки
    assert first.update.call_count == 2
    second.update.assert_called_once_with("first", {})


def test_collected_observable_does_not_retain_subscriber(tmp_path):
    """<summary>Долгоживущий источник не удерживает наблюдателя после удаления внешних сильных ссылок.</summary>"""
    # Подготовка
    source = observable()
    path = tmp_path / "application.jsonl"
    subscriber = logger_manager(path)
    reference = ref(subscriber)
    source.attach(subscriber)

    # Действие
    del subscriber
    gc.collect()
    source.notify("log", {"level": "INFO", "subsystem": "crud", "message": "После удаления"})

    # Проверки
    assert reference() is None
    assert not path.exists()
