import XCTest
import Darwin

final class BrowserAuthNativeUITests: XCTestCase {
  override func setUpWithError() throws {
    continueAfterFailure = false
  }

  private func sendCallback(
    port: Int,
    target: String
  ) -> String? {
    let descriptor = socket(AF_INET, SOCK_STREAM, 0)
    guard descriptor >= 0 else {
      return nil
    }
    defer { close(descriptor) }

    var address = sockaddr_in()
    address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
    address.sin_family = sa_family_t(AF_INET)
    address.sin_port = in_port_t(port).bigEndian
    guard inet_pton(AF_INET, "127.0.0.1", &address.sin_addr) == 1 else {
      return nil
    }
    let connected = withUnsafePointer(to: &address) { pointer in
      pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) {
        Darwin.connect(
          descriptor,
          $0,
          socklen_t(MemoryLayout<sockaddr_in>.size)
        )
      }
    }
    guard connected == 0 else {
      return nil
    }

    let request =
      "GET \(target) HTTP/1.1\r\n"
      + "Host: localhost:\(port)\r\n"
      + "Connection: close\r\n\r\n"
    let requestData = Data(request.utf8)
    let written = requestData.withUnsafeBytes { bytes in
      Darwin.write(descriptor, bytes.baseAddress, bytes.count)
    }
    guard written == requestData.count else {
      return nil
    }

    var response = Data()
    var buffer = [UInt8](repeating: 0, count: 2048)
    while true {
      let count = Darwin.read(descriptor, &buffer, buffer.count)
      if count <= 0 {
        break
      }
      response.append(contentsOf: buffer.prefix(count))
    }
    return String(data: response, encoding: .utf8)
  }

  private func element(
    _ root: XCUIElement,
    _ identifier: String
  ) -> XCUIElement {
    return root.descendants(matching: .any)
      .matching(identifier: identifier)
      .firstMatch
  }

  func testReceiverRebindsTheSamePortAfterSuccess() throws {
    let app = XCUIApplication()
    app.launchEnvironment["CLC_ENABLE_BROWSER_AUTH_NATIVE_HARNESS"] = "1"
    app.launchArguments.append("--browser-auth-native-harness")
    var firstPort: Int?
    for _ in 0..<3 {
      app.launch()
      app.activate()
      let ready = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Desktop browser auth native ready port ")).firstMatch
      XCTAssertTrue(ready.waitForExistence(timeout: 30), app.debugDescription)
      let port = try XCTUnwrap(ready.label.split(separator: " ").last.flatMap { Int($0) })
      if let firstPort { XCTAssertEqual(port, firstPort, "The prior callback's TIME_WAIT blocked immediate reuse") }
      else { firstPort = port }
      let response = try XCTUnwrap(sendCallback(port: port, target: "/auth/callback?code=rebind-code&state=rebind-state"))
      XCTAssertTrue(response.hasPrefix("HTTP/1.1 200 OK\r\n"))
      let completed = app.buttons["Desktop browser auth native completed port \(port)"]
      XCTAssertTrue(completed.waitForExistence(timeout: 15), app.debugDescription)
      app.terminate()
    }
  }

  func testOneShotLocalhostReceiverConsumesWithoutReflectingSecrets() throws {
    let app = XCUIApplication()
    app.launchEnvironment["CLC_ENABLE_BROWSER_AUTH_NATIVE_HARNESS"] = "1"
    app.launchArguments.append("--browser-auth-native-harness")
    app.launch()
    app.activate()

    let ready = app.buttons.matching(
      NSPredicate(
        format: "label BEGINSWITH %@",
        "Desktop browser auth native ready port "
      )
    ).firstMatch
    XCTAssertTrue(ready.waitForExistence(timeout: 30), app.debugDescription)
    let components = ready.label.split(separator: " ")
    guard let portText = components.last, let port = Int(portText) else {
      XCTFail("Missing receiver port in \(ready.label)")
      return
    }

    let ignored = try XCTUnwrap(sendCallback(port: port, target: "/favicon.ico"))
    XCTAssertTrue(ignored.hasPrefix("HTTP/1.1 204 No Content\r\n"), ignored)
    XCTAssertTrue(ready.exists, "An incidental asset request consumed the callback receiver")

    let callbackCanary = "desktop-native-code-canary"
    let stateCanary = "desktop-native-state-canary"
    let callbackTarget =
      "/auth/callback?code=\(callbackCanary)&state=\(stateCanary)"
    let responseText = try XCTUnwrap(
      sendCallback(port: port, target: callbackTarget)
    )
    XCTAssertTrue(
      responseText.hasPrefix("HTTP/1.1 200 OK\r\n"),
      responseText
    )
    XCTAssertTrue(
      responseText.hasSuffix(
        "\r\n\r\nReturn to Crystal Lattice to finish signing in. You may close this browser tab."
      )
    )
    XCTAssertFalse(responseText.contains(callbackCanary))
    XCTAssertFalse(responseText.contains(stateCanary))

    let completed = app.buttons[
      "Desktop browser auth native completed port \(port)"
    ]
    XCTAssertTrue(completed.waitForExistence(timeout: 15), app.debugDescription)
    XCTAssertFalse(app.debugDescription.contains(callbackCanary))
    XCTAssertFalse(app.debugDescription.contains(stateCanary))

    XCTAssertNil(sendCallback(port: port, target: callbackTarget))
  }

  func testBrowserAuthStatusWindowWaitsForActionsPopoverToClose() throws {
    let app = XCUIApplication()
    app.launchEnvironment["CLC_ENABLE_BROWSER_AUTH_WINDOW_HARNESS"] = "1"
    app.launchArguments.append("--browser-auth-window-harness")
    app.launch()
    app.activate()

    let harnessWindow = app.windows["DesktopBrowserAuthWindowHarnessWindow"]
    XCTAssertTrue(
      harnessWindow.waitForExistence(timeout: 30),
      app.debugDescription
    )

    let actionsButton = element(app, "session-actions-menu")
    XCTAssertTrue(
      actionsButton.waitForExistence(timeout: 15),
      app.debugDescription
    )
    actionsButton.click()

    let actionsPopover = harnessWindow.popovers.firstMatch
    XCTAssertTrue(
      actionsPopover.waitForExistence(timeout: 15),
      app.debugDescription
    )
    let browserLogin = element(
      actionsPopover,
      "actions-menu-action-session_browser_auth:browser-login"
    )
    XCTAssertTrue(
      browserLogin.waitForExistence(timeout: 15),
      app.debugDescription
    )
    browserLogin.click()

    let statusWindow = app.windows["browserAuthStatusWindow"]
    XCTAssertTrue(
      statusWindow.waitForExistence(timeout: 15),
      app.debugDescription
    )
    XCTAssertFalse(actionsPopover.exists)
    XCTAssertEqual(app.state, .runningForeground)
    XCTAssertTrue(
      element(
        statusWindow,
        "desktop-session-browser-auth-cancel"
      ).waitForExistence(timeout: 10),
      app.debugDescription
    )
  }
}