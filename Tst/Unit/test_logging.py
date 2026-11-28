import json
from datetime import datetime, timedelta

from Src.Logics.logger_manager import logger_manager
from Src.Logics.observer import observer


def test_equals_observer_publish_appends_one_json_line_per_event(tmp_path):
    """<summary>Подписчики получают события, а журнал сохраняет их отдельными строками с временем UTC.</summary>"""
    # Подготовка
    path = tmp_path / "application.jsonl"
    events = observer()
    logger = logger_manager(path)
    received = []
    expected = [("INFO", "crud", "Создана группа"), ("DEBUG", "warehouse", "Проверка\nдвижения")]

    def capture(*event):
        """Запоминает события второго подписчика."""
        received.append(event)

    events.subscribe(logger.write)
    events.subscribe(logger.write)
    events.subscribe(capture)

    # Действие
    for event in expected:
        events.publish(*event)

    # Проверки
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert received == expected
    assert [(row["level"], row["subsystem"], row["message"]) for row in records] == expected
    assert all(set(row) == {"period", "level", "subsystem", "message"} for row in records)
    assert all(datetime.fromisoformat(row["period"]).utcoffset() == timedelta(0) for row in records)
