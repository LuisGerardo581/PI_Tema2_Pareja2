package mx.tecnm.valles.cana

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri

// Abre una imagen (de la galeria o la que guardo la camara) y la endereza segun el EXIF
// (las fotos de telefono muchas veces se guardan de lado y la rotacion va en el EXIF).
object Imagenes {

    // Las fotos de la camara pueden ser de 4000 x 3000 o mas. Para no llenar la memoria,
    // si el lado mayor pasa de este valor se abre a la mitad, a la cuarta parte, etc.
    // Las fotos del conjunto de datos miden alrededor de 1040 px, asi que esas se abren completas.
    private const val LADO_MAXIMO = 2048

    fun cargar(context: Context, uri: Uri): Bitmap? {
        // primero solo se lee el tamano, sin abrir la imagen
        val tamanos = BitmapFactory.Options()
        tamanos.inJustDecodeBounds = true
        context.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, tamanos) }
        var muestreo = 1
        while (Math.max(tamanos.outWidth, tamanos.outHeight) / muestreo > LADO_MAXIMO) {
            muestreo *= 2
        }

        val opciones = BitmapFactory.Options()
        opciones.inSampleSize = muestreo
        val foto = context.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, opciones) }
            ?: return null

        val orientacion = try {
            context.contentResolver.openInputStream(uri)?.use {
                ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)
            } ?: ExifInterface.ORIENTATION_NORMAL
        } catch (e: Exception) {
            ExifInterface.ORIENTATION_NORMAL     // por ejemplo un PNG que no trae EXIF
        }

        val grados = when (orientacion) {
            ExifInterface.ORIENTATION_ROTATE_90 -> 90f
            ExifInterface.ORIENTATION_ROTATE_180 -> 180f
            ExifInterface.ORIENTATION_ROTATE_270 -> 270f
            else -> 0f
        }
        if (grados == 0f) return foto

        val matriz = Matrix()
        matriz.postRotate(grados)
        return Bitmap.createBitmap(foto, 0, 0, foto.width, foto.height, matriz, true)
    }
}
