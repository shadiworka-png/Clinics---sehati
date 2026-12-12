package ye.sehati.patient

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import com.huawei.hms.aaid.HmsInstanceId
import com.huawei.hms.api.ConnectionResult
import com.huawei.hms.api.HuaweiApiAvailability
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel
import org.json.JSONObject

/**
 * AppGallery build: Huawei Push Kit behind "sehati/hms_push" (calls) and
 * "sehati/hms_push/events" (token, message, opened), read by lib/push/hms_push_client.dart.
 */
object StorePush {
    private const val SCOPE = "HCM"
    private val main = Handler(Looper.getMainLooper())
    private var sink: EventChannel.EventSink? = null
    private var pendingToken: String? = null
    private var initial: Map<String, String>? = null

    fun attach(engine: FlutterEngine, activity: Activity) {
        initial = extras(activity.intent)
        val messenger = engine.dartExecutor.binaryMessenger
        EventChannel(messenger, "sehati/hms_push/events").setStreamHandler(
            object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink) {
                    sink = events
                    pendingToken?.let { emit(mapOf("type" to "token", "token" to it)) }
                    pendingToken = null
                }

                override fun onCancel(arguments: Any?) {
                    sink = null
                }
            },
        )
        MethodChannel(messenger, "sehati/hms_push").setMethodCallHandler { call, result ->
            val context = activity.applicationContext
            when (call.method) {
                "available" -> result.success(appId(context) != null && hmsReady(context))
                "requestPermission" -> result.success(requestPermission(activity))
                "register" -> {
                    background(result) {
                        val id = appId(context) ?: return@background
                        val token = HmsInstanceId.getInstance(context).getToken(id, SCOPE)
                        // Empty means the token arrives later in SehatiHmsService.onNewToken.
                        if (!token.isNullOrEmpty()) onToken(token)
                    }
                }
                "unregister" -> {
                    background(result) {
                        val id = appId(context) ?: return@background
                        HmsInstanceId.getInstance(context).deleteToken(id, SCOPE)
                    }
                }
                "initialMessage" -> {
                    result.success(initial)
                    initial = null
                }
                else -> result.notImplemented()
            }
        }
    }

    fun onNewIntent(intent: Intent) {
        extras(intent)?.let { emit(it + ("type" to "opened")) }
    }

    fun onToken(token: String) {
        main.post {
            if (sink == null) pendingToken = token else emit(mapOf("type" to "token", "token" to token))
        }
    }

    fun onMessage(data: String?, title: String?, body: String?) {
        val fields = mutableMapOf("type" to "message")
        try {
            val json = JSONObject(data ?: "{}")
            json.keys().forEach { key -> fields[key] = json.optString(key) }
        } catch (_: Exception) {
            // Not JSON: ignore the data, still show the text.
        }
        title?.let { fields["title"] = it }
        body?.let { fields["body"] = it }
        main.post { emit(fields) }
    }

    private fun emit(event: Map<String, String>) {
        sink?.success(event)
    }

    /** Message data the notification's intent carried (S.appointment, S.kind). */
    private fun extras(intent: Intent?): Map<String, String>? {
        val appointment = intent?.getStringExtra("appointment") ?: return null
        val out = mutableMapOf("appointment" to appointment)
        intent.getStringExtra("kind")?.let { out["kind"] = it }
        return out
    }

    private fun appId(context: Context): String? {
        val info = context.packageManager.getApplicationInfo(
            context.packageName,
            PackageManager.GET_META_DATA,
        )
        val value = info.metaData?.getString("com.huawei.hms.client.appid") ?: return null
        return value.removePrefix("appid=").takeIf { it.isNotBlank() }
    }

    private fun hmsReady(context: Context): Boolean =
        HuaweiApiAvailability.getInstance().isHuaweiMobileServicesAvailable(context) ==
            ConnectionResult.SUCCESS

    private fun requestPermission(activity: Activity): Boolean {
        if (Build.VERSION.SDK_INT < 33) return true
        val permission = Manifest.permission.POST_NOTIFICATIONS
        if (activity.checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED) return true
        activity.requestPermissions(arrayOf(permission), 7101)
        return false
    }

    private fun background(result: MethodChannel.Result, work: () -> Unit) {
        Thread {
            try {
                work()
                main.post { result.success(null) }
            } catch (error: Exception) {
                main.post { result.error("hms", error.javaClass.simpleName, null) }
            }
        }.start()
    }
}
