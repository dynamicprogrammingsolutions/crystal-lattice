package com.dynamicprogrammingsolutions.crystallatticecontrolrn

import android.util.Base64
import com.facebook.react.ReactPackage
import com.facebook.react.bridge.*
import com.facebook.react.uimanager.ViewManager
import java.security.MessageDigest
import java.security.SecureRandom

class BridgePkcePackage : ReactPackage {
    override fun createNativeModules(context: ReactApplicationContext): List<NativeModule> = listOf(BridgePkce(context))
    override fun createViewManagers(context: ReactApplicationContext): List<ViewManager<*, *>> = emptyList()
}

private class BridgePkce(context: ReactApplicationContext) : ReactContextBaseJavaModule(context) {
    override fun getName() = "BridgePkce"
    @ReactMethod fun createPkce(promise: Promise) {
        try {
            fun encode(bytes: ByteArray) = Base64.encodeToString(bytes, Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING)
            val rng = SecureRandom()
            fun randomString() = encode(ByteArray(32).also(rng::nextBytes))
            val verifier = randomString()
            promise.resolve(Arguments.createMap().apply {
                putString("verifier", verifier)
                putString("state", randomString())
                putString("challenge", encode(MessageDigest.getInstance("SHA-256").digest(verifier.toByteArray(Charsets.US_ASCII))))
            })
        } catch (e: Exception) {
            promise.reject("bridge_auth_pkce_unavailable", "Secure randomness unavailable.")
        }
    }
}
