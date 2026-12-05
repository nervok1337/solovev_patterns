#!/usr/bin/env bash
set -euo pipefail

api="${1:-http://127.0.0.1:8000}"
api="${api%/}/api/entities"

# Отправляет JSON и возвращает код созданной сущности.
create() {
    curl -fsS -H 'Content-Type: application/json' --data "$2" "$api/$1" | jq -er '.unique_code'
}

# Подготовка
group=$(create groups '{"name":"Продукты ДЗ 11"}')
unit=$(create ranges '{"name":"Грамм ДЗ 11","conversion_factor":1}')
product=$(create nomenclatures "$(jq -nc --arg group "$group" --arg unit "$unit" \
    '{name:"Мука ДЗ 11",full_name:"Мука для демонстрации очистки",group:{ref:$group},range:{ref:$unit}}')")
ingredient=$(create ingredients "$(jq -nc --arg product "$product" \
    '{nomenclature:{ref:$product},gross_weight:20,net_weight:15}')")
recipe=$(create recipes "$(jq -nc --arg ingredient "$ingredient" \
    '{name:"Рецепт ДЗ 11",ingredients:[{ref:$ingredient}]}')")

# Действие
before=$(curl -fsS "$api/recipes")
status=$(curl -fsS -o /dev/null -w '%{http_code}' -X DELETE "$api/nomenclatures/$product")
after=$(curl -fsS "$api/recipes")

# Проверки
printf 'Рецепт до удаления\n'
jq -e --arg recipe "$recipe" --arg ingredient "$ingredient" \
    '.[] | select(.unique_code == $recipe and .ingredients == [{ref: $ingredient}])' <<<"$before"
printf 'Удаление номенклатуры %s — HTTP %s\n' "$product" "$status"
[[ "$status" == 204 ]]
printf 'Рецепт после удаления\n'
jq -e --arg recipe "$recipe" '.[] | select(.unique_code == $recipe and .ingredients == [])' <<<"$after"
