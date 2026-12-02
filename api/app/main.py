# main.py
# API del nodo de niebla (la computadora de la pareja) con FastAPI.
# Proyecto integrador - Tema 2 - Pareja 2
# Marisol Rivera Correa y Luis Gerardo Moctezuma Avila
#
# Viene de la Practica 3. Cambios para el proyecto:
#   - modelo de hojas de cana (5 clases, 224 x 224)
#   - cada diagnostico guarda la parcela y la fecha en que se hizo
#     (en el telefono puede ser horas antes de que llegue, si se hizo sin red)
#   - GET /resultados filtra por fecha, parcela y origen; GET /resumen cuenta por parcela
#
# Para ejecutar (desde la carpeta api/):
#     uvicorn app.main:app --host 0.0.0.0 --port 8000

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.predictor import Predictor

CARPETA = Path(__file__).resolve().parent.parent      # carpeta api/
RUTA_BD = CARPETA / "datos" / "resultados.db"
ZONA = ZoneInfo("America/Mexico_City")
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"


# ---------------- modelos de Pydantic (forma de los JSON) ----------------

class Salud(BaseModel):
    estado: str


class Info(BaseModel):
    nombre: str
    version: str
    archivo: str
    clases: list[str]
    clases_es: list[str]
    tam_imagen: list[int]
    umbral: float
    exactitud_prueba: Optional[float]
    tiempo_carga_ms: float


class Prediccion(BaseModel):
    id: int
    clase: str
    clase_probable: str
    confianza: float
    concluyente: bool
    probabilidades: dict[str, float]
    tiempo_ms: float
    primera_inferencia: bool
    parcela: str


class ResultadoEntrada(BaseModel):
    origen: str = Field(min_length=1, max_length=40, examples=["movil-marisol"])
    parcela: str = Field("sin parcela", min_length=1, max_length=40, examples=["El Naranjo 3"])
    clase: str = Field(examples=["Rust"])
    confianza: float = Field(ge=0, le=1, examples=[0.87])
    fecha_diagnostico: Optional[str] = Field(None, examples=["2026-12-01 09:30:00"])
    tiempo_ms: Optional[float] = Field(None, ge=0, examples=[85.2])
    id_local: Optional[int] = Field(None, examples=[12])


class Resultado(BaseModel):
    id: int
    fecha_recibido: str
    fecha_diagnostico: str
    origen: str
    parcela: str
    clase: str
    confianza: float
    tiempo_ms: Optional[float]
    id_local: Optional[int]


# ---------------- base de datos SQLite ----------------

def conectar():
    con = sqlite3.connect(RUTA_BD)
    con.row_factory = sqlite3.Row
    return con


def crear_tabla():
    RUTA_BD.parent.mkdir(exist_ok=True)
    con = conectar()
    con.execute("""
        CREATE TABLE IF NOT EXISTS resultados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_recibido TEXT NOT NULL,
            fecha_diagnostico TEXT NOT NULL,
            origen TEXT NOT NULL,
            parcela TEXT NOT NULL,
            clase TEXT NOT NULL,
            confianza REAL NOT NULL,
            tiempo_ms REAL,
            id_local INTEGER
        )""")
    con.commit()
    con.close()


def ahora():
    return datetime.now(ZONA).strftime(FORMATO_FECHA)


def guardar(origen, parcela, clase, confianza, fecha_diagnostico=None, tiempo_ms=None, id_local=None):
    recibido = ahora()
    con = conectar()
    cursor = con.execute(
        """INSERT INTO resultados (fecha_recibido, fecha_diagnostico, origen, parcela, clase,
                                   confianza, tiempo_ms, id_local)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (recibido, fecha_diagnostico or recibido, origen, parcela, clase, confianza, tiempo_ms, id_local))
    con.commit()
    fila = con.execute("SELECT * FROM resultados WHERE id = ?", (cursor.lastrowid,)).fetchone()
    con.close()
    return dict(fila)


# ---------------- aplicacion ----------------

app = FastAPI(
    title="Diagnóstico de hojas de caña - Pareja 2",
    description="Nodo de niebla del proyecto integrador (Tema 2). Clasifica fotos de hojas de caña "
                "en 5 clases y concentra los diagnósticos que envían los teléfonos.",
    version="1.1")

# permite que otra pagina web (en otro puerto o dominio) consulte la API
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

predictor = Predictor(CARPETA / "modelo")     # se carga una sola vez
crear_tabla()


@app.get("/", include_in_schema=False)
def pagina():
    return FileResponse(CARPETA / "app" / "static" / "index.html")


@app.get("/salud", response_model=Salud)
def salud():
    return {"estado": "ok"}


@app.get("/info", response_model=Info)
def info():
    c = predictor.config
    return {
        "nombre": c.get("nombre", "MobileNetV2 hojas de cana"),
        "version": c.get("version", "1.0"),
        "archivo": predictor.archivo,
        "clases": predictor.clases,
        "clases_es": predictor.clases_es,
        "tam_imagen": predictor.tam,
        "umbral": predictor.umbral,
        "exactitud_prueba": predictor.exactitud(),
        "tiempo_carga_ms": round(predictor.tiempo_carga_ms, 2),
    }


@app.post("/predecir", response_model=Prediccion)
async def predecir(imagen: UploadFile = File(...), origen: str = Form("web"),
                   parcela: str = Form("sin parcela")):
    # 415 si lo que llega no es una imagen
    if imagen.content_type is None or not imagen.content_type.startswith("image/"):
        raise HTTPException(status_code=415,
                            detail=f"Se esperaba una imagen y llegó '{imagen.content_type}'")
    contenido = await imagen.read()
    try:
        resultado = predictor.predecir(contenido)
    except Exception:
        raise HTTPException(status_code=415, detail="El archivo no se pudo abrir como imagen")

    parcela = parcela.strip()[:40] or "sin parcela"
    fila = guardar(origen.strip()[:40] or "web", parcela, resultado["clase"], resultado["confianza"],
                   tiempo_ms=resultado["tiempo_ms"])
    return {"id": fila["id"], "parcela": parcela, **resultado}


@app.post("/resultados", response_model=Resultado, status_code=201)
def recibir_resultado(datos: ResultadoEntrada):
    # Pydantic ya regresa 422 si falta un campo o la confianza no esta entre 0 y 1
    validas = predictor.clases + ["no concluyente"]
    if datos.clase not in validas:
        raise HTTPException(status_code=422, detail=f"Clase desconocida. Válidas: {validas}")
    if datos.fecha_diagnostico is not None:
        try:
            datetime.strptime(datos.fecha_diagnostico, FORMATO_FECHA)
        except ValueError:
            raise HTTPException(status_code=422, detail="fecha_diagnostico debe ser 'AAAA-MM-DD HH:MM:SS'")

    # si el telefono reintenta el envio (se corto la red a medio camino), no se duplica
    if datos.id_local is not None:
        con = conectar()
        repetido = con.execute("SELECT * FROM resultados WHERE origen = ? AND id_local = ?",
                               (datos.origen, datos.id_local)).fetchone()
        con.close()
        if repetido:
            return dict(repetido)

    return guardar(datos.origen, datos.parcela.strip(), datos.clase, datos.confianza,
                   datos.fecha_diagnostico, datos.tiempo_ms, datos.id_local)


@app.get("/resultados", response_model=list[Resultado])
def listar_resultados(fecha: Optional[str] = Query(None, description="AAAA-MM-DD (día del diagnóstico)"),
                      parcela: Optional[str] = None,
                      origen: Optional[str] = None,
                      limite: int = Query(100, ge=1, le=1000)):
    condiciones, valores = [], []
    if fecha:
        condiciones.append("fecha_diagnostico LIKE ?")
        valores.append(fecha + "%")
    if parcela:
        condiciones.append("parcela = ?")
        valores.append(parcela)
    if origen:
        condiciones.append("origen = ?")
        valores.append(origen)
    donde = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    con = conectar()
    filas = con.execute(f"SELECT * FROM resultados {donde} ORDER BY fecha_diagnostico DESC, id DESC LIMIT ?",
                        valores + [limite]).fetchall()
    con.close()
    return [dict(f) for f in filas]


@app.get("/resumen")
def resumen(fecha: Optional[str] = Query(None, description="AAAA-MM-DD")):
    """Cuantos diagnosticos de cada clase hay en cada parcela (para la vista Historial)."""
    donde, valores = ("WHERE fecha_diagnostico LIKE ?", [fecha + "%"]) if fecha else ("", [])
    con = conectar()
    filas = con.execute(f"""SELECT parcela, clase, COUNT(*) AS n, MAX(fecha_diagnostico) AS ultima
                            FROM resultados {donde} GROUP BY parcela, clase""", valores).fetchall()
    con.close()
    parcelas = {}
    for f in filas:
        p = parcelas.setdefault(f["parcela"], {"parcela": f["parcela"], "total": 0, "ultima": f["ultima"],
                                               "por_clase": {}})
        p["por_clase"][f["clase"]] = f["n"]
        p["total"] += f["n"]
        p["ultima"] = max(p["ultima"], f["ultima"])
    return sorted(parcelas.values(), key=lambda p: p["parcela"])
