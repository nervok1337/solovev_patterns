from abc import ABC, abstractmethod


class abstract_observer(ABC):
    """Контракт объекта, получающего уведомления от наблюдаемого источника."""

    @abstractmethod
    def update(self, event: str, data: dict) -> None:
        """Обрабатывает событие и его данные без зависимости источника от реализации."""
        pass
