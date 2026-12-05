import logging
from threading import RLock
from weakref import WeakSet

from Src.Core.abstract_observer import abstract_observer


class observable:
    """Управляет объектами-наблюдателями без удержания их времени жизни."""

    def __init__(self) -> None:
        """Создаёт независимые подписки и продолжает инициализацию базовых классов."""
        super().__init__()
        self.__observers: WeakSet[abstract_observer] = WeakSet()
        self.__lock = RLock()

    def attach(self, subscriber: abstract_observer) -> None:
        """Подписывает объект с контрактом наблюдателя без повторного добавления."""
        if not isinstance(subscriber, abstract_observer):
            raise TypeError("Ожидается объект-наблюдатель")
        with self.__lock:
            self.__observers.add(subscriber)

    def detach(self, subscriber: abstract_observer) -> None:
        """Отписывает объект; отсутствие подписки не считается ошибкой."""
        with self.__lock:
            self.__observers.discard(subscriber)

    def notify(self, event: str, data: dict, *, raise_errors: bool = False) -> None:
        """Уведомляет снимок подписчиков и при необходимости передаёт ошибку вызывающему коду."""
        with self.__lock:
            subscribers = tuple(self.__observers)
        for subscriber in subscribers:
            try:
                subscriber.update(event, data)
            except Exception:
                if raise_errors:
                    raise
                logging.getLogger(__name__).exception("Не удалось обработать событие наблюдаемого объекта")
