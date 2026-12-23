import XCTest

private func acceptSystemAuthenticationConsent(_ test: XCTestCase, app: XCUIApplication) {
  var approved = false
  let monitor = test.addUIInterruptionMonitor(withDescription: "System authentication consent") { alert in
    let button = alert.buttons["Continue"]
    if button.exists {
      button.tap()
      approved = true
      return true
    }
    return false
  }
  defer { test.removeUIInterruptionMonitor(monitor) }
  let browsers = [app, XCUIApplication(bundleIdentifier: "com.apple.SafariViewService"),
    XCUIApplication(bundleIdentifier: "com.apple.AuthenticationServicesUI"),
    XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")]
  let deadline = Date().addingTimeInterval(30)
  while Date() < deadline {
    if approved || browsers.contains(where: { host in
      let view = host.webViews.firstMatch
      return view.exists && view.isHittable
    }) { return }
    // The session starts after the Account sheet dismisses. Keep the system
    // interruption handler installed while requesting a real UI interaction.
    app.tap()
    RunLoop.current.run(until: Date().addingTimeInterval(0.2))
  }
  XCTFail("The system authentication session did not become available")
}

final class AccountLoginUITests: XCTestCase {
  private let app = XCUIApplication()

  override func setUpWithError() throws {
    continueAfterFailure = false
    addUIInterruptionMonitor(withDescription: "Decline saving disposable passwords") { dialog in
      let skip = dialog.buttons["Not Now"]
      if skip.exists && (dialog.buttons["Save Password"].exists || dialog.buttons["Update Password"].exists) {
        skip.tap()
        return true
      }
      return false
    }
  }

  private func target(_ identifier: String) -> XCUIElement {
    app.descendants(matching: .any).matching(identifier: identifier).firstMatch
  }

  private func wait(_ identifier: String, timeout: TimeInterval = 30) -> XCUIElement {
    let element = target(identifier)
    XCTAssertTrue(element.waitForExistence(timeout: timeout), "Missing control \(identifier)")
    return element
  }

  private func tap(_ identifier: String) {
    let element = wait(identifier)
    let ready = XCTNSPredicateExpectation(
      predicate: NSPredicate { _, _ in element.exists && element.isHittable }, object: nil
    )
    XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 20), .completed, identifier)
    element.tap()
  }

  private func label(_ identifier: String, equals value: String) {
    let element = wait(identifier)
    let expected = XCTNSPredicateExpectation(
      predicate: NSPredicate(format: "label == %@", value), object: element
    )
    XCTAssertEqual(XCTWaiter.wait(for: [expected], timeout: 25), .completed, identifier)
  }

  private func enterURL(_ field: XCUIElement, _ value: String) {
    field.tap()
    for character in value {
      field.typeText(String(character))
    }
    XCTAssertEqual(field.value as? String, value, "The complete URL must be entered before continuing")
    field.typeText("\n")
  }

  private func credentials(_ record: [String: Any]) throws -> [String: [String: String]] {
    let base = try XCTUnwrap(record["controlUrl"] as? String)
    var request = URLRequest(url: try XCTUnwrap(URL(string: base + "/accounts")))
    request.setValue(try XCTUnwrap(record["controlKey"] as? String), forHTTPHeaderField: "X-Fixture-Key")
    let completed = expectation(description: "Read disposable fixture accounts")
    var received: Data?
    URLSession.shared.dataTask(with: request) { data, _, _ in
      received = data
      completed.fulfill()
    }.resume()
    wait(for: [completed], timeout: 30)
    return try XCTUnwrap(
      try JSONSerialization.jsonObject(with: XCTUnwrap(received)) as? [String: [String: String]]
    )
  }

  private func command(_ record: [String: Any], _ action: String) throws {
    var request = URLRequest(url: try XCTUnwrap(URL(string: try XCTUnwrap(record["controlUrl"] as? String) + "/" + action)))
    request.httpMethod = "POST"
    request.setValue(try XCTUnwrap(record["controlKey"] as? String), forHTTPHeaderField: "X-Fixture-Key")
    let completed = expectation(description: "Fixture operation " + action)
    var status = 0
    URLSession.shared.dataTask(with: request) { _, response, _ in
      status = (response as? HTTPURLResponse)?.statusCode ?? 0
      completed.fulfill()
    }.resume()
    wait(for: [completed], timeout: 190)
    XCTAssertEqual(status, 200, "Fixture operation failed")
  }

  private func browser() -> XCUIElement {
    acceptSystemAuthenticationConsent(self, app: app)
    let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
    for application in [springboard, app, XCUIApplication(bundleIdentifier: "com.apple.AuthenticationServicesUI"), XCUIApplication(bundleIdentifier: "com.apple.SafariViewService")] {
      let consent = application.alerts.buttons["Continue"]
      if consent.waitForExistence(timeout: 2) { consent.tap() }
    }
    let candidates = [
      app,
      XCUIApplication(bundleIdentifier: "com.apple.SafariViewService"),
      XCUIApplication(bundleIdentifier: "com.apple.AuthenticationServicesUI"),
      XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    ]
    let deadline = Date().addingTimeInterval(30)
    while Date() < deadline {
      for application in candidates {
        let view = application.webViews.firstMatch
        if view.exists && view.isHittable { return view }
      }
      RunLoop.current.run(until: Date().addingTimeInterval(0.2))
    }
    XCTFail("The system authentication browser did not appear")
    return app.webViews.firstMatch
  }

  private func visible(_ query: XCUIElementQuery, name: String) throws -> XCUIElement {
    let element = query.firstMatch
    XCTAssertTrue(element.waitForExistence(timeout: 25), name)
    return element
  }

  private func submit(_ view: XCUIElement) throws {
    let button = try visible(view.buttons.matching(
      NSPredicate(format: "label IN %@", ["Log in", "Sign in", "Continue", "Next"])
    ), name: "Provider submit button")
    button.tap()
  }

  private func signIn(_ account: [String: String]) throws {
    var view = browser()
    let username = try visible(view.textFields.matching(
      NSPredicate(format: "label IN %@", ["Email or Username", "Username", "Email"])
    ), name: "Provider username field")
    username.typeText(try XCTUnwrap(account["username"]))
    try submit(view)
    view = browser()
    let password = try visible(view.secureTextFields.matching(
      NSPredicate(format: "label != %@", "")
    ), name: "Provider password field")
    password.typeText(try XCTUnwrap(account["password"]) + "\n")
    waitForBrowserReturn(view)
  }

  private func confirmBrowserAccount(_ name: String) throws {
    let view = browser()
    _ = try visible(view.staticTexts.matching(NSPredicate(format: "label == %@", "Continue as \(name)?")), name: "Browser account confirmation")
    let approve = try visible(view.buttons.matching(NSPredicate(format: "label == %@", "Continue")), name: "Browser confirmation button")
    approve.tap()
    waitForBrowserReturn(view)
  }

  private func waitForBrowserReturn(_ view: XCUIElement) {
    // The remote accessibility element can vanish between exists and
    // isHittable during dismissal. Wait for removal in one XCTest query.
    XCTAssertTrue(view.waitForNonExistence(timeout: 30), "Authentication browser stayed open")
  }

  private func openBridgeAddress(_ address: String) {
    tap("connections-new-connection")
    tap("connection-method-bridge")
    tap("bridge-add-new")
    enterURL(wait("bridge-url-input"), address)
  }

  func testGlobalAndSeparateBridgeAccountsThroughRealAuthentication() throws {
    let resource = try XCTUnwrap(
      Bundle(for: Self.self).url(forResource: "account-ui-fixture", withExtension: "json")
    )
    let record = try XCTUnwrap(
      try JSONSerialization.jsonObject(with: Data(contentsOf: resource)) as? [String: Any]
    )
    let secondary = try XCTUnwrap(record["secondary"] as? [String: Any])
    let accounts = try credentials(record)
    let issuer = try XCTUnwrap(record["issuer"] as? String)
    app.launch()
    tap("global-account-menu")
    tap("global-account-settings")
    let input = wait("account-issuer-input")
    enterURL(input, issuer)
    tap("account-settings-save")
    _ = wait("account-settings-saved")
    tap("global-settings-modal-close")
    app.terminate()
    app.launch()
    tap("global-account-menu")
    tap("global-account-login")
    try signIn(try XCTUnwrap(accounts["primary"]))
    tap("global-account-menu")
    label("global-account-state", equals: "Session owner")
    label("global-account-issuer", equals: try XCTUnwrap(URL(string: issuer)?.port.map { "127.0.0.1:\($0)" }))
    tap("global-account-panel-close")
    XCTAssertFalse(target("connections-bridge-login").exists)
    XCTAssertFalse(target("connections-bridge-logout").exists)

    // Explicit logout must present a fresh form on every shared-browser attempt.
    for _ in 0..<2 {
      tap("global-account-menu")
      tap("global-account-logout")
      tap("global-account-menu")
      tap("global-account-login")
      try signIn(try XCTUnwrap(accounts["primary"]))
      tap("global-account-menu")
      label("global-account-state", equals: "Session owner")
      tap("global-account-panel-close")
    }
    try command(record, "revoke-mobile-grants")
    app.terminate()
    // Reopen after the real 30-second access token expires; profile history must survive.
    let expired = Date().addingTimeInterval(32)
    while Date() < expired { RunLoop.current.run(until: Date().addingTimeInterval(0.5)) }
    app.launch()
    tap("global-account-menu")
    label("global-account-state", equals: "Signed out")
    tap("global-account-login")
    // SSO skips credentials, but must still wait on the provider's confirmation.
    try confirmBrowserAccount("Session owner")
    let recovered = XCTNSPredicateExpectation(
      predicate: NSPredicate(format: "label == %@", "Account Session owner"),
      object: target("global-account-menu")
    )
    XCTAssertEqual(XCTWaiter.wait(for: [recovered], timeout: 30), .completed)
    tap("global-account-menu")
    label("global-account-state", equals: "Session owner")
    tap("global-account-panel-close")

    // A valid grant and prior consent must not suppress a new browser confirmation.
    for _ in 0..<2 {
      openBridgeAddress(try XCTUnwrap(record["bridgeHttpUrl"] as? String))
      tap("bridge-address-login")
      try confirmBrowserAccount("Session owner")
      tap("connection-wizard-modal-close")
    }

    for key in ["bridgeHttpUrl", "matchingBridgeHttpUrl"] {
      openBridgeAddress(try XCTUnwrap(record[key] as? String))
      tap("bridge-connect-button")
      if key == "bridgeHttpUrl" {
        _ = wait("bridge-server-\(try XCTUnwrap(record["primaryServerId"] as? String))")
      } else {
        XCTAssertTrue(app.staticTexts["Available Servers (0)"].waitForExistence(timeout: 20))
      }
      tap("connection-wizard-modal-close")
    }

    openBridgeAddress(try XCTUnwrap(secondary["bridgeHttpUrl"] as? String))
    tap("bridge-address-login")
    try signIn(try XCTUnwrap(accounts["secondary"]))
    tap("bridge-connect-button")
    tap("bridge-server-\(try XCTUnwrap(secondary["serverId"] as? String))")
    let connected = XCTNSPredicateExpectation(
      predicate: NSPredicate { _, _ in !self.target("connection-wizard-modal").exists }, object: nil
    )
    XCTAssertEqual(XCTWaiter.wait(for: [connected], timeout: 30), .completed)
    tap("home-tab")
    let rowLogin = app.buttons.matching(
      NSPredicate(format: "identifier BEGINSWITH %@", "connection-bridge-login-")
    ).firstMatch
    XCTAssertTrue(rowLogin.waitForExistence(timeout: 20))
    let connectionID = String(rowLogin.identifier.dropFirst("connection-bridge-login-".count))
    XCTAssertFalse(connectionID.isEmpty)
    tap("connection-bridge-login-\(connectionID)")
    try confirmBrowserAccount("Bridge visitor")
    tap("global-account-menu")
    label("global-account-state", equals: "Session owner")
    label("global-account-issuer", equals: try XCTUnwrap(URL(string: issuer)?.port.map { "127.0.0.1:\($0)" }))
    tap("global-account-logout")
    tap("global-account-menu")
    label("global-account-state", equals: "Signed out")
    tap("global-account-panel-close")
    tap("connection-disconnect")
    label("connection-status-\(connectionID)", equals: "Closed")
    tap("sessions-tab")
    XCTAssertTrue(wait("sessions-bridge-login").isEnabled)
    XCTAssertFalse(wait("sessions-header-action-new-session").isEnabled)
    tap("sessions-actions-menu")
    label("actions-menu-pin-bridgeLogin", equals: "Unpin Log in")
    tap("actions-menu-pin-bridgeLogin")
    label("actions-menu-pin-bridgeLogin", equals: "Pin Log in")
    tap("actions-menu-action-bridgeLogin")
    try confirmBrowserAccount("Bridge visitor")
    XCTAssertFalse(target("sessions-bridge-login").exists)
    tap("home-tab")
    XCTAssertTrue(wait("connection-bridge-login-\(connectionID)").isEnabled)
    tap("connection-card-\(connectionID)")
    let newSession = wait("sessions-header-action-new-session")
    let ready = XCTNSPredicateExpectation(predicate: NSPredicate { _, _ in
      newSession.exists && newSession.isEnabled && newSession.isHittable
    }, object: nil)
    XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 30), .completed)
    tap("sessions-header-action-new-session")
    tap("new-session-agent-default")
    _ = wait("message-composer-input")
  }
}

// Detox exercises the production app until the system browser handoff.
// XCTest owns interaction with the OS permission alert outside the app process.
final class SystemBrowserConsentUITests: XCTestCase {
  func testApproveSystemBrowser() {
    continueAfterFailure = false
    let app = XCUIApplication(bundleIdentifier: "com.dynamicprogrammingsolutions.crystallatticecontrolrn")
    acceptSystemAuthenticationConsent(self, app: app)
    // Let the real issuer receive the browser's request before this runner exits.
    RunLoop.current.run(until: Date().addingTimeInterval(3))
  }
}
