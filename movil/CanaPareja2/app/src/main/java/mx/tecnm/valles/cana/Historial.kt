package mx.tecnm.valles.cana

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

// Un diagnostico guardado en el telefono
data class Diagnostico(
    val id: Long,           // usamos la hora en milisegundos como id
    val fecha: String,      // "2026-12-01 09:30:05" (cuando se tomo, aunque se envie despues)
    val parcela: String,
    val clase: String,      // clase o "no concluyente"
    val confianza: Float,
    val msInferencia: Double,
    val enviado: Boolean    // si ya se mando a POST /resultados
)

// El historial se guarda en un archivo JSON dentro de la app (filesDir),
// asi se conserva aunque se cierre la aplicacion o se apague el telefono.
object Historial {

    private const val ARCHIVO = "historial.json"

    fun cargar(context: Context): MutableList<Diagnostico> {
        val lista = mutableListOf<Diagnostico>()
        val archivo = File(context.filesDir, ARCHIVO)
        if (!archivo.exists()) return lista

        try {
            val arreglo = JSONArray(archivo.readText())
            for (i in 0 until arreglo.length()) {
                val o = arreglo.getJSONObject(i)
                lista.add(
                    Diagnostico(
                        id = o.getLong("id"),
                        fecha = o.getString("fecha"),
                        parcela = o.optString("parcela", "sin parcela"),
                        clase = o.getString("clase"),
                        confianza = o.getDouble("confianza").toFloat(),
                        msInferencia = o.optDouble("ms_inferencia", 0.0),
                        enviado = o.getBoolean("enviado")
                    )
                )
            }
        } catch (e: Exception) {
            // si el archivo se dano empezamos con el historial vacio
            lista.clear()
        }
        return lista
    }

    fun guardar(context: Context, lista: List<Diagnostico>) {
        val arreglo = JSONArray()
        for (d in lista) {
            val o = JSONObject()
            o.put("id", d.id)
            o.put("fecha", d.fecha)
            o.put("parcela", d.parcela)
            o.put("clase", d.clase)
            o.put("confianza", d.confianza.toDouble())
            o.put("ms_inferencia", d.msInferencia)
            o.put("enviado", d.enviado)
            arreglo.put(o)
        }
        File(context.filesDir, ARCHIVO).writeText(arreglo.toString())
    }
}
