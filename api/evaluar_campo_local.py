# evaluar_campo_local.py
# Evalua las fotos de campo (completas y recortadas) con los dos modelos TFLite,
# con el mismo preprocesamiento de la API, sin tener que levantar el servicio.
# Proyecto integrador - Tema 2 - Pareja 2
#
# Uso (desde la carpeta api/):  python evaluar_campo_local.py
# Lee ../campo/campo.csv y guarda ../mediciones/campo_resultados.csv
import sys, csv, os
from pathlib import Path
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))
import numpy as np
from app.predictor import Predictor
EN2ES = {"Healthy":"Sana","Mosaic":"Mosaico","RedRot":"Pudrición roja","Rust":"Roya","Yellow":"Amarillamiento"}
campo = list(csv.DictReader(open(RAIZ / "campo" / "campo.csv", encoding="utf-8")))
filas = []
for q in ("", "q"):
    os.environ["MODELO"] = q
    p = Predictor(AQUI / "modelo")
    for version, carpeta in (("original", ""), ("recorte", "recortes/")):
        for c in campo:
            x = p.preprocesar(open(RAIZ / "campo" / f"{carpeta}{c['archivo']}", "rb").read())
            p.interprete.set_tensor(p.indice_entrada, x); p.interprete.invoke()
            pr = p.interprete.get_tensor(p.indice_salida)[0]
            k = int(np.argmax(pr))
            resp = p.clases[k] if pr[k] >= p.umbral else "no concluyente"
            filas.append({"modelo": p.archivo, "version": version, "archivo": c["archivo"], "clase_real": c["clase_real"],
                          "clase_probable": p.clases[k], "confianza": round(float(pr[k]), 4), "respuesta": resp,
                          "correcta_probable": (p.clases[k] == c["clase_real"]) if c["clase_real"] != "desconocida" else ""})
with open(RAIZ / "mediciones" / "campo_resultados.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=filas[0].keys()); w.writeheader(); w.writerows(filas)
for m in ("modelo.tflite", "modelo_q.tflite"):
    for v in ("original", "recorte"):
        s = [r for r in filas if r["modelo"] == m and r["version"] == v]
        con = [r for r in s if r["clase_real"] != "desconocida"]
        resp = [r for r in con if r["respuesta"] != "no concluyente"]
        print(m, v, "| probable correcta:", sum(r["correcta_probable"] for r in con), "/", len(con),
              "| respondio", len(resp), "acerto", sum(r["respuesta"] == r["clase_real"] for r in resp),
              "| NC total:", sum(r["respuesta"] == "no concluyente" for r in s))
        print("   ", [(r["archivo"][6:8], EN2ES.get(r["respuesta"], "NC"), round(r["confianza"]*100,1)) for r in s])
