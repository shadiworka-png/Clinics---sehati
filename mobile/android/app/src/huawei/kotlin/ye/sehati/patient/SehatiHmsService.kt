package ye.sehati.patient

import android.os.Bundle
import com.huawei.hms.push.HmsMessageService
import com.huawei.hms.push.RemoteMessage

/** Receives Push Kit tokens and messages that arrive while the app is open. */
class SehatiHmsService : HmsMessageService() {
    override fun onNewToken(token: String?, bundle: Bundle?) {
        if (!token.isNullOrEmpty()) StorePush.onToken(token)
    }

    override fun onMessageReceived(message: RemoteMessage?) {
        message ?: return
        StorePush.onMessage(message.data, message.notification?.title, message.notification?.body)
    }
}
