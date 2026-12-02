# cliente.py
# Pruebas de la API y medicion de tiempos (Fase 5 y Fase 6, punto 4).
# Proyecto integrador - Tema 2 - Pareja 2
#
# Uso (con el servicio corriendo):
#     python cliente.py --foto ../campo/IMG_01.jpg                     -> http://127.0.0.1:8000
#     python cliente.py --foto ../campo/IMG_01.jpg --etiqueta docker
#     python cliente.py --foto ../campo/IMG_01.jpg --url http://192.168.1.70:8000 --etiqueta red-local
#
# Guarda los tiempos en ../mediciones/tiempos_api_<etiqueta>.csv

import argparse
import csv
import statistics
import time
from pathlib import Path

import requests

CARPETA = Path(__file__).resolve().parent

parser = argparse.ArgumentParser()
# 127.0.0.1 y no localhost: en Windows, localhost prueba primero IPv6 y tarda 2 s de mas
parser.add_argument("--url", default="http://127.0.0.1:8000")
parser.add_argument("--foto", required=True, help="foto de una hoja para medir tiempos")
parser.add_argument("--veces", type=int, default=30)
parser.add_argument("--etiqueta", default="local")
args = parser.parse_args()
URL = args.url.rstrip("/")


def revisar(nombre, condicion):
    print(("  OK    " if condicion else "  FALLA ") + nombre)
    return condicion


print(f"Pruebas contra {URL}  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n")

# ---------- 1. rutas basicas ----------
print("1. Rutas")
r = requests.get(URL + "/salud", timeout=10)
revisar("GET /salud responde ok", r.status_code == 200 and r.json()["estado"] == "ok")
info = requests.get(URL + "/info", timeout=10).json()
revisar(f"GET /info: {info['archivo']}, {len(info['clases'])} clases, umbral {info['umbral']}", len(info["clases"]) == 5)

r = requests.post(URL + "/predecir", files={"imagen": ("nota.txt", b"hola", "text/plain")}, timeout=10)
revisar("POST /predecir con un .txt regresa 415", r.status_code == 415)

r = requests.post(URL + "/resultados", json={"origen": "prueba", "clase": "Rust", "confianza": 1.5}, timeout=10)
revisar("POST /resultados con confianza 1.5 regresa 422", r.status_code == 422)
r = requests.post(URL + "/resultados", json={"origen": "prueba", "clase": "Pina", "confianza": 0.5}, timeout=10)
revisar("POST /resultados con una clase que no existe regresa 422", r.status_code == 422)

envio = {"origen": "prueba-cliente", "parcela": "Prueba", "clase": "Rust", "confianza": 0.91,
         "fecha_diagnostico": "2026-12-01 08:15:00", "tiempo_ms": 80.0, "id_local": int(time.time())}
r1 = requests.post(URL + "/resultados", json=envio, timeout=10)
r2 = requests.post(URL + "/resultados", json=envio, timeout=10)      # mismo envio otra vez
revisar("POST /resultados guarda el diagnostico (201)", r1.status_code == 201)
revisar("Un reenvio con el mismo id_local no se duplica", r1.json()["id"] == r2.json()["id"])
filas = requests.get(URL + "/resultados", params={"parcela": "Prueba", "fecha": "2026-12-01"}, timeout=10).json()
revisar("GET /resultados filtra por parcela y fecha", any(f["id"] == r1.json()["id"] for f in filas))

# ---------- 2. tiempos ----------
print(f"\n2. Tiempos con {args.veces} envios de {Path(args.foto).name}")
contenido = Path(args.foto).read_bytes()
medidas = []
for i in range(args.veces):
    inicio = time.perf_counter()
    r = requests.post(URL + "/predecir", files={"imagen": (Path(args.foto).name, contenido, "image/jpeg")},
                      data={"origen": "cliente-" + args.etiqueta, "parcela": "Mediciones"}, timeout=30)
    total = (time.perf_counter() - inicio) * 1000
    d = r.json()
    medidas.append({"envio": i + 1, "total_ms": round(total, 2), "computo_ms": d["tiempo_ms"],
                    "red_ms": round(max(total - d["tiempo_ms"], 0), 2),
                    "primera_del_servicio": d["primera_inferencia"], "clase": d["clase"], "confianza": d["confianza"]})

salida = CARPETA.parent / "mediciones" / f"tiempos_api_{args.etiqueta}.csv"
salida.parent.mkdir(exist_ok=True)
with open(salida, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=medidas[0].keys())
    w.writeheader()
    w.writerows(medidas)

primera, resto = medidas[0], medidas[1:]
print(f"  Primer envio:   total {primera['total_ms']:.1f} ms | computo {primera['computo_ms']:.1f} ms | "
      f"red {primera['red_ms']:.1f} ms" + ("  (primera inferencia del servicio)" if primera["primera_del_servicio"] else ""))
for campo in ["total_ms", "computo_ms", "red_ms"]:
    valores = [m[campo] for m in resto]
    print(f"  Siguientes {campo:11s} promedio {statistics.mean(valores):7.1f} | mediana {statistics.median(valores):7.1f}")
print(f"  Tiempo de carga del modelo al arrancar el servicio: {info['tiempo_carga_ms']} ms")
print(f"\nGuardado en {salida}")
