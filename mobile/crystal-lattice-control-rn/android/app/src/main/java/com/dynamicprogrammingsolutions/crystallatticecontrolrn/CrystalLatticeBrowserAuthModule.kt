package com.dynamicprogrammingsolutions.crystallatticecontrolrn

import android.app.Activity
import android.content.Intent
import android.net.Uri
import androidx.browser.customtabs.CustomTabsClient
import androidx.browser.customtabs.CustomTabsIntent
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.BaseActivityEventListener
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import com.facebook.react.bridge.ReadableMap
import com.facebook.react.bridge.ReadableType
import com.facebook.react.modules.core.DeviceEventManagerModule
import java.io.ByteArrayOutputStream
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.SocketTimeoutException
import java.nio.ByteBuffer
import java.nio.charset.CodingErrorAction
import java.util.Locale
import java.util.UUID
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledFuture
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

private const val BROWSER_AUTH_EVENT_NAME = "CrystalLatticeBrowserAuthEvent"
private const val MINIMUM_CALLBACK_PORT = 1024
private const val MAXIMUM_CALLBACK_PATH_BYTES = 1024
private const val MAXIMUM_HEADER_BYTES = 16 * 1024
private const val REQUEST_TIMEOUT_MILLISECONDS = 10_000
private const val RECEIVER_LIFETIME_MINUTES = 15L

private data class BrowserAuthFlow(
  val flowId: String,
  val port: Int,
  val callbackPath: String,
  val listener: ServerSocket,
  val browserRequestCode: Int,
  @Volatile var acceptedSocket: Socket? = null,
  @Volatile var callbackUrl: String? = null,
  @Volatile var callbackAccepted: Boolean = false,
  @Volatile var callbackEventSent: Boolean = false,
  @Volatile var presented: Boolean = false,
  @Volatile var closed: Boolean = false,
  @Volatile var lifetimeTimeout: ScheduledFuture<*>? = null,
)

private sealed interface ParsedRequest {
  data class Callback(val redirectUrl: String) : ParsedRequest

  data class Failure(val status: Int) : ParsedRequest
}

class CrystalLatticeBrowserAuthModule(
  private val reactContext: ReactApplicationContext,
) : ReactContextBaseJavaModule(reactContext) {
  private val stateLock = Any()
  private val ioExecutor = Executors.newCachedThreadPool()
  private val prepareExecutor = Executors.newSingleThreadExecutor()
  private val timeoutExecutor = Executors.newSingleThreadScheduledExecutor()
  private var activeFlow: BrowserAuthFlow? = null
  private val nextBrowserRequestCode = AtomicInteger(29_455)
  @Volatile private var invalidated = false

  private val activityEventListener =
    object : BaseActivityEventListener() {
      override fun onNewIntent(intent: Intent) {
        handleReturnIntent(intent)
      }

      override fun onActivityResult(
        activity: Activity,
        requestCode: Int,
        resultCode: Int,
        data: Intent?,
      ) {
        val flow =
          synchronized(stateLock) {
            activeFlow?.takeIf {
              it.browserRequestCode == requestCode &&
                it.presented && !it.callbackAccepted && !it.closed
            }
          } ?: return
        emit("canceled", flow.flowId)
        closeFlow(flow)
      }
    }

  init {
    reactContext.addActivityEventListener(activityEventListener)
  }

  override fun getName(): String = "CrystalLatticeBrowserAuth"

  @ReactMethod
  fun prepare(receiver: ReadableMap, promise: Promise) {
    try {
      prepareExecutor.execute {
        val declaration = validateReceiver(receiver)
        if (declaration == null) {
          promise.reject(
            "browser_auth_invalid_receiver",
            "Browser authentication receiver declaration is invalid.",
          )
          return@execute
        }

        synchronized(stateLock) {
          activeFlow?.let(::closeFlowLocked)
        }

        val flowId = UUID.randomUUID().toString().lowercase(Locale.US)
        val flow = bindFirstAvailable(flowId, declaration.first, declaration.second)
        if (flow == null) {
          promise.reject(
            "browser_auth_ports_unavailable",
            "No declared browser authentication callback port is available.",
          )
          return@execute
        }

        synchronized(stateLock) {
          if (invalidated) {
            flow.listener.closeQuietly()
            promise.reject("browser_auth_closed", "Browser authentication is unavailable.")
            return@execute
          }
          activeFlow = flow
          flow.lifetimeTimeout =
            timeoutExecutor.schedule(
              {
                if (isActive(flow)) {
                  emit("failed", flow.flowId)
                  closeFlow(flow)
                }
              },
              RECEIVER_LIFETIME_MINUTES,
              TimeUnit.MINUTES,
            )
          ioExecutor.execute { acceptOneRequest(flow) }
        }

        val result = Arguments.createMap()
        result.putString("flowId", flow.flowId)
        result.putString(
          "redirectUri",
          "http://localhost:${flow.port}${flow.callbackPath}",
        )
        promise.resolve(result)
      }
    } catch (_: RejectedExecutionException) {
      promise.reject("browser_auth_closed", "Browser authentication is unavailable.")
    }
  }

  @ReactMethod
  fun present(options: ReadableMap, promise: Promise) {
    val flowId = options.stringValue("flowId")
    val authorizationUrlText = options.stringValue("authorizationUrl")
    val presentation =
      if (
        options.hasKey("presentation") &&
          options.getType("presentation") == ReadableType.Map
      ) {
        options.getMap("presentation")
      } else {
        null
      }
    val authorizationUrl =
      authorizationUrlText
        ?.let(Uri::parse)
        ?.takeIf {
          (it.scheme == "http" || it.scheme == "https") && !it.host.isNullOrEmpty()
        }
    if (
      flowId.isNullOrEmpty() ||
        authorizationUrl == null ||
        presentation?.stringValue("kind") != "custom_tabs"
    ) {
      promise.reject(
        "browser_auth_invalid_presentation",
        "Browser authentication presentation request is invalid.",
      )
      return
    }

    val flow =
      synchronized(stateLock) {
        activeFlow?.takeIf {
          it.flowId == flowId && !it.callbackAccepted && !it.closed
        }
      }
    val activity = reactContext.currentActivity
    if (flow == null || activity == null) {
      promise.reject(
        "browser_auth_unknown_flow",
        "Browser authentication flow is unavailable.",
      )
      return
    }

    reactContext.runOnUiQueueThread {
      try {
        val browserPackage = CustomTabsClient.getPackageName(activity, null)
          ?: throw IllegalStateException("custom_tabs_unavailable")
        val customTab =
          CustomTabsIntent.Builder()
            .setShowTitle(true)
            .setShareState(CustomTabsIntent.SHARE_STATE_OFF)
            .build()
        customTab.intent.data = authorizationUrl
        customTab.intent.setPackage(browserPackage)
        synchronized(stateLock) {
          if (activeFlow !== flow || flow.closed || flow.callbackAccepted) {
            promise.reject(
              "browser_auth_unknown_flow",
              "Browser authentication flow is unavailable.",
            )
            return@runOnUiQueueThread
          }
          flow.presented = true
        }
        activity.startActivityForResult(customTab.intent, flow.browserRequestCode)
        promise.resolve(null)
      } catch (_: Exception) {
        emit("failed", flow.flowId)
        closeFlow(flow)
        promise.reject(
          "browser_auth_presentation_failed",
          "The system authentication session could not start.",
        )
      }
    }
  }

  @ReactMethod
  fun consumeCallback(flowId: String, promise: Promise) {
    val callback =
      synchronized(stateLock) {
        val flow = activeFlow
        if (flow == null || flow.flowId != flowId || flow.closed) {
          null
        } else {
          val value = flow.callbackUrl
          flow.callbackUrl = null
          value
        }
      }
    if (callback == null) {
      promise.resolve(null)
      return
    }
    val result = Arguments.createMap()
    result.putString("redirectUrl", callback)
    promise.resolve(result)
  }

  @ReactMethod
  fun close(flowId: String, promise: Promise) {
    synchronized(stateLock) {
      activeFlow?.takeIf { it.flowId == flowId }?.let(::closeFlowLocked)
    }
    promise.resolve(null)
  }

  @ReactMethod
  fun addListener(eventName: String) = Unit

  @ReactMethod
  fun removeListeners(count: Int) = Unit

  override fun invalidate() {
    invalidated = true
    reactContext.removeActivityEventListener(activityEventListener)
    synchronized(stateLock) {
      activeFlow?.let(::closeFlowLocked)
    }
    ioExecutor.shutdownNow()
    prepareExecutor.shutdownNow()
    timeoutExecutor.shutdownNow()
    super.invalidate()
  }

  private fun validateReceiver(receiver: ReadableMap): Pair<List<Int>, String>? {
    if (
      receiver.stringValue("owner") != "ui" ||
        receiver.stringValue("bind_host") != "127.0.0.1" ||
        receiver.stringValue("advertised_host") != "localhost" ||
        receiver.booleanValue("bind_before_start") != true ||
        receiver.booleanValue("one_shot") != true ||
        receiver.stringValue("redirect_uri_param").isNullOrEmpty()
    ) {
      return null
    }
    val callbackPath = receiver.stringValue("path") ?: return null
    if (!isValidCallbackPath(callbackPath)) {
      return null
    }
    if (!receiver.hasKey("ports") || receiver.getType("ports") != ReadableType.Array) {
      return null
    }
    val rawPorts = receiver.getArray("ports") ?: return null
    if (rawPorts.size() == 0) {
      return null
    }
    val ports = mutableListOf<Int>()
    for (index in 0 until rawPorts.size()) {
      if (rawPorts.getType(index) != ReadableType.Number) {
        return null
      }
      val raw = rawPorts.getDouble(index)
      val port = raw.toInt()
      if (
        raw != port.toDouble() ||
          port !in MINIMUM_CALLBACK_PORT..65_535 ||
          ports.contains(port)
      ) {
        return null
      }
      ports.add(port)
    }
    return ports to callbackPath
  }

  private fun bindFirstAvailable(
    flowId: String,
    ports: List<Int>,
    callbackPath: String,
  ): BrowserAuthFlow? {
    for (port in ports) {
      val listener = ServerSocket()
      try {
        listener.reuseAddress = true
        listener.bind(
          InetSocketAddress(InetAddress.getByName("127.0.0.1"), port),
          1,
        )
        val requestCode = nextBrowserRequestCode.getAndUpdate {
          if (it >= 65_535) 1 else it + 1
        }
        return BrowserAuthFlow(flowId, port, callbackPath, listener, requestCode)
      } catch (_: Exception) {
        listener.closeQuietly()
      }
    }
    return null
  }

  private fun acceptOneRequest(flow: BrowserAuthFlow) {
    val socket =
      try {
        flow.listener.accept()
      } catch (_: Exception) {
        if (isActive(flow) && !flow.closed) {
          emit("failed", flow.flowId)
          closeFlow(flow)
        }
        return
      }
    if (!isActive(flow)) {
      socket.closeQuietly()
      return
    }

    synchronized(stateLock) {
      if (activeFlow !== flow || flow.closed) {
        socket.closeQuietly()
        return
      }
      flow.acceptedSocket = socket
      flow.listener.closeQuietly()
    }
    val parsed =
      try {
        parseRequest(socket, flow)
      } catch (_: SocketTimeoutException) {
        ParsedRequest.Failure(408)
      } catch (_: Exception) {
        ParsedRequest.Failure(400)
      }

    when (parsed) {
      is ParsedRequest.Failure -> {
        respond(socket, parsed.status, flowId = null)
        if (isActive(flow)) {
          emit("failed", flow.flowId)
        }
        closeFlow(flow)
      }
      is ParsedRequest.Callback -> {
        synchronized(stateLock) {
          if (activeFlow !== flow || flow.closed) {
            socket.closeQuietly()
            return
          }
          flow.callbackUrl = parsed.redirectUrl
          flow.callbackAccepted = true
        }
        respond(socket, 302, flow.flowId)
        emitCallbackOnce(flow)
      }
    }
    flow.acceptedSocket = null
    socket.closeQuietly()
  }

  private fun parseRequest(socket: Socket, flow: BrowserAuthFlow): ParsedRequest {
    val input = socket.getInputStream()
    val buffer = ByteArrayOutputStream()
    var lastFour = 0
    val deadline = System.nanoTime() +
      TimeUnit.MILLISECONDS.toNanos(REQUEST_TIMEOUT_MILLISECONDS.toLong())
    while (buffer.size() <= MAXIMUM_HEADER_BYTES) {
      val remaining = TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime())
      if (remaining <= 0) {
        return ParsedRequest.Failure(408)
      }
      socket.soTimeout = remaining.coerceAtMost(REQUEST_TIMEOUT_MILLISECONDS.toLong()).toInt()
      val next = input.read()
      if (next < 0) {
        return ParsedRequest.Failure(400)
      }
      buffer.write(next)
      lastFour = (lastFour shl 8) or next
      if (lastFour == 0x0D0A0D0A) {
        break
      }
    }
    if (buffer.size() > MAXIMUM_HEADER_BYTES) {
      return ParsedRequest.Failure(431)
    }
    val text =
      Charsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(buffer.toByteArray()))
        .toString()
    val lines = text.removeSuffix("\r\n\r\n").split("\r\n")
    val requestParts = lines.firstOrNull()?.split(" ") ?: return ParsedRequest.Failure(400)
    if (requestParts.size != 3 || requestParts.any { it.isEmpty() }) {
      return ParsedRequest.Failure(400)
    }
    if (requestParts[0] != "GET") {
      return ParsedRequest.Failure(405)
    }
    if (requestParts[2] != "HTTP/1.1" && requestParts[2] != "HTTP/1.0") {
      return ParsedRequest.Failure(400)
    }
    val target = requestParts[1]
    if (
      target != flow.callbackPath &&
        !target.startsWith("${flow.callbackPath}?") ||
        target.contains("#") ||
        target.any { it.code <= 0x20 || it.code == 0x7F }
    ) {
      return ParsedRequest.Failure(404)
    }

    val hosts = mutableListOf<String>()
    var contentLength = 0
    var transferEncodingPresent = false
    for (line in lines.drop(1)) {
      if (line.startsWith(" ") || line.startsWith("\t")) {
        return ParsedRequest.Failure(400)
      }
      val separator = line.indexOf(':')
      if (separator <= 0) {
        return ParsedRequest.Failure(400)
      }
      val name = line.substring(0, separator).trim().lowercase(Locale.US)
      val value = line.substring(separator + 1).trim()
      when (name) {
        "host" -> hosts.add(value.lowercase(Locale.US))
        "content-length" -> {
          contentLength = value.toIntOrNull() ?: return ParsedRequest.Failure(400)
          if (contentLength != 0) {
            return ParsedRequest.Failure(400)
          }
        }
        "transfer-encoding" -> transferEncodingPresent = true
      }
    }
    if (
      hosts.size != 1 ||
        (
          hosts[0] != "localhost:${flow.port}" &&
            hosts[0] != "127.0.0.1:${flow.port}"
        )
    ) {
      return ParsedRequest.Failure(400)
    }
    if (contentLength != 0 || transferEncodingPresent) {
      return ParsedRequest.Failure(400)
    }
    return ParsedRequest.Callback("http://localhost:${flow.port}$target")
  }

  private fun respond(socket: Socket, status: Int, flowId: String?) {
    val reason =
      when (status) {
        302 -> "Found"
        404 -> "Not Found"
        405 -> "Method Not Allowed"
        408 -> "Request Timeout"
        431 -> "Request Header Fields Too Large"
        else -> "Bad Request"
      }
    val body =
      when (status) {
        302 -> "Authentication received. Returning to Crystal Lattice."
        404 -> "Authentication callback path not found."
        405 -> "Authentication callback method not allowed."
        408 -> "Authentication request timed out."
        431 -> "Authentication request headers are too large."
        else -> "Authentication callback was invalid."
      }
    val bodyBytes = body.toByteArray(Charsets.UTF_8)
    val headers =
      buildList {
          add("HTTP/1.1 $status $reason")
          if (status == 302 && flowId != null) {
            add("Location: crystal-lattice://auth-return/$flowId")
          }
          add("Content-Type: text/plain; charset=utf-8")
          add("Content-Length: ${bodyBytes.size}")
          add("Cache-Control: no-store")
          add("Pragma: no-cache")
          add("Content-Security-Policy: default-src 'none'; frame-ancestors 'none'")
          add("X-Content-Type-Options: nosniff")
          add("Referrer-Policy: no-referrer")
          add("Connection: close")
          add("")
          add("")
        }
        .joinToString("\r\n")
        .toByteArray(Charsets.UTF_8)
    try {
      socket.getOutputStream().apply {
        write(headers)
        write(bodyBytes)
        flush()
      }
    } catch (_: Exception) {
    }
  }

  private fun handleReturnIntent(intent: Intent) {
    val uri = intent.data ?: return
    if (uri.scheme != "crystal-lattice" || uri.host != "auth-return") {
      return
    }
    if (uri.query != null || uri.fragment != null || uri.userInfo != null) {
      return
    }
    val flowId = uri.pathSegments.singleOrNull() ?: return
    val flow =
      synchronized(stateLock) {
        activeFlow?.takeIf {
          it.flowId == flowId &&
            it.callbackAccepted &&
            it.callbackUrl != null &&
            !it.closed
        }
      } ?: return
    emitCallbackOnce(flow)
  }

  private fun emitCallbackOnce(flow: BrowserAuthFlow) {
    synchronized(stateLock) {
      if (activeFlow !== flow || flow.closed || flow.callbackEventSent) {
        return
      }
      flow.callbackEventSent = true
    }
    emit("callback_ready", flow.flowId)
  }

  private fun emit(type: String, flowId: String) {
    val event = Arguments.createMap()
    event.putString("type", type)
    event.putString("flowId", flowId)
    reactContext.runOnUiQueueThread {
      if (reactContext.hasActiveReactInstance()) {
        reactContext
          .getJSModule(DeviceEventManagerModule.RCTDeviceEventEmitter::class.java)
          .emit(BROWSER_AUTH_EVENT_NAME, event)
      }
    }
  }

  private fun isActive(flow: BrowserAuthFlow): Boolean =
    synchronized(stateLock) {
      activeFlow === flow && !flow.closed
    }

  private fun closeFlow(flow: BrowserAuthFlow) {
    synchronized(stateLock) {
      if (activeFlow === flow) {
        closeFlowLocked(flow)
      } else if (!flow.closed) {
        flow.closed = true
        flow.lifetimeTimeout?.cancel(false)
        flow.listener.closeQuietly()
        flow.acceptedSocket?.closeQuietly()
        flow.callbackUrl = null
      }
    }
  }

  private fun closeFlowLocked(flow: BrowserAuthFlow) {
    flow.closed = true
    flow.lifetimeTimeout?.cancel(false)
    flow.lifetimeTimeout = null
    flow.listener.closeQuietly()
    flow.acceptedSocket?.closeQuietly()
    flow.acceptedSocket = null
    flow.callbackUrl = null
    if (activeFlow === flow) {
      activeFlow = null
    }
    if (flow.presented) {
      reactContext.runOnUiQueueThread {
        reactContext.currentActivity?.finishActivity(flow.browserRequestCode)
      }
    }
  }
}

private fun ReadableMap.stringValue(key: String): String? =
  if (hasKey(key) && getType(key) == ReadableType.String) getString(key) else null

private fun ReadableMap.booleanValue(key: String): Boolean? =
  if (hasKey(key) && getType(key) == ReadableType.Boolean) getBoolean(key) else null

private fun isValidCallbackPath(path: String): Boolean =
  path.startsWith("/") &&
    path.toByteArray(Charsets.UTF_8).size <= MAXIMUM_CALLBACK_PATH_BYTES &&
    !path.contains("?") &&
    !path.contains("#") &&
    !path.contains("\\") &&
    path.none { it.isWhitespace() || it.code < 0x20 || it.code == 0x7F }

private fun ServerSocket.closeQuietly() {
  try {
    close()
  } catch (_: Exception) {
  }
}

private fun Socket.closeQuietly() {
  try {
    close()
  } catch (_: Exception) {
  }
}