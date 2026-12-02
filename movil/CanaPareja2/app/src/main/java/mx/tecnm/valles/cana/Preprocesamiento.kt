package mx.tecnm.valles.cana

// Preprocesamiento igual al del notebook del proyecto (datos.py):
//   RGB -> redimensionar a 224x224 (bilineal) -> redondear a entero 0-255 -> dividir entre 255
// (en el notebook las imagenes se guardan como uint8, por eso se redondea)
//
// No usamos Bitmap.createScaledBitmap porque redimensiona distinto a tf.image.resize. Aqui calculamos cada pixel de salida como
// tf.image.resize: se toma el centro del pixel, se busca en la imagen original
// y se mezclan los 4 vecinos mas cercanos. Lo probamos contra TensorFlow en Python
// y la diferencia maxima fue menor a 0.01 (en escala de 0 a 255).
//
// Este archivo no usa nada de Android para poder probarlo en la computadora.
object Preprocesamiento {

    /**
     * ancho, alto: tamano de la imagen original
     * tam: tamano de entrada del modelo (224, se lee del config.json)
     * pixel(x, y): color del pixel como Int ARGB, igual que Bitmap.getPixel(x, y)
     * Regresa un arreglo [1][tam][tam][3] con valores entre 0 y 1, listo para el interprete.
     */
    fun redimensionar(ancho: Int, alto: Int, tam: Int, pixel: (Int, Int) -> Int): Array<Array<Array<FloatArray>>> {
        val entrada = Array(1) { Array(tam) { Array(tam) { FloatArray(3) } } }
        val escalaY = alto.toFloat() / tam
        val escalaX = ancho.toFloat() / tam

        for (y in 0 until tam) {
            val fy = (y + 0.5f) * escalaY - 0.5f       // posicion en la imagen original
            val y0 = Math.floor(fy.toDouble()).toInt()
            val dy = fy - y0                            // que tanto pesa la fila de abajo
            val ya = limitar(y0, alto)
            val yb = limitar(y0 + 1, alto)

            for (x in 0 until tam) {
                val fx = (x + 0.5f) * escalaX - 0.5f
                val x0 = Math.floor(fx.toDouble()).toInt()
                val dx = fx - x0
                val xa = limitar(x0, ancho)
                val xb = limitar(x0 + 1, ancho)

                // los 4 vecinos
                val p1 = pixel(xa, ya)
                val p2 = pixel(xb, ya)
                val p3 = pixel(xa, yb)
                val p4 = pixel(xb, yb)

                for (c in 0 until 3) {
                    // canal 0 = R (bits 16-23), 1 = G (bits 8-15), 2 = B (bits 0-7)
                    val corrimiento = 16 - 8 * c
                    val v1 = ((p1 shr corrimiento) and 0xFF).toFloat()
                    val v2 = ((p2 shr corrimiento) and 0xFF).toFloat()
                    val v3 = ((p3 shr corrimiento) and 0xFF).toFloat()
                    val v4 = ((p4 shr corrimiento) and 0xFF).toFloat()

                    val arriba = v1 + (v2 - v1) * dx
                    val abajo = v3 + (v4 - v3) * dx
                    val valor = arriba + (abajo - arriba) * dy

                    entrada[0][y][x][c] = Math.round(valor) / 255f      // igual que en el entrenamiento
                }
            }
        }
        return entrada
    }

    // para no salirnos de la imagen en las orillas
    private fun limitar(valor: Int, tamano: Int): Int {
        return Math.min(Math.max(valor, 0), tamano - 1)
    }
}
