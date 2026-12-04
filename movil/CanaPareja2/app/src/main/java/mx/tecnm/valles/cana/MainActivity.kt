package mx.tecnm.valles.cana

// Proyecto integrador - Tema 2 - Pareja 2
// Marisol Rivera Correa (24690123) y Luis Gerardo Moctezuma Avila (24690682)
//
// App del borde: clasifica fotos de hojas de cana en el propio telefono, sin Internet,
// con el modelo MobileNetV2 mitigado del notebook (modelos/despliegue).
// Guarda el historial con la parcela y lo manda a la API (nodo de niebla) con Sincronizar.
// Viene de la app de la Practica 4, que a su vez parte del ejemplo oficial de LiteRT.

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import android.util.Log
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.core.content.FileProvider
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MainActivity : Activity() {

    companion object {
        private const val PEDIR_CAMARA = 1
        private const val FOTO_CAMARA = 2
        private const val FOTO_GALERIA = 3
        // por defecto se sincroniza con la API en Render (nube); se puede cambiar en las opciones tecnicas
        private const val URL_POR_DEFECTO = "https://cana-api-pareja2.onrender.com"
        private const val TAG = "CanaPareja2"
    }

    private lateinit var clasificador: Clasificador
    private lateinit var historial: MutableList<Diagnostico>
    private var ultimaFoto: Bitmap? = null
    private var archivoCamara: File? = null       // donde la camara guarda la foto completa

    private lateinit var txtInfo: TextView
    private lateinit var panelTecnico: LinearLayout
    private lateinit var edtParcela: EditText
    private lateinit var imgFoto: ImageView
    private lateinit var txtClase: TextView
    private lateinit var txtDetalle: TextView
    private lateinit var edtUrl: EditText
    private lateinit var btnSincronizar: Button
    private lateinit var btnMedir: Button
    private lateinit var txtMedicion: TextView
    private lateinit var txtTituloHistorial: TextView
    private lateinit var listaHistorial: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        txtInfo = findViewById(R.id.txtInfo)
        panelTecnico = findViewById(R.id.panelTecnico)
        edtParcela = findViewById(R.id.edtParcela)
        imgFoto = findViewById(R.id.imgFoto)
        txtClase = findViewById(R.id.txtClase)
        txtDetalle = findViewById(R.id.txtDetalle)
        edtUrl = findViewById(R.id.edtUrl)
        btnSincronizar = findViewById(R.id.btnSincronizar)
        btnMedir = findViewById(R.id.btnMedir)
        txtMedicion = findViewById(R.id.txtMedicion)
        txtTituloHistorial = findViewById(R.id.txtTituloHistorial)
        listaHistorial = findViewById(R.id.listaHistorial)

        // el modelo se carga una sola vez al abrir la app
        clasificador = Clasificador(this)
        txtInfo.text = String.format(
            Locale.US, "%s · %d clases · %d×%d · umbral %.2f · carga %.0f ms · sin Internet",
            clasificador.archivoModelo, clasificador.clases.size, clasificador.tam, clasificador.tam,
            clasificador.umbral, clasificador.cargaMs
        )

        // la direccion de la API y la parcela se guardan para no escribirlas cada vez
        val ajustes = getSharedPreferences("ajustes", Context.MODE_PRIVATE)
        val urlGuardada = ajustes.getString("url_api", "").orEmpty()
        edtUrl.setText(if (urlGuardada.isEmpty()) URL_POR_DEFECTO else urlGuardada)
        edtParcela.setText(ajustes.getString("parcela", ""))

        // si la app se cerro mientras la camara estaba abierta, recuperamos el archivo
        savedInstanceState?.getString("archivo_camara")?.let { archivoCamara = File(it) }

        historial = Historial.cargar(this)
        mostrarHistorial()

        findViewById<Button>(R.id.btnCamara).setOnClickListener { abrirCamara() }
        findViewById<Button>(R.id.btnGaleria).setOnClickListener { abrirGaleria() }
        btnSincronizar.setOnClickListener { sincronizar() }
        btnMedir.setOnClickListener { medirTiempos() }

        // Las opciones tecnicas (datos del modelo y direccion de la API) estan ocultas para que
        // el productor solo vea lo que necesita. Se muestran manteniendo presionado el titulo.
        findViewById<TextView>(R.id.txtTitulo).setOnLongClickListener {
            mostrarOpcionesTecnicas(panelTecnico.visibility != View.VISIBLE)
            true
        }
    }

    private fun mostrarOpcionesTecnicas(mostrar: Boolean) {
        panelTecnico.visibility = if (mostrar) View.VISIBLE else View.GONE
        if (!mostrar) guardarAjustes()
        avisar(if (mostrar) "Opciones técnicas visibles" else "Opciones técnicas ocultas")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        archivoCamara?.let { outState.putString("archivo_camara", it.absolutePath) }
    }

    override fun onPause() {
        super.onPause()
        guardarAjustes()
    }

    override fun onDestroy() {
        super.onDestroy()
        clasificador.cerrar()
    }

    private fun guardarAjustes() {
        getSharedPreferences("ajustes", Context.MODE_PRIVATE).edit()
            .putString("url_api", edtUrl.text.toString().trim())
            .putString("parcela", edtParcela.text.toString().trim())
            .apply()
    }

    private fun parcelaActual(): String {
        val p = edtParcela.text.toString().trim()
        return if (p.isEmpty()) "sin parcela" else p.take(40)
    }

    // ---------------- foto: camara y galeria ----------------

    private fun abrirCamara() {
        // como la app declara el permiso CAMERA, Android pide que este concedido
        // antes de abrir la camara
        if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            lanzarCamara()
        } else {
            requestPermissions(arrayOf(Manifest.permission.CAMERA), PEDIR_CAMARA)
        }
    }

    private fun lanzarCamara() {
        // En la Practica 4 la camara regresaba una miniatura (bastaba para 96 x 96).
        // Para 224 x 224 queremos la foto completa, asi que le damos un archivo donde guardarla.
        // Las fotos quedan en Android/data/mx.tecnm.valles.cana/files/Pictures y sirven como fotos de campo.
        val nombre = "HOJA_" + SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date()) + ".jpg"
        val archivo = File(getExternalFilesDir(Environment.DIRECTORY_PICTURES), nombre)
        archivoCamara = archivo
        val uri = FileProvider.getUriForFile(this, "$packageName.fotos", archivo)

        val intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        intent.putExtra(MediaStore.EXTRA_OUTPUT, uri)
        intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try {
            startActivityForResult(intent, FOTO_CAMARA)
        } catch (e: ActivityNotFoundException) {
            avisar("No se encontró una app de cámara")
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == PEDIR_CAMARA) {
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                lanzarCamara()
            } else {
                avisar("Sin permiso de cámara. Puedes usar la galería.")
            }
        }
    }

    private fun abrirGaleria() {
        val intent = Intent(Intent.ACTION_GET_CONTENT)
        intent.type = "image/*"
        startActivityForResult(Intent.createChooser(intent, "Elige una foto"), FOTO_GALERIA)
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK) return

        if (requestCode == FOTO_CAMARA) {
            val archivo = archivoCamara
            if (archivo == null || !archivo.exists() || archivo.length() == 0L) {
                avisar("La cámara no guardó la foto")
                return
            }
            val foto = Imagenes.cargar(this, Uri.fromFile(archivo))
            if (foto != null) clasificarFoto(foto) else avisar("No se pudo abrir la foto")
        } else if (requestCode == FOTO_GALERIA) {
            val uri = data?.data ?: return
            val foto = Imagenes.cargar(this, uri)
            if (foto != null) clasificarFoto(foto) else avisar("No se pudo abrir la imagen")
        }
    }

    // ---------------- clasificar ----------------

    private fun clasificarFoto(foto: Bitmap) {
        ultimaFoto = foto
        imgFoto.setImageBitmap(foto)
        imgFoto.visibility = View.VISIBLE
        txtClase.text = "Clasificando..."
        txtDetalle.text = ""
        val parcela = parcelaActual()
        guardarAjustes()

        // el modelo corre en otro hilo para no congelar la pantalla
        Thread {
            val r = clasificador.clasificar(foto)
            runOnUiThread {
                mostrarResultado(r)

                val fecha = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(Date())
                historial.add(0, Diagnostico(System.currentTimeMillis(), fecha, parcela, r.clase,
                    r.confianza, r.msInferencia, false))
                Historial.guardar(this, historial)
                mostrarHistorial()
            }
        }.start()
    }

    private fun mostrarResultado(r: Resultado) {
        val porcentaje = String.format(Locale.US, "%.1f %%", r.confianza * 100)
        if (r.concluyente) {
            txtClase.text = "${clasificador.nombre(r.clase)} ($porcentaje)"
            txtClase.setTextColor(Color.parseColor("#1F2A1C"))
        } else {
            txtClase.text = "No concluyente"
            txtClase.setTextColor(Color.parseColor("#A86B00"))
        }

        // probabilidades de mayor a menor
        val texto = StringBuilder()
        if (!r.concluyente) {
            texto.append("Confianza $porcentaje, menor que el umbral (${Math.round(clasificador.umbral * 100)} %).\n")
            texto.append("Lo más probable: ${clasificador.nombre(r.claseProbable)}.\n")
            texto.append("Toma otra foto más cerca, con buena luz y sin moverte.\n\n")
        }
        val orden = clasificador.clases.indices.sortedByDescending { r.probabilidades[it] }
        for (i in orden) {
            val linea = String.format(Locale.US, "%-16s %6.2f %%", clasificador.clasesEs[i], r.probabilidades[i] * 100)
            texto.append(linea).append("\n")
        }
        texto.append(String.format(Locale.US, "\nInferencia: %.1f ms · con preprocesamiento: %.1f ms", r.msInferencia, r.msTotal))
        if (r.primera) texto.append("\n(primera inferencia desde que se abrió la app)")
        texto.append("\n\nEs un apoyo: confirma con un técnico antes de aplicar un tratamiento.")
        txtDetalle.text = texto.toString()

        Log.i(TAG, "clase=${r.clase} confianza=${r.confianza} inferencia_ms=${r.msInferencia} primera=${r.primera}")
    }

    // ---------------- historial ----------------

    private fun mostrarHistorial() {
        val pendientes = historial.count { !it.enviado }
        txtTituloHistorial.text = "Historial (${historial.size} · $pendientes pendientes)"
        btnSincronizar.text = if (pendientes > 0) "Sincronizar ($pendientes)" else "Sincronizar"

        listaHistorial.removeAllViews()
        val margen = (8 * resources.displayMetrics.density).toInt()
        for (d in historial) {
            val fila = TextView(this)
            val estado = if (d.enviado) "✓ enviado" else "• pendiente"
            fila.text = String.format(
                Locale.US, "%s · %s\n%s   %.1f %%   %s",
                d.fecha.substring(5, 16), d.parcela, clasificador.nombre(d.clase), d.confianza * 100, estado
            )
            fila.textSize = 14f
            fila.setPadding(0, margen, 0, margen)
            fila.setTextColor(if (d.enviado) Color.parseColor("#3D7A35") else Color.parseColor("#33402F"))
            listaHistorial.addView(fila)
        }
    }

    // ---------------- sincronizar con la API (nodo de niebla) ----------------

    private fun sincronizar() {
        // si el campo quedo vacio usamos la direccion de Render
        val url = edtUrl.text.toString().trim().ifEmpty { URL_POR_DEFECTO }
        guardarAjustes()

        val pendientes = historial.filter { !it.enviado }
        if (pendientes.isEmpty()) {
            avisar("No hay diagnósticos pendientes")
            return
        }

        btnSincronizar.isEnabled = false
        btnSincronizar.text = "Enviando..."
        // el origen identifica al telefono en la app web, por ejemplo "movil-SM-A145M"
        val origen = ("movil-" + Build.MODEL).take(40)

        // la red nunca se usa desde el hilo de la interfaz (Android no lo permite)
        Thread {
            val enviados = mutableListOf<Long>()
            var sinConexion = false
            for (d in pendientes) {
                try {
                    if (Sincronizador.enviar(url, origen, d)) enviados.add(d.id)
                } catch (e: Exception) {
                    // modo avion, IP equivocada o el servicio apagado
                    Log.w(TAG, "Sin conexion: ${e.message}")
                    sinConexion = true
                    break
                }
            }

            runOnUiThread {
                for (i in historial.indices) {
                    if (historial[i].id in enviados) historial[i] = historial[i].copy(enviado = true)
                }
                Historial.guardar(this, historial)
                mostrarHistorial()
                btnSincronizar.isEnabled = true

                if (sinConexion && enviados.isEmpty()) {
                    avisar("Sin conexión. Los diagnósticos se guardan y se envían cuando haya Internet.")
                } else if (sinConexion) {
                    avisar("Se enviaron ${enviados.size}, pero se perdió la conexión")
                } else {
                    avisar("Enviados ${enviados.size} de ${pendientes.size}")
                }
            }
        }.start()
    }

    // ---------------- medir tiempos de los dos modelos ----------------

    private fun medirTiempos() {
        val foto = ultimaFoto
        if (foto == null) {
            avisar("Primero toma o elige una foto")
            return
        }
        btnMedir.isEnabled = false
        txtMedicion.text = "Midiendo..."

        Thread {
            val texto = StringBuilder()
            texto.append("Teléfono: ${Build.MANUFACTURER} ${Build.MODEL} (Android ${Build.VERSION.RELEASE})\n")
            texto.append("Procesador: ${if (Build.VERSION.SDK_INT >= 31) Build.SOC_MODEL else Build.HARDWARE}\n")
            texto.append(String.format(Locale.US, "%-15s %7s %7s %7s %7s\n", "modelo", "KB", "carga", "1a", "prom"))
            for (archivo in listOf("modelo.tflite", "modelo_q.tflite")) {
                try {
                    val m = Clasificador.medir(this, archivo, foto)
                    texto.append(String.format(Locale.US, "%-15s %7.0f %7.1f %7.1f %7.1f\n",
                        m.archivo, m.tamanoKb, m.cargaMs, m.primeraMs, m.promedioMs))
                } catch (e: Exception) {
                    texto.append("$archivo: no se pudo medir (${e.message})\n")
                }
            }
            texto.append("(ms; prom = promedio de las 20 inferencias después de la primera)")
            Log.i(TAG, texto.toString())

            runOnUiThread {
                txtMedicion.text = texto.toString()
                btnMedir.isEnabled = true
            }
        }.start()
    }

    // ---------------- utilidades ----------------

    private fun avisar(mensaje: String) {
        Toast.makeText(this, mensaje, Toast.LENGTH_LONG).show()
    }
}
