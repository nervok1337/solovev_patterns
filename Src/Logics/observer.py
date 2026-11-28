import logging
from collections.abc import Callable


class observer:
    """Рассылает события приложения зарегистрированным обработчикам."""

    def __init__(self) -> None:
        """Хранит подписчиков отдельно для каждого экземпляра приложения."""
        self.__subscribers: list[Callable[[str, str, str], None]] = []

    def subscribe(self, handler: Callable[[str, str, str], None]) -> None:
        """Добавляет обработчик один раз."""
        if handler not in self.__subscribers:
            self.__subscribers.append(handler)

    def publish(self, level: str, subsystem: str, message: str) -> None:
        """Передаёт событие подписчикам независимо от сбоя одного из них."""
        for handler in tuple(self.__subscribers):
            try:
                handler(level, subsystem, message)
            except Exception:
                logging.getLogger(__name__).exception("Не удалось обработать событие журнала")
