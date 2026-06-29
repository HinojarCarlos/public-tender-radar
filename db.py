"""Creación de la base de datos y operaciones de guardado/consulta."""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "radar.db"


def conectar():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row  # permite acceder a columnas por nombre
    return con


def crear_tablas():
    con = conectar()
    con.executescript("""
    -- Una fila por licitación (deduplicada por expediente)
    CREATE TABLE IF NOT EXISTS licitaciones (
        expediente      TEXT PRIMARY KEY,   -- ContractFolderID
        titulo          TEXT,
        organo          TEXT,
        estado          TEXT,               -- código de estado PLACSP
        tipo_contrato   TEXT,               -- 2 = servicios, 1 = obras...
        procedimiento   TEXT,
        importe         REAL,               -- presupuesto sin IVA
        cpvs            TEXT,               -- códigos separados por ;
        nuts            TEXT,               -- lugar de ejecución
        fecha_limite    TEXT,               -- ISO yyyy-mm-dd
        url             TEXT,               -- enlace al expediente
        url_pliego_admin   TEXT,
        url_pliego_tecnico TEXT,
        actualizado     TEXT,               -- timestamp de la entrada ATOM
        primera_vista   TEXT DEFAULT (datetime('now')),
        score_llm       REAL,               -- puntuación 0-10 del LLM local
        razon_llm       TEXT,               -- justificación del LLM
        paso_filtro     INTEGER DEFAULT 0   -- 1 si superó los filtros
    );

    -- La traza diaria que pediste: una fila por ejecución
    CREATE TABLE IF NOT EXISTS ejecuciones (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha           TEXT DEFAULT (datetime('now')),
        entradas_leidas INTEGER,            -- entradas ATOM procesadas
        nuevas          INTEGER,            -- expedientes no vistos antes
        tras_estado     INTEGER,            -- vivas tras filtro de estado/plazo
        tras_cpv        INTEGER,            -- vivas tras filtro CPV
        tras_importe    INTEGER,            -- vivas tras filtro de importe
        tras_territorio INTEGER,            -- vivas tras filtro NUTS
        candidatas      INTEGER,            -- las que van a Telegram
        error           TEXT                -- NULL si todo fue bien
    );
    """)
    con.commit()
    con.close()


def guardar_licitacion(lic: dict):
    """Inserta o actualiza (la entrada más reciente gana)."""
    con = conectar()
    con.execute("""
        INSERT INTO licitaciones
            (expediente, titulo, organo, estado, tipo_contrato, procedimiento,
             importe, cpvs, nuts, fecha_limite, url,
             url_pliego_admin, url_pliego_tecnico, actualizado)
        VALUES (:expediente, :titulo, :organo, :estado, :tipo_contrato,
                :procedimiento, :importe, :cpvs, :nuts, :fecha_limite,
                :url, :url_pliego_admin, :url_pliego_tecnico, :actualizado)
        ON CONFLICT(expediente) DO UPDATE SET
            titulo=excluded.titulo, organo=excluded.organo,
            estado=excluded.estado, tipo_contrato=excluded.tipo_contrato,
            procedimiento=excluded.procedimiento, importe=excluded.importe,
            cpvs=excluded.cpvs, nuts=excluded.nuts,
            fecha_limite=excluded.fecha_limite, url=excluded.url, 
            url_pliego_admin=excluded.url_pliego_admin,
            url_pliego_tecnico=excluded.url_pliego_tecnico,
            actualizado=excluded.actualizado
        WHERE excluded.actualizado > licitaciones.actualizado
    """, lic)
    con.commit()
    con.close()


def expediente_existe(expediente: str) -> bool:
    con = conectar()
    fila = con.execute(
        "SELECT 1 FROM licitaciones WHERE expediente = ?", (expediente,)
    ).fetchone()
    con.close()
    return fila is not None


def registrar_ejecucion(stats: dict):
    con = conectar()
    con.execute("""
        INSERT INTO ejecuciones
            (entradas_leidas, nuevas, tras_estado, tras_cpv,
             tras_importe, tras_territorio, candidatas, error)
        VALUES (:entradas_leidas, :nuevas, :tras_estado, :tras_cpv,
                :tras_importe, :tras_territorio, :candidatas, :error)
    """, stats)
    con.commit()
    con.close()

def guardar_evaluacion(expediente: str, score, razon: str):
    """Guarda la puntuación y razón del LLM para una licitación ya existente."""
    con = conectar()
    con.execute(
        "UPDATE licitaciones SET score_llm = ?, razon_llm = ? WHERE expediente = ?",
        (score, razon, expediente))
    con.commit()
    con.close()