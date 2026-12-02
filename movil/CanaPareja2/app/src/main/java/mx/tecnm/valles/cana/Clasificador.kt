package mx.tecnm.valles.cana

import android.content.Context
import android.graphics.Bitmap
import android.os.Build
import org.json.JSONObject
import org.tensorflow.lite.Interpreter
import org.tensorflow.lite.support.common.FileUtil

// Resultado de clasificar una foto
data class Resultado(
    val clase: String,              // la clase, o "no concluyente" si no llega al umbral
    val claseProbable: String,      // la clase con mayor probabilidad (aunque no llegue)
    val confianza: Float,
    val concluyente: Boolean,
    val probabilidades: FloatArray,
    val msInferencia: Double,       // solo interprete.run()
    val msTotal: Double,            // preprocesar + inferencia
    val primera: Boolean            // si fue la primera inferencia desde que se abrio la app
)

// Resultado de medir los tiempos de un modelo
data class Medicion(
    val archivo: String,
    val tamanoKb: Double,
    val cargaMs: Double,            // leer el archivo y crear el interprete
    val primeraMs: Double,          // primera inferencia (el interprete prepara todo aqui)
    val promedioMs: Double,         // promedio de las siguientes
    val repeticiones: Int
)

// Carga el modelo y el config.json de assets/ y clasifica fotos.
// Las clases, los nombres en espanol, el tamano y el umbral se leen del config.json
// (nada escrito a mano), asi que al cambiar el modelo solo se cambian los assets.
class Clasificador(context: Context, val archivoModelo: String = "modelo.tflite") {

    val clases: List<String>
    val clasesEs: List<String>
    val tam: Int
    val umbral: Float
    val cargaMs: Double
    private val interprete: Interpreter
    private var inferencias = 0

    init {
        val texto = context.assets.open("config.json").bufferedReader().use { it.readText() }
        val config = JSONObject(texto)

        val arregloClases = config.getJSONArray("clases")
        clases = List(arregloClases.length()) { i -> arregloClases.getString(i) }
        val arregloEs = config.optJSONArray("clases_es")
        clasesEs = if (arregloEs != null) List(arregloEs.length()) { i -> arregloEs.getString(i) } else clases
        tam = config.getJSONArray("tam_imagen").getInt(0)
        umbral = config.getDouble("umbral").toFloat()

        val inicio = System.nanoTime()
        val opciones = Interpreter.Options().setNumThreads(4)
        interprete = Interpreter(FileUtil.loadMappedFile(context, archivoModelo), opciones)
        cargaMs = (System.nanoTime() - inicio) / 1_000_000.0
    }

    fun nombre(clase: String): String {
        val i = clases.indexOf(clase)
        return if (i >= 0) clasesEs[i] else if (clase == "no concluyente") "No concluyente" else clase
    }

    fun preprocesar(foto: Bitmap): Array<Array<Array<FloatArray>>> {
        // getPixel no funciona con bitmaps de tipo HARDWARE, por si acaso lo copiamos
        val img = if (Build.VERSION.SDK_INT >= 26 && foto.config == Bitmap.Config.HARDWARE) {
            foto.copy(Bitmap.Config.ARGB_8888, false)
        } else {
            foto
        }
        // leer todos los pixeles de una vez es mucho mas rapido que getPixel uno por uno
        val ancho = img.width
        val pixeles = IntArray(ancho * img.height)
        img.getPixels(pixeles, 0, ancho, 0, 0, ancho, img.height)
        return Preprocesamiento.redimensionar(ancho, img.height, tam) { x, y -> pixeles[y * ancho + x] }
    }

    // @Synchronized para que dos fotos no usen el interprete al mismo tiempo
    @Synchronized
    fun clasificar(foto: Bitmap): Resultado {
        val inicio = System.nanoTime()
        val entrada = preprocesar(foto)

        val inicioInferencia = System.nanoTime()
        val salida = Array(1) { FloatArray(clases.size) }
        interprete.run(entrada, salida)
        val fin = System.nanoTime()
        inferencias++

        val probabilidades = salida[0]
        var indice = 0
        for (i in probabilidades.indices) {
            if (probabilidades[i] > probabilidades[indice]) indice = i
        }
        val confianza = probabilidades[indice]
        val concluyente = confianza >= umbral

        return Resultado(
            clase = if (concluyente) clases[indice] else "no concluyente",
            claseProbable = clases[indice],
            confianza = confianza,
            concluyente = concluyente,
            probabilidades = probabilidades,
            msInferencia = (fin - inicioInferencia) / 1_000_000.0,
            msTotal = (fin - inicio) / 1_000_000.0,
            primera = inferencias == 1
        )
    }

    // Solo el tiempo del modelo con una entrada ya preparada
    fun soloInferencia(entrada: Array<Array<Array<FloatArray>>>): Double {
        val salida = Array(1) { FloatArray(clases.size) }
        val inicio = System.nanoTime()
        interprete.run(entrada, salida)
        return (System.nanoTime() - inicio) / 1_000_000.0
    }

    fun cerrar() {
        interprete.close()
    }

    companion object {
        // Mide un modelo desde cero: lo carga (tiempo de carga), toma el tiempo de la
        // primera inferencia y luego el promedio de las siguientes "repeticiones".
        fun medir(context: Context, archivo: String, foto: Bitmap, repeticiones: Int = 20): Medicion {
            val tamanoKb = context.assets.openFd(archivo).use { it.length } / 1024.0

            val c = Clasificador(context, archivo)
            val entrada = c.preprocesar(foto)
            val primera = c.soloInferencia(entrada)
            var suma = 0.0
            for (i in 1..repeticiones) {
                suma += c.soloInferencia(entrada)
            }
            c.cerrar()

            return Medicion(archivo, tamanoKb, c.cargaMs, primera, suma / repeticiones, repeticiones)
        }
    }
}
