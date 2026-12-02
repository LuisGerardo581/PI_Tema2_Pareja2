# datos.py
# Funciones para encontrar, limpiar, cargar y dividir las imagenes del proyecto.
# Proyecto integrador - Pareja 2 (Tema 2: enfermedades foliares de la cana de azucar)
# Marisol Rivera Correa y Luis Gerardo Moctezuma Avila

import os
import hashlib

import numpy as np
import tensorflow as tf
from PIL import Image, ImageOps
from sklearn.model_selection import train_test_split

EXTENSIONES = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


def listar_imagenes(carpeta_raiz):
    """Recorre la carpeta y regresa las rutas de las imagenes y su clase.
    La clase es el nombre de la carpeta donde esta cada imagen."""
    rutas, etiquetas = [], []
    for carpeta, _, archivos in os.walk(carpeta_raiz):
        for archivo in sorted(archivos):
            if archivo.lower().endswith(EXTENSIONES):
                rutas.append(os.path.join(carpeta, archivo))
                etiquetas.append(os.path.basename(carpeta))
    return rutas, etiquetas


def quitar_duplicados(rutas, etiquetas):
    """Quita imagenes repetidas (mismo contenido byte por byte).
    Si una imagen repetida cae en entrenamiento y en prueba, eso es fuga de datos.
    Regresa las listas limpias, cuantas se quitaron y cuantos duplicados tenian clases distintas."""
    vistos = {}
    rutas_ok, etiquetas_ok = [], []
    repetidas = 0
    conflictos = 0
    for ruta, etiqueta in zip(rutas, etiquetas):
        with open(ruta, "rb") as f:
            huella = hashlib.md5(f.read()).hexdigest()
        if huella in vistos:
            repetidas += 1
            if vistos[huella] != etiqueta:
                conflictos += 1       # la misma foto con dos etiquetas: etiqueta incorrecta
            continue
        vistos[huella] = etiqueta
        rutas_ok.append(ruta)
        etiquetas_ok.append(etiqueta)
    return rutas_ok, etiquetas_ok, repetidas, conflictos


def cargar_imagen(ruta, tam):
    """Abre una imagen igual que lo hacen la API y la app:
    RGB -> tf.image.resize bilineal a tam x tam (sin conservar proporcion).
    Regresa un arreglo uint8 (0 a 255); la division entre 255 se hace al entrenar."""
    img = Image.open(ruta)
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    arreglo = tf.image.resize(np.asarray(img), (tam, tam)).numpy()
    return np.clip(np.round(arreglo), 0, 255).astype("uint8")


def cargar_varias(rutas, tam, cada=500):
    """Carga una lista de imagenes a un solo arreglo (n, tam, tam, 3) uint8."""
    salida = np.zeros((len(rutas), tam, tam, 3), dtype="uint8")
    for i, ruta in enumerate(rutas):
        salida[i] = cargar_imagen(ruta, tam)
        if (i + 1) % cada == 0:
            print(f"  {i + 1} de {len(rutas)} imagenes")
    return salida


def dividir(rutas, etiquetas_num, semilla, prueba=0.15, validacion=0.15):
    """Divide en entrenamiento, validacion y prueba de forma estratificada.
    Se divide la lista de archivos ANTES de cargar o aumentar nada, asi no hay fuga de datos."""
    rutas = np.array(rutas)
    etiquetas_num = np.array(etiquetas_num)
    r_tmp, r_pru, y_tmp, y_pru = train_test_split(
        rutas, etiquetas_num, test_size=prueba, stratify=etiquetas_num, random_state=semilla)
    proporcion_val = validacion / (1 - prueba)
    r_ent, r_val, y_ent, y_val = train_test_split(
        r_tmp, y_tmp, test_size=proporcion_val, stratify=y_tmp, random_state=semilla)
    return (r_ent, y_ent), (r_val, y_val), (r_pru, y_pru)


def hacer_dataset(X, y, lote, aumento=None, barajar=False, semilla=0):
    """tf.data con las imagenes uint8: las pasa a float 0-1 por lote (ahorra memoria).
    aumento: una capa de Keras (por ejemplo RandomFlip) que solo se aplica al entrenar."""
    ds = tf.data.Dataset.from_tensor_slices((X, y))
    if barajar:
        ds = ds.shuffle(len(X), seed=semilla, reshuffle_each_iteration=True)
    ds = ds.batch(lote)
    ds = ds.map(lambda a, b: (tf.cast(a, tf.float32) / 255.0, b), num_parallel_calls=tf.data.AUTOTUNE)
    if aumento is not None:
        ds = ds.map(lambda a, b: (aumento(a, training=True), b), num_parallel_calls=tf.data.AUTOTUNE)
    return ds.prefetch(tf.data.AUTOTUNE)
