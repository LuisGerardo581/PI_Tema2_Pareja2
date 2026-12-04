# Diagnóstico de enfermedades foliares de la caña de azúcar con una CNN

**Proyecto integrador · Tema 2** · Ingeniería en Inteligencia Artificial · Instituto Tecnológico de Ciudad Valles 

| | |
|---|---|
| **Integrante** | Marisol Rivera Correa 24690123 |
| **Integrante** | Luis Gerardo Moctezuma Avila 24690682 |
| **Fecha** | Diciembre de 2026 |
| **Profesor** | Dr. Alfredo Barrón Rodríguez |
|**Pareja:** | 2 |
|**Materias:** | Cómputo Suave · Programación para IA · Modelos de Aprendizaje Automático · Arquitectura de Computadoras para IA |

---

## De qué trata

Una red neuronal convolucional que clasifica fotos de hojas de caña en 5 clases: **sana, mosaico, pudrición roja, roya y amarillamiento**. El productor toma la foto con su teléfono en la parcela y la app la clasifica ahí mismo, sin Internet (borde). Si la red no está segura, responde "no concluyente". Cuando el teléfono llega a una red Wi-Fi, los diagnósticos se envían a una computadora de la comunidad que los concentra por parcela (niebla).

El modelo es un apoyo para detectar problemas a tiempo. No sustituye el diagnóstico de un agrónomo.

## Resultados principales

| Modelo | Exactitud en prueba | F1 macro | Tamaño |
|---|---|---|---|
| CNN base (Keras, 23 909 parámetros) | 66.0 % | 0.647 | 322 KB |
| CNN base (PyTorch, misma red) | 64.8 % | 0.640 | 97 KB |
| scikit-learn: histogramas de color + bosque aleatorio | 74.9 % | 0.745 | 18 981 KB |
| MobileNetV2 con transferencia de aprendizaje | 87.6 % | 0.876 | 21 282 KB |
| **MobileNetV2 mitigado (modelo final)** | **88.2 %** | **0.881** | 8 705 KB (`.tflite`) · 2 477 KB (cuantizado) |

- Con el umbral de 0.55, el modelo final responde el 95.7 % de las fotos de prueba y acierta el 90.1 % de las que responde.
- La mitigación (aumento de datos que simula luz, desenfoque y ruido) mantuvo la exactitud y mejoró mucho la tolerancia: con desenfoque sigma 2 pasó de 56.5 % a 80.4 %, y con ruido de 0.10 de 41.5 % a 70.6 %.
- La exportación a TFLite sin cuantizar predice la misma clase que Keras en el 100 % de las fotos de prueba. La cuantizada coincide en el 97.4 % y pesa 3.5 veces menos.

El análisis completo está en el notebook y en el informe.

## Estructura del repositorio

```
PI_Tema2_Pareja2.ipynb   notebook ejecutado: datos, Fase 2, Fase 3, Fase 4 y Fase 7
src/                     datos.py, modelo.py, entrenar.py, evaluar.py (los mismos que escribe el notebook)
modelos/                 .keras, .pt, .tflite, config.json y el clasificador de scikit-learn
  despliegue/            modelo final: modelo.tflite, modelo_q.tflite y config.json
api/                     API con FastAPI, app web y Dockerfile (nodo de niebla)
movil/                   app de Android en Kotlin y su .apk (borde)
campo/                   fotos de campo y campo.csv
mediciones/              tiempos y resultados en CSV
tutoriales/              tutoriales oficiales de TensorFlow y PyTorch ejecutados
informe/                 informe técnico (PDF) y presentación
```

## Cómo reproducirlo

### 1. Notebook (Google Colab)

1. Descargar el conjunto **Sugarcane Leaf Disease Dataset** de Kaggle (`archive.zip`, 2 521 imágenes en 5 carpetas).
2. En Google Drive, crear `MyDrive/PI_Tema2/` y subir ahí el `archive.zip` sin descomprimir.
3. Abrir `PI_Tema2_Pareja2.ipynb` en Colab con GPU T4 y dar *Ejecutar todas*. Tarda entre 20 y 50 minutos. Todo se guarda en `MyDrive/PI_Tema2/` (modelos, mediciones y figuras).

La semilla es 202 y la división es estratificada (70/15/15) sobre la lista de archivos, después de quitar 210 imágenes repetidas, así que se obtiene la misma división en cualquier computadora.

### 2. API y app web (computadora)

```
cd api
docker build -t cana-api:1.0 .
docker run -d --name cana-api -p 8000:8000 -v "%cd%/datos:/api/datos" cana-api:1.0
```

Abrir `http://127.0.0.1:8000`. Desde el teléfono, en la misma red Wi-Fi: `http://IP-DE-LA-COMPUTADORA:8000`. Detalles en [`api/README.md`](api/README.md).

### 3. App móvil (teléfono Android)

Instalar `movil/CanaPareja2.apk`. En la app, escribir la parcela, tomar o elegir la foto, y en "Dirección de la computadora" poner `http://IP-DE-LA-COMPUTADORA:8000` para sincronizar. Detalles en [`movil/README.md`](movil/README.md).

### 4. Fotos de campo

Copiar las fotos y el `campo.csv` a `campo/` (y a `MyDrive/PI_Tema2/campo/` para la sección 6 del notebook). Con la API corriendo: `python api/probar_campo.py`.

## Datos y licencia

**Sugarcane Leaf Disease Dataset**, Daphal, S. D. y Koli, S. M. (2022), Savitribai Phule Pune University. Mendeley Data, V1, doi: 10.17632/9424skmnrk.1. Licencia **CC BY 4.0**, que permite usarlo y modificarlo dando crédito a los autores. Usamos la copia de Kaggle (2 521 imágenes JPEG).


## Distribución del trabajo

| Parte | Responsable principal |
|---|---|
| Parte A (problemas a mano) | Ambos |
| Datos, limpieza y división | Luis |
| Análisis de la CNN, umbral y tolerancia (Cómputo Suave) | Marisol |
| Keras, PyTorch y scikit-learn (Programación para IA) | Luis |
| Sesgos, mitigación y Grad-CAM (Modelos de Aprendizaje Automático) | Marisol |
| API, app web y Docker | Luis |
| App móvil, pruebas en el teléfono y fotos de campo | Marisol |
| Informe y presentación | Ambos |


## Declaración de uso de IA
Durante el proyecto usamos **Claude** (Anthropic)
| | |
|---|---|
| **Nivel de uso:** | Nivel 2 y 3 |
| **Porcentage gobal estimado de IA:** | 30% |

| | |
|-----|-----|
| **Modelo** | Sonnet 5.5
| **Seccion** | Parte B
| **Proposito** | Entender lo que solicita: 1.-Proponer la estructura del notebook y de los módulos `src/`, y escribir partes del código del notebook, la API, la app web y la app de Android, 2.-Revisar errores al ejecutar en Colab, Docker y Android Studio, 3.-Estructura del README e Informe tecnico a partir de nuestras pruebas y resultados   |
| **Porcentaje** | 30% |

## Servicio en la nube

La API también está desplegada en Render (plan gratuito), con la misma imagen de Docker:
https://cana-api-pareja2.onrender.com

Si no se usa durante 15 minutos se duerme, y la primera vez tarda unos 50 segundos en abrir. El historial se borra cuando el servicio se reinicia.

## Informe y presentación

Están en la carpeta `Informe/`.
