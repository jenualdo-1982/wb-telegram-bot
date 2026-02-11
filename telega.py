import asyncio
import aiohttp
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # чтобы графики работали на macOS / сервере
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

# --- Главное меню ---
main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="/search")],
        [KeyboardButton(text="/help")],
    ],
    resize_keyboard=True
)

@dp.message(Command("start"))
async def start(message: types.Message):
    text = (
        "👋 Привет! Я бот для аналитики Wildberries.\n\n"
        "<b>Что я умею:</b>\n"
        "• искать товары по запросу\n"
        "• собирать данные о брендах, ценах, рейтингах\n"
        "• строить графики и визуализации\n"
        "• формировать CSV‑файлы с результатами\n\n"
        "<b>Как пользоваться:</b>\n"
        "Нажми кнопку <code>/search</code> или введи команду вручную.\n"
        "Например:\n"
        "• /search смартфон\n"
        "• /search клавиатура\n"
        "• /search наушники\n\n"
        "Готов начать анализ!"
    )
    await message.answer(text, reply_markup=main_menu)

@dp.message(Command("help"))
async def help_cmd(message: types.Message):
    text = (
        "🛠 <b>Помощь по боту</b>\n\n"
        "Доступные команды:\n"
        "• /search &lt;товар&gt; — поиск и аналитика\n"
        "• /help — справка\n\n"
        "Пример:\n"
        "/search ноутбук"
    )
    await message.answer(text)

@dp.message(Command("search"))
async def search_wb(message: types.Message):
    parts = message.text.split(" ", 1)
    if len(parts) < 2:
        await message.answer("Используй: <b>/search смартфон</b>")
        return

    query = parts[1].strip()
    await message.answer(f"🔍 Ищу товары по запросу: <b>{query}</b>")


    WB_URL = "https://search.wb.ru/exactmatch/ru/common/v18/search"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/118.0.5993.117 Safari/537.36",
        "Accept": "application/json,text/javascript,*/*;q=0.01",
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
                    await message.answer(f"❌ Ошибка при запросе к Wildberries: {resp.status}")
                    return
                text = await resp.text()
                try:
                    data = json.loads(text)
                except Exception:
                    await message.answer("❌ Не удалось разобрать данные от Wildberries")
                    return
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
    "Вот что сделал бот:\n"
    "• Выполнил поиск по запросу: <b>{}</b>\n"
    "• Получил данные с Wildberries\n"
    "• Обработал {} товаров\n"
    "• Построил 3 аналитических графика\n"
    "• Сформировал CSV‑файл с результатами\n\n"
    "📊 Ниже — визуализация данных."
    ).format(query, len(df))

    await message.answer(info_text)


    # --- График 1: распределение цен ---
    plt.figure(figsize=(10, 8))
    sns.histplot(df["price"], bins=20, kde=True)
    plt.title("Распределение цен")
    plt.xlabel("Цена, ₽")
    plt.ylabel("Количество")
    buf1 = io.BytesIO()
    plt.savefig(buf1, format="png")
    buf1.seek(0)
    plt.close()

    # --- График 2: топ-10 брендов по количеству ---
    top_brands = df["brand"].value_counts().head(10)
    plt.figure(figsize=(10, 8))
    sns.barplot(x=top_brands.index, y=top_brands.values)
    plt.xticks(rotation=45)
    plt.title("Топ-10 брендов по количеству")
    buf2 = io.BytesIO()
    plt.savefig(buf2, format="png")
    buf2.seek(0)
    plt.close()

    # --- График 3: топ-10 брендов по средней цене ---
    brand_price = df.groupby("brand")["price"].mean().sort_values(ascending=False).head(10)
    plt.figure(figsize=(10, 8))
    sns.barplot(x=brand_price.index, y=brand_price.values)
    plt.xticks(rotation=45)
    plt.title("Топ-10 брендов по средней цене")
    buf3 = io.BytesIO()
    plt.savefig(buf3, format="png")
    buf3.seek(0)
    plt.close()

    # --- Сохранение и отправка CSV ---
    csv_buffer = io.BytesIO()
    df.to_csv(csv_buffer, index=False, encoding="utf-8-sig")
    csv_buffer.seek(0)

    await message.answer_document(
    types.BufferedInputFile(csv_buffer.getvalue(), filename=f"wb_{query}.csv")
    )

    # Отправляем графики
    await message.answer_photo(types.BufferedInputFile(buf1.getvalue(), filename="prices.png"))
    await message.answer_photo(types.BufferedInputFile(buf2.getvalue(), filename="brands_count.png"))
    await message.answer_photo(types.BufferedInputFile(buf3.getvalue(), filename="brands_price.png"))

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
