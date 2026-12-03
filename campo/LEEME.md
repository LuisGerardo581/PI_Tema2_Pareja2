# campo/

Fotografías de hojas de caña tomadas en la región, con su archivo `campo.csv`.

- `campo_01.jpg` a `campo_12.jpg`: 12 fotos de una sola hoja, tomadas por Marisol en el Tec de Ciudad Valles el 3 de diciembre de 2026, tal como salieron de la cámara.
- `recortes/`: las mismas fotos recortadas a mano a un rectángulo sobre la hoja, como lo haría el usuario con el editor del teléfono.

Columnas de `campo.csv`:

```
archivo,clase_real,iluminacion,fondo,parcela,fecha,identifico,notas
```

- `clase_real`: Healthy, Mosaic, RedRot, Rust, Yellow, o `desconocida` si no estamos seguros. La identificamos a simple vista, sin ser expertos.
- `notas`: lo que vimos en cada hoja.

Los resultados del modelo están en `../mediciones/campo_resultados.csv` (los dos archivos TFLite, foto completa y recortada) y el análisis en la sección 6 del notebook y en el informe.

Las fotos no llevan ubicación GPS ni datos de personas (ver la sección de privacidad del informe).
