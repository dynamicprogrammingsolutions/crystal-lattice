import AppKit
import XCTest
import Vision

final class BridgeAuthSessionUITests: XCTestCase {
  override func setUpWithError() throws {
    continueAfterFailure = false
    addUIInterruptionMonitor(withDescription: "Decline saving disposable passwords") { dialog in
      let skip = dialog.buttons.matching(NSPredicate(format: "title == %@ OR label == %@", "Not Now", "Not Now")).firstMatch
      let save = dialog.buttons.matching(NSPredicate(format: "title IN %@ OR label IN %@", ["Save Password", "Update Password"], ["Save Password", "Update Password"])).firstMatch
      if skip.exists && save.exists { skip.click(); return true }
      return false
    }
  }

  private func element(_ app: XCUIApplication, _ identifier: String) -> XCUIElement {
    app.descendants(matching: .any).matching(identifier: identifier).firstMatch
  }

  private func require(_ app: XCUIApplication, _ identifier: String) -> XCUIElement {
    let result = element(app, identifier)
    XCTAssertTrue(result.waitForExistence(timeout: 30), app.debugDescription)
    return result
  }

  private func command(_ record: [String: Any], _ action: String) throws {
    let base = try XCTUnwrap(record["controlUrl"] as? String)
    var request = URLRequest(url: try XCTUnwrap(URL(string: "\(base)/\(action)")))
    request.httpMethod = "POST"
    request.timeoutInterval = 180
    request.setValue(try XCTUnwrap(record["controlKey"] as? String), forHTTPHeaderField: "X-Fixture-Key")
    let done = expectation(description: "Fixture operation \(action)")
    var status = 0
    URLSession.shared.dataTask(with: request) { _, response, _ in
      status = (response as? HTTPURLResponse)?.statusCode ?? 0
      done.fulfill()
    }.resume()
    wait(for: [done], timeout: 190)
    XCTAssertEqual(status, 200, "Fixture operation \(action) failed")
  }

  private func finishBrowserLogin(_ record: [String: Any], app: XCUIApplication) throws {
    let issuer = try XCTUnwrap(URL(string: try XCTUnwrap(record["authUrl"] as? String)))
    let handler = try XCTUnwrap(NSWorkspace.shared.urlForApplication(toOpen: issuer))
    let browser = XCUIApplication(bundleIdentifier: try XCTUnwrap(Bundle(url: handler)?.bundleIdentifier))
    let control = try XCTUnwrap(URL(string: try XCTUnwrap(record["controlUrl"] as? String)))
    var request = URLRequest(url: control.appendingPathComponent("accounts/primary"))
    request.setValue(try XCTUnwrap(record["controlKey"] as? String), forHTTPHeaderField: "X-Fixture-Key")
    let read = expectation(description: "Read disposable fixture account")
    var account: [String: String]?
    URLSession.shared.dataTask(with: request) { data, _, _ in
      if let data { account = try? JSONDecoder().decode([String: String].self, from: data) }
      read.fulfill()
    }.resume()
    wait(for: [read], timeout: 15)
    let user = try XCTUnwrap(account?["username"])
    let password = try XCTUnwrap(account?["password"])
    browser.activate()
    try dismissPasswordOffer(browser)
    let window = browser.windows.firstMatch
    let page = window.webViews.firstMatch
    // This entry follows explicit logout, so credentials must be collected.

    var username: XCUIElement?
    let ready = XCTNSPredicateExpectation(predicate: NSPredicate { _, _ in
      username = page.textFields.allElementsBoundByIndex.first { $0.isHittable && $0.frame.intersects(page.frame) }
      return username != nil
    }, object: nil)
    guard XCTWaiter.wait(for: [ready], timeout: 40) == .completed else {
      XCTFail("Expected a visible fixture sign-in field")
      return
    }
    guard let username else { return }

    // Verify the exact disposable origin before typing into the browser.
    browser.typeKey("l", modifierFlags: .command)
    let host = try XCTUnwrap(issuer.host)
    let port = try XCTUnwrap(issuer.port)
    let address = window.descendants(matching: .textField).matching(NSPredicate(
      format: "value BEGINSWITH %@ OR value BEGINSWITH %@", issuer.absoluteString + "/", "\(host):\(port)/"
    )).firstMatch
    guard address.waitForExistence(timeout: 5) else {
      XCTFail("Expected the active browser tab to belong to the fixture issuer")
      return
    }
    browser.typeKey(.escape, modifierFlags: [])
    username.click()
    username.typeKey("a", modifierFlags: .command)
    username.typeText(user)
    XCTAssertEqual(username.value as? String, user, "The visible username must be filled before submission")
    username.typeKey(.return, modifierFlags: [])
    var secret: XCUIElement?
    let passwordReady = XCTNSPredicateExpectation(predicate: NSPredicate { _, _ in
      secret = page.secureTextFields.allElementsBoundByIndex.first { $0.isHittable && $0.frame.intersects(page.frame) }
      return secret != nil
    }, object: nil)
    guard XCTWaiter.wait(for: [passwordReady], timeout: 20) == .completed, let secret else {
      XCTFail("Authentik did not present its password field")
      return
    }
    secret.click()
    secret.typeKey("a", modifierFlags: .command)
    secret.typeText(password + "\n")
    let completed = XCTNSPredicateExpectation(predicate: NSPredicate { _, _ in
      try? self.dismissPasswordOffer(browser)
      return self.element(app, "desktop-session-browser-auth-close").exists
    }, object: nil)
    XCTAssertEqual(XCTWaiter.wait(for: [completed], timeout: 30), .completed,
                   "Fresh credentials should complete login without another approval")
    try dismissPasswordOffer(browser)
  }

  private func dismissPasswordOffer(_ browser: XCUIApplication) throws {
    // AutoFill can expose only Touch Bar buttons to AX, which XCTest cannot
    // click. Recognize this specific visible panel without saving screenshots
    // or altering the user's password preferences.
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["en-US"]
    try VNImageRequestHandler(data: XCUIScreen.main.screenshot().pngRepresentation).perform([request])
    let recognized = (request.results ?? []).compactMap { item -> (String, CGRect)? in
      guard let text = item.topCandidates(1).first?.string else { return nil }
      return (text.trimmingCharacters(in: .whitespacesAndNewlines), item.boundingBox)
    }
    guard recognized.contains(where: { ["Save Password?", "Save Password", "Update Password?", "Update Password"].contains($0.0) }),
      let button = recognized.first(where: { $0.0 == "Not Now" }), let screen = NSScreen.main else { return }
    let window = browser.windows.firstMatch
    let frame = window.frame
    let point = CGPoint(x: button.1.midX * screen.frame.width, y: (1 - button.1.midY) * screen.frame.height)
    window.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0))
      .withOffset(CGVector(dx: point.x - frame.minX, dy: point.y - frame.minY)).click()
  }

  private func confirmBrowserAccount(_ record: [String: Any], app: XCUIApplication) throws {
    let issuer = try XCTUnwrap(URL(string: try XCTUnwrap(record["authUrl"] as? String)))
    let handler = try XCTUnwrap(NSWorkspace.shared.urlForApplication(toOpen: issuer))
    let browser = XCUIApplication(bundleIdentifier: try XCTUnwrap(Bundle(url: handler)?.bundleIdentifier))
    let page = browser.windows.firstMatch.webViews.firstMatch
    browser.activate()
    let heading = page.staticTexts.matching(NSPredicate(format: "title == %@ OR label == %@", "Continue as Session owner?", "Continue as Session owner?")).firstMatch
    var panelError: Error?
    let available = XCTNSPredicateExpectation(predicate: NSPredicate { _, _ in
      do { try self.dismissPasswordOffer(browser) } catch { panelError = error; return true }
      return heading.exists
    }, object: nil)
    XCTAssertEqual(XCTWaiter.wait(for: [available], timeout: 30), .completed, "Authentik must confirm the account in the browser. App state: " + app.debugDescription)
    if let panelError { throw panelError }
    try dismissPasswordOffer(browser)
    XCTAssertFalse(element(app, "desktop-session-browser-auth-close").exists, "The app finished before browser approval")
    var approve: XCUIElement?
    let ready = XCTNSPredicateExpectation(predicate: NSPredicate { _, _ in
      approve = page.buttons.matching(NSPredicate(format: "title == %@ OR label == %@", "Continue", "Continue")).allElementsBoundByIndex.first { $0.isHittable }
      return approve != nil
    }, object: nil)
    XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 15), .completed)
    // Use real pointer input so Safari submits through the page's JS executor.
    try XCTUnwrap(approve).coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).click()
    // Keep Safari foreground until its redirect has reached the native receiver.
    XCTAssertTrue(element(app, "desktop-session-browser-auth-close").waitForExistence(timeout: 30), "Browser approval did not complete the callback")
  }

  private func action(_ app: XCUIApplication, _ label: String = "Bridge login status", expected: String = "Bridge login complete") {
    app.activate()
    require(app, "sessions-actions-menu").click()
    let action = app.buttons.matching(NSPredicate(format: "label == %@", label)).firstMatch
    XCTAssertTrue(action.waitForExistence(timeout: 15), app.debugDescription)
    action.click()
    let window = app.windows["actionDisplayWindow"]
    XCTAssertTrue(window.waitForExistence(timeout: 20), app.debugDescription)
    let title = XCTNSPredicateExpectation(
      predicate: NSPredicate(format: "title == %@", expected), object: window
    )
    XCTAssertEqual(XCTWaiter.wait(for: [title], timeout: 15), .completed, app.debugDescription)
    window.buttons[XCUIIdentifierCloseWindow].click()
    let closed = XCTNSPredicateExpectation(
      predicate: NSPredicate(format: "exists == false"), object: window
    )
    XCTAssertEqual(XCTWaiter.wait(for: [closed], timeout: 10), .completed)
  }

  func testLoginSurvivesActualExpiryOutageAndRestart() throws {
    let path = URL(fileURLWithPath: #filePath)
      .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
      .appendingPathComponent("build/bridge-auth-session-fixture.json")
    let record = try XCTUnwrap(try JSONSerialization.jsonObject(with: Data(contentsOf: path)) as? [String: Any])
    let app = XCUIApplication(bundleIdentifier: try XCTUnwrap(record["bundleIdentifier"] as? String))
    app.launch()
    app.activate()
    require(app, "connections-menu").click()
    let newConnection = app.menuItems["New connection…"]
    XCTAssertTrue(newConnection.waitForExistence(timeout: 15), app.debugDescription)
    newConnection.click()
    let name = require(app, "connection-editor-name")
    name.click()
    let connectionName = "Bridge session \(Int(Date().timeIntervalSince1970))"
    name.typeText(connectionName)
    let port = require(app, "connection-editor-port")
    port.click()
    port.typeKey("a", modifierFlags: .command)
    port.typeText(String(try XCTUnwrap(record["port"] as? Int)))
    require(app, "connection-editor-save").click()
    let connection = app.buttons["Connection \(connectionName)"]
    XCTAssertTrue(connection.waitForExistence(timeout: 30), app.debugDescription)
    connection.click()
    action(app)
    for fromBanner in [false, true] {
      action(app, "Log out of bridge", expected: "Bridge logout complete")
      try command(record, "wait-for-sign-in-required")
      let snapshotURL = URL(string: try XCTUnwrap(record["baseUrl"] as? String) + "/application/notifications")!
      let snapshot = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: snapshotURL)) as? [String: Any])
      let notifications = try XCTUnwrap(snapshot["notifications"] as? [[String: Any]])
      let notice = try XCTUnwrap(notifications.first { $0["key"] as? String == "bridge_auth:server_login" })
      let id = try XCTUnwrap(notice["id"] as? String)
      let bannerButton = require(app, "notification-banner-\(id)-action-sign_in")
      if fromBanner {
        bannerButton.click()
      } else {
        let pinned = require(app, "sessions-header-bridge_auth-bridge_login")
        pinned.click()
      }
      try finishBrowserLogin(record, app: app)
      app.activate()
      require(app, "desktop-session-browser-auth-close").click()
      try command(record, "wait-for-registration")
      try command(record, "verify-proxy")
      XCTAssertFalse(bannerButton.exists)
      let historyURL = URL(string: snapshotURL.absoluteString + "?include_terminal=true")!
      let history = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: historyURL)) as? [String: Any])
      let records = try XCTUnwrap(history["notifications"] as? [[String: Any]])
      XCTAssertEqual(records.first { $0["id"] as? String == id }?["status"] as? String, "resolved")
    }
    // A lost grant without logout should reuse Safari's existing session.
    try command(record, "lose-server-grant")
    require(app, "sessions-header-bridge_auth-bridge_login").click()
    try confirmBrowserAccount(record, app: app)
    app.activate()
    require(app, "desktop-session-browser-auth-close").click()
    try command(record, "wait-for-registration")
    try command(record, "verify-proxy")
    // Repeated same-account login with a valid grant always asks in the browser.
    for _ in 0..<2 {
      require(app, "sessions-header-bridge_auth-bridge_login").click()
      try confirmBrowserAccount(record, app: app)
      app.activate()
      require(app, "desktop-session-browser-auth-close").click()
    }
    try command(record, "expire-offline")
    action(app)
    try command(record, "recover")
    try command(record, "expire-provider")
    action(app, expected: "Bridge login temporarily unavailable")
    try command(record, "recover-provider")
    action(app)
    try command(record, "restart")
    action(app)
  }
}