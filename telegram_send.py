"""Envío del resumen diario al bot de Telegram."""
import requests
import config

API = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
LIMITE = 4000  # margen bajo el límite real de 4096 de Telegram


def _esc(texto) -> str:
    """Escapa los caracteres especiales del modo HTML de Telegram."""
    if texto is None:
        return ""
    return (str(texto).replace("&", "&amp;")
                      .replace("<", "&lt;")
                      .replace(">", "&gt;"))


def _trocear_por_lineas(texto: str):
    """Parte el texto en bloques < LIMITE cortando SOLO en saltos de línea,
    para no partir nunca una etiqueta HTML por la mitad."""
    bloques, actual = [], ""
    for linea in texto.split("\n"):
        if len(actual) + len(linea) + 1 > LIMITE and actual:
            bloques.append(actual)
            actual = linea
        else:
            actual = f"{actual}\n{linea}" if actual else linea
    if actual:
        bloques.append(actual)
    return bloques


def enviar(texto: str):
    """Envía el texto, troceado por líneas si supera el límite de Telegram."""
    for bloque in _trocear_por_lineas(texto):
        resp = requests.post(API, data={
            "chat_id": config.TELEGRAM_CHAT_ID,
            "text": bloque,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }, timeout=30)
        datos = resp.json()
        if not datos.get("ok"):
            print(f"❌ Telegram rechazó el envío: {datos}")
        else:
            print("✅ Mensaje enviado a Telegram")


def _emoji_score(score) -> str:
    if score is None:
        return "⚪"
    if score >= 7:
        return "🟢"
    if score >= 4:
        return "🟡"
    return "🔴"


def formatear_resumen(stats: dict, candidatas: list, llm_ok: bool = True) -> str:
    lineas = [
        "📋 <b>Radar licitaciones</b>",
        (f"Leídas: {stats['entradas_leidas']} · Nuevas: {stats['nuevas']} · "
         f"En plazo: {stats['tras_estado']} · CPV: {stats['tras_cpv']} · "
         f"Importe: {stats['tras_importe']} · "
         f"Territorio: {stats['tras_territorio']}"),
        f"🎯 <b>Candidatas: {stats['candidatas']}</b>",
    ]
    if not llm_ok:
        lineas.append("⚠️ Ollama no disponible: candidatas sin puntuar")
    lineas.append("")

    for lic in candidatas:
        importe = f"{lic['importe']:,.0f}€" if lic["importe"] else "importe s/d"
        score = lic.get("score")
        cabecera = (f"{_emoji_score(score)} <b>{score}/10</b> — "
                    if score is not None else "▪️ ")
        lineas += [
            f"{cabecera}<b>{_esc(lic['titulo'][:200])}</b>",
            f"   {_esc(lic['organo'])}",
            f"   💰 {importe} · ⏰ límite {(lic['fecha_limite'] or 's/d')[:10]}",
        ]
        if lic.get("razon"):
            lineas.append(f"   🧠 {_esc(lic['razon'])}")
        if lic.get("banderas"):
            lineas.append(f"   ⚠️ {_esc(' · '.join(lic['banderas']))}")
        lineas += [f"   🔗 {_esc(lic['url'])}", ""]

    if not candidatas:
        lineas.append("Hoy no hay candidatas que pasen los filtros.")
    return "\n".join(lineas)