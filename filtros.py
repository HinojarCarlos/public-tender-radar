"""Filtros del embudo. Cada función: una licitación (dict) -> bool."""
from datetime import date
import config

# Estados PLACSP que indican plazo de presentación abierto.
# ⚠️ Verifica el código exacto en tu exploración (suele ser 'PUB').
ESTADOS_VIVOS = {"PUB"}


def en_plazo(lic) -> bool:
    if lic["estado"] not in ESTADOS_VIVOS:
        return False
    if not lic["fecha_limite"]:
        return False
    try:
        limite = date.fromisoformat(lic["fecha_limite"][:10])
    except ValueError:
        return False
    return (limite - date.today()).days >= config.DIAS_MINIMOS


def cpv_encaja(lic) -> bool:
    if not lic["cpvs"]:
        return False
    codigos = lic["cpvs"].split(";")
    # un CPV encaja si EMPIEZA por alguno de tus prefijos
    return any(c.startswith(p) for c in codigos for p in config.CPV_INTERESANTES)


def importe_encaja(lic) -> bool:
    if lic["importe"] is None:
        return True  # sin dato no descartamos: que lo valore el LLM en MVP1
    return config.IMPORTE_MIN <= lic["importe"] <= config.IMPORTE_MAX


def territorio_encaja(lic) -> bool:
    # Filtro NO excluyente: sin territorio declarado → pasa
    if not lic["nuts"]:
        return True
    return any(lic["nuts"].startswith(n) for n in config.NUTS_INTERESANTES)