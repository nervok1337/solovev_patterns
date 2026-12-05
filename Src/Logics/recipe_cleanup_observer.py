from Src.Core.abstract_observer import abstract_observer
from Src.Logics.storage_repository import storage_repository


class recipe_cleanup_observer(abstract_observer):
    """Подготавливает очистку состава рецептов при удалении номенклатуры."""

    def __init__(self, repository: storage_repository) -> None:
        """Принимает репозиторий с записями ингредиентов и рецептов."""
        self.__repository = repository

    def update(self, event: str, data: dict) -> None:
        """Собирает изменения состава и коды удаляемых строк ингредиентов."""
        if event != "nomenclature_deleting":
            return

        ingredient_codes = {
            code for code in self.__repository.codes("ingredients")
            if self.__repository.get("ingredients", code)["nomenclature"]["ref"] == data["code"]
        }
        if not ingredient_codes:
            return

        for code in self.__repository.codes("recipes"):
            recipe = self.__repository.get("recipes", code)
            ingredients = [item for item in recipe["ingredients"] if item["ref"] not in ingredient_codes]
            if len(ingredients) != len(recipe["ingredients"]):
                recipe["ingredients"] = ingredients
                data["updates"][code] = recipe

        data["dependents"].update(ingredient_codes)
