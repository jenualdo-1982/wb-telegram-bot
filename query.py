import requests
import pandas as pd

# Поисковый запрос
query = "бочка"

# URL Wildberries
url = "https://search.wb.ru/exactmatch/ru/common/v18/search"

# Параметры запроса
params = {
    "appType": 1,
    "curr": "rub",
    "dest": -1257786,
    "lang": "ru",
    "page": 1,
    "query": query,
    "resultset": "catalog",
    "sort": "popular",
    "spp": 30
}

# Заголовки (без них WB часто не отвечает)
headers = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json"
}

# Запрос
response = requests.get(url, params=params, headers=headers)
response.raise_for_status()
data = response.json()

# Получаем товары
products = data.get("products", [])

items = []
for p in products:
    sizes = p.get("sizes") or []
    price = (
        sizes[0].get("price", {}).get("product", 0) / 100
        if sizes else 0
    )

    item = {
        "id": p.get("id"),
        "name": p.get("name"),
        "brand": p.get("brand"),
        "price": price,
        "rating": p.get("rating", 0),
        "feedbacks": p.get("feedbacks", 0)
    }
    items.append(item)

# DataFrame
df = pd.DataFrame(items)

print(df.head())

# Сохранение в CSV
df.to_csv("wildberries.csv", index=False, encoding="utf-8-sig")
