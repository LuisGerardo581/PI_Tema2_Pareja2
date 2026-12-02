# modelos/

Archivos que genera el notebook. Se copian desde Google Drive (`MyDrive/PI_Tema2/modelos/`).

| Archivo | Qué es |
|---|---|
| `modelo_base.keras` | CNN base en Keras (23 909 parámetros, 128 × 128) |
| `modelo_base.pt` | La misma CNN base en PyTorch (`state_dict` y configuración) |
| `modelo.keras` | MobileNetV2 con transferencia de aprendizaje (224 × 224) |
| `modelo.tflite`, `modelo_q.tflite`, `config.json` | Exportación de la Fase 4 (sin cuantizar y cuantizado) |
| `modelo_mitigado.keras` | MobileNetV2 después del aumento de datos dirigido (Fase 7) |
| `clasificador_base_sklearn.joblib` | Pipeline de histogramas de color y bosque aleatorio |
| `despliegue/` | **Modelo final** (el mitigado) exportado a TFLite con su `config.json`. Es el que usan la API y la app |
