"""Backtest del radar: evalúa con el LLM TODAS las licitaciones del ámbito CPV
ya guardadas en la base (cualquier estado, cualquier importe), sin descargar
nada de PLACSP ni enviar nada a Telegram.

Propósito: calibrar el radar sobre el histórico en vez de esperar semanas.
Es REANUDABLE: si lo paras (Ctrl+C) y lo relanzas, continúa donde iba,
porque salta las que ya tienen nota guardada.

Uso:  python backtest.py
"""
import time
import db
import llm_local
import config


def licitaciones_del_ambito(incluir_ya_evaluadas=False):
    """Lee de la base las licitaciones cuyo CPV encaja con el perfil.
    Por defecto excluye las que ya tienen score (para poder reanudar)."""
    con = db.conectar()
    filas = con.execute("SELECT * FROM licitaciones").fetchall()
    con.close()
    seleccion = []
    for f in filas:
        lic = dict(f)
        cpvs = lic.get("cpvs") or ""
        encaja_cpv = any(
            c.startswith(p)
            for c in cpvs.split(";")
            for p in config.CPV_INTERESANTES
        )
        if not encaja_cpv:
            continue
        if not incluir_ya_evaluadas and lic.get("score_llm") is not None:
            continue
        seleccion.append(lic)
    return seleccion


def main():
    if not llm_local.ollama_disponible():
        print("❌ Ollama no responde en localhost:11434. Arráncalo y reintenta.")
        return

    pendientes = licitaciones_del_ambito()
    total = len(pendientes)
    if total == 0:
        print("✅ No hay licitaciones pendientes de evaluar en el ámbito CPV.")
        print("   (Si quieres re-evaluar TODAS desde cero, borra antes la "
              "columna score_llm o usa reevaluar_todo.)")
        return

    print(f"🧠 Backtest: {total} licitaciones del ámbito CPV por evaluar.")
    print("   (reanudable: si lo paras con Ctrl+C, al relanzar sigue donde iba)\n")

    inicio = time.time()
    hechas = 0
    for i, lic in enumerate(pendientes, 1):
        t0 = time.time()
        ev = llm_local.evaluar(lic)
        if ev:
            db.guardar_evaluacion(lic["expediente"], ev["puntuacion"], ev["razon"])
            hechas += 1
            marca = "🟢" if ev["puntuacion"] >= 7 else (
                    "🟡" if ev["puntuacion"] >= 4 else "🔴")
            # ETA: tiempo medio por evaluación * lo que queda
            transcurrido = time.time() - inicio
            eta_min = (transcurrido / i) * (total - i) / 60
            print(f"{marca} {i}/{total} · {ev['puntuacion']}/10 · "
                  f"{time.time()-t0:.0f}s · ETA {eta_min:.0f} min · "
                  f"{(lic['titulo'] or '')[:55]}...")
        else:
            print(f"⚠️  {i}/{total} · sin evaluar · "
                  f"{(lic['titulo'] or '')[:55]}...")

    print(f"\n🏁 Backtest terminado: {hechas}/{total} evaluadas en "
          f"{(time.time()-inicio)/60:.0f} min.")
    print("   Resultados guardados en radar.db (columnas score_llm y razon_llm).")
    print("   Analízalos con las consultas SQL en DB Browser.")


if __name__ == "__main__":
    main()