package mx.tecnm.valles.cana

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

// Manda un diagnostico a POST /resultados de la API (nodo de niebla).
// Se llama desde un hilo aparte (nunca desde el hilo de la interfaz).
object Sincronizador {

    /**
     * Regresa true si la API contesto 201 (guardado o ya lo tenia).
     * Si no hay red lanza una excepcion (la atrapamos en MainActivity para avisar).
     */
    fun enviar(urlBase: String, origen: String, d: Diagnostico): Boolean {
        // OJO: en el telefono "localhost" es el propio telefono,
        // por eso urlBase debe ser la IP de la computadora, por ejemplo http://192.168.1.71:8000
        val url = URL(urlBase.trim().trimEnd('/') + "/resultados")
        val conexion = url.openConnection() as HttpURLConnection
        try {
            conexion.requestMethod = "POST"
            // Render (plan gratuito) se duerme y tarda hasta ~50 s en despertar, por eso esperamos mas
            conexion.connectTimeout = 15000
            conexion.readTimeout = 60000
            conexion.doOutput = true
            conexion.setRequestProperty("Content-Type", "application/json; charset=utf-8")

            // el JSON que espera la API. fecha_diagnostico es cuando se tomo la foto,
            // e id_local evita duplicados si el envio se corta y se repite
            val cuerpo = JSONObject()
            cuerpo.put("origen", origen)
            cuerpo.put("parcela", d.parcela)
            cuerpo.put("clase", d.clase)
            cuerpo.put("confianza", Math.round(d.confianza * 10000) / 10000.0)
            cuerpo.put("fecha_diagnostico", d.fecha)
            cuerpo.put("tiempo_ms", Math.round(d.msInferencia * 100) / 100.0)
            cuerpo.put("id_local", d.id)

            conexion.outputStream.use { it.write(cuerpo.toString().toByteArray(Charsets.UTF_8)) }
            return conexion.responseCode == 201
        } finally {
            conexion.disconnect()
        }
    }
}
