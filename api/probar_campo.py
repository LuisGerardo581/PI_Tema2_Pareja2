# probar_campo.py
# Manda a la API todas las fotos de campo y guarda la prediccion, la probabilidad
# y si fue correcta (Fase 5, punto 4).
# Proyecto integrador - Tema 2 - Pareja 2
#
# Uso (con el servicio corriendo):
#     python probar_campo.py
#     python probar_campo.py --url http://192.168.1.70:8000
#
# Lee ../campo/campo.csv (columnas: archivo, clase_real, iluminacion, fondo, parcela)
# y guarda ../mediciones/api_campo.csv

import argparse
import csv
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8000")
args = parser.parse_args()
URL = args.url.rstrip("/")

with open(RAIZ / "campo" / "campo.csv", encoding="utf-8") as f:
    fotos = list(csv.DictReader(f))

filas = []
for foto in fotos:
    ruta = RAIZ / "campo" / foto["archivo"]
    with open(ruta, "rb") as img:
        r = requests.post(URL + "/predecir", files={"imagen": (ruta.name, img, "image/jpeg")},
                          data={"origen": "prueba-campo", "parcela": foto.get("parcela", "sin parcela")}, timeout=30)
    d = r.json()
    conocida = foto["clase_real"] != "desconocida"
    filas.append({
        "archivo": foto["archivo"],
        "clase_real": foto["clase_real"],
        "iluminacion": foto.get("iluminacion", ""),
        "fondo": foto.get("fondo", ""),
        "parcela": foto.get("parcela", ""),
        "respuesta": d["clase"],
        "clase_probable": d["clase_probable"],
        "confianza": d["confianza"],
        "correcta_probable": (d["clase_probable"] == foto["clase_real"]) if conocida else "",
        "tiempo_ms": d["tiempo_ms"],
    })
    print(f"{foto['archivo']:20s} real: {foto['clase_real']:12s} -> {d['clase']:15s} ({d['confianza']:.2f})")

salida = RAIZ / "mediciones" / "api_campo.csv"
with open(salida, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=filas[0].keys())
    w.writeheader()
    w.writerows(filas)

conocidas = [f for f in filas if f["correcta_probable"] != ""]
if conocidas:
    aciertos = sum(f["correcta_probable"] for f in conocidas)
    print(f"\nClase mas probable correcta: {aciertos} de {len(conocidas)} fotos con clase conocida")
respondidas = [f for f in conocidas if f["respuesta"] != "no concluyente"]
if respondidas:
    bien = sum(f["respuesta"] == f["clase_real"] for f in respondidas)
    print(f"Con umbral: respondio {len(respondidas)} de {len(conocidas)} y acerto {bien}")
print(f"No concluyentes: {sum(f['respuesta'] == 'no concluyente' for f in filas)} de {len(filas)}")
print(f"Guardado en {salida}")
