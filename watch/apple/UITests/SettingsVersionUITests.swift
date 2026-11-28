import XCTest

/// Settings tells which build is installed: the About row reads "version (build)". Two installs
/// of one version differ only by their build, and the row is the one place to see it at a glance.
final class SettingsVersionUITests: XCTestCase {
    private func shot(_ name: String) {
        guard let dir = ProcessInfo.processInfo.environment["SHOTS_DIR"] else { return }
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: dir).appendingPathComponent(name + ".png"))
    }

    func testTheAboutRowShowsVersionAndBuild() throws {
        let app = XCUIApplication()
        app.launchArguments = ["--mock", "--no-notification-prompt", "--screen", "settings"]
        app.launch()
        let about = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'About'")).firstMatch
        XCTAssertTrue(about.waitForExistence(timeout: 15), app.debugDescription)
        var turns = 0
        while !about.isHittable && turns < 12 { XCUIDevice.shared.rotateDigitalCrown(delta: 1.0); turns += 1 }
        XCTAssertTrue(about.isHittable, app.debugDescription)
        // "About, 0.17.0 (41)": a version, then its build in parentheses.
        let versionAndBuild = NSPredicate(format: "label MATCHES %@", "About.*[0-9]+\\.[0-9]+(\\.[0-9]+)? \\([0-9.]+\\)")
        XCTAssertTrue(versionAndBuild.evaluate(with: about), about.label)
        shot("settings-about-row")
    }
}
