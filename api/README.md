# API y app web (nodo de niebla)

Servicio con FastAPI que corre en la computadora de la pareja dentro de un contenedor Docker. Clasifica fotos de hojas de caña con el modelo final del notebook (`modelos/despliegue/`) y concentra los diagnósticos que envían los teléfonos por la red Wi-Fi local.

## Rutas

| Ruta | Qué hace |
|---|---|
| `GET /` | App web con dos vistas: **Diagnóstico** (subir o tomar una foto y clasificarla) e **Historial** (diagnósticos de todos los teléfonos, filtrados por fecha y parcela, con un resumen por parcela) |
| `GET /salud` | Regresa `{"estado": "ok"}` |
| `GET /info` | Modelo cargado, clases, tamaño de imagen, umbral, exactitud en prueba y tiempo de carga |
| `POST /predecir` | Recibe una imagen (`imagen`) y opcionalmente `origen` y `parcela`. Devuelve la clase, su probabilidad, todas las probabilidades y el tiempo de cómputo. Si la probabilidad máxima es menor al umbral (0.55), la clase es `"no concluyente"` |
| `POST /resultados` | Recibe un diagnóstico hecho en el teléfono: `origen`, `parcela`, `clase`, `confianza`, `fecha_diagnostico`, `tiempo_ms` e `id_local`. Si el mismo teléfono reenvía el mismo `id_local`, no se duplica |
| `GET /resultados` | Lista los diagnósticos. Filtros: `fecha` (AAAA-MM-DD), `parcela`, `origen`, `limite` |
| `GET /resumen` | Cuántos diagnósticos de cada clase hay por parcela (opcional `fecha`) |

La documentación interactiva queda en `http://IP:8000/docs`.

Errores: 415 si lo que llega a `/predecir` no es una imagen y 422 si a `/resultados` le falta un campo, la confianza no está entre 0 y 1, la clase no existe o la fecha no tiene el formato correcto.

## Cómo ejecutarlo con Docker

Desde esta carpeta (`api/`):

```
docker build -t cana-api:1.0 .
docker run -d --name cana-api -p 8000:8000 -v "%cd%/datos:/api/datos" cana-api:1.0
```

En PowerShell el volumen se escribe `-v "${PWD}/datos:/api/datos"`. El volumen sirve para que la base de datos (`datos/resultados.db`) no se borre al recrear el contenedor.

Para usar el modelo cuantizado: `docker run ... -e MODELO=q cana-api:1.0`.

Luego:

- En la misma computadora: `http://127.0.0.1:8000`
- Desde el teléfono, en la misma red Wi-Fi: `http://IP-DE-LA-COMPUTADORA:8000`. La IP sale con `ipconfig`, en "Dirección IPv4" del adaptador Wi-Fi. Si no abre, hay que permitir Docker o el puerto 8000 en el Firewall de Windows para redes privadas.

Sin Docker (para desarrollo): `pip install -r requirements.txt` y `uvicorn app.main:app --host 0.0.0.0 --port 8000`.

Las versiones de todas las dependencias están fijas en `requirements.txt`, y la imagen usa Python 3.12 con solo el intérprete de LiteRT (`ai-edge-litert`), sin TensorFlow completo.

## Preprocesamiento

`app/predictor.py` prepara la imagen igual que `datos.py` del notebook: corrige la rotación con el EXIF, pasa a RGB, redimensiona a 224 × 224 con `cv2.resize` bilineal (que da lo mismo que `tf.image.resize`), redondea a entero y divide entre 255. Lo verificamos con las 347 fotos de prueba: la API dio 88.18 % de exactitud, respondió el 95.7 % y acertó el 90.1 % de lo que respondió, exactamente lo mismo que el notebook.

## Scripts de prueba

Con el servicio corriendo:

- `python cliente.py --foto ../campo/FOTO.jpg --etiqueta pc-local` revisa todas las rutas y los errores, manda la misma foto 30 veces y guarda en `../mediciones/tiempos_api_<etiqueta>.csv` el tiempo total, el de cómputo y el de red, separando el primer envío.
- `python probar_campo.py` manda todas las fotos de `../campo/` (según `campo.csv`) y guarda en `../mediciones/api_campo.csv` la predicción, la probabilidad y si fue correcta.
