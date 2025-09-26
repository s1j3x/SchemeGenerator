# config.py
import os
from dotenv import load_dotenv

# Загружаем переменные окружения из файла .env
load_dotenv()

# Получаем токены из переменных окружения
BOT_TOKEN = os.getenv("BOT_TOKEN")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

# Проверка, что токены были загружены
if BOT_TOKEN is None:
    raise ValueError("Не удалось загрузить BOT_TOKEN. Убедитесь, что он задан в .env файле.")
if NVIDIA_API_KEY is None:
    raise ValueError("Не удалось загрузить NVIDIA_API_KEY. Убедитесь, что он задан в .env файле.")

# Модели для генерации схем
MODEL_ANALYST = "moonshotai/kimi-k2-instruct"
MODEL_LOGICIAN = "meta/llama-4-maverick-17b-128e-instruct"
MODEL_DESIGNER = "qwen/qwen3-coder-480b-a35b-instruct"