import json

from Src.Core.abstract_manager import abstract_manager
from Src.Core.abstract_observer import abstract_observer
from Src.Core.common import common
from Src.Core.observable import observable
from Src.Core.validator import argument_exception, validator
from Src.Dtos.report_type_dto import report_type_enum
from Src.Logics.deserialize_factory import deserialize_factory
from Src.Logics.deserializer import deserializer
from Src.Models.settings_model import settings_model


class settings_manager(observable, abstract_manager, abstract_observer):
    """Преобразует настройки и предоставляет единый экземпляр менеджера."""

    def __new__(cls):
        """Возвращает единственный экземпляр менеджера настроек."""
        if not hasattr(cls, "instance"):
            cls.instance = super().__new__(cls)
        return cls.instance

    def __init__(self) -> None:
        """Инициализирует состояние только при первом создании singleton."""
        if getattr(self, "_settings_manager__initialized", False):
            return

        super().__init__()
        self.__settings = settings_model()
        self.__settings.attach(self)
        self.__is_loaded = False
        self.__initialized = True

    @property
    def is_loaded(self) -> bool:
        """Возвращает признак успешного преобразования настроек."""
        return self.__is_loaded

    def load(self, file_name: str = "settings.json") -> bool:
        """Загружает настройки из JSON-файла и преобразует их в модель."""
        validator.validate(file_name, str)

        with open(file_name, encoding="utf-8") as file:
            data = json.load(file)

        return self.convert(data)

    def convert(self, data: dict) -> bool:
        """Восстанавливает настройки общей десериализацией, сохраняя прежний контракт."""
        validator.validate(data, dict)
        for field in ("organization", "account_name", "is_first_start", "response_format"):
            if field not in data:
                raise argument_exception(f"Не указана настройка: {field}")
        values = data.copy()
        validator.validate(values["response_format"], str)
        try:
            values["response_format"] = report_type_enum[values["response_format"].strip().upper()].value
            if not values.get("boss_name"):
                values.pop("boss_name", None)
            converted_settings = deserializer(deserialize_factory()).deserialize(values, settings_model)
        except (KeyError, ValueError) as error:
            raise argument_exception(str(error)) from error

        changed = []
        if self.__is_loaded:
            changed = self.__changed_fields(self.__settings, converted_settings)
        self.__settings.detach(self)
        converted_settings.attach(self)
        self.__settings = converted_settings
        self.__is_loaded = True
        self.__notify_changes(changed)
        return True

    @classmethod
    def __changed_fields(cls, previous: settings_model, current: settings_model) -> list[str]:
        """Сравнивает значения параметров и возвращает только имена изменённых полей."""
        changed = [field for field in common.get_fields(current)
                   if field not in ("unique_code", "organization")
                   and getattr(previous, field) != getattr(current, field)]
        changed.extend(cls.__organization_changes(previous.organization, current.organization))
        return changed

    @staticmethod
    def __organization_changes(previous: object, current: object) -> list[str]:
        """Сравнивает реквизиты организации без служебного идентификатора."""
        return [f"organization.{field}" for field in common.get_fields(current)
                if field != "unique_code" and getattr(previous, field, None) != getattr(current, field)]

    def update(self, event: str, data: dict) -> None:
        """Принимает изменения от активной модели через контракт наблюдателя."""
        if event != "setting_changed":
            return
        field, previous, current = data["field"], data["previous"], data["current"]
        if field == "organization":
            self.__notify_changes(self.__organization_changes(previous, current))
        elif previous != current:
            self.__notify_changes([field])

    def __notify_changes(self, changed: list[str]) -> None:
        """Уведомляет подписчиков менеджера об именах изменённых настроек."""
        if changed:
            self.notify("log", {"level": "INFO", "subsystem": "settings",
                                "message": f"Изменены настройки: {', '.join(changed)}"})

    @property
    def settings(self) -> settings_model:
        """Возвращает преобразованные настройки приложения."""
        return self.__settings
