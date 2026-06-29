"""Evaluación de candidatas con el LLM local (Ollama + Qwen3).

Mismo patrón que telegram_send.py: un requests.post con JSON...
solo que el servidor es tu propia máquina (localhost:11434).
"""
import json
import requests
import config

_PERFIL = None  # caché: el perfil se lee del disco una vez por ejecución


def _cargar_perfil() -> str:
    global _PERFIL
    if _PERFIL is None:
        with open(config.PERFIL_PATH, encoding="utf-8") as f:
            _PERFIL = f.read()
    return _PERFIL


def ollama_disponible() -> bool:
    """Comprueba si el servidor de Ollama está escuchando."""
    try:
        return requests.get(config.OLLAMA_URL.replace("/api/chat", ""),
                            timeout=5).status_code == 200
    except requests.RequestException:
        return False


def _extraer_json(texto: str) -> dict:
    """Saca el JSON de la respuesta, tolerando restos de <think> o texto extra."""
    if "</think>" in texto:                      # por si el modo pensar se cuela
        texto = texto.split("</think>")[-1]
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio == -1 or fin == -1:
        raise ValueError(f"Sin JSON en la respuesta: {texto[:200]}")
    return json.loads(texto[inicio:fin + 1])


def evaluar(lic: dict):
    """Evalúa una licitación contra el perfil. Devuelve dict con
    puntuacion (0-10), razon (str) y banderas (list), o None si falla."""
    prompt_sistema = (
        "Eres un analista de licitaciones públicas españolas. Evalúas si una "
        "licitación encaja con el perfil de un consultor autónomo concreto.\n\n"
        "PERFIL DEL CONSULTOR:\n" + _cargar_perfil() + "\n\n"
        "Responde SOLO con un objeto JSON válido, sin texto adicional, con "
        "exactamente estas claves:\n"
        '{"puntuacion": <entero 0-10 de encaje global>, '
        '"razon": "<una sola frase en español justificando la nota>", '
        '"banderas": ["<riesgos o motivos de descarte detectados, lista vacía si no hay>"]}\n\n'
        "Criterios: 0-3 = no ejecutable por este perfil (producto/licencia, "
        "fuera de capacidades, exige empresa o equipo); 4-6 = dudoso o con "
        "riesgos; 7-10 = encaja y es ejecutable por una persona con esas horas."
    )
    prompt_usuario = (
        f"LICITACIÓN A EVALUAR:\n"
        f"- Título: {lic.get('titulo')}\n"
        f"- Órgano: {lic.get('organo')}\n"
        f"- Importe (sin IVA): {lic.get('importe')} EUR\n"
        f"- CPVs: {lic.get('cpvs')}\n"
        f"- Procedimiento (código): {lic.get('procedimiento')}\n"
        f"- Fecha límite: {lic.get('fecha_limite')}\n"
        f"- Lugar (NUTS): {lic.get('nuts')}"
    )
    try:
        resp = requests.post(config.OLLAMA_URL, json={
            "model": config.OLLAMA_MODEL,
            "messages": [
                {"role": "system", "content": prompt_sistema},
                {"role": "user", "content": prompt_usuario},
            ],
            "stream": False,
            "think": False,            # criba directa: sin cadena de pensamiento
            "format": "json",          # fuerza salida JSON
            "options": {"temperature": 0.1, "num_ctx": 8192},
        }, timeout=300)                # la 1ª llamada carga el modelo en RAM: paciencia
        resp.raise_for_status()
        datos = _extraer_json(resp.json()["message"]["content"])

        puntuacion = max(0, min(10, int(float(datos.get("puntuacion", 0)))))
        razon = str(datos.get("razon", ""))[:300]
        banderas = [str(b)[:120] for b in datos.get("banderas", [])][:5]
        return {"puntuacion": puntuacion, "razon": razon, "banderas": banderas}

    except Exception as e:
        print(f"❌ Evaluación LLM fallida para {lic.get('expediente')}: {e}")
        return None