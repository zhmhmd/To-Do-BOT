import asyncio
from datetime import datetime

import psycopg
from decouple import config

from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext


BOT_TOKEN = config("BOT_TOKEN")


def get_db():
    return psycopg.connect(
        f"dbname={config('POSTGRES_DB').strip()} "
        f"user={config('POSTGRES_USER').strip()} "
        f"password={config('POSTGRES_PASSWORD').strip()} "
        f"host=127.0.0.1 "
        f"port={config('POSTGRES_PORT').strip()} "
        f"connect_timeout=3"
    )

def init_db():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    text VARCHAR(255) NOT NULL,
                    deadline VARCHAR(50),
                    status VARCHAR(20) NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()
    finally:
        conn.close()


bot = Bot(BOT_TOKEN)
dp = Dispatcher()


class Form(StatesGroup):
    text = State()
    deadline = State()
    status = State()


@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "Привет! Команды:\n"
        "/add - Добавить задачу\n"
        "/list - Список задач\n"
        "/done - Отметить выполненной\n"
        "/delete - Удалить задачу\n"
        "/clear - Очистить всё"
    )


@dp.message(Command('done'))
async def done(message: Message, state: FSMContext):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT * FROM tasks')
    tasks = cur.fetchall()

    info = ''

    for el in tasks:
        info += f'Название: {el[2]}\n Срок: {el[3]}\n Статус: {el[4]}\n Создан: {el[5]}\n\n'    

    await message.answer(info)

    cur.close()
    conn.close()

    await message.answer('Выберите какую задачу отметить как выполнено!')
    
    

   


@dp.message(Command('list'))
async def list(message: Message, state: FSMContext):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT * FROM tasks')
    tasks = cur.fetchall()

    info = ''

    for el in tasks:
        info += f' Название: {el[2]}\n Срок: {el[3]}\n Статус: {el[4]}\n Создан: {el[5]}\n\n'
        

    cur.close()
    conn.close()

    await message.answer(info)

@dp.message(Command("add"))
async def add(message: Message, state: FSMContext):
    await message.answer("Введите название задачи:")
    await state.set_state(Form.text)


@dp.message(Form.text)
async def get_text(message: Message, state: FSMContext):
    text = message.text.strip()
    if not text:
        await message.answer("Название не может быть пустым. Введите текст задачи ещё раз:")
        return

    await state.update_data(text=text)
    await message.answer("Введите срок задачи (например: сегодня / завтра / 2026-02-20) или напиши '-' если без срока:")
    await state.set_state(Form.deadline)


@dp.message(Form.deadline)
async def get_deadline(message: Message, state: FSMContext):
    deadline = message.text.strip()
    if deadline == "-":
        deadline = None

    await state.update_data(deadline=deadline)
    await message.answer("Введите приоритет (Низкий / Средний / Высокий):")
    await state.set_state(Form.status)


@dp.message(Form.status)
async def get_status(message: Message, state: FSMContext):
    status = message.text.strip().lower()

    mapping = {
        "низкий": "low",
        "низ": "low",
        "low": "low",
        "средний": "medium",
        "сред": "medium",
        "medium": "medium",
        "высокий": "high",
        "выс": "high",
        "high": "high",
    }

    if status not in mapping:
        await message.answer("Непонятный приоритет. Напиши: Низкий / Средний / Высокий.")
        return

    user_data = await state.get_data()
    text = user_data["text"]
    deadline = user_data.get("deadline")
    normalized_status = mapping[status]

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tasks (user_id, text, deadline, status) VALUES (%s, %s, %s, %s)",
                (message.from_user.id, text, deadline, normalized_status),
            )
            conn.commit()
    finally:
        conn.close()

    await message.answer("Задача создана.")
    await state.clear()


async def main():
    init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
    