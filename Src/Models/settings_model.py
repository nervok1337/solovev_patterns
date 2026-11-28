from collections.abc import Callable

from Src.Core.abstract_model import abstract_model
from Src.Core.validator import validator
from Src.Dtos.report_type_dto import report_type_enum
from Src.Models.organization_model import organization_model


class settings_model(abstract_model):
    """Настройки приложения."""

    # Карточка организации
    __organization: organization_model = None
    # Наименование директора
    __boss_name:str = ""
    # Наименование главного бухгалтера
    __account_name:str = ""
    __is_first_start: bool = True
    __response_format: report_type_enum = report_type_enum.TXT
    __change_handler: Callable[[str, object, object], None] | None = None

    def set_change_handler(self, handler: Callable[[str, object, object], None] | None) -> None:
        """Подключает обработчик изменений активной модели настроек."""
        self.__change_handler = handler

    def __notify_change(self, field: str, previous: object, current: object) -> None:
        """Передаёт обработчику значение до и после успешного присваивания."""
        if self.__change_handler is not None:
            self.__change_handler(field, previous, current)

    @property
    def organization(self) -> organization_model:
        """Возвращает карточку организации."""
        return self.__organization

    @organization.setter
    def organization(self, value: organization_model) -> None:
        """Применяет проверенную карточку организации."""
        validator.validate(value, organization_model)
        previous = self.__organization
        self.__organization = value
        self.__notify_change("organization", previous, self.__organization)

    @property
    def boss_name(self) -> str:
        """Возвращает имя директора."""
        return self.__boss_name

    @boss_name.setter
    def boss_name(self, value: str) -> None:
        """Проверяет и сохраняет имя директора."""
        validator.validate(value, str, 255)
        previous = self.__boss_name
        self.__boss_name = value.strip()
        self.__notify_change("boss_name", previous, self.__boss_name)
    
    @property
    def account_name(self) -> str:
        """Возвращает имя главного бухгалтера."""
        return self.__account_name

    @account_name.setter
    def account_name(self, value: str) -> None:
        """Проверяет и сохраняет имя главного бухгалтера."""
        validator.validate(value, str, 255)
        previous = self.__account_name
        self.__account_name = value.strip()
        self.__notify_change("account_name", previous, self.__account_name)

    @property
    def is_first_start(self) -> bool:
        """Возвращает признак первого запуска."""
        return self.__is_first_start

    @is_first_start.setter
    def is_first_start(self, value: bool) -> None:
        """Проверяет и сохраняет признак первого запуска."""
        validator.validate(value, bool)
        previous = self.__is_first_start
        self.__is_first_start = value
        self.__notify_change("is_first_start", previous, self.__is_first_start)

    @property
    def response_format(self) -> report_type_enum:
        """Возвращает формат отчёта по умолчанию."""
        return self.__response_format

    @response_format.setter
    def response_format(self, value: report_type_enum) -> None:
        """Устанавливает один из поддерживаемых форматов отчёта."""
        validator.validate(value, report_type_enum)
        previous = self.__response_format
        self.__response_format = value
        self.__notify_change("response_format", previous, self.__response_format)

