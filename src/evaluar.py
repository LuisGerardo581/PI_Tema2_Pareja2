# evaluar.py
# Metricas, graficas, umbral de confianza, pruebas de tolerancia y Grad-CAM.
# Proyecto integrador - Pareja 2

import time

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import cv2
import tensorflow as tf
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, ConfusionMatrixDisplay


def metricas(y, pred, clases):
    """Exactitud, F1 macro y F1 de cada clase."""
    f1_clases = f1_score(y, pred, average=None, labels=range(len(clases)))
    resultado = {"exactitud": accuracy_score(y, pred), "f1_macro": f1_score(y, pred, average="macro")}
    for c, f in zip(clases, f1_clases):
        resultado["f1_" + c] = f
    return resultado


def graficar_historial(hist, tiempos, titulo):
    epocas = range(1, len(hist["loss"]) + 1)
    fig, ejes = plt.subplots(1, 3, figsize=(16, 4))
    ejes[0].plot(epocas, hist["loss"], label="entrenamiento")
    ejes[0].plot(epocas, hist["val_loss"], label="validacion")
    ejes[0].set_title("Perdida")
    ejes[1].plot(epocas, hist["accuracy"], label="entrenamiento")
    ejes[1].plot(epocas, hist["val_accuracy"], label="validacion")
    ejes[1].set_title("Exactitud")
    ejes[2].bar(epocas, tiempos, color="tab:gray")
    ejes[2].set_title("Tiempo por epoca (s)")
    mejor = int(np.argmin(hist["val_loss"])) + 1
    for e in ejes[:2]:
        e.axvline(mejor, color="red", linestyle="--", linewidth=1)
        e.legend()
    for e in ejes:
        e.set_xlabel("epoca")
    plt.suptitle(f"{titulo} (linea roja: mejor epoca = {mejor})")
    plt.tight_layout()
    plt.show()


def graficar_confusion(y, pred, clases, titulo, eje=None):
    matriz = confusion_matrix(y, pred, labels=range(len(clases)))
    if eje is None:
        _, eje = plt.subplots(figsize=(6, 5))
    ConfusionMatrixDisplay(matriz, display_labels=clases).plot(ax=eje, cmap="Greens", colorbar=False)
    eje.set_title(f"{titulo} (exactitud {accuracy_score(y, pred):.3f})")
    eje.set_xlabel("prediccion")
    eje.set_ylabel("real")
    plt.setp(eje.get_xticklabels(), rotation=30)
    return matriz


def tabla_umbral(probabilidades, y, umbrales=None):
    """Para cada umbral: % de imagenes respondidas y exactitud de las respondidas."""
    if umbrales is None:
        umbrales = np.round(np.arange(0.30, 0.96, 0.05), 2)
    pred = probabilidades.argmax(1)
    conf = probabilidades.max(1)
    acierto = pred == y
    filas = []
    for u in umbrales:
        resp = conf >= u
        filas.append({
            "umbral": u,
            "respondidas_%": round(resp.mean() * 100, 1),
            "exactitud_respondidas_%": round(acierto[resp].mean() * 100, 1) if resp.sum() > 0 else np.nan,
            "errores_detenidos_%": round((~resp & ~acierto).sum() / max((~acierto).sum(), 1) * 100, 1),
            "aciertos_perdidos_%": round((~resp & acierto).sum() / max(acierto.sum(), 1) * 100, 1),
        })
    return pd.DataFrame(filas)


def elegir_umbral(tabla, meta_exactitud, min_respondidas):
    """El umbral mas bajo que llega a la exactitud meta respondiendo al menos min_respondidas %.
    Si ninguno llega, el que tenga mayor exactitud cumpliendo el minimo de respondidas."""
    ok = tabla[(tabla["exactitud_respondidas_%"] >= meta_exactitud) & (tabla["respondidas_%"] >= min_respondidas)]
    if len(ok) > 0:
        return float(ok.iloc[0]["umbral"])
    resto = tabla[tabla["respondidas_%"] >= min_respondidas]
    if len(resto) == 0:
        # ni el umbral mas bajo responde lo suficiente: nos quedamos con el mas bajo
        print("Aviso: ningun umbral responde el minimo pedido, se usa el mas bajo")
        return float(tabla["umbral"].min())
    return float(resto.sort_values("exactitud_respondidas_%").iloc[-1]["umbral"])


# ---------------- Pruebas de tolerancia ----------------
PERTURBACIONES = {
    "brillo": [0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6],          # factor que multiplica la imagen
    "desenfoque": [0, 1, 2, 3, 4, 6],                         # sigma del filtro gaussiano (pixeles)
    "rotacion": [0, 15, 30, 45, 60, 90],                      # grados
    "ruido": [0.0, 0.05, 0.10, 0.15, 0.20, 0.30],             # desviacion estandar (imagen 0-1)
}


def perturbar(X01, tipo, nivel, semilla=0):
    """Aplica una perturbacion a imagenes float (n, alto, ancho, 3) entre 0 y 1."""
    if tipo == "brillo":
        return np.clip(X01 * nivel, 0, 1)
    if tipo == "ruido":
        rng = np.random.default_rng(semilla)
        return np.clip(X01 + rng.normal(0, nivel, X01.shape), 0, 1).astype("float32")
    salida = np.empty_like(X01)
    for i in range(len(X01)):
        img = X01[i]
        if tipo == "desenfoque":
            salida[i] = img if nivel == 0 else cv2.GaussianBlur(img, (0, 0), nivel)
        elif tipo == "rotacion":
            alto, ancho = img.shape[:2]
            matriz = cv2.getRotationMatrix2D((ancho / 2, alto / 2), nivel, 1.0)
            salida[i] = cv2.warpAffine(img, matriz, (ancho, alto), borderMode=cv2.BORDER_REFLECT)
    return salida


def prueba_tolerancia(funcion_predecir, X01, y):
    """funcion_predecir(X01) -> probabilidades. Regresa una tabla tipo / nivel / exactitud."""
    filas = []
    for tipo, niveles in PERTURBACIONES.items():
        for nivel in niveles:
            pred = funcion_predecir(perturbar(X01, tipo, nivel)).argmax(1)
            filas.append({"perturbacion": tipo, "nivel": nivel, "exactitud": accuracy_score(y, pred)})
    return pd.DataFrame(filas)


def graficar_tolerancia(tablas, criterio):
    """tablas: dict nombre_modelo -> tabla de prueba_tolerancia."""
    fig, ejes = plt.subplots(1, 4, figsize=(20, 4))
    for eje, tipo in zip(ejes, PERTURBACIONES):
        for nombre, tabla in tablas.items():
            t = tabla[tabla["perturbacion"] == tipo]
            eje.plot(t["nivel"], t["exactitud"], marker="o", label=nombre)
        eje.axhline(criterio, color="red", linestyle="--", linewidth=1, label=f"criterio {criterio:.0%}")
        eje.set_title(tipo)
        eje.set_xlabel("nivel")
        eje.set_ylim(0, 1)
    ejes[0].set_ylabel("exactitud en prueba")
    ejes[0].legend()
    plt.tight_layout()
    plt.show()


def limite_tolerancia(tabla, criterio):
    """Para cada perturbacion, los niveles en los que la exactitud sigue >= criterio."""
    filas = []
    for tipo, niveles in PERTURBACIONES.items():
        t = tabla[tabla["perturbacion"] == tipo]
        ok = t[t["exactitud"] >= criterio]["nivel"].tolist()
        filas.append({"perturbacion": tipo, "niveles_que_cumplen": ok,
                      "peor_exactitud": round(t["exactitud"].min(), 3)})
    return pd.DataFrame(filas)


# ---------------- Tiempos de inferencia ----------------
def tiempo_por_imagen(funcion, X, repeticiones=50):
    """Primera inferencia y promedio de las siguientes, una imagen a la vez (ms)."""
    inicio = time.perf_counter()
    funcion(X[0:1])
    primera = (time.perf_counter() - inicio) * 1000
    tiempos = []
    for i in range(repeticiones):
        x = X[(i % len(X)):(i % len(X)) + 1]
        inicio = time.perf_counter()
        funcion(x)
        tiempos.append((time.perf_counter() - inicio) * 1000)
    return primera, float(np.mean(tiempos))


# ---------------- Grad-CAM ----------------
def gradcam(modelo_gc, img01, clase=None):
    """Mapa de activacion de la clase predicha (o de la que se indique).
    modelo_gc regresa [mapas de la ultima capa convolucional, probabilidades]."""
    x = tf.convert_to_tensor(img01[np.newaxis], dtype=tf.float32)
    with tf.GradientTape() as cinta:
        mapas, pred = modelo_gc(x, training=False)
        if clase is None:
            clase = int(tf.argmax(pred[0]))
        puntaje = pred[:, clase]
    gradientes = cinta.gradient(puntaje, mapas)
    pesos = tf.reduce_mean(gradientes, axis=(0, 1, 2))            # importancia de cada mapa
    cam = tf.nn.relu(tf.reduce_sum(mapas[0] * pesos, axis=-1))
    cam = cam / (tf.reduce_max(cam) + 1e-8)
    cam = tf.image.resize(cam[..., tf.newaxis], img01.shape[:2]).numpy()[..., 0]
    return cam, clase, float(pred[0, clase])
