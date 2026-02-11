import asyncio
import aiohttp
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import io
import os
import json
import logging

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.client.default import DefaultBotProperties
from aiogram.enums.parse_mode import ParseMode
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

logging.basicConfig(level=logging.INFO)
load_dotenv()

bot = Bot(
    token=os.getenv("TOKEN"),
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()

# --- /start ---
@dp.message(Command("start"))
async def start(message: types.Message):
    text = (
"👋 Привет! Я бот для аналитики Wildberries.\n\n" 
"<b>Что я умею:</b>\n" "• искать товары по запросу\n" 
"• собирать данные о брендах, ценах, рейтингах\n" 
"• строить графики и визуализации\n" 
"• формировать CSV‑файлы\n\n" 
"<b>Как пользоваться:</b>\n" 
"Просто введи название товара, например:\n" 
"• смартфон\n" 
"• клавиатура\n" 
"• наушники\n\n" 
    )
    await message.answer(text)

# --- Функция поиска (НЕ хэндлер!) ---
async def search_wb(message: types.Message, query: str):

    await message.answer(f"🔍 Ищу товары по запросу: <b>{query}</b>")

    WB_URL = "https://search.wb.ru/exactmatch/ru/common/v18/search"
    HEADERS = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
        "Referer": "https://www.wildberries.ru/"
    }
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

    try:
        async with aiohttp.ClientSession(headers=HEADERS) as session:
            async with session.get(WB_URL, params=params) as resp:
                if resp.status != 200:
                    await message.answer(f"❌ Ошибка Wildberries: {resp.status}")
                    return
                data = json.loads(await resp.text())
    except Exception as e:
        await message.answer(f"❌ Ошибка при запросе: {e}")
        return

    products = data.get("products", [])
    if not products:
        await message.answer("❌ Товары не найдены")
        return

    items = []
    for p in products:
        sizes = p.get("sizes") or []
        price = sizes[0].get("price", {}).get("product", 0) / 100 if sizes else 0
        items.append({
            "name": p.get("name"),
            "brand": p.get("brand"),
            "price": price,
            "rating": p.get("rating", 0),
            "feedbacks": p.get("feedbacks", 0)
        })

    df = pd.DataFrame(items)

    info_text = (
        "🤖 <b>Аналитика Wildberries готова!</b>\n\n"
        f"• Запрос: <b>{query}</b>\n"
        f"• Найдено товаров: <b>{len(df)}</b>\n"
        "• Построено 3 графика\n"
        "• Сформирован CSV‑файл\n\n"
        "📊 Ниже — визуализация данных."
    )
    await message.answer(info_text)

    # --- График 1 ---
    plt.figure(figsize=(12, 10))
    sns.histplot(df["price"], bins=20, kde=True)
    plt.title("Распределение цен")
    buf1 = io.BytesIO()
    plt.savefig(buf1, format="png")
    buf1.seek(0)
    plt.close()

    # --- График 2 ---
    top_brands = df["brand"].value_counts().head(10)
    plt.figure(figsize=(12, 10))
    sns.barplot(x=top_brands.index, y=top_brands.values)
    plt.xticks(rotation=45)
    plt.title("Топ-10 брендов по количеству")
    buf2 = io.BytesIO()
    plt.savefig(buf2, format="png")
    buf2.seek(0)
    plt.close()

    # --- График 3 ---
    brand_price = df.groupby("brand")["price"].mean().sort_values(ascending=False).head(10)
    plt.figure(figsize=(12, 10))
    sns.barplot(x=brand_price.index, y=brand_price.values)
    plt.xticks(rotation=45)
    plt.title("Топ-10 брендов по средней цене")
    buf3 = io.BytesIO()
    plt.savefig(buf3, format="png")
    buf3.seek(0)
    plt.close()

    # --- CSV ---
    csv_buffer = io.BytesIO()
    df.to_csv(csv_buffer, index=False, encoding="utf-8-sig")
    csv_buffer.seek(0)

    await message.answer_document(
        types.BufferedInputFile(csv_buffer.getvalue(), filename=f"wb_{query}.csv")
    )

    # --- Отправка графиков ---
    await message.answer_photo(types.BufferedInputFile(buf1.getvalue(), filename="prices.png"))
    await message.answer_photo(types.BufferedInputFile(buf2.getvalue(), filename="brands_count.png"))
    await message.answer_photo(types.BufferedInputFile(buf3.getvalue(), filename="brands_price.png"))

# --- Обработчик команды /search ---
@dp.message(Command("search"))
async def cmd_search(message: types.Message):
    parts = message.text.split(" ", 1)
    query = parts[1].strip() if len(parts) > 1 else ""

    if not query:
        await message.answer("Введите название товара, например: <b>смартфон</b>")
        return

    await search_wb(message, query)

# --- Обработчик обычного текста ---
@dp.message()
async def handle_plain_text(message: types.Message):
    text = message.text.strip()

    if text.startswith("/"):
        return

    await search_wb(message, text)

# --- Запуск ---
async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
