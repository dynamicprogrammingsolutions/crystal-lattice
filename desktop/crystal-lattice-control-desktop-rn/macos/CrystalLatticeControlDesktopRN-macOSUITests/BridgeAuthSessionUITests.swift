import XCTest

final class BridgeAuthSessionUITests: XCTestCase {
  override func setUpWithError() throws {
    continueAfterFailure = false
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
    if label == "Log in to bridge" {
      let controls = window.descendants(matching: .any)
      XCTAssertTrue(controls.matching(NSPredicate(format: "label == %@ OR title == %@", "Open login", "Open login")).firstMatch.waitForExistence(timeout: 10), app.debugDescription)
      XCTAssertFalse(controls.matching(NSPredicate(format: "label == %@ OR title == %@", "Copy code", "Copy code")).firstMatch.exists)
    }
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
    try command(record, "expire-offline")
    action(app)
    try command(record, "recover")
    try command(record, "expire-provider")
    action(app, expected: "Bridge login temporarily unavailable")
    try command(record, "recover-provider")
    action(app)
    action(app, "Log out of bridge", expected: "Bridge logout complete")
    try command(record, "wait-for-sign-in-required")
    action(app, "Log in to bridge", expected: "Bridge login")
    try command(record, "approve-desktop-login")
    try command(record, "verify-proxy")
    try command(record, "restart")
    action(app)
  }
}