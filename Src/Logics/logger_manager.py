import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from Src.Core.abstract_observer import abstract_observer


class logger_manager(abstract_observer):
    """Записывает события приложения в журнал JSONL."""

    def __init__(self, path: Path) -> None:
        """Настраивает путь и блокировку записи для общего журнала приложения."""
        self.__path = path
        self.__lock = Lock()

    def update(self, event: str, data: dict) -> None:
        """Принимает уведомления о журналировании через общий контракт наблюдателя."""
        if event == "log":
            self.write(data["level"], data["subsystem"], data["message"])

    def write(self, level: str, subsystem: str, message: str) -> None:
        """Добавляет одну запись с временем события в UTC."""
        with self.__lock:
            record = {
                "period": datetime.now(timezone.utc).isoformat(),
                "subsystem": subsystem,
                "level": level,
                "message": message,
            }
            self.__path.parent.mkdir(parents=True, exist_ok=True)
            with self.__path.open("a", encoding="utf-8") as log_file:
                log_file.write(json.dumps(record, ensure_ascii=False) + "\n")
