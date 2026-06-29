"""Punto de entrada: descarga → guarda → filtra → evalúa (LLM) → notifica → traza."""
import time
import traceback
import db
import placsp
import filtros
import llm_local
import telegram_send


def log(msg: str):
    """Print con marca de tiempo, para seguir el progreso en la terminal."""
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def ejecutar():
    inicio = time.time()
    log("🚀 Radar iniciado")
    db.crear_tablas()
    stats = {k: 0 for k in ("entradas_leidas", "nuevas", "tras_estado",
                            "tras_cpv", "tras_importe", "tras_territorio",
                            "candidatas")}
    stats["error"] = None
    candidatas = []
    llm_ok = True

    try:
        log("⬇️  Descargando feed de PLACSP (10 páginas)...")
        entradas = placsp.descargar_paginas()
        stats["entradas_leidas"] = len(entradas)
        log(f"✅ Feed descargado: {len(entradas)} entradas")

        log("🔍 Parseando y filtrando...")
        vistas_en_esta_pasada = set()
        for i, entry in enumerate(entradas, 1):
            if i % 1000 == 0:
                log(f"   ... {i}/{len(entradas)} entradas procesadas")
            lic = placsp.parsear_entrada(entry)
            if lic is None or not lic["expediente"]:
                continue
            if lic["expediente"] in vistas_en_esta_pasada:
                continue
            vistas_en_esta_pasada.add(lic["expediente"])

            es_nueva = not db.expediente_existe(lic["expediente"])
            db.guardar_licitacion(lic)
            if not es_nueva:
                continue
            stats["nuevas"] += 1

            # ---- embudo determinista ----
            if not filtros.en_plazo(lic):
                continue
            stats["tras_estado"] += 1
            if not filtros.cpv_encaja(lic):
                continue
            stats["tras_cpv"] += 1
            if not filtros.importe_encaja(lic):
                continue
            stats["tras_importe"] += 1
            if not filtros.territorio_encaja(lic):
                continue
            stats["tras_territorio"] += 1

            stats["candidatas"] += 1
            candidatas.append(lic)

        log(f"✅ Embudo: nuevas {stats['nuevas']} → en plazo {stats['tras_estado']} "
            f"→ CPV {stats['tras_cpv']} → importe {stats['tras_importe']} "
            f"→ candidatas {stats['candidatas']}")

        # ---- etapa MVP1: evaluación con el LLM local ----
        llm_ok = llm_local.ollama_disponible()
        if not llm_ok:
            log("⚠️  Ollama NO disponible: las candidatas irán sin puntuar")
        if llm_ok and candidatas:
            log(f"🧠 Evaluando {len(candidatas)} candidatas con "
                "Qwen (la 1ª tarda más: carga el modelo en RAM)...")
        for n, lic in enumerate(candidatas, 1):
            if not llm_ok:
                lic["score"], lic["razon"], lic["banderas"] = None, None, []
                continue
            t0 = time.time()
            ev = llm_local.evaluar(lic)
            if ev:
                lic["score"] = ev["puntuacion"]
                lic["razon"] = ev["razon"]
                lic["banderas"] = ev["banderas"]
                db.guardar_evaluacion(lic["expediente"], lic["score"], lic["razon"])
                log(f"   {n}/{len(candidatas)} → {lic['score']}/10 "
                    f"({time.time()-t0:.0f}s) {lic['titulo'][:60]}...")
            else:
                lic["score"], lic["razon"], lic["banderas"] = None, None, []
                log(f"   {n}/{len(candidatas)} → ❌ sin evaluar "
                    f"{lic['titulo'][:60]}...")
        if llm_ok:
            candidatas.sort(key=lambda l: (l["score"] is not None,
                                           l["score"] or 0), reverse=True)

        log("📤 Enviando resumen a Telegram...")
        telegram_send.enviar(
            telegram_send.formatear_resumen(stats, candidatas, llm_ok))

    except Exception:
        stats["error"] = traceback.format_exc()
        log(f"💥 Error:\n{stats['error']}")
        telegram_send.enviar(
            f"⚠️ Radar: error en la ejecución\n{stats['error'][:1000]}")

    finally:
        db.registrar_ejecucion(stats)
        log(f"🏁 Radar terminado en {time.time()-inicio:.0f}s")


if __name__ == "__main__":
    ejecutar()