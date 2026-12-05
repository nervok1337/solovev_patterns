from contextlib import contextmanager

from Src.Core.observable import observable
from Src.Dtos.filter_dto import filter_dto
from Src.Logics.deserialize_factory import deserialize_factory
from Src.Logics.deserializer import deserializer
from Src.Logics.prototype import prototype
from Src.Logics.turnover_service import turnover_service
from Src.Models.transaction_model import transaction_model


class crud_service(observable):
    """Выполняет сценарии CRUD через прослойку, не изменяя доменные модели."""

    def __init__(self, adapter):
        """Принимает адаптер хранилища и создаёт собственные подписки наблюдателей."""
        super().__init__()
        self.__adapter = adapter
        self.__repository = adapter.repository
        self.__loader = deserializer(deserialize_factory())

    def types(self):
        """Возвращает доступные коллекции доменных сущностей."""
        return list(self.__repository.types())

    def list(self, collection):
        """Возвращает согласованный снимок запрошенной коллекции."""
        with self.__track(self.__subsystem(collection), "LIST", collection, level="DEBUG"):
            return self.__read_collection(collection)

    def __read_collection(self, collection):
        """Читает коллекцию под общей блокировкой для списков, фильтров и ОСВ."""
        with self.__repository.locked():
            return self.__adapter.list(collection)

    def __criteria(self, filters) -> list[filter_dto]:
        """Восстанавливает условия для всех сценариев через один механизм DTO."""
        return self.__loader.deserialize(filters, list[filter_dto])

    def select(self, collection, filters):
        """Фильтрует согласованный снимок любой коллекции общим прототипом."""
        with self.__track(self.__subsystem(collection), "FILTER", collection, level="DEBUG"):
            criteria = self.__criteria(filters)
            items = self.__read_collection(collection)
            model_type = self.__repository.types()[collection]
            return prototype(items, model_type).clone(criteria)

    def turnover(self, filters, **period):
        """Передаёт исходные движения расчёту ОСВ до применения условий отбора."""
        with self.__track("warehouse", "TURNOVER", level="DEBUG"):
            criteria = self.__criteria(filters)
            transactions = self.__read_collection("transactions")
            return turnover_service(transactions, **period).build(criteria)

    def snapshot(self) -> dict:
        """Читает полный согласованный снимок текущих данных, включая новые коллекции."""
        with self.__track("warehouse", "SNAPSHOT", level="DEBUG"), self.__repository.locked():
            return self.__adapter.snapshot()

    def restore_snapshot(self, source: dict) -> None:
        """Проверяет и целиком восстанавливает снимок без частичных изменений."""
        with self.__track("warehouse", "RESTORE_SNAPSHOT"), self.__repository.locked():
            collections = self.__loader.deserialize_collections(source, self.__repository.types())
            self.__adapter.restore_snapshot(collections)

    def get(self, collection, code):
        """Получает модель через индекс уникальных кодов."""
        target = f"{collection}/{code}"
        with self.__track(self.__subsystem(collection), "GET", target, level="DEBUG"), self.__repository.locked():
            return self.__adapter.get(collection, code)

    def find_entity(self, entity_type, code):
        """Разрешает прежние параметры отчётов через тот же индекс CRUD."""
        with self.__repository.locked():
            return self.__adapter.find_entity(entity_type, code)

    def create(self, collection, body):
        """Сначала проверяет модель, затем фиксирует запись и её ссылки."""
        with self.__track(self.__subsystem(collection), "CREATE", collection) as details, self.__repository.locked():
            candidate, record = self.__adapter.prepare(collection, body)
            self.__repository.create(collection, record)
            details.extend(self.__entity_details(candidate))
            return candidate

    def update(self, collection, code, body):
        """Заменяет данные объекта с сохранением кода, если новый код не передан."""
        target = f"{collection}/{code}"
        with self.__track(self.__subsystem(collection), "UPDATE", target) as details, self.__repository.locked():
            self.__repository.get(collection, code)
            candidate, record = self.__adapter.prepare(collection, body, code)
            self.__repository.update(collection, code, record)
            details.extend(self.__entity_details(candidate))
            return candidate

    def delete(self, collection, code):
        """Удаляет сущность с учётом изменений, подготовленных её наблюдателями."""
        target = f"{collection}/{code}"
        with self.__track(self.__subsystem(collection), "DELETE", target) as details, self.__repository.locked():
            if collection == "nomenclatures":
                self.__repository.get(collection, code)
                cleanup = {"code": code, "updates": {}, "dependents": set()}
                self.notify("nomenclature_deleting", cleanup, raise_errors=True)
                self.__repository.delete(collection, code, updates=cleanup["updates"], dependents=cleanup["dependents"])
                if cleanup["updates"]:
                    details.append(f"очищены рецепты={', '.join(cleanup['updates'])}")
                return
            if collection == "transactions":
                details.extend(self.__entity_details(self.__adapter.get(collection, code)))
            self.__repository.delete(collection, code)

    @staticmethod
    def __subsystem(collection: str) -> str:
        """Относит учёт складов и движений к подсистеме складского учёта."""
        return "warehouse" if collection in ("warehouses", "transactions") else "crud"

    @staticmethod
    def __entity_details(entity) -> list[str]:
        """Возвращает код сущности и параметры движения для сообщения журнала."""
        details = [f"код={entity.unique_code}"]
        if isinstance(entity, transaction_model):
            movement = "приход" if entity.value > 0 else "расход"
            quantity = str(abs(entity.value)).removesuffix(".0")
            details.extend((f"склад={entity.storage.unique_code}", movement, f"количество={quantity}"))
        return details

    @contextmanager
    def __track(self, subsystem: str, action: str, target: str = "", *, level: str = "INFO"):
        """Уведомляет наблюдателей об исходе операции после выхода из блокировки."""
        details = []
        description = f"{action} {target}".rstrip()
        try:
            yield details
        except Exception as error:
            self.notify("log", {"level": "ERROR", "subsystem": subsystem,
                                "message": f"{description} отклонено ({type(error).__name__})"})
            raise
        else:
            message = " ".join((description, "выполнено", *details))
            self.notify("log", {"level": level, "subsystem": subsystem, "message": message})
