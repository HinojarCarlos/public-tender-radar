"""Parámetros del radar. Toca esto, no los otros ficheros."""
import os
from pathlib import Path

FEED_URL = ("https://contrataciondelestado.es/sindicacion/sindicacion_643/"
            "licitacionesPerfilesContratanteCompleto3.atom")
MAX_PAGINAS = 10

# --- Filtro CPV: familias y códigos que te encajan ---
CPV_INTERESANTES = [
    "72",        # Servicios TI: consultoría, desarrollo, soporte (toda la familia)
    "79400000",  # Consultoría de negocio y gestión
    "79411000",  # Consultoría general de gestión
    "72316000",  # Análisis de datos
    "80533100",  # Formación informática
]

# --- Filtro de importe (presupuesto base sin IVA) ---
IMPORTE_MIN = 3000
IMPORTE_MAX = 60000

# --- Filtro de plazo: días mínimos que deben quedar para presentar ---
DIAS_MINIMOS = 7

# --- Filtro territorial NO EXCLUYENTE ---
NUTS_INTERESANTES = ["ES30", "ES424", "ES425", "ES0", "ES"]

# --- Telegram (secretos en variables de entorno) ---
TELEGRAM_TOKEN = os.environ.get("RADAR_TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("RADAR_TELEGRAM_CHAT_ID", "")

# --- LLM local (MVP1) ---
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen3:8b"
PERFIL_PATH = Path(__file__).parent / "perfil_capacidades.md"