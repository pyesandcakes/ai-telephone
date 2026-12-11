package eu.brulab.telephone

import android.app.Activity
import android.app.AlertDialog
import android.content.*
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.os.*
import android.text.InputType
import android.util.Base64
import android.view.KeyEvent
import android.view.View
import android.view.WindowManager
import android.webkit.*
import android.widget.EditText
import android.widget.LinearLayout
import com.sunmi.peripheral.printer.*
import com.sunmi.scanner.IScanInterface
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import javax.crypto.spec.GCMParameterSpec
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

class MainActivity : Activity() {
    private lateinit var web: WebView
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private val printing = AtomicBoolean(false)
    private val feedLease = PaperFeedLease()
    private val feedInFlight = AtomicBoolean(false)
    @Volatile private var foreground = false
    private val feedTicker = Runnable { tickPaperFeed() }
    private val prefs by lazy { getSharedPreferences("terminal", MODE_PRIVATE) }
    private lateinit var sounds: SonicIdentity
    private var printer: SunmiPrinterService? = null
    private var scanService: IScanInterface? = null
    private var scanBound = false
    private val scanConnection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName, binder: IBinder) { scanService = IScanInterface.Stub.asInterface(binder) }
        override fun onServiceDisconnected(name: ComponentName) { scanService = null }
    }
    private var scanKeys = StringBuilder()
    private var lastKey = 0L
    private var pageReady = false
    private var pendingScan: String? = null
    private val printerConnection = object : InnerPrinterCallback() {
        override fun onConnected(service: SunmiPrinterService) { printer = service }
        override fun onDisconnected() { printer = null }
    }
    private val scanner = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            intent.getStringExtra("data")?.let { receiveScan(it) }
        }
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        sounds = SonicIdentity(this,prefs)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        web = WebView(this)
        web.setBackgroundColor(Color.rgb(8,9,11))
        web.settings.javaScriptEnabled = true
        web.settings.textZoom = 100
        web.settings.allowFileAccess = false
        web.settings.allowContentAccess = false
        web.settings.allowFileAccessFromFileURLs = false
        web.settings.allowUniversalAccessFromFileURLs = false
        web.settings.domStorageEnabled = false
        web.settings.mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
        web.addJavascriptInterface(Bridge(), "Terminal")
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = true
            @Deprecated("Legacy WebView support")
            override fun shouldOverrideUrlLoading(view: WebView, url: String) = true
            override fun onPageFinished(view: WebView, url: String) {
                pageReady = true
                emit("ready", JSONObject().put("configured", prefs.contains("config"))
                    .put("uncertain", prefs.contains("pending")))
                pendingScan?.let { emit("scan", JSONObject().put("code", it)) }; pendingScan = null
            }
        }
        setContentView(web)
        web.loadDataWithBaseURL("https://terminal.invalid/", assets.open("index.html").bufferedReader().use { it.readText() }, "text/html", "UTF-8", null)
        try { InnerPrinterManager.getInstance().bindService(this, printerConnection) } catch (_: Exception) { }
        try { scanBound = bindService(Intent("com.sunmi.scanner.IScanInterface").setPackage("com.sunmi.scanner"),scanConnection,BIND_AUTO_CREATE) } catch (_: Exception) { }
    }

    // Android 7 lacks the exported-flag overload. The API 33+ branch sets it explicitly.
    @android.annotation.SuppressLint("UnspecifiedRegisterReceiverFlag")
    override fun onResume() {
        super.onResume()
        foreground = true
        sounds.resume()
        val filter = IntentFilter("com.sunmi.scanner.ACTION_DATA_CODE_RECEIVED")
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(scanner,filter,RECEIVER_EXPORTED) else registerReceiver(scanner,filter)
    }
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) stopPaperFeed()
        if (hasFocus) window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
    }
    override fun onPause() { foreground = false; stopPaperFeed(); sounds.pause(); try { scanService?.stop() } catch (_: Exception) { }; unregisterReceiver(scanner); super.onPause() }
    override fun onDestroy() {
        foreground = false; stopPaperFeed()
        sounds.release()
        try { InnerPrinterManager.getInstance().unBindService(this, printerConnection) } catch (_: Exception) { }
        if (scanBound) unbindService(scanConnection)
        web.removeJavascriptInterface("Terminal"); web.destroy(); worker.shutdown(); super.onDestroy()
    }

    private fun receiveScan(value: String) {
        val code = value.replace(Regex("[\\s-]"), "")
        if (!code.matches(Regex("[0-9]{40}"))) return
        try { scanService?.stop() } catch (_: Exception) { }
        if (pageReady) emit("scan", JSONObject().put("code", code)) else pendingScan = code
    }

    private fun cameraScan() {
        if (printing.get()) return
        try {
            startActivityForResult(Intent("com.summi.scan").setPackage("com.sunmi.sunmiqrcodescanner")
                .putExtra("IDENTIFY_MORE_CODE",false).putExtra("IS_SHOW_SETTING",false)
                .putExtra("IS_SHOW_ALBUM",false).putExtra("CURRENT_PPI",0x0003), 41)
        } catch (_: Exception) { emit("scan-error",JSONObject().put("message","SUNMI camera scanner unavailable. Enter the code manually.")) }
    }

    @Deprecated("Supports the SUNMI OS scanner on Android 7")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode,resultCode,data)
        if (requestCode != 41 || data == null) return
        val results = data.getSerializableExtra("data") as? ArrayList<*>
        if (results == null) {
            emit("scan-error",JSONObject().put("message","Scanner returned no collection code. Try again or enter the code."))
            return
        }
        val value = results.take(10).mapNotNull { (it as? Map<*,*>)?.get("VALUE") as? String }
            .firstOrNull { it.replace(Regex("[\\s-]"),"").matches(Regex("[0-9]{40}")) }
        if (value != null) {
            receiveScan(value)
        } else emit("scan-error",JSONObject().put("message","That is not a collection ticket. Scan the full barcode."))
    }

    // Some scanner configurations deliver keyboard events instead of broadcasts.
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (currentFocus is EditText) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_DOWN) {
            val now = SystemClock.elapsedRealtime()
            if (now-lastKey > 500) scanKeys.clear()
            lastKey = now
            if (event.keyCode == KeyEvent.KEYCODE_ENTER && scanKeys.isNotEmpty()) {
                receiveScan(scanKeys.toString()); scanKeys.clear(); return true
            }
            val char = event.unicodeChar.toChar()
            if (char in '0'..'9') {
                if (scanKeys.length >= 40) scanKeys.clear()
                scanKeys.append(char)
                if (scanKeys.length == 40) { receiveScan(scanKeys.toString()); scanKeys.clear() }
                return true
            }
        }
        return super.dispatchKeyEvent(event)
    }

    private fun emit(event: String, data: JSONObject) {
        main.post { if (!isDestroyed) web.evaluateJavascript("window.nativeEvent(${JSONObject.quote(event)},$data);", null) }
    }

    private fun stopPaperFeed() {
        feedLease.stop()
        main.removeCallbacks(feedTicker)
    }

    private fun tickPaperFeed() {
        val token = feedLease.generation()
        if (!foreground || printing.get() || prefs.contains("pending") ||
            !feedLease.allows(token,SystemClock.elapsedRealtime())) { stopPaperFeed(); return }
        // Never enqueue a train of feed commands behind network/printing work.
        if (feedInFlight.compareAndSet(false,true)) {
            worker.execute {
                try {
                    if (!foreground || printing.get() || prefs.contains("pending") ||
                        !feedLease.allows(token,SystemClock.elapsedRealtime())) return@execute
                    val service = printer ?: throw IllegalStateException("Printer service unavailable.")
                    require(service.updatePrinterState() == 1) { "Printer is not ready. Check the paper and cover." }
                    // One small blank line; already submitted hardware work may finish after release.
                    service.lineWrap(1,null)
                    if (BuildConfig.DEBUG) android.util.Log.d("DebrisPaperFeed","one-line feed")
                } catch (e: Exception) {
                    main.post { stopPaperFeed(); emit("feed-error",JSONObject().put("message",e.message ?: "Paper feed failed.")) }
                } finally { feedInFlight.set(false) }
            }
        }
        main.postDelayed(feedTicker,250)
    }

    private fun crypto(mode: Int, bytes: ByteArray): ByteArray {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val alias = "telephone-credentials"
        if (!store.containsAlias(alias)) {
            val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore")
            generator.init(KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
            generator.generateKey()
        }
        val key = store.getKey(alias,null) as SecretKey
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        return if (mode == Cipher.ENCRYPT_MODE) {
            cipher.init(mode,key); cipher.iv + cipher.doFinal(bytes)
        } else {
            cipher.init(mode,key,GCMParameterSpec(128,bytes.copyOfRange(0,12))); cipher.doFinal(bytes.copyOfRange(12,bytes.size))
        }
    }

    private fun config(): JSONObject {
        val encrypted = prefs.getString("config",null) ?: throw IllegalStateException("Open operator settings to pair this terminal.")
        return JSONObject(String(crypto(Cipher.DECRYPT_MODE, Base64.decode(encrypted,Base64.NO_WRAP)),Charsets.UTF_8))
    }

    private fun request(data: JSONObject): JSONObject {
        val config = config()
        val origin = config.getString("origin")
        val url = URL(origin+"/api/collection")
        require(url.protocol == "https" || BuildConfig.DEBUG && url.host == "127.0.0.1" && url.protocol == "http") { "HTTPS is required." }
        val connection = url.openConnection() as HttpURLConnection
        try {
            connection.instanceFollowRedirects = false
            connection.connectTimeout = 15000; connection.readTimeout = 30000
            connection.requestMethod = "POST"; connection.doOutput = true
            connection.setRequestProperty("Content-Type","application/json")
            connection.setRequestProperty("User-Agent","AI-Telephone-SUNMI/0.1")
            connection.setRequestProperty("Authorization","Bearer "+config.getString("key"))
            if (config.optString("clientId").isNotEmpty()) {
                connection.setRequestProperty("CF-Access-Client-Id",config.getString("clientId"))
                connection.setRequestProperty("CF-Access-Client-Secret",config.getString("clientSecret"))
            }
            val body = data.toString().toByteArray(Charsets.UTF_8)
            connection.setFixedLengthStreamingMode(body.size)
            connection.outputStream.use { it.write(body) }
            val status = connection.responseCode
            if (status in 300..399 || status in listOf(401,403)) throw IllegalStateException("Connection denied. Check Access and the terminal key in operator settings.")
            val stream = if (status in 200..299) connection.inputStream else connection.errorStream
            val raw = stream?.use { it.readBytesBounded() } ?: throw IllegalStateException("The PC returned no response.")
            val result = try { JSONObject(String(raw,Charsets.UTF_8)) } catch (_: Exception) { throw IllegalStateException("The PC did not return collection data. Check its installed version.") }
            if (status !in 200..299) throw IllegalStateException(result.optString("error","The PC could not complete this request.").take(200))
            return result
        } finally { connection.disconnect() }
    }

    private fun java.io.InputStream.readBytesBounded(): ByteArray {
        val output = java.io.ByteArrayOutputStream(); val chunk = ByteArray(16384)
        while (true) { val n = read(chunk); if (n < 0) break; require(output.size()+n <= 8*1024*1024) { "Response is too large." }; output.write(chunk,0,n) }
        return output.toByteArray()
    }

    private fun settings() {
        if (printing.get()) return
        val old = try { config() } catch (_: Exception) { JSONObject() }
        val layout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(30,10,30,10) }
        fun field(hint: String, value: String, secret: Boolean = false): EditText {
            return EditText(this).apply { this.hint = hint; setText(value); setSingleLine(); inputType = if(secret) InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD else InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI; layout.addView(this) }
        }
        val origin = field("PC control origin",old.optString("origin","https://telephone-control.brulab.eu"))
        val key = field("Collection terminal key",old.optString("key"),true)
        val clientId = field("Access Client ID",old.optString("clientId"),true)
        val clientSecret = field("Access Client Secret",old.optString("clientSecret"),true)
        val dialog = AlertDialog.Builder(this).setTitle("Pair collection terminal").setView(layout).setNegativeButton("Cancel",null).setPositiveButton("Save",null).create()
        dialog.setOnShowListener { dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            try {
                val value = origin.text.toString().trim().trimEnd('/')
                val url = URL(value)
                require(url.userInfo == null && url.query == null && url.ref == null && url.path.isEmpty()) { "Enter only the control origin." }
                require(url.protocol == "https" || BuildConfig.DEBUG && url.host == "127.0.0.1" && url.protocol == "http") { "HTTPS is required." }
                require(key.text.length >= 32) { "Enter the collection terminal key." }
                require(clientId.text.isEmpty() == clientSecret.text.isEmpty()) { "Both Access fields are required together." }
                val data = JSONObject().put("origin",value).put("key",key.text.toString().trim()).put("clientId",clientId.text.toString().trim()).put("clientSecret",clientSecret.text.toString().trim())
                prefs.edit().putString("config",Base64.encodeToString(crypto(Cipher.ENCRYPT_MODE,data.toString().toByteArray(Charsets.UTF_8)),Base64.NO_WRAP)).commit()
                dialog.dismiss(); emit("ready",JSONObject().put("configured",true).put("uncertain",prefs.contains("pending")))
            } catch (e: Exception) { origin.error = e.message ?: "Could not save credentials." }
        } }
        dialog.show()
    }

    inner class Bridge {
        @JavascriptInterface fun paperFeed(action: String) {
            main.post {
                when (action) {
                    "stop" -> stopPaperFeed()
                    "keep" -> feedLease.keepAlive(SystemClock.elapsedRealtime())
                    "start" -> {
                        if (!foreground || printing.get() || prefs.contains("pending")) {
                            emit("feed-error",JSONObject().put("message","Finish or check the previous print before feeding paper."))
                        } else {
                            main.removeCallbacks(feedTicker)
                            feedLease.start(SystemClock.elapsedRealtime())
                            tickPaperFeed()
                        }
                    }
                }
            }
        }
        @JavascriptInterface fun soundSettings() { main.post { if (!printing.get()) sounds.settings() } }
        @JavascriptInterface fun sound(name: String, event: String) {
            if (event.length > 128) return
            val cue = when(name) { "session" -> SonicIdentity.Cue.SESSION; "select" -> SonicIdentity.Cue.SELECT; else -> return }
            main.post { sounds.play(cue,event) }
        }
        @JavascriptInterface fun camera() { main.post { cameraScan() } }
        @JavascriptInterface fun scan() {
            worker.execute {
                try {
                    val service = scanService ?: throw IllegalStateException("Scanner service unavailable. Use the device trigger or enter the code.")
                    val model = service.scannerModel
                    if (model == 100) { main.post { cameraScan() }; return@execute }
                    service.stop()
                    service.scan()
                    emit("scan-started",JSONObject().put("model",model))
                    main.postDelayed({ try { scanService?.stop() } catch (_: Exception) { } },15000)
                } catch (e: Exception) { emit("scan-error",JSONObject().put("message",e.message ?: "Scanner unavailable.")) }
            }
        }
        @JavascriptInterface fun settings() { main.post { this@MainActivity.settings() } }
        @JavascriptInterface fun clearUncertain() {
            if (printing.get()) return
            main.post { AlertDialog.Builder(this@MainActivity).setTitle("Have you checked the paper?")
                .setMessage("A previous print may have completed. Clearing this notice does not print again.")
                .setNegativeButton("Cancel",null).setPositiveButton("Paper checked") { _,_ -> prefs.edit().remove("pending").commit(); emit("checked",JSONObject()) }.show() }
        }
        @JavascriptInterface fun diagnostics() {
            worker.execute { val state = try { printer?.updatePrinterState() ?: -1 } catch (_: Exception) { -1 }
                val https = try {
                    val savedOrigin = try { config().getString("origin") } catch (_: Exception) { "https://telephone-control.brulab.eu" }
                    val origin = if (savedOrigin.startsWith("http://127.0.0.1")) "https://telephone-control.brulab.eu" else savedOrigin
                    val connection = URL(origin+"/health").openConnection() as HttpURLConnection
                    try { connection.instanceFollowRedirects=false;connection.connectTimeout=10000;connection.readTimeout=10000;"reachable (${connection.responseCode})" } finally { connection.disconnect() }
                } catch (e: Exception) { "unavailable (${e.javaClass.simpleName})" }
                emit("diagnostics",JSONObject().put("printer",state).put("android",Build.VERSION.RELEASE).put("https",https)) }
        }
        @JavascriptInterface fun call(id: String, raw: String) {
            worker.execute {
                try { emit("response",JSONObject().put("id",id).put("data",request(JSONObject(raw)))) }
                catch (e: Exception) { emit("response",JSONObject().put("id",id).put("error",e.message?.take(200) ?: "Connection failed.")) }
            }
        }
        @JavascriptInterface fun print(raw: String) {
            if (!printing.compareAndSet(false,true)) return
            main.post { stopPaperFeed() }
            worker.execute {
                var attempted = false
                try {
                    require(!prefs.contains("pending")) { "Check the previous receipt before printing again." }
                    val data = JSONObject(raw)
                    val service = printer ?: throw IllegalStateException("Printer service unavailable.")
                    val state = service.updatePrinterState()
                    require(state == 1) { when(state) { 4 -> "Load a paper roll."; 5 -> "Printer is cooling down."; 6 -> "Close the paper cover."; else -> "Printer is not ready (status $state)." } }
                    // Fetch the persisted preview again and verify it; JS cannot submit arbitrary bitmaps.
                    val preview = request(JSONObject().put("operation","print-bitmap").put("ticket",data.getString("ticket")).put("job",data.getString("job")))
                    val pages = preview.optJSONArray("pages") ?: org.json.JSONArray().put(JSONObject().put("png",preview.getString("png")))
                    require(pages.length() in 1..100) { "Unsupported receipt length." }
                    val digest = java.security.MessageDigest.getInstance("SHA-256")
                    var totalRows = 0L
                    val bitmaps = (0 until pages.length()).map { index ->
                        val page = pages.getJSONObject(index)
                        val bytes = Base64.decode(page.getString("png"),Base64.DEFAULT)
                        val hash = java.security.MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
                        require(!page.has("sha256") || hash == page.getString("sha256")) { "Receipt page changed." }
                        digest.update(bytes)
                        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                        BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
                        require(bounds.outWidth == 384 && bounds.outHeight in 1..2400) { "Unsupported receipt size." }
                        totalRows += bounds.outHeight
                        bytes
                    }
                    val hash = digest.digest().joinToString("") { "%02x".format(it) }
                    require(hash == data.getString("sha256") && hash == preview.getString("sha256")) { "Receipt preview changed. Create a new preview." }
                    request(JSONObject().put("operation","state").put("ticket",data.getString("ticket")).put("job",data.getString("job")).put("state","printing"))
                    require(prefs.edit().putString("pending",data.toString()).commit()) { "Could not save print recovery state." }
                    attempted = true
                    // Raster images print much slower than text. Start conservatively and learn
                    // from successful physical completion callbacks on this terminal.
                    val msPerRow = prefs.getFloat("print_ms_per_row",14f).coerceIn(3f,150f)
                    val estimatedDuration = (totalRows*msPerRow).toLong()+2000L
                    val printStartedAt = android.os.SystemClock.elapsedRealtime()
                    emit("printing",JSONObject().put("duration_ms",estimatedDuration.coerceIn(12000L,900000L)))
                    android.util.Log.i("DebrisPrinter","receipt start pages=${pages.length()} rows=$totalRows")
                    var section = 0
                    for ((pageIndex, bytes) in bitmaps.withIndex()) {
                        val bitmap = BitmapFactory.decodeByteArray(bytes,0,bytes.size) ?: throw IllegalStateException("Invalid receipt bitmap.")
                        try {
                            var y = 0
                            while (y < bitmap.height) {
                                val height = minOf(256,bitmap.height-y)
                                val last = pageIndex == bitmaps.lastIndex && y+height == bitmap.height
                                val gate = PrintSectionGate(if (last) 2 else 1)
                                fun command(label: String) = object : InnerResultCallback() {
                                    private val accepted = AtomicBoolean(false)
                                    override fun onRunResult(success: Boolean) {
                                        if (!accepted.compareAndSet(false,true)) return
                                        if (success) gate.commandAccepted() else gate.failed("Printer rejected $label. Check the paper before retrying.")
                                    }
                                    override fun onReturnString(result: String?) { }
                                    override fun onRaiseException(code: Int, message: String?) {
                                        gate.failed("Printer $label error $code: ${message?.take(100) ?: "unknown"}. Check the paper before retrying.")
                                    }
                                    override fun onPrintResult(code: Int, message: String?) { if (code != 0) gate.failed("Printer $label failed (code $code).") }
                                }
                                val strip = Bitmap.createBitmap(bitmap,0,y,bitmap.width,height)
                                section++
                                try {
                                    // Bound the service queue to one raster block. Long receipts must
                                    // never enqueue every page into SUNMI's 10 MB task buffer at once.
                                    service.enterPrinterBuffer(true)
                                    service.printBitmap(strip,command("bitmap"))
                                    if (last) service.lineWrap(3,command("paper feed"))
                                    val current = section
                                    service.exitPrinterBufferWithCallback(true,object : InnerResultCallback() {
                                        override fun onRunResult(success: Boolean) { if (!success) gate.failed("Printer rejected section $current.") }
                                        override fun onReturnString(result: String?) { }
                                        override fun onRaiseException(code: Int, message: String?) { gate.failed("Printer section $current error $code. Check the paper before retrying.") }
                                        override fun onPrintResult(code: Int, message: String?) {
                                            android.util.Log.i("DebrisPrinter","section=$current rows=$height transaction result=$code")
                                            gate.transactionResult(code)
                                        }
                                    })
                                    gate.awaitSuccess(maxOf(60000L,height*150L+30000L))
                                } finally { if (strip !== bitmap) strip.recycle() }
                                y += height
                            }
                        } finally { bitmap.recycle() }
                    }
                    android.util.Log.i("DebrisPrinter","receipt complete sections=$section rows=$totalRows")
                    // Only the final physically completed section can complete/chime the receipt.
                    main.post { sounds.play(SonicIdentity.Cue.COMPLETE,data.getString("job")) }
                    val observed = ((android.os.SystemClock.elapsedRealtime()-printStartedAt).toFloat()/totalRows).coerceIn(3f,150f)
                    val calibrated = if (prefs.contains("print_ms_per_row")) msPerRow*0.4f+observed*0.6f else observed
                    prefs.edit().putFloat("print_ms_per_row",calibrated).apply()
                    var reported = false
                    try { request(JSONObject().put("operation","state").put("ticket",data.getString("ticket")).put("job",data.getString("job")).put("state","printed")); reported = true } catch (_: Exception) { }
                    if (reported) prefs.edit().remove("pending").commit()
                    printing.set(false)
                    emit("printed",JSONObject().put("ok",true).put("message","Receipt printed.").put("uncertain",prefs.contains("pending")))

                } catch (e: Exception) {
                    if (attempted) {
                        android.util.Log.e("DebrisPrinter","receipt incomplete: ${e.message}")
                        // A partial receipt is never retried automatically or marked successful.
                        try { printer?.enterPrinterBuffer(true); printer?.exitPrinterBuffer(false) } catch (_: Exception) { }
                        try {
                            val data = JSONObject(raw)
                            request(JSONObject().put("operation","state").put("ticket",data.getString("ticket")).put("job",data.getString("job")).put("state","uncertain"))
                        } catch (_: Exception) { }
                    }
                    printing.set(false)
                    emit("printed",JSONObject().put("ok",false).put("uncertain",attempted || prefs.contains("pending")).put("message",e.message ?: "Print failed. Check the paper."))
                }
            }
        }
    }
}
