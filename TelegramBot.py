#TelegramBot
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.client.default import DefaultBotProperties
from config import BOT_TOKEN, MODEL_LOGICIAN, MODEL_ANALYST, MODEL_DESIGNER
from LlmClient import LlmCall
import asyncio
import json
import prompts
import logging
from SchemaCompiler import compile_schema, finalize_for_editor

from prompts import ADD_GRID_TO_STRUCTURE

# Инициализация
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

logger = logging.getLogger(__name__)

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user_name = message.from_user.first_name
    logger.info(f"Пользователь {message.from_user.id} ({user_name}) запустил бота командой /start")
    await message.answer(
        f"Здравствуйте, {user_name}!\n\n"
        "Я помогу вам создать блок-схему по вашему коду. "
    )


@dp.message(F.text)
async def handle_user_code(message: types.Message):
    logger.info(f"Получено сообщение от пользователя {message.from_user.id}. Начинаю обработку.")
    user_code = message.text

    # --- ШАГ 1: Анализ ---
    sequence_text = await LlmCall(model_name=MODEL_ANALYST, promt_template=prompts.CODE_TO_SEQUENCE, user_code=user_code) #moonshotai/kimi-k2-instruct
    if not sequence_text:
        await message.answer("Ошибка в работе нейросети (Аналитик). Нет возврата.")
        return
    logger.info("Шаг 1 (Аналитик) успешно выполнен.")

    try:
        # --- ШАГ 2: Логика + создание скелета ---
        skeleton_str = await LlmCall(model_name=MODEL_LOGICIAN, promt_template=prompts.SEQUENCE_TO_STRUCTURE, data=sequence_text)
        if not skeleton_str:
            await message.answer("Ошибка в работе нейросети (Логик). Нет возврата.")
            return
        logger.info("Шаг 2 (Логик) успешно выполнен.")

        # --- ШАГ 3: Добавление грида (x,y) к скелету ---
        layout_str = await LlmCall(model_name=MODEL_DESIGNER, promt_template=ADD_GRID_TO_STRUCTURE, structure=skeleton_str)
        if not layout_str:
            await message.answer("Ошибка в работе нейросети (Верстальщик). Нет возврата.")
            return
        logger.info("Шаг 3 (Верстальщик) успешно выполнен.")

        # --- Сборка ---
        # Очищаем от ```json ... ``` если они есть
        if layout_str.strip().startswith("```json"):
            layout_str = layout_str.strip()[7:-3]

        # Превращаем финальный ответ в словарь для вывода
        raw_layout_data = json.loads(layout_str)

        # --- ШАГ 4.1: Исправление логики ---

        fixed_layout_data = compile_schema(raw_layout_data, sequence_text)
        logger.info("Шаг 4.1 (Компилятор) успешно выполнен.")

        # --- ШАГ 4.2: Преобразование в запрашиваемый редактором формат ---
        final_editor_json = finalize_for_editor(fixed_layout_data)
        logger.info("Шаг 4.2 (Финализатор) успешно выполнен.")

        # --- ШАГ 5: Отправка пользователю ---
        final_json_str = json.dumps(final_editor_json, ensure_ascii=False, indent=2)

        output_file = types.BufferedInputFile(final_json_str.encode('utf-8'), filename="schema.json")

        await message.answer_document(
            output_file,
            caption="Ваша блок-схема готова! Загрузите этот файл в онлайн-редактор."
        )
        logger.info(f"Файл schema.json успешно отправлен пользователю {message.from_user.id }.")


    except json.JSONDecodeError as e:
        logger.error(f"Ошибка декодирования JSON: {e}")
        await message.answer("Нейросеть вернула ответ в некорректном формате (не JSON).")
    except Exception as e:
        logger.error(f"Непредвиденная ошибка в handle_user_code: {e}")
        await message.answer(f"Произошла внутренняя ошибка: {e}")


# --- Точка входа ---
async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s"
    )
    logger.info("Бот запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())