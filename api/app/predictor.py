# predictor.py
# Clase Predictor: carga el modelo TFLite una sola vez, prepara la imagen
# igual que en el notebook y aplica el umbral de "no concluyente".
# Proyecto integrador - Tema 2 - Pareja 2
# Marisol Rivera Correa y Luis Gerardo Moctezuma Avila
#
# Viene de la Practica 3: solo cambiaron el modelo (hojas de cana, 224 x 224)
# y que ahora se puede elegir el modelo cuantizado con una variable de entorno.

import io
import json
import os
import time
import threading
from pathlib import Path

import numpy as np
import cv2
from PIL import Image, ImageOps

try:
    from ai_edge_litert.interpreter import Interpreter
except ImportError:
    # por si en alguna computadora no se puede instalar ai-edge-litert
    import tensorflow as tf
    Interpreter = tf.lite.Interpreter


class Predictor:
    def __init__(self, carpeta_modelo="modelo"):
        carpeta = Path(carpeta_modelo)

        with open(carpeta / "config.json", encoding="utf-8") as f:
            self.config = json.load(f)

        self.clases = self.config["clases"]
        self.clases_es = self.config.get("clases_es", self.clases)
        self.tam = self.config["tam_imagen"]          # [224, 224]
        self.umbral = self.config["umbral"]

        # MODELO=q usa el cuantizado; si no se indica nada, el normal
        clave = "tflite_cuantizado" if os.environ.get("MODELO", "") == "q" else "tflite"
        self.archivo = self.config["archivos"][clave]

        # el modelo se carga una sola vez, cuando arranca el servicio
        inicio = time.perf_counter()
        self.interprete = Interpreter(model_path=str(carpeta / self.archivo))
        self.interprete.allocate_tensors()
        self.indice_entrada = self.interprete.get_input_details()[0]["index"]
        self.indice_salida = self.interprete.get_output_details()[0]["index"]
        self.tiempo_carga_ms = (time.perf_counter() - inicio) * 1000
        self.candado = threading.Lock()
        self.predicciones_hechas = 0

    def exactitud(self):
        """Busca en el config la exactitud de prueba del archivo que se cargo."""
        for nombre, valor in self.config.get("exactitud_prueba", {}).items():
            if nombre.endswith(self.archivo):
                return valor
        return None

    def preprocesar(self, contenido):
        """Recibe los bytes de la imagen y regresa un arreglo (1, 224, 224, 3) float32.

        Igual que en datos.py del notebook:
        RGB -> redimensionar a 224x224 (bilineal, sin conservar proporcion) -> dividir entre 255.
        """
        img = Image.open(io.BytesIO(contenido))
        img = ImageOps.exif_transpose(img)     # fotos de telefono: girarlas segun el EXIF
        img = img.convert("RGB")               # Pillow da RGB (cv2.imread daria BGR)
        arreglo = np.asarray(img, dtype=np.float32)

        # cv2.resize con INTER_LINEAR sobre float32 da lo mismo que tf.image.resize
        # (el resize de Pillow suaviza la imagen y da valores distintos)
        arreglo = cv2.resize(arreglo, (self.tam[1], self.tam[0]), interpolation=cv2.INTER_LINEAR)

        # el notebook guarda las imagenes como enteros 0-255 (uint8), asi que tambien redondeamos
        arreglo = np.round(arreglo) / 255.0
        return arreglo[np.newaxis, ...].astype(np.float32)

    def predecir(self, contenido):
        inicio = time.perf_counter()

        x = self.preprocesar(contenido)
        # el interprete no se puede usar desde dos solicitudes al mismo tiempo,
        # asi que solo una a la vez entra a esta parte
        with self.candado:
            self.interprete.set_tensor(self.indice_entrada, x)
            self.interprete.invoke()
            probabilidades = self.interprete.get_tensor(self.indice_salida)[0].copy()
            self.predicciones_hechas += 1
            primera = self.predicciones_hechas == 1

        tiempo_ms = (time.perf_counter() - inicio) * 1000

        indice = int(np.argmax(probabilidades))
        confianza = float(probabilidades[indice])
        concluyente = confianza >= self.umbral

        return {
            "clase": self.clases[indice] if concluyente else "no concluyente",
            "clase_probable": self.clases[indice],
            "confianza": round(confianza, 4),
            "concluyente": concluyente,
            "probabilidades": {c: round(float(p), 4) for c, p in zip(self.clases, probabilidades)},
            "tiempo_ms": round(tiempo_ms, 2),
            "primera_inferencia": primera,
        }
