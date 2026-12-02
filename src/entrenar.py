# entrenar.py
# Ciclos de entrenamiento para Keras y PyTorch con las mismas condiciones.
# Proyecto integrador - Pareja 2

import time
import copy

import numpy as np
import keras
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader


class TiempoPorEpoca(keras.callbacks.Callback):
    def on_train_begin(self, logs=None):
        self.tiempos = []

    def on_epoch_begin(self, epoch, logs=None):
        self.inicio = time.time()

    def on_epoch_end(self, epoch, logs=None):
        self.tiempos.append(time.time() - self.inicio)


def entrenar_keras(modelo, ds_ent, ds_val, epocas=30, paciencia=5, pesos_clase=None, verbose=0):
    """Entrena con parada temprana (recupera los mejores pesos) y ReduceLROnPlateau."""
    reloj = TiempoPorEpoca()
    cb = [keras.callbacks.EarlyStopping(monitor="val_loss", patience=paciencia, restore_best_weights=True),
          keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2),
          reloj]
    hist = modelo.fit(ds_ent, validation_data=ds_val, epochs=epocas, callbacks=cb,
                      class_weight=pesos_clase, verbose=verbose)
    return hist.history, reloj.tiempos


# ---------------- PyTorch ----------------
class ImagenesTorch(Dataset):
    """Convierte las imagenes uint8 (n, alto, ancho, 3) a tensores (3, alto, ancho) entre 0 y 1.
    Si voltear=True aplica el mismo aumento que Keras: volteo horizontal y vertical al azar."""
    def __init__(self, X, y, voltear=False):
        self.X = X
        self.y = y
        self.voltear = voltear

    def __len__(self):
        return len(self.X)

    def __getitem__(self, i):
        x = torch.from_numpy(self.X[i]).permute(2, 0, 1).float() / 255.0
        if self.voltear:
            if torch.rand(1).item() < 0.5:
                x = torch.flip(x, dims=[2])   # horizontal
            if torch.rand(1).item() < 0.5:
                x = torch.flip(x, dims=[1])   # vertical
        return x, int(self.y[i])


def una_epoca(modelo, cargador, perdida, dispositivo, opt=None):
    entrenar = opt is not None
    modelo.train(entrenar)
    suma, aciertos, total = 0.0, 0, 0
    with torch.set_grad_enabled(entrenar):
        for xb, yb in cargador:
            xb, yb = xb.to(dispositivo), yb.to(dispositivo)
            salida = modelo(xb)
            l = perdida(salida, yb)
            if entrenar:
                opt.zero_grad()
                l.backward()
                opt.step()
            suma += l.item() * len(yb)
            aciertos += (salida.argmax(1) == yb).sum().item()
            total += len(yb)
    return suma / total, aciertos / total


def entrenar_torch(modelo, X_ent, y_ent, X_val, y_val, dispositivo, semilla,
                   epocas=30, paciencia=5, lote=32, lr=1e-3, mostrar=False):
    torch.manual_seed(semilla)
    g = torch.Generator().manual_seed(semilla)
    cargador_ent = DataLoader(ImagenesTorch(X_ent, y_ent, voltear=True), batch_size=lote,
                              shuffle=True, generator=g)
    cargador_val = DataLoader(ImagenesTorch(X_val, y_val), batch_size=128)

    modelo = modelo.to(dispositivo)
    perdida = nn.CrossEntropyLoss()
    opt = torch.optim.Adam(modelo.parameters(), lr=lr)
    plan = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, mode="min", factor=0.5, patience=2)

    hist = {"loss": [], "accuracy": [], "val_loss": [], "val_accuracy": []}
    tiempos = []
    mejor, mejor_estado, sin_mejora = float("inf"), None, 0
    for epoca in range(epocas):
        inicio = time.time()
        l_ent, a_ent = una_epoca(modelo, cargador_ent, perdida, dispositivo, opt)
        l_val, a_val = una_epoca(modelo, cargador_val, perdida, dispositivo)
        if dispositivo == "cuda":
            torch.cuda.synchronize()
        tiempos.append(time.time() - inicio)
        plan.step(l_val)
        for k, v in zip(hist.keys(), [l_ent, a_ent, l_val, a_val]):
            hist[k].append(v)
        if mostrar:
            print(f"epoca {epoca + 1:2d} | perdida {l_ent:.4f} acc {a_ent:.4f} | "
                  f"val_perdida {l_val:.4f} val_acc {a_val:.4f} | {tiempos[-1]:.1f} s")
        if l_val < mejor:
            mejor, mejor_estado, sin_mejora = l_val, copy.deepcopy(modelo.state_dict()), 0
        else:
            sin_mejora += 1
            if sin_mejora >= paciencia:
                break
    modelo.load_state_dict(mejor_estado)
    return modelo, hist, tiempos


def predecir_torch(modelo, X, dispositivo, lote=128):
    """Probabilidades (softmax) para imagenes uint8."""
    modelo.eval()
    cargador = DataLoader(ImagenesTorch(X, np.zeros(len(X))), batch_size=lote)
    salida = []
    with torch.no_grad():
        for xb, _ in cargador:
            salida.append(torch.softmax(modelo(xb.to(dispositivo)), dim=1).cpu().numpy())
    return np.concatenate(salida)
