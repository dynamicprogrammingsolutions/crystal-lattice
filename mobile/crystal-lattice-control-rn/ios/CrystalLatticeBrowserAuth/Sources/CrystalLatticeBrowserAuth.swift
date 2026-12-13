import AuthenticationServices
import Foundation
import Network
import React
import UIKit
import CryptoKit
import Security

private let browserAuthEventName = "CrystalLatticeBrowserAuthEvent"
private let minimumCallbackPort = 1024
private let maximumCallbackPathBytes = 1024
private let maximumHeaderBytes = 16 * 1024
private let requestTimeoutSeconds: TimeInterval = 10
private let receiverLifetimeSeconds: TimeInterval = 15 * 60

private func isValidCallbackPath(_ path: String) -> Bool {
  path.hasPrefix("/") &&
    path.utf8.count <= maximumCallbackPathBytes &&
    path.contains("?") == false &&
    path.contains("#") == false &&
    path.contains("\\") == false &&
    path.rangeOfCharacter(from: .controlCharacters) == nil &&
    path.rangeOfCharacter(from: .whitespacesAndNewlines) == nil
}

private final class BrowserAuthFlow {
  let flowId: String
  let port: UInt16
  let callbackPath: String
  var listener: NWListener?
  var connection: NWConnection?
  var browserSession: ASWebAuthenticationSession?
  var requestTimeout: DispatchWorkItem?
  var lifetimeTimeout: DispatchWorkItem?
  var callbackURL: String?
  var callbackAccepted = false
  var foregroundRecoveryArmed = false

  init(flowId: String, port: UInt16, callbackPath: String) {
    self.flowId = flowId
    self.port = port
    self.callbackPath = callbackPath
  }
}

private enum RequestParseResult {
  case callback(String)
  case failure(Int)
}

@objc(CrystalLatticeBrowserAuth)
final class CrystalLatticeBrowserAuth: RCTEventEmitter,
  ASWebAuthenticationPresentationContextProviding
{
  private let stateQueue = DispatchQueue(
    label: "com.dynamicprogrammingsolutions.crystallattice.browser-auth"
  )
  private var lifecycleObservers: [NSObjectProtocol] = []
  private var preparingFlow: BrowserAuthFlow?
  private var activeFlow: BrowserAuthFlow?
  private var bridgeBrowserSession: ASWebAuthenticationSession?
  private var bridgeBrowserAttempt: UUID?

  override init() {
    super.init()
    let center = NotificationCenter.default
    lifecycleObservers = [
      center.addObserver(
        forName: UIApplication.didBecomeActiveNotification,
        object: nil,
        queue: .main
      ) { [weak self] _ in
        self?.applicationDidBecomeActive()
      },
      center.addObserver(
        forName: UIApplication.didEnterBackgroundNotification,
        object: nil,
        queue: .main
      ) { [weak self] _ in
        self?.applicationDidEnterBackground()
      },
    ]
  }

  deinit {
    for observer in lifecycleObservers {
      NotificationCenter.default.removeObserver(observer)
    }
  }

  @objc
  override static func requiresMainQueueSetup() -> Bool {
    true
  }

  override func supportedEvents() -> [String]! {
    [browserAuthEventName]
  }

  @objc(openBridgeBrowser:resolver:rejecter:)
  func openBridgeBrowser(
    _ authorizationURLText: String,
    resolver resolve: @escaping RCTPromiseResolveBlock,
    rejecter reject: @escaping RCTPromiseRejectBlock
  ) {
    guard
      let authorizationURL = URL(string: authorizationURLText),
      authorizationURL.scheme == "https",
      authorizationURL.host != nil
    else {
      reject("bridge_auth_browser_failed", "Invalid bridge authorization URL.", nil)
      return
    }

    DispatchQueue.main.async {
      guard self.bridgeBrowserSession == nil else {
        reject("bridge_auth_browser_failed", "Bridge login is already open.", nil)
        return
      }

      let attempt = UUID()
      let session = ASWebAuthenticationSession(
        url: authorizationURL,
        callbackURLScheme: "crystal-lattice"
      ) { [weak self] callbackURL, error in
        DispatchQueue.main.async {
          guard let self, self.bridgeBrowserAttempt == attempt else {
            return
          }
          self.bridgeBrowserAttempt = nil
          self.bridgeBrowserSession = nil
          if let callbackURL {
            resolve(callbackURL.absoluteString)
          } else if (error as? ASWebAuthenticationSessionError)?.code == .canceledLogin {
            reject("bridge_auth_login_canceled", "Bridge login was canceled.", nil)
          } else {
            reject("bridge_auth_browser_failed", "The system browser could not finish bridge login.", nil)
          }
        }
      }
      session.presentationContextProvider = self
      // Fresh login uses the issuer's user-switch flow. Share the resulting
      // browser session so recovery can use SSO without another password.
      session.prefersEphemeralWebBrowserSession = false
      self.bridgeBrowserAttempt = attempt
      self.bridgeBrowserSession = session
      guard session.start() else {
        self.bridgeBrowserAttempt = nil
        self.bridgeBrowserSession = nil
        reject("bridge_auth_browser_failed", "The system browser could not start bridge login.", nil)
        return
      }
      DispatchQueue.main.asyncAfter(deadline: .now() + 5 * 60) { [weak self] in
        guard let self, self.bridgeBrowserAttempt == attempt else {
          return
        }
        self.bridgeBrowserAttempt = nil
        self.bridgeBrowserSession?.cancel()
        self.bridgeBrowserSession = nil
        reject("bridge_auth_browser_expired", "Bridge login expired.", nil)
      }
    }
  }

  @objc(createPkce:rejecter:)
  func createPkce(_ resolve: RCTPromiseResolveBlock, rejecter reject: RCTPromiseRejectBlock) {
    func encode(_ bytes: Data) -> String {
      bytes.base64EncodedString().replacingOccurrences(of: "+", with: "-")
        .replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "=", with: "")
    }
    func randomString() -> String? {
      var bytes = [UInt8](repeating: 0, count: 32)
      guard SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes) == errSecSuccess else { return nil }
      return encode(Data(bytes))
    }
    guard let verifier = randomString(), let state = randomString() else {
      reject("bridge_auth_pkce_unavailable", "Secure randomness unavailable.", nil)
      return
    }
    resolve(["state": state, "verifier": verifier,
             "challenge": encode(Data(SHA256.hash(data: Data(verifier.utf8))))])
  }

  @objc(prepare:resolver:rejecter:)
  func prepare(
    _ receiver: NSDictionary,
    resolver resolve: @escaping RCTPromiseResolveBlock,
    rejecter reject: @escaping RCTPromiseRejectBlock
  ) {
    stateQueue.async {
      guard
        receiver["owner"] as? String == "ui",
        receiver["bind_host"] as? String == "127.0.0.1",
        receiver["advertised_host"] as? String == "localhost",
        let callbackPath = receiver["path"] as? String,
        isValidCallbackPath(callbackPath),
        receiver["bind_before_start"] as? Bool == true,
        receiver["one_shot"] as? Bool == true,
        let rawPorts = receiver["ports"] as? [NSNumber]
      else {
        reject(
          "browser_auth_invalid_receiver",
          "Browser authentication receiver declaration is invalid.",
          nil
        )
        return
      }

      let ports = rawPorts.compactMap { number -> UInt16? in
        let value = number.intValue
        guard
          value >= minimumCallbackPort,
          value <= Int(UInt16.max)
        else {
          return nil
        }
        return UInt16(value)
      }
      guard
        ports.count == rawPorts.count,
        !ports.isEmpty,
        Set(ports).count == ports.count
      else {
        reject(
          "browser_auth_invalid_ports",
          "Browser authentication callback ports are invalid.",
          nil
        )
        return
      }

      self.closeActiveFlow()
      self.bind(
        ports: ports,
        position: 0,
        flowId: UUID().uuidString.lowercased(),
        callbackPath: callbackPath,
        resolve: resolve,
        reject: reject
      )
    }
  }

  @objc(present:resolver:rejecter:)
  func present(
    _ options: NSDictionary,
    resolver resolve: @escaping RCTPromiseResolveBlock,
    rejecter reject: @escaping RCTPromiseRejectBlock
  ) {
    guard
      let flowId = options["flowId"] as? String,
      let authorizationURLText = options["authorizationUrl"] as? String,
      let authorizationURL = URL(string: authorizationURLText),
      ["http", "https"].contains(authorizationURL.scheme?.lowercased() ?? ""),
      authorizationURL.host != nil,
      let presentation = options["presentation"] as? NSDictionary,
      presentation["kind"] as? String == "as_web_authentication_session",
      presentation["prefersEphemeral"] as? Bool == false
    else {
      reject(
        "browser_auth_invalid_presentation",
        "Browser authentication presentation request is invalid.",
        nil
      )
      return
    }

    stateQueue.async {
      guard
        let flow = self.activeFlow,
        flow.flowId == flowId,
        flow.callbackAccepted == false
      else {
        reject(
          "browser_auth_unknown_flow",
          "Browser authentication flow is unavailable.",
          nil
        )
        return
      }

      DispatchQueue.main.async {
        let session = ASWebAuthenticationSession(
          url: authorizationURL,
          callbackURLScheme: nil
        ) { [weak self, weak flow] _, error in
          guard let self, let flow else {
            return
          }
          self.stateQueue.async {
            guard
              self.activeFlow === flow,
              flow.callbackAccepted == false
            else {
              return
            }
            if let authenticationError = error as? ASWebAuthenticationSessionError,
              authenticationError.code == .canceledLogin
            {
              self.emit(type: "canceled", flowId: flow.flowId)
            } else {
              self.emit(type: "failed", flowId: flow.flowId)
            }
            self.closeActiveFlow()
          }
        }
        session.presentationContextProvider = self
        session.prefersEphemeralWebBrowserSession = false

        self.stateQueue.async {
          guard self.activeFlow === flow else {
            reject(
              "browser_auth_unknown_flow",
              "Browser authentication flow is unavailable.",
              nil
            )
            return
          }
          flow.browserSession = session
          DispatchQueue.main.async {
            let started = session.start()
            self.stateQueue.async {
              guard self.activeFlow === flow else {
                return
              }
              if started {
                resolve(nil)
              } else {
                self.emit(type: "failed", flowId: flow.flowId)
                self.closeActiveFlow()
                reject(
                  "browser_auth_presentation_failed",
                  "The system authentication session could not start.",
                  nil
                )
              }
            }
          }
        }
      }
    }
  }

  @objc(consumeCallback:resolver:rejecter:)
  func consumeCallback(
    _ flowId: String,
    resolver resolve: @escaping RCTPromiseResolveBlock,
    rejecter reject: @escaping RCTPromiseRejectBlock
  ) {
    stateQueue.async {
      guard let flow = self.activeFlow, flow.flowId == flowId else {
        resolve(nil)
        return
      }
      guard let callbackURL = flow.callbackURL else {
        resolve(nil)
        return
      }
      flow.callbackURL = nil
      resolve(["redirectUrl": callbackURL])
    }
  }

  @objc(close:resolver:rejecter:)
  func close(
    _ flowId: String,
    resolver resolve: @escaping RCTPromiseResolveBlock,
    rejecter reject: @escaping RCTPromiseRejectBlock
  ) {
    stateQueue.async {
      if let flow = self.activeFlow, flow.flowId == flowId {
        self.closeActiveFlow()
      }
      resolve(nil)
    }
  }

  func presentationAnchor(
    for session: ASWebAuthenticationSession
  ) -> ASPresentationAnchor {
    for case let scene as UIWindowScene in UIApplication.shared.connectedScenes
    where scene.activationState == .foregroundActive {
      if let keyWindow = scene.windows.first(where: \.isKeyWindow) {
        return keyWindow
      }
      if let window = scene.windows.first {
        return window
      }
    }
    return ASPresentationAnchor()
  }

  private func bind(
    ports: [UInt16],
    position: Int,
    flowId: String,
    callbackPath: String,
    resolve: @escaping RCTPromiseResolveBlock,
    reject: @escaping RCTPromiseRejectBlock
  ) {
    guard position < ports.count else {
      reject(
        "browser_auth_ports_unavailable",
        "No declared browser authentication callback port is available.",
        nil
      )
      return
    }

    let port = ports[position]
    guard let networkPort = NWEndpoint.Port(rawValue: port) else {
      bind(
        ports: ports,
        position: position + 1,
        flowId: flowId,
        callbackPath: callbackPath,
        resolve: resolve,
        reject: reject
      )
      return
    }

    do {
      let parameters = NWParameters.tcp
      parameters.allowLocalEndpointReuse = false
      parameters.requiredLocalEndpoint = .hostPort(
        host: "127.0.0.1",
        port: networkPort
      )
      let listener = try NWListener(using: parameters)
      let flow = BrowserAuthFlow(
        flowId: flowId,
        port: port,
        callbackPath: callbackPath
      )
      flow.listener = listener
      preparingFlow = flow
      var ready = false

      listener.newConnectionHandler = { [weak self, weak flow] connection in
        guard let self, let flow else {
          connection.cancel()
          return
        }
        self.stateQueue.async {
          self.accept(connection: connection, flow: flow)
        }
      }
      listener.stateUpdateHandler = { [weak self, weak flow] state in
        guard let self, let flow else {
          return
        }
        switch state {
        case .ready:
          guard ready == false, self.preparingFlow === flow else {
            return
          }
          ready = true
          self.preparingFlow = nil
          self.activeFlow = flow
          self.scheduleLifetimeTimeout(flow)
          let result = [
            "flowId": flow.flowId,
            "redirectUri":
              "http://localhost:\(flow.port)\(flow.callbackPath)",
          ]
          DispatchQueue.main.async {
            resolve(result)
          }
        case .failed:
          if ready {
            self.markListenerUnavailable(listener, flow: flow)
          } else {
            listener.cancel()
            if self.preparingFlow === flow {
              self.preparingFlow = nil
            }
            self.bind(
              ports: ports,
              position: position + 1,
              flowId: flowId,
              callbackPath: callbackPath,
              resolve: resolve,
              reject: reject
            )
          }
        case .cancelled:
          if ready {
            self.markListenerUnavailable(listener, flow: flow)
          } else if self.preparingFlow === flow {
            self.preparingFlow = nil
            self.bind(
              ports: ports,
              position: position + 1,
              flowId: flowId,
              callbackPath: callbackPath,
              resolve: resolve,
              reject: reject
            )
          }
        default:
          break
        }
      }
      listener.start(queue: stateQueue)
    } catch {
      bind(
        ports: ports,
        position: position + 1,
        flowId: flowId,
        callbackPath: callbackPath,
        resolve: resolve,
        reject: reject
      )
    }
  }

  private func accept(connection: NWConnection, flow: BrowserAuthFlow) {
    guard
      activeFlow === flow,
      flow.connection == nil,
      flow.callbackAccepted == false
    else {
      connection.cancel()
      return
    }
    let listener = flow.listener
    flow.listener = nil
    listener?.cancel()
    flow.connection = connection
    connection.start(queue: stateQueue)

    let timeout = DispatchWorkItem { [weak self, weak flow] in
      guard let self, let flow, self.activeFlow === flow else {
        return
      }
      self.respond(
        status: 408,
        body: "Authentication request timed out.",
        connection: connection
      ) {
        self.emit(type: "failed", flowId: flow.flowId)
        self.closeActiveFlow()
      }
    }
    flow.requestTimeout = timeout
    stateQueue.asyncAfter(
      deadline: .now() + requestTimeoutSeconds,
      execute: timeout
    )
    receive(on: connection, flow: flow, buffer: Data())
  }

  private func receive(
    on connection: NWConnection,
    flow: BrowserAuthFlow,
    buffer: Data
  ) {
    let remaining = maximumHeaderBytes + 1 - buffer.count
    guard remaining > 0 else {
      rejectRequest(status: 431, connection: connection, flow: flow)
      return
    }
    connection.receive(
      minimumIncompleteLength: 1,
      maximumLength: remaining
    ) { [weak self, weak flow] content, _, isComplete, error in
      guard let self, let flow else {
        connection.cancel()
        return
      }
      self.stateQueue.async {
        guard self.activeFlow === flow else {
          connection.cancel()
          return
        }
        if error != nil {
          self.emit(type: "failed", flowId: flow.flowId)
          self.closeActiveFlow()
          return
        }
        var nextBuffer = buffer
        if let content {
          nextBuffer.append(content)
        }
        if nextBuffer.count > maximumHeaderBytes {
          self.rejectRequest(status: 431, connection: connection, flow: flow)
          return
        }
        if nextBuffer.range(of: Data("\r\n\r\n".utf8)) != nil {
          self.handleRequest(nextBuffer, connection: connection, flow: flow)
          return
        }
        if isComplete {
          self.rejectRequest(status: 400, connection: connection, flow: flow)
          return
        }
        self.receive(on: connection, flow: flow, buffer: nextBuffer)
      }
    }
  }

  private func handleRequest(
    _ data: Data,
    connection: NWConnection,
    flow: BrowserAuthFlow
  ) {
    flow.requestTimeout?.cancel()
    flow.requestTimeout = nil

    switch parseRequest(data, flow: flow) {
    case .failure(let status):
      rejectRequest(status: status, connection: connection, flow: flow)
    case .callback(let callbackURL):
      flow.callbackURL = callbackURL
      flow.callbackAccepted = true
      flow.lifetimeTimeout?.cancel()
      flow.lifetimeTimeout = nil
      respond(
        status: 200,
        body: "Authentication received. Return to Crystal Lattice.",
        connection: connection
      ) {
        flow.connection = nil
        self.dismissBrowserSession(flow)
        self.emit(type: "callback_ready", flowId: flow.flowId)
      }
    }
  }

  private func parseRequest(
    _ data: Data,
    flow: BrowserAuthFlow
  ) -> RequestParseResult {
    guard
      let headerEnd = data.range(of: Data("\r\n\r\n".utf8)),
      let text = String(
        data: data[..<headerEnd.lowerBound],
        encoding: .utf8
      )
    else {
      return .failure(400)
    }

    let lines = text.components(separatedBy: "\r\n")
    guard let requestLine = lines.first else {
      return .failure(400)
    }
    let requestParts = requestLine.split(separator: " ", omittingEmptySubsequences: false)
    guard requestParts.count == 3 else {
      return .failure(400)
    }
    guard requestParts[0] == "GET" else {
      return .failure(405)
    }
    guard requestParts[2] == "HTTP/1.1" || requestParts[2] == "HTTP/1.0" else {
      return .failure(400)
    }

    let target = String(requestParts[1])
    guard
      target == flow.callbackPath || target.hasPrefix("\(flow.callbackPath)?"),
      target.contains("#") == false
    else {
      return .failure(404)
    }

    var hosts: [String] = []
    var contentLength = 0
    var transferEncodingPresent = false
    for line in lines.dropFirst() {
      guard
        line.first != " ",
        line.first != "\t",
        let separator = line.firstIndex(of: ":")
      else {
        return .failure(400)
      }
      let name = line[..<separator]
        .trimmingCharacters(in: .whitespacesAndNewlines)
        .lowercased()
      let value = line[line.index(after: separator)...]
        .trimmingCharacters(in: .whitespacesAndNewlines)
      if name == "host" {
        hosts.append(value.lowercased())
      } else if name == "content-length" {
        guard let parsedLength = Int(value), parsedLength >= 0 else {
          return .failure(400)
        }
        contentLength = parsedLength
      } else if name == "transfer-encoding" {
        transferEncodingPresent = true
      }
    }
    guard
      hosts.count == 1,
      hosts[0] == "localhost:\(flow.port)" || hosts[0] == "127.0.0.1:\(flow.port)"
    else {
      return .failure(400)
    }
    guard contentLength == 0, transferEncodingPresent == false else {
      return .failure(400)
    }
    return .callback("http://localhost:\(flow.port)\(target)")
  }

  private func rejectRequest(
    status: Int,
    connection: NWConnection,
    flow: BrowserAuthFlow
  ) {
    let body: String
    switch status {
    case 404:
      body = "Authentication callback path not found."
    case 405:
      body = "Authentication callback method not allowed."
    case 408:
      body = "Authentication request timed out."
    case 431:
      body = "Authentication request headers are too large."
    default:
      body = "Authentication callback was invalid."
    }
    respond(status: status, body: body, connection: connection) {
      self.emit(type: "failed", flowId: flow.flowId)
      self.closeActiveFlow()
    }
  }

  private func respond(
    status: Int,
    body: String,
    connection: NWConnection,
    completion: @escaping () -> Void
  ) {
    let reason: String
    switch status {
    case 200:
      reason = "OK"
    case 404:
      reason = "Not Found"
    case 405:
      reason = "Method Not Allowed"
    case 408:
      reason = "Request Timeout"
    case 431:
      reason = "Request Header Fields Too Large"
    default:
      reason = "Bad Request"
    }
    let bodyData = Data(body.utf8)
    let headers = [
      "HTTP/1.1 \(status) \(reason)",
      "Content-Type: text/plain; charset=utf-8",
      "Content-Length: \(bodyData.count)",
      "Cache-Control: no-store",
      "Pragma: no-cache",
      "Content-Security-Policy: default-src 'none'; frame-ancestors 'none'",
      "X-Content-Type-Options: nosniff",
      "Referrer-Policy: no-referrer",
      "Connection: close",
      "",
      "",
    ].joined(separator: "\r\n")
    var response = Data(headers.utf8)
    response.append(bodyData)
    connection.send(
      content: response,
      completion: .contentProcessed { _ in
        self.stateQueue.async {
          connection.cancel()
          completion()
        }
      }
    )
  }

  private func scheduleLifetimeTimeout(_ flow: BrowserAuthFlow) {
    let timeout = DispatchWorkItem { [weak self, weak flow] in
      guard let self, let flow, self.activeFlow === flow else {
        return
      }
      self.emit(type: "failed", flowId: flow.flowId)
      self.closeActiveFlow()
    }
    flow.lifetimeTimeout = timeout
    stateQueue.asyncAfter(
      deadline: .now() + receiverLifetimeSeconds,
      execute: timeout
    )
  }

  private func applicationDidBecomeActive() {
    stateQueue.async {
      guard
        let flow = self.activeFlow,
        flow.callbackAccepted == false,
        flow.callbackURL == nil
      else {
        return
      }
      flow.foregroundRecoveryArmed = true
      self.recoverMissingListener(flow)
      self.stateQueue.asyncAfter(deadline: .now() + 0.1) {
        self.recoverMissingListener(flow)
      }
    }
  }

  private func applicationDidEnterBackground() {
    stateQueue.async {
      guard
        let flow = self.activeFlow,
        flow.callbackAccepted == false,
        flow.connection == nil
      else {
        return
      }
      flow.foregroundRecoveryArmed = false
      #if targetEnvironment(simulator)
        let arguments = ProcessInfo.processInfo.arguments
        guard
          arguments.contains("-clcBrowserAuthInterruptListenerOnBackground")
            || arguments.contains("clcBrowserAuthInterruptListenerOnBackground")
        else {
          return
        }
        let listener = flow.listener
        flow.listener = nil
        listener?.cancel()
      #endif
    }
  }

  private func markListenerUnavailable(
    _ listener: NWListener,
    flow: BrowserAuthFlow
  ) {
    guard
      activeFlow === flow,
      flow.listener === listener,
      flow.callbackAccepted == false,
      flow.connection == nil
    else {
      return
    }
    flow.listener = nil
    listener.cancel()
    if flow.foregroundRecoveryArmed {
      rebindOriginalListener(flow)
    }
  }

  private func recoverMissingListener(_ flow: BrowserAuthFlow) {
    guard
      activeFlow === flow,
      flow.foregroundRecoveryArmed,
      flow.callbackAccepted == false,
      flow.callbackURL == nil,
      flow.connection == nil,
      flow.listener == nil
    else {
      return
    }
    rebindOriginalListener(flow)
  }

  private func rebindOriginalListener(_ flow: BrowserAuthFlow) {
    guard
      activeFlow === flow,
      flow.listener == nil,
      flow.connection == nil,
      flow.callbackAccepted == false,
      let port = NWEndpoint.Port(rawValue: flow.port)
    else {
      return
    }

    do {
      let parameters = NWParameters.tcp
      parameters.allowLocalEndpointReuse = false
      parameters.requiredLocalEndpoint = .hostPort(
        host: "127.0.0.1",
        port: port
      )
      let listener = try NWListener(using: parameters)
      flow.listener = listener

      listener.newConnectionHandler = { [weak self, weak flow] connection in
        guard let self, let flow else {
          connection.cancel()
          return
        }
        self.stateQueue.async {
          self.accept(connection: connection, flow: flow)
        }
      }
      listener.stateUpdateHandler = { [weak self, weak flow] state in
        guard let self, let flow else {
          return
        }
        switch state {
        case .ready:
          guard
            self.activeFlow === flow,
            flow.listener === listener,
            flow.callbackAccepted == false
          else {
            listener.cancel()
            return
          }
        case .failed, .cancelled:
          guard
            self.activeFlow === flow,
            flow.listener === listener
          else {
            return
          }
          flow.listener = nil
          listener.cancel()
          self.emit(type: "failed", flowId: flow.flowId)
          self.closeActiveFlow()
        default:
          break
        }
      }
      listener.start(queue: stateQueue)
    } catch {
      emit(type: "failed", flowId: flow.flowId)
      closeActiveFlow()
    }
  }

  private func emit(type: String, flowId: String) {
    DispatchQueue.main.async {
      self.sendEvent(
        withName: browserAuthEventName,
        body: [
          "type": type,
          "flowId": flowId,
        ]
      )
    }
  }

  private func dismissBrowserSession(_ flow: BrowserAuthFlow) {
    guard let session = flow.browserSession else {
      return
    }
    flow.browserSession = nil
    DispatchQueue.main.async {
      session.cancel()
    }
  }

  private func closeActiveFlow() {
    if let preparingFlow {
      preparingFlow.requestTimeout?.cancel()
      preparingFlow.lifetimeTimeout?.cancel()
      preparingFlow.listener?.cancel()
      preparingFlow.connection?.cancel()
      self.preparingFlow = nil
    }
    guard let flow = activeFlow else {
      return
    }
    activeFlow = nil
    flow.requestTimeout?.cancel()
    flow.lifetimeTimeout?.cancel()
    flow.listener?.cancel()
    flow.connection?.cancel()
    flow.listener = nil
    flow.connection = nil
    flow.callbackURL = nil
    dismissBrowserSession(flow)
  }
}
