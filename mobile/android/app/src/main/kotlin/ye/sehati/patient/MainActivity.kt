package ye.sehati.patient

import android.content.Intent
import android.view.WindowManager
import io.flutter.embedding.android.FlutterFragmentActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

/**
 * FragmentActivity: the fingerprint prompt (local_auth) needs it.
 * "sehati/secure" turns FLAG_SECURE on while medical screens are open, so they cannot be
 * captured in screenshots or shown in the recent-apps preview.
 * [StorePush] is the store build's push glue (src/google or src/huawei).
 */
class MainActivity : FlutterFragmentActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        StorePush.attach(flutterEngine, this)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "sehati/secure")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "set" -> {
                        if (call.arguments == true) {
                            window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
                        } else {
                            window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
                        }
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        StorePush.onNewIntent(intent)
    }
}
