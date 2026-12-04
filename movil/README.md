# App móvil (borde): Caña Pareja 2

App de Android en Kotlin que clasifica fotos de hojas de caña **en el propio teléfono, sin Internet**, con el modelo final del notebook (`modelos/despliegue/`: `modelo.tflite`, `modelo_q.tflite` y `config.json`, copiados en `app/src/main/assets/`).

Viene de nuestra app de la Práctica 4, que a su vez parte del ejemplo oficial de LiteRT (`google-ai-edge/litert-samples`, `image_classification/android`). Del ejemplo conservamos la configuración de Gradle y la forma de usar LiteRT (`Interpreter`, `FileUtil.loadMappedFile` e `interprete.run`).

## Qué hace

1. Se escribe la **parcela** (se recuerda para la siguiente vez).
2. **Tomar foto** abre la cámara y guarda la foto completa en `Android/data/mx.tecnm.valles.cana/files/Pictures/`, o **Galería** permite elegir una foto que ya está en el teléfono.
3. La app clasifica la foto en el teléfono y muestra la clase en español con su confianza, o **"No concluyente"** si la confianza es menor al umbral del `config.json` (0.55), junto con las probabilidades de las 5 clases y el tiempo de inferencia.
4. Cada diagnóstico se guarda en el **historial** del teléfono (fecha, parcela, clase, confianza y si ya se envió).
5. **Sincronizar** manda los pendientes a `POST /resultados` de la API de la computadora cuando el teléfono está en la misma red Wi-Fi. Si no hay conexión (por ejemplo, en modo avión), avisa y los diagnósticos se quedan pendientes para después.
6. **Medir tiempos** carga cada modelo desde cero y mide el tiempo de carga, la primera inferencia y el promedio de las 20 siguientes, para el modelo cuantizado y el sin cuantizar.

## Cambios respecto a la Práctica 4

| Parte | Práctica 4 (flores) | Proyecto (caña) |
|---|---|---|
| Modelo | CNN propia, 96 × 96 | MobileNetV2 mitigado, 224 × 224 |
| Nombres de las clases | Escritos en el código | `clases_es` del `config.json` |
| Foto de la cámara | Miniatura del Intent | Foto completa guardada con `FileProvider` (la miniatura queda chica para 224 × 224) |
| Fotos muy grandes | No hacía falta | Si el lado mayor pasa de 2048 px se abren a la mitad para no llenar la memoria |
| Preprocesamiento | Bilineal y dividir entre 255 | Igual, más redondeo a entero, porque el notebook guarda las imágenes como `uint8` |
| Lectura de pixeles | `getPixel` uno por uno | `getPixels` de una vez (mucho más rápido con fotos grandes) |
| Datos enviados | origen, clase, confianza | origen (modelo del teléfono), parcela, clase, confianza, fecha del diagnóstico, tiempo de inferencia e id local |

## Preprocesamiento

`Preprocesamiento.kt` hace lo mismo que `datos.py`: toma los pixeles en orden RGB, redimensiona a 224 × 224 con interpolación bilineal calculada igual que `tf.image.resize`, redondea y divide entre 255. Lo probamos en la computadora con 4 fotos reales del conjunto (de 736 × 452 a 758 × 1600) contra `datos.cargar_imagen`: la diferencia máxima fue de 1/255 en menos del 0.2 % de los valores, por el redondeo.

## Cómo compilar e instalar

1. Abrir la carpeta `CanaPareja2` en Android Studio y esperar a que Gradle sincronice. Si Gradle se queja de la versión de Java, elegir JDK 17 o 21 en *Settings → Build Tools → Gradle → Gradle JDK*.
2. *Build → Generate App Bundles or APKs → Generate APKs*. El archivo queda en `app/build/outputs/apk/debug/app-debug.apk`. Se copia a esta carpeta como `CanaPareja2.apk`.
3. En el teléfono: copiar el `.apk`, abrirlo desde Archivos, permitir "instalar apps de origen desconocido" y tocar **Instalar** (si sale Play Protect, "Instalar de todas formas").

## Configurar la dirección de la API

Para que el productor solo vea lo que necesita, los datos técnicos (modelo, umbral, tiempo de carga) y el campo **"Dirección de la computadora (API)"** están ocultos. Se muestran **manteniendo presionado el título "Hojas de caña"**, y se vuelven a ocultar de la misma forma.

Por defecto la app sincroniza con la API en Render: `https://cana-api-pareja2.onrender.com`. Para usar la computadora de la red local se escribe `http://IP-DE-LA-COMPUTADORA:8000`, por ejemplo `http://192.168.1.71:8000`, con el teléfono y la computadora en la misma red Wi-Fi. En el teléfono, `localhost` es el propio teléfono, por eso se usa la IP. El `AndroidManifest.xml` trae `usesCleartextTraffic="true"` porque la API de la red local usa `http`.

Como Render (plan gratuito) se duerme después de 15 minutos sin uso, la app espera hasta 60 segundos la respuesta al sincronizar.
