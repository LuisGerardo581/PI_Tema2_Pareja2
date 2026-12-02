# modelo.py
# Arquitecturas del proyecto: CNN base en Keras y en PyTorch (misma red) y MobileNetV2.
# Proyecto integrador - Pareja 2

import numpy as np
import tensorflow as tf
import keras
from keras import layers
import torch
import torch.nn as nn


# ---------------- CNN base en Keras ----------------
def crear_cnn_keras(tam=128, n_clases=5, filtros=(16, 32, 64), dropout=0.3,
                    con_pooling=True, lr=1e-3):
    """Bloques Conv2D(3x3) + ReLU + MaxPooling, luego GlobalAveragePooling,
    Dropout y salida softmax. La entrada ya viene dividida entre 255."""
    capas = [keras.Input((tam, tam, 3))]
    for f in filtros:
        capas.append(layers.Conv2D(f, 3, activation="relu"))
        if con_pooling:
            capas.append(layers.MaxPooling2D())
    capas.append(layers.GlobalAveragePooling2D())
    if dropout > 0:
        capas.append(layers.Dropout(dropout))
    capas.append(layers.Dense(n_clases, activation="softmax"))
    modelo = keras.Sequential(capas)
    modelo.compile(optimizer=keras.optimizers.Adam(lr),
                   loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return modelo


def capa_aumento(fuerte=False):
    """Aumento de datos. El normal solo voltea la hoja (horizontal y vertical).
    El fuerte (mitigacion de la Fase 7) es la capa AumentoCampo de abajo."""
    if fuerte:
        return AumentoCampo()
    return keras.Sequential([layers.RandomFlip("horizontal_and_vertical")])


def kernel_gaussiano(sigma, tam=9):
    """Filtro gaussiano de tam x tam para los 3 canales (para depthwise_conv2d)."""
    x = np.arange(tam) - tam // 2
    g = np.exp(-(x ** 2) / (2 * sigma ** 2))
    k = np.outer(g, g)
    k = k / k.sum()
    k = np.stack([k, k, k], axis=-1)[:, :, :, np.newaxis]     # (tam, tam, 3, 1)
    return tf.constant(k, dtype=tf.float32)


class AumentoCampo(layers.Layer):
    """Simula condiciones de campo que vimos que hacen fallar al modelo:
    mucha o poca luz, foto movida (desenfoque) y camara con ruido.
    Solo cambia las imagenes al entrenar."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.voltear = layers.RandomFlip("horizontal_and_vertical")
        self.k1 = kernel_gaussiano(1.0)
        self.k2 = kernel_gaussiano(2.0)

    def desenfocar(self, x, k):
        return tf.nn.depthwise_conv2d(x, k, strides=[1, 1, 1, 1], padding="SAME")

    def call(self, x, training=False):
        if not training:
            return x
        x = self.voltear(x, training=True)
        n = tf.shape(x)[0]
        # luz: multiplicar cada foto por un factor entre 0.6 y 1.4
        x = x * tf.random.uniform([n, 1, 1, 1], 0.6, 1.4)
        # foto movida: un tercio sin desenfoque, un tercio sigma 1 y un tercio sigma 2
        azar = tf.random.uniform([n, 1, 1, 1])
        x = tf.where(azar < 1 / 3, x,
                     tf.where(azar < 2 / 3, self.desenfocar(x, self.k1), self.desenfocar(x, self.k2)))
        # ruido: a la mitad de las fotos, con desviacion entre 0 y 0.1
        con_ruido = tf.cast(tf.random.uniform([n, 1, 1, 1]) < 0.5, tf.float32)
        std = tf.random.uniform([n, 1, 1, 1], 0.0, 0.1) * con_ruido
        x = x + tf.random.normal(tf.shape(x)) * std
        return tf.clip_by_value(x, 0.0, 1.0)


# ---------------- La misma CNN base en PyTorch ----------------
class CNNTorch(nn.Module):
    def __init__(self, n_clases=5, filtros=(16, 32, 64), dropout=0.3):
        super().__init__()
        capas = []
        c_ent = 3
        for f in filtros:
            capas += [nn.Conv2d(c_ent, f, 3), nn.ReLU(), nn.MaxPool2d(2)]
            c_ent = f
        capas += [nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(dropout), nn.Linear(c_ent, n_clases)]
        self.red = nn.Sequential(*capas)

    def forward(self, x):
        return self.red(x)        # logits (CrossEntropyLoss aplica softmax por dentro)


def contar_parametros_torch(modelo):
    return sum(p.numel() for p in modelo.parameters())


# ---------------- Transferencia de aprendizaje ----------------
def crear_mobilenet(tam=224, n_clases=5, dropout=0.3, lr=1e-3, pesos="imagenet"):
    """MobileNetV2 preentrenada en ImageNet, sin su capa de salida.
    Recibe la imagen dividida entre 255 (igual que la CNN base) y por dentro
    la pasa al rango -1 a 1 que espera MobileNetV2. Asi la app y la API
    preparan la imagen igual para cualquier modelo.
    Regresa: el modelo, un modelo auxiliar para Grad-CAM y la base."""
    base = keras.applications.MobileNetV2(input_shape=(tam, tam, 3), include_top=False, weights=pesos)
    base.trainable = False                       # primero solo se entrena la cabeza

    entrada = keras.Input((tam, tam, 3))
    x = layers.Rescaling(2.0, offset=-1.0)(entrada)   # 0..1 -> -1..1
    mapas = base(x, training=False)                     # ultimos mapas de caracteristicas (7x7x1280)
    x = layers.GlobalAveragePooling2D()(mapas)
    x = layers.Dropout(dropout)(x)
    salida = layers.Dense(n_clases, activation="softmax")(x)

    modelo = keras.Model(entrada, salida, name="mobilenetv2_cana")
    modelo_gradcam = keras.Model(entrada, [mapas, salida])
    modelo.compile(optimizer=keras.optimizers.Adam(lr),
                   loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return modelo, modelo_gradcam, base


def preparar_ajuste_fino(modelo, base, capas_entrenables=30, lr=1e-5):
    """Ajuste fino: descongela solo las ultimas capas de MobileNetV2 y usa una tasa
    de aprendizaje muy baja para no romper lo que ya aprendio con ImageNet."""
    base.trainable = True
    for capa in base.layers[:-capas_entrenables]:
        capa.trainable = False
    for capa in base.layers:
        if isinstance(capa, layers.BatchNormalization):
            capa.trainable = False                 # las BatchNorm se quedan fijas
    modelo.compile(optimizer=keras.optimizers.Adam(lr),
                   loss="sparse_categorical_crossentropy", metrics=["accuracy"])
