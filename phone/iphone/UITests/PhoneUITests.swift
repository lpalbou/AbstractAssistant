import XCTest

final class PhoneUITests: XCTestCase {
    @MainActor func testAutomationFailureShowsCauseAttemptsTimesAndExpandableActivity() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--screen", "automations"]; app.launch()
        app.buttons["automation.open.auto-morning"].tap()
        let failed = app.buttons["automation.run.occ-39"]
        for _ in 0..<6 where !failed.isHittable { app.swipeUp() }
        XCTAssertTrue(failed.waitForExistence(timeout: 12)); XCTAssertTrue(failed.isHittable)
        capture(app, "Automation — dated runs with failure explanations")
        failed.tap()
        XCTAssertTrue(app.navigationBars["Automation run"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["automation.run.explanation"].label.contains("Your iPhone is connected"))
        XCTAssertTrue(app.descendants(matching: .any)["automation.run.attempts"].exists)
        XCTAssertTrue(app.descendants(matching: .any)["automation.run.started"].exists && app.descendants(matching: .any)["automation.run.finished"].exists)
        app.buttons["automation.run.error"].tap()
        XCTAssertTrue(app.staticTexts["OpenAI-compatible server API error (401): Missing or invalid AIRelays bearer token."].waitForExistence(timeout: 5))
        capture(app, "Automation failure — explanation, next step and recorded error")
        app.buttons["Done"].tap()
        XCTAssertTrue(app.buttons["automation.run.occ-39"].waitForExistence(timeout: 5))
    }
    /// Operator 2026-11-03: an automation's page opens with Run now and Pause clear of the status bar
    /// and the back button, at rest and after the page settles.
    @MainActor func testAutomationHeaderSitsBelowTheNavigationBar() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--screen", "automations"]; app.launch()
        let card = app.buttons["automation.open.auto-morning"]
        XCTAssertTrue(card.waitForExistence(timeout: 15))
        Thread.sleep(forTimeInterval: 1.5)                       // the list has settled (its first refresh relays it out)
        app.staticTexts["Morning digest"].firstMatch.tap()
        let run = app.buttons["Run now"].firstMatch, pause = app.buttons["Pause"].firstMatch
        XCTAssertTrue(run.waitForExistence(timeout: 12)); XCTAssertTrue(pause.waitForExistence(timeout: 5))
        Thread.sleep(forTimeInterval: 1.5)                       // the page's first refresh has landed
        let bar = app.navigationBars.firstMatch.frame, back = app.navigationBars.buttons.firstMatch.frame
        capture(app, "Automation page — header below the navigation bar")
        for button in [run, pause] {
            XCTAssertGreaterThanOrEqual(button.frame.minY, bar.maxY - 0.5, "\(button.label) sits under the navigation bar (\(button.frame) vs \(bar))")
            XCTAssertFalse(button.frame.intersects(back), "\(button.label) overlaps the back button")
        }
        // Scrolled so the buttons pass under the bar: the bar's hard edge hides them (checked on the screenshot).
        let from = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.6))
        from.press(forDuration: 0.1, thenDragTo: from.withOffset(CGVector(dx: 0, dy: -(run.frame.minY - bar.minY))))
        Thread.sleep(forTimeInterval: 1)
        capture(app, "Automation page — scrolled under the navigation bar")
    }
    /// Operator 2026-11-03: a run card shows its answer as plain text (no `**`, no bold), and a run's
    /// answer is read aloud from its sheet with the conversation's controls: read, pause, resume, stop.
    @MainActor func testAutomationRunsShowPlainAnswersAndReadAloud() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--screen", "automations"]; app.launch()
        XCTAssertTrue(app.buttons["automation.open.auto-morning"].waitForExistence(timeout: 15))
        Thread.sleep(forTimeInterval: 1.5)
        app.staticTexts["Morning digest"].firstMatch.tap()
        let card = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH 'automation.run.occ-' AND label CONTAINS 'Digest'")).firstMatch
        for _ in 0..<4 where !card.waitForExistence(timeout: 4) { app.swipeUp() }
        XCTAssertTrue(card.exists, app.debugDescription)
        XCTAssertFalse(card.label.contains("**"), "the run card shows raw Markdown: \(card.label)")
        XCTAssertFalse(card.label.contains("*nothing"), card.label)
        capture(app, "Automation runs — answers rendered")
        if !card.isHittable { app.swipeUp() }
        card.tap()
        XCTAssertTrue(app.navigationBars["Automation run"].waitForExistence(timeout: 5))
        let read = app.buttons["automation.run.read"], stop = app.buttons["automation.run.stop"]
        XCTAssertTrue(read.waitForExistence(timeout: 8)); XCTAssertEqual(read.label, "Read answer aloud")
        // The sheet reads its details once open (the content moves): tap once they are in.
        XCTAssertTrue(app.staticTexts["Checking run details…"].waitForNonExistence(timeout: 15))
        Thread.sleep(forTimeInterval: 1)
        XCTAssertFalse(stop.exists)
        read.tap()
        XCTAssertTrue(stop.waitForExistence(timeout: 5), "no Stop while it reads")
        XCTAssertEqual(read.label, "Pause or resume reading")
        capture(app, "Automation run — reading aloud")
        read.tap()                                                   // pause
        XCTAssertTrue(stop.exists, "a paused reading keeps Stop")
        read.tap()                                                   // resume
        stop.tap()
        XCTAssertTrue(stop.waitForNonExistence(timeout: 5)); XCTAssertEqual(read.label, "Read answer aloud")
    }
    @MainActor func testSettingsShowsBuildAndTestFlightUpdateInstructions() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--updates=testflight"]; app.launch(); openSettings(app)
        let updates = app.buttons["settings.updates"]
        for _ in 0..<4 where !updates.isHittable { app.swipeUp() }
        XCTAssertTrue(updates.waitForExistence(timeout: 5)); updates.tap()
        XCTAssertTrue(app.navigationBars["Version & updates"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.buttons["updates.check"].label.contains("TestFlight"))
        XCTAssertTrue(app.staticTexts["updates.automatic"].label.contains("Automatic Updates"))
        XCTAssertTrue(app.staticTexts["Installed version"].exists)
        XCTAssertFalse(app.switches["Automatic Updates"].exists)
        capture(app, "Version and updates — installed build and Apple-managed beta updates")
    }
    @MainActor func testCategoryBulkControlsRespectHiddenAndDisabledTools() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults", "--category-fixture"]; app.launch(); openTools(app)
        let category = app.segmentedControls["tools.categoryMode.files"]
        XCTAssertTrue(category.waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["Mixed"].exists)
        capture(app, "Tools — category controls with mixed inherited Files choices")
        searchTools(app, for: "read_file")
        XCTAssertTrue(app.staticTexts["All 3 Files tools"].waitForExistence(timeout: 5))
        app.segmentedControls["tools.categoryMode.files"].buttons["Ask"].tap()
        searchTools(app, for: "files")
        XCTAssertTrue(app.segmentedControls["tool.read_file"].buttons["Ask"].isSelected)
        XCTAssertTrue(app.segmentedControls["tool.write_file"].buttons["Ask"].isSelected)
        XCTAssertFalse(app.segmentedControls["tool.blocked_file"].isEnabled)
        XCTAssertTrue(app.segmentedControls["tool.blocked_file"].buttons["Off"].isSelected)
        capture(app, "Tools — category choice includes hidden tools and keeps disabled tools Off")
        app.buttons["tools.save"].tap(); openTools(app)
        searchTools(app, for: "read_file")
        XCTAssertTrue(app.segmentedControls["tool.read_file"].buttons["Ask"].isSelected)
        searchTools(app, for: "fetch_url")
        XCTAssertTrue(app.segmentedControls["tool.fetch_url"].buttons["Ask"].isSelected)
    }
    @MainActor func testGroupedHistoryArchivesAndRestoresUsingExistingActions() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--conversation-list-fixture"]; app.launch()
        app.buttons["chat.conversations"].tap()
        XCTAssertTrue(app.staticTexts["Today"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["Needs you"].exists); XCTAssertTrue(app.staticTexts["Working"].exists)
        XCTAssertTrue(app.staticTexts["Needs you"].isHittable)
        XCTAssertGreaterThan(app.staticTexts["Needs you"].frame.width, 35)
        XCTAssertGreaterThan(app.staticTexts["Working"].frame.width, 35)
        XCTAssertLessThan(app.staticTexts["Needs you"].frame.height, 26, "Status must remain readable on one line")
        XCTAssertLessThan(app.staticTexts["Working"].frame.height, 26)
        XCTAssertFalse(app.buttons["conversation.archive.s-build"].isEnabled)
        capture(app, "Conversations — Today groups, icon stats and visible states")
        app.swipeUp()
        let archive = app.buttons["conversation.archive.s-docs"]
        XCTAssertTrue(archive.waitForExistence(timeout: 5)); if !archive.isHittable { app.swipeUp() }
        capture(app, "Conversations — Yesterday and Earlier with archive actions")
        archive.tap(); XCTAssertTrue(app.buttons["Archive"].waitForExistence(timeout: 5))
        capture(app, "Archive — cross-device scope and restore confirmation")
        app.buttons["Archive"].tap()
        XCTAssertTrue(archive.waitForNonExistence(timeout: 5))
        app.swipeDown(); app.swipeDown()
        app.buttons["conversations.archived"].tap()
        let restore = app.buttons["conversation.restore.s-docs"]
        XCTAssertTrue(restore.waitForExistence(timeout: 10))
        capture(app, "Archived — original stats and restore action")
        restore.tap(); XCTAssertTrue(restore.waitForNonExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Nothing archived"].waitForExistence(timeout: 5))
        app.navigationBars["Archived"].buttons.firstMatch.tap()
        app.swipeUp()
        XCTAssertTrue(app.buttons["conversation.archive.s-docs"].waitForExistence(timeout: 5))
    }
    @MainActor func testCycleGraphAndToolCallsHaveDistinctDestinationsAndDetails() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--activity=cycle-detail", "--screen", "media"]; app.launch()
        let cycles = app.buttons["answer.cycles.media-demo"], tools = app.buttons["answer.tools.media-demo"]
        XCTAssertTrue(cycles.waitForExistence(timeout: 15)); XCTAssertTrue(tools.exists)
        cycles.tap(); XCTAssertTrue(app.navigationBars["Agent cycles"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Cycle 1"].exists && app.staticTexts["Cycle 2"].exists)
        XCTAssertFalse(app.textFields["activity.tools.search"].exists)
        capture(app, "Cycles — connected progression with amber approval")
        app.buttons["activity.step.media-demo:cycle-1:model"].tap()
        XCTAssertTrue(app.staticTexts["I’ll read the notes and save a short summary."].waitForExistence(timeout: 5))
        capture(app, "Cycles — selected model output and timing")
        app.buttons["Done"].tap(); tools.tap()
        XCTAssertTrue(app.navigationBars["Tool calls"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.textFields["activity.tools.search"].exists)
        XCTAssertFalse(app.staticTexts["Cycle 1"].exists)
        capture(app, "Tools — individual calls in lavender")
        app.buttons["activity.step.media-demo:tool:read-notes"].tap()
        XCTAssertTrue(app.staticTexts["Input"].waitForExistence(timeout: 5)); XCTAssertTrue(app.staticTexts["Output"].exists)
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS '[Hidden]'")).firstMatch.exists)
        XCTAssertFalse(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'fixture-private-key'")).firstMatch.exists)
        capture(app, "Tools — redacted input and public output")
        app.buttons["activity.step.media-demo:tool:read-notes"].tap()
        let search = app.textFields["activity.tools.search"]; search.tap(); search.typeText("summary")
        XCTAssertTrue(app.buttons["activity.step.media-demo:tool:write-summary"].exists)
        XCTAssertFalse(app.buttons["activity.step.media-demo:tool:read-notes"].exists)
        search.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 7) + "fetch")
        app.buttons["activity.step.media-demo:tool:fetch-timeout"].tap()
        XCTAssertTrue(app.staticTexts["The server timed out."].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Failed"].exists)
        capture(app, "Tools — failed call keeps lavender identity and red status")
    }
    @MainActor func testEmptyHistoryShowsActivityAccessWithoutZeroCounters() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--activity=empty-history", "--screen", "media"]; app.launch()
        let activity = app.buttons["answer.activity.media-demo"]
        XCTAssertTrue(activity.waitForExistence(timeout: 15))
        XCTAssertFalse(app.buttons["answer.cycles.media-demo"].exists)
        XCTAssertFalse(app.buttons["answer.tools.media-demo"].exists)
        XCTAssertFalse(app.buttons["answer.emails.media-demo"].exists)
        capture(app, "Activity — no zero or unresolved count placeholders")
        activity.tap()
        XCTAssertTrue(app.staticTexts["No recorded activity for this answer."].waitForExistence(timeout: 5))
    }
    @MainActor func testDirectToolbarExposesActionsWithSettingsRightmost() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--activity=timed-history", "--screen", "media"]; app.launch()
        let history = app.buttons["chat.conversations"], share = app.buttons["chat.share"], files = app.buttons["chat.files"], tools = app.buttons["chat.tools"], settings = app.buttons["chat.settings"]
        XCTAssertTrue(settings.waitForExistence(timeout: 15))
        for button in [history, share, files, tools, settings] { XCTAssertTrue(button.isHittable) }
        XCTAssertLessThan(history.frame.midX, share.frame.midX)
        XCTAssertLessThan(share.frame.midX, files.frame.midX); XCTAssertLessThan(files.frame.midX, tools.frame.midX)
        XCTAssertLessThan(tools.frame.midX, settings.frame.midX)
        XCTAssertGreaterThan(share.frame.minX - history.frame.maxX, 10)
        XCTAssertGreaterThan(settings.frame.minX - tools.frame.maxX, 10)
        XCTAssertFalse(app.buttons["chat.new"].exists)
        XCTAssertFalse(app.buttons["Share answer"].exists)
        XCTAssertTrue(app.buttons["answer.cycles.media-demo"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["answer.tools.media-demo"].exists)
        capture(app, "Navigation — three islands and quiet responder picker")
        files.tap(); XCTAssertTrue(app.navigationBars["Conversation files"].waitForExistence(timeout: 5)); app.buttons["Done"].tap()
        tools.tap(); XCTAssertTrue(app.navigationBars["Tools"].waitForExistence(timeout: 5)); app.buttons["tools.close"].tap()
        settings.tap(); XCTAssertTrue(app.navigationBars["Settings"].waitForExistence(timeout: 5)); app.buttons["Done"].tap()
        share.tap()
        XCTAssertTrue(app.cells["Copy"].waitForExistence(timeout: 10))
        capture(app, "Share — conversation text in native share sheet")
        app.cells["Copy"].tap()
        history.tap(); XCTAssertTrue(app.navigationBars["Conversations"].waitForExistence(timeout: 5))
        capture(app, "New conversation — accented action above history")
        app.buttons["New conversation"].tap()
        XCTAssertTrue(app.buttons["Type a message"].waitForExistence(timeout: 5))
        XCTAssertFalse(share.isEnabled)
        capture(app, "Navigation — empty conversation sharing disabled")
    }
    @MainActor func testSharedConversationIncludesBothSpeakers() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--screen", "conversation"]; app.launch()
        XCTAssertTrue(app.buttons["Copy answer"].firstMatch.waitForExistence(timeout: 30))
        let share = app.buttons["chat.share"]
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true AND hittable == true"), object: share)], timeout: 15), .completed)
        share.tap()
        let copy = app.cells["Copy"]
        XCTAssertTrue(copy.waitForExistence(timeout: 10))
        capture(app, "Share — user and assistant conversation snapshot")
        copy.tap()
        let restored = XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: share)
        XCTAssertEqual(XCTWaiter.wait(for: [restored], timeout: 10), .completed)
    }
    @MainActor func testModelStepsExpandToTimingUsageAndPublicOutput() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--activity=running", "--screen", "conversation"]; app.launch()
        let toggle = app.buttons["activity.toggle"]
        XCTAssertTrue(toggle.waitForExistence(timeout: 15)); toggle.tap()
        let row = app.buttons["activity.step.activity-child:cycle-1:model"]
        XCTAssertTrue(row.waitForExistence(timeout: 5)); row.tap()
        XCTAssertTrue(app.staticTexts["assistant-model"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["1,254 in · 32 out"].exists || app.staticTexts["1254 in · 32 out"].exists)
        XCTAssertTrue(app.staticTexts["I’ll inspect the host’s operating system and architecture."].exists)
        XCTAssertTrue(app.staticTexts["3.0 s"].exists)
        capture(app, "Activity — expanded model timing and public output")
    }
    @MainActor func testHistoricalActivityExplainsRoutingAndMediaWithTime() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--activity=timed-history", "--screen", "media"]; app.launch()
        let cycles = app.buttons["answer.cycles.media-demo"]
        XCTAssertTrue(cycles.waitForExistence(timeout: 15)); cycles.tap()
        XCTAssertTrue(app.staticTexts["Oldest first · Times on this iPhone"].waitForExistence(timeout: 5))
        capture(app, "Activity — chronological completed media steps")
        let route = app.buttons["activity.step.media-demo:route:model"]
        XCTAssertTrue(route.exists); route.tap()
        XCTAssertTrue(app.staticTexts["Routing decision"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["router-model"].exists)
        capture(app, "Activity — routing decision and recorded timings")
        route.tap()
        capture(app, "Activity — routing collapsed before opening generation")
        app.buttons["activity.step.media-demo:image:model"].tap()
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'Requested output: image'")).firstMatch.waitForExistence(timeout: 5))
        capture(app, "Activity — generation result and elapsed time")
    }
    @MainActor func testSentEmailReceiptsShowMessageRecipientsAndRecordedTime() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--email-fixture", "--screen", "media"]; app.launch()
        let sent = app.buttons["answer.emails.media-demo"], read = app.buttons["answer.read-emails.media-demo"]
        XCTAssertTrue(sent.waitForExistence(timeout: 15)); XCTAssertTrue(read.exists)
        XCTAssertEqual(sent.label, "3 sent emails. View receipts")
        XCTAssertEqual(read.label, "3 read emails. View messages")
        capture(app, "Email collections — separate directional counts")
        sent.tap()
        XCTAssertTrue(app.navigationBars["Sent emails"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Our discussion"].exists)
        XCTAssertTrue(app.staticTexts["Re: Our discussion"].exists)
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label BEGINSWITH 'Project handoff'")).firstMatch.exists)
        capture(app, "Email collections — three sent messages")
        app.buttons["email.row.0"].tap()
        XCTAssertTrue(app.navigationBars["Sent email"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["alex@example.com"].firstMatch.exists)
        XCTAssertTrue(app.staticTexts["you@example.com"].firstMatch.exists)
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'Here is a short summary'")).firstMatch.exists)
        XCTAssertFalse(app.staticTexts["Time unavailable"].exists)
        capture(app, "Email collections — individual sent message")
        app.navigationBars["Sent email"].buttons.element(boundBy: 0).tap()
        app.buttons["email.row.2"].tap()
        XCTAssertTrue(app.staticTexts["alex@example.com, sam@example.com, design-team@example.com"].waitForExistence(timeout: 5))
        capture(app, "Email collections — long subject and several recipients")
        app.buttons["Done"].tap()
        XCTAssertTrue(read.waitForExistence(timeout: 5)); read.tap()
        XCTAssertTrue(app.navigationBars["Read emails"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Project notes"].exists)
        XCTAssertTrue(app.staticTexts["Large message"].exists)
        capture(app, "Email collections — three read messages")
        app.buttons["email.row.0"].tap()
        XCTAssertTrue(app.staticTexts["Alex <alex@example.com>"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'The project notes are ready'")).firstMatch.exists)
        capture(app, "Email collections — individual read message")
        app.navigationBars["Read email"].buttons.element(boundBy: 0).tap()
        app.buttons["email.row.2"].tap()
        XCTAssertTrue(app.staticTexts["Headers only"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Only headers were read. Message exceeds the reading limit."].exists)
    }
    @MainActor func testEmailCollectionSearchOpensTheMatchingMessage() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--email-fixture", "--screen", "media"]; app.launch()
        XCTAssertTrue(app.buttons["answer.emails.media-demo"].waitForExistence(timeout: 15))
        app.buttons["answer.emails.media-demo"].tap()
        let search = app.searchFields.firstMatch
        if !search.isHittable { app.swipeDown() }
        XCTAssertTrue(search.waitForExistence(timeout: 5)); search.tap(); search.typeText("design-team")
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label BEGINSWITH 'Project handoff'")).firstMatch.waitForExistence(timeout: 5))
        XCTAssertFalse(app.staticTexts["Our discussion"].exists)
        app.buttons["email.row.0"].tap()
        XCTAssertTrue(app.navigationBars["Sent email"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["alex@example.com, sam@example.com, design-team@example.com"].exists)
        capture(app, "Email collections — searched message detail")
    }

    @MainActor func testOptionalFileActionsShowRecordedReadsAndChangesAndOpenWorkspace() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--access-fixture", "--screen", "media"]; app.launch()
        let read = app.buttons["answer.access.filesRead.media-demo"], changed = app.buttons["answer.access.filesChanged.media-demo"]
        XCTAssertTrue(read.waitForExistence(timeout: 15)); XCTAssertEqual(read.label,"2 files read. View sources")
        XCTAssertEqual(changed.label,"1 files changed. View sources")
        XCTAssertFalse(app.buttons["answer.read-emails.media-demo"].exists); XCTAssertFalse(app.buttons["answer.emails.media-demo"].exists)
        capture(app,"Sources — positive file actions")
        read.tap(); XCTAssertTrue(app.navigationBars["Files read"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["notes.md"].exists); XCTAssertTrue(app.staticTexts["plan.md"].exists)
        XCTAssertFalse(app.staticTexts["missing.md"].exists)
        capture(app,"Sources — files read collection")
        app.buttons["access.row.0"].tap()
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format:"label CONTAINS 'Review the available evidence'")).firstMatch.waitForExistence(timeout:5))
        capture(app,"Sources — read and skim excerpts")
        app.buttons["access.browse-files"].tap()
        XCTAssertTrue(app.navigationBars["Conversation files"].waitForExistence(timeout: 10))
        app.buttons["files.workspace.discussion-summary.md"].tap()
        XCTAssertTrue(app.staticTexts["Discussion summary"].waitForExistence(timeout:10)); app.buttons["media.preview.close"].tap(); app.buttons["Done"].tap()
        changed.tap(); XCTAssertTrue(app.staticTexts["discussion-summary.md"].waitForExistence(timeout:5)); app.buttons["access.row.0"].tap()
        XCTAssertTrue(app.staticTexts["Written"].waitForExistence(timeout:5)); XCTAssertTrue(app.staticTexts["Edited"].exists)
        capture(app,"Sources — write and edit receipts")
    }
    @MainActor func testWebSearchAndPageReceiptsStaySeparateAndScrollable() throws {
        let app=XCUIApplication();app.launchArguments=["--demo","--ui-test","--media-fixture","--email-fixture","--access-fixture","--screen","media"];app.launch()
        let search=app.buttons["answer.access.searches.media-demo"], pages=app.buttons["answer.access.pages.media-demo"]
        XCTAssertTrue(search.waitForExistence(timeout:15)); let strip=app.scrollViews["answer.actions.media-demo"]
        if !search.isHittable {strip.swipeLeft()}
        XCTAssertEqual(search.label,"2 web searches. View sources");XCTAssertEqual(pages.label,"2 web pages fetched. View sources")
        capture(app,"Sources — full optional strip scrolled")
        search.tap();XCTAssertTrue(app.navigationBars["Web searches"].waitForExistence(timeout:5))
        XCTAssertTrue(app.staticTexts["Swift UI accessibility"].firstMatch.exists);XCTAssertTrue(app.staticTexts["Swift file previews"].firstMatch.exists)
        capture(app,"Sources — skim and full searches")
        app.buttons["access.row.0"].tap()
        // SwiftUI Link is exposed as Button on iOS26 and Link on iOS27.
        let lead = app.descendants(matching: .any).matching(NSPredicate(format: "label == %@ AND (elementType == %d OR elementType == %d)", "Accessibility guide", XCUIElement.ElementType.button.rawValue, XCUIElement.ElementType.link.rawValue)).firstMatch
        XCTAssertTrue(lead.waitForExistence(timeout: 5))
        capture(app,"Sources — search result leads")
        app.buttons["Done"].tap();if !pages.isHittable {strip.swipeLeft()};pages.tap()
        XCTAssertTrue(app.navigationBars["Web pages fetched"].waitForExistence(timeout:5));capture(app,"Sources — fetched pages")
        app.buttons["access.row.1"].tap();XCTAssertTrue(app.staticTexts["Requested: https://example.com/previews"].waitForExistence(timeout:5))
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format:"label CONTAINS 'A preview lets people inspect'")).firstMatch.exists)
        capture(app,"Sources — fetched page excerpt and redirect")
    }
    @MainActor func testZeroMailDirectionsAndUnusedSourcesAreHiddenIndependently() throws {
        let app=XCUIApplication()
        for mode in ["mail-sent","mail-read"] {
            app.launchArguments=["--demo","--ui-test","--media-fixture","--email-fixture","--activity="+mode,"--screen","media"];app.launch()
            let positive=app.buttons[mode=="mail-sent" ? "answer.emails.media-demo" : "answer.read-emails.media-demo"]
            XCTAssertTrue(positive.waitForExistence(timeout:15))
            XCTAssertFalse(app.buttons[mode=="mail-sent" ? "answer.read-emails.media-demo" : "answer.emails.media-demo"].exists)
            for kind in ["filesRead","filesChanged","searches","pages"] {XCTAssertFalse(app.buttons["answer.access."+kind+".media-demo"].exists)}
            XCTAssertFalse(app.buttons["answer.files"].exists)
        }
        capture(app,"Sources — no zero-count actions")
    }
    @MainActor func testCompletedActionsAreCompactAndOpenAnswerActivity() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--screen", "media"]; app.launch()
        XCTAssertTrue(app.buttons["answer.cycles.media-demo"].waitForExistence(timeout: 15))
        XCTAssertFalse(app.buttons["answer.tools.media-demo"].exists)
        XCTAssertFalse(app.staticTexts["Activity complete"].exists)
        XCTAssertFalse(app.buttons["activity.toggle"].exists)
        XCTAssertFalse(app.buttons["answer.emails.media-demo"].exists)
        XCTAssertFalse(app.buttons["answer.read-emails.media-demo"].exists)
        XCTAssertFalse(app.buttons["answer.files"].exists)
        capture(app, "Files — compact completed answer actions")
        app.buttons["answer.cycles.media-demo"].tap()
        XCTAssertTrue(app.navigationBars["Model calls"].waitForExistence(timeout: 5))
        capture(app, "Files — answer activity sheet")
    }
    @MainActor func testSessionWorkspaceMarkdownAndHierarchyPreview() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--screen", "media"]; app.launch()
        XCTAssertTrue(app.buttons["Conversation files"].waitForExistence(timeout: 15)); app.buttons["Conversation files"].tap()
        let summary = app.buttons["files.workspace.discussion-summary.md"]
        XCTAssertTrue(summary.waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["Research"].exists)
        capture(app, "Files — workspace documents and attachments")
        summary.tap()
        XCTAssertTrue(app.staticTexts["Discussion summary"].waitForExistence(timeout: 10))
        capture(app, "Files — rendered Markdown preview")
        app.buttons["media.preview.close"].tap()
        app.staticTexts["Research"].tap()
        XCTAssertTrue(app.buttons["files.workspace.Research/notes.md"].waitForExistence(timeout: 5))
        capture(app, "Files — nested workspace folder")
        app.buttons["files.workspace.Research/notes.md"].tap()
        XCTAssertTrue(app.staticTexts["Research notes"].waitForExistence(timeout: 10))
        app.buttons["media.preview.close"].tap()
    }
    @MainActor func testConversationAudioToggleKeepsGeneratedVoiceVisible() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--screen", "media"]; app.launch()
        XCTAssertTrue(app.buttons["Conversation files"].waitForExistence(timeout: 15)); app.buttons["Conversation files"].tap()
        XCTAssertTrue(app.buttons["files.artifact.demo-voice"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["files.artifact.demo-playback"].exists)
        app.switches["files.voice"].coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
        XCTAssertTrue(app.buttons["files.artifact.demo-playback"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.buttons["files.artifact.demo-voice"].exists)
        capture(app, "Files — optional conversation audio")
    }
    @MainActor func testGeneratedImageAndVoiceAreInlineAndImageCanBeReused() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--screen", "media"]; app.launch()
        let image = app.buttons["media.image.demo-image"]
        XCTAssertTrue(image.waitForExistence(timeout: 15))
        XCTAssertTrue(NSPredicate(format: "value == 'Ready'").evaluate(with: image) || XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == 'Ready'"), object: image)], timeout: 10) == .completed)
        XCTAssertTrue(app.buttons["media.play.demo-voice"].exists)
        capture(app, "Media — generated image and voice in the restored AI message")
        app.buttons["media.reference.demo-image"].tap()
        XCTAssertTrue(app.buttons["Remove Quiet horizon.png"].exists || app.staticTexts["Quiet horizon.png"].exists)
        capture(app, "Media — generated image reused as a reference")
    }
    @MainActor func testRestoredImageSurvivesColdRelaunchPreviewAndTabChanges() throws {
        let app = XCUIApplication()
        app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--screen", "media"]
        for launch in 0..<2 {
            app.launch()
            let image = app.buttons["media.image.demo-image"]
            XCTAssertTrue(image.waitForExistence(timeout: 15))
            XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == 'Ready'"), object: image)], timeout: 10), .completed)
            XCTAssertFalse(app.otherElements["media.error.demo-image"].exists)
            image.tap()
            XCTAssertTrue(app.images["media.preview.image"].waitForExistence(timeout: 10))
            app.buttons["media.preview.close"].tap()
            XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == 'Ready'"), object: image)], timeout: 10), .completed)
            app.tabBars.buttons["Inbox"].tap(); app.tabBars.buttons["Assistant"].tap()
            XCTAssertTrue(image.waitForExistence(timeout: 10))
            XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == 'Ready'"), object: image)], timeout: 10), .completed)
            XCTAssertFalse(app.staticTexts["cancelled"].exists)
            capture(app, "Restored image — cold launch \(launch + 1), preview and navigation")
            app.terminate()
        }
    }
    @MainActor func testGeneratedImageOpensNativePreview() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--screen", "media"]; app.launch()
        let image = app.buttons["media.image.demo-image"]
        XCTAssertTrue(image.waitForExistence(timeout: 15))
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == 'Ready'"), object: image)], timeout: 10), .completed)
        image.tap()
        let close = app.buttons["media.preview.close"]
        XCTAssertTrue(close.waitForExistence(timeout: 5))
        XCTAssertTrue(app.images["media.preview.image"].waitForExistence(timeout: 10))
        capture(app, "Media — full screen native image preview")
        close.tap()
        XCTAssertTrue(image.waitForExistence(timeout: 5))
    }
    @MainActor func testGeneratedVoicePlaybackIsInlineAndStops() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--media-fixture", "--screen", "media"]; app.launch()
        let play = app.buttons["media.play.demo-voice"]
        XCTAssertTrue(play.waitForExistence(timeout: 15)); play.tap()
        XCTAssertTrue(app.buttons["Stop audio"].waitForExistence(timeout: 5))
        capture(app, "Media — voice playback with scrubber")
        app.buttons["Stop audio"].tap()
        XCTAssertFalse(app.buttons["Stop audio"].exists)
    }
    @MainActor func testLiveActivityExpandsAndShowsToolResults() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--activity=running", "--screen", "conversation"]; app.launch()
        let toggle = app.buttons["activity.toggle"]
        XCTAssertTrue(toggle.waitForExistence(timeout: 15))
        XCTAssertFalse(app.staticTexts["Your assistant is working…"].exists)
        capture(app, "Activity — compact live view")
        toggle.tap()
        XCTAssertTrue(app.staticTexts["read file, Done"].exists || app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'read file'")).firstMatch.exists || app.buttons.containing(NSPredicate(format: "label CONTAINS 'read file'")).firstMatch.exists)
        let result = app.buttons.containing(NSPredicate(format: "label CONTAINS 'read file'")).firstMatch
        if result.exists { result.tap() }
        XCTAssertTrue(app.staticTexts["Operating system: Linux. Architecture: arm64."].waitForExistence(timeout: 5))
        capture(app, "Activity — tool result expanded")
        toggle.tap()
        XCTAssertFalse(app.staticTexts["Operating system: Linux. Architecture: arm64."].exists)
    }
    @MainActor func testChildApprovalIsVisibleInConversationAndOffersThreeChoices() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--activity=approval", "--screen", "conversation"]; app.launch()
        XCTAssertTrue(app.buttons["activity.review"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.staticTexts["Approval needed"].exists)
        XCTAssertFalse(app.staticTexts["Your assistant is working…"].exists)
        capture(app, "Activity — approval needs you")
        app.buttons["activity.review"].tap()
        XCTAssertTrue(app.buttons["Approve"].waitForExistence(timeout: 5))
        app.swipeUp()
        XCTAssertTrue(app.buttons["Deny"].exists)
        XCTAssertTrue(app.buttons["approval.all"].exists)
        capture(app, "Approval — three choices and conversation scope")
        app.buttons["approval.all"].tap()
        XCTAssertTrue(app.buttons["answer.tools.activity-root"].waitForExistence(timeout: 15))
        XCTAssertFalse(app.buttons["activity.review"].exists)
        capture(app, "Activity — completed after approval")
    }
    @MainActor func testSessionApprovalShieldRevokesWithoutChangingToolModes() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults", "--activity=approval", "--screen", "conversation"]; app.launch()
        let shield = app.buttons["chat.approvals.revoke"]
        XCTAssertTrue(app.buttons["activity.review"].waitForExistence(timeout: 15))
        XCTAssertFalse(shield.exists)
        app.buttons["activity.review"].tap()
        XCTAssertTrue(app.buttons["Approve"].waitForExistence(timeout: 5)); app.swipeUp()
        app.buttons["approval.all"].tap()
        XCTAssertTrue(shield.waitForExistence(timeout: 15))
        XCTAssertTrue(shield.isHittable)
        capture(app, "Session approval — orange revoke shield in toolbar")
        app.buttons["chat.tools"].tap()
        XCTAssertTrue(app.buttons["tools.approvals.revoke"].waitForExistence(timeout: 8))
        capture(app, "Session approval — temporary grant remains separate from modes")
        app.buttons["tools.close"].tap()
        shield.tap()
        XCTAssertFalse(shield.exists)
        app.buttons["chat.tools"].tap()
        XCTAssertFalse(app.buttons["tools.approvals.revoke"].exists)
        capture(app, "Session approval — asks again after one tap")
    }

    @MainActor func testGuardOrbOpensScopedApprovalInsteadOfStoppingRun() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--activity=approval", "--screen", "conversation"]; app.launch()
        let guardOrb = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label == 'Review tool approval'")).firstMatch
        XCTAssertTrue(guardOrb.waitForExistence(timeout: 15))
        XCTAssertTrue(app.staticTexts["Needs you"].exists)
        capture(app, "Guard orb — orange hand awaits a decision")
        guardOrb.tap()
        XCTAssertTrue(app.buttons["Approve"].waitForExistence(timeout: 5))
        app.swipeUp()
        XCTAssertTrue(app.buttons["Deny"].exists)
        XCTAssertTrue(app.buttons["approval.all"].exists)
        capture(app, "Guard orb — opens the three approval choices")
        app.buttons["approval.all"].tap()
        XCTAssertTrue(app.buttons["answer.tools.activity-root"].waitForExistence(timeout: 15))
        XCTAssertFalse(app.staticTexts["Run stopped."].exists)
        XCTAssertFalse(guardOrb.exists)
    }

    @MainActor func testSpokenTurnAndReplyAreVisibleWithoutScrollingRestoredHistory() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--history-fixture", "--voice-fixture", "--speech-delay-fixture", "--screen", "history"]; app.launch()
        let latestCopy = app.buttons["chat.latest-copy"]
        XCTAssertTrue(latestCopy.waitForExistence(timeout: 15))
        let restored = XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: latestCopy)
        XCTAssertEqual(XCTWaiter.wait(for: [restored], timeout: 5), .completed)
        openSettings(app); app.buttons["Voice & reading"].tap()
        for identifier in ["voice.autoSend", "voice.readAloud"] {
            let toggle = app.switches[identifier]; XCTAssertTrue(toggle.waitForExistence(timeout: 5))
            toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        }
        app.navigationBars["Voice"].buttons.element(boundBy: 0).tap(); app.buttons["Done"].tap()
        let orb = app.buttons["voice.orb"]
        // Repeat the exact spoken question; a new turn identity must still move the viewport.
        for turn in 1...2 {
            XCTAssertTrue(orb.waitForExistence(timeout: 5)); orb.tap()
            let started = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == 'Stop assistant'"), object: orb)
            XCTAssertEqual(XCTWaiter.wait(for: [started], timeout: 18), .completed)
            let question = app.staticTexts["chat.latest-question"]
            XCTAssertEqual(question.label, "Help me make room for focused work this week")
            let visibleQuestion = XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: question)
            XCTAssertEqual(XCTWaiter.wait(for: [visibleQuestion], timeout: 3), .completed)
            capture(app, "Spoken turn \(turn) — visible without scrolling")
            let preparing = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label == 'Preparing speech. Tap to cancel'")).firstMatch
            XCTAssertTrue(preparing.waitForExistence(timeout: 25))
            let visibleReply = XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: latestCopy)
            XCTAssertEqual(XCTWaiter.wait(for: [visibleReply], timeout: 4), .completed)
            capture(app, "Answer \(turn) — visible during speech preparation")
            let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == 'Tap to speak'"), object: orb)
            XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 20), .completed)
            XCTAssertTrue(latestCopy.isHittable)
        }
        capture(app, "Completed speech — latest answer stays visible")
    }

    @MainActor func testKeyboardSendKeepsShortTranscriptVisibleWithoutDragging() throws {
        let app = XCUIApplication()
        app.launchArguments = ["--demo", "--ui-test"]
        // Repeat with a fresh short transcript: closing the keyboard enlarges the viewport.
        for attempt in 1...3 {
            app.launch()
            let keyboard = app.buttons["composer.keyboard"]
            XCTAssertTrue(keyboard.waitForExistence(timeout: 15))
            keyboard.tap()
            let input = app.textFields["composer.input"]
            XCTAssertTrue(input.waitForExistence(timeout: 5))
            input.typeText("Keyboard visibility check \(attempt)")
            app.buttons["Send message"].tap()
            let question = app.staticTexts["chat.latest-question"]
            XCTAssertTrue(question.waitForExistence(timeout: 5))
            let visible = XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: question)
            XCTAssertEqual(XCTWaiter.wait(for: [visible], timeout: 5), .completed)
            // Check again after the keyboard/composer animation has settled.
            sleep(1)
            XCTAssertTrue(question.isHittable, "The short transcript disappeared after keyboard dismissal")
            app.terminate()
        }
    }

    /// The jump buttons (operator 2026-11-28): shown by the person's scroll and a moment after,
    /// never by following the reply, each hidden at its end.
    @MainActor func testJumpButtonsShowBrieflyOnScrollAndHideAtTheirEnd() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--history-fixture", "--screen", "history"]; app.launch()
        let copy = app.buttons["chat.latest-copy"]
        XCTAssertTrue(copy.waitForExistence(timeout: 15))
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: copy)], timeout: 5), .completed)
        let latest = app.buttons["chat.latest"], beginning = app.buttons["chat.beginning"], transcript = app.scrollViews["chat.transcript"]
        XCTAssertFalse(latest.exists); XCTAssertFalse(beginning.exists)
        // Add enough content to move beyond the near-bottom tolerance. A short restored
        // conversation can remain within that tolerance even at its oldest message.
        app.buttons["composer.keyboard"].tap()
        app.textFields["composer.input"].typeText("A longer conversation for testing manual return to the latest reply.")
        app.buttons["Send message"].tap()
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == 'Tap to speak'"), object: app.buttons["voice.orb"])
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 30), .completed)
        // Following the reply scrolled the transcript: not the person, no buttons.
        XCTAssertFalse(latest.exists, jumpGeometry(app)); XCTAssertFalse(beginning.exists, jumpGeometry(app))
        // Timing: the buttons hide 1.4 s after a scroll ends, and one query takes 0.1-1 s on a CI
        // simulator. So every check about them comes straight after the swipe that showed them, and
        // every tap straight after a swipe, with nothing in between. Each message carries the live
        // scroll numbers (`scroll.jump.geometry`), evaluated only when the check fails.
        transcript.swipeDown()
        XCTAssertTrue(latest.exists, jumpGeometry(app))
        XCTAssertEqual(latest.label, "Go to the latest")
        // Only for a moment after scrolling.
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: latest)], timeout: 5), .completed, jumpGeometry(app))
        // Return by dragging, without the button: at the bottom only "beginning" is offered.
        var atBottom = false
        for _ in 0..<6 {
            transcript.swipeUp()
            if beginning.exists && !latest.exists { atBottom = true; break }
        }
        XCTAssertTrue(atBottom, "at the bottom, only the beginning: " + jumpGeometry(app))
        XCTAssertTrue(copy.isHittable)
        // A drag past the end (it stays at the bottom) shows the buttons again; the tap follows it.
        transcript.swipeUp()
        beginning.tap()
        let first = app.staticTexts["Earlier question 1"]
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: first)], timeout: 5), .completed, jumpGeometry(app))
        capture(app, "Jump buttons — the beginning")
        // At the top, a scroll offers only "latest": checked while shown, then the tap.
        transcript.swipeDown()
        XCTAssertFalse(beginning.exists, "at the top, no beginning: " + jumpGeometry(app))
        latest.tap()
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: copy)], timeout: 5), .completed, jumpGeometry(app))
        XCTAssertFalse(latest.exists, jumpGeometry(app))
        capture(app, "Jump buttons — latest returns to the reply")
    }

    /// The jump buttons' live scroll numbers (`--ui-test` only), for failure messages.
    @MainActor private func jumpGeometry(_ app: XCUIApplication) -> String {
        let probe = app.descendants(matching: .any)["scroll.jump.geometry"]
        guard probe.exists else { return "(no scroll.jump.geometry element)" }
        return "scroll geometry: " + ((probe.value as? String) ?? "(no value)")
    }

    @MainActor func testReadingEarlierMessagesIsPreservedUntilLatestOrNewSubmission() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--history-fixture", "--screen", "history"]; app.launch()
        let keyboard = app.buttons["composer.keyboard"]
        XCTAssertTrue(keyboard.waitForExistence(timeout: 15))
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true AND hittable == true"), object: keyboard)], timeout: 10), .completed)
        keyboard.tap()
        let input = app.textFields["composer.input"]; input.typeText("A keyboard question with earlier history")
        app.buttons["Send message"].tap()
        let question = app.staticTexts["chat.latest-question"]
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: question)], timeout: 4), .completed)
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == 'Stop assistant'"), object: app.buttons["voice.orb"])], timeout: 10), .completed)
        let transcript = app.scrollViews["chat.transcript"]
        let earlier = app.staticTexts["Earlier question 1"]
        for _ in 0..<5 { if earlier.isHittable { break }; transcript.swipeDown() }
        XCTAssertTrue(earlier.isHittable)
        let latest = app.buttons["chat.latest"]
        revealJumpButtons(transcript)
        XCTAssertTrue(latest.exists, jumpGeometry(app))
        capture(app, "Streaming — reading earlier messages")
        let before = earlier.frame.minY
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == 'Tap to speak'"), object: app.buttons["voice.orb"])
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 25), .completed)
        XCTAssertTrue(earlier.isHittable); XCTAssertEqual(earlier.frame.minY, before, accuracy: 8)
        // The jump buttons hid a moment after scrolling: a short drag brings them back, and the tap
        // follows it at once (they hide 1.4 s after the drag).
        revealJumpButtons(transcript)
        latest.tap()
        let latestCopy = app.buttons["chat.latest-copy"]
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: latestCopy)], timeout: 5), .completed)
        XCTAssertFalse(latest.exists)
        capture(app, "Latest — answer visible without a pan")
        transcript.swipeDown()
        XCTAssertTrue(latest.exists, jumpGeometry(app))
        keyboard.tap(); input.typeText("A keyboard question with earlier history"); app.buttons["Send message"].tap()
        XCTAssertFalse(latest.waitForExistence(timeout: 2))
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: question)], timeout: 4), .completed)
        capture(app, "Repeated keyboard submission — following resumes")
    }

    /// `--speech-hold-fixture`: the first transcription never answers, so the cancelling tap has no
    /// clock to beat; the second one answers after the delay fixture's 4 s.
    @MainActor func testTranscriptionOrbCancelsPendingSpeechAndReturnsToEditableReview() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--voice-fixture", "--speech-delay-fixture", "--speech-hold-fixture"]; app.launch()
        let orb = app.buttons["voice.orb"]
        XCTAssertTrue(orb.waitForExistence(timeout: 10)); orb.tap()
        let transcribing = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label == 'Transcribing. Tap to cancel'")).firstMatch
        XCTAssertTrue(transcribing.waitForExistence(timeout: 10))
        capture(app, "STT — geodesic while awaiting transcription")
        orb.tap()
        XCTAssertEqual(orb.label, "Tap to speak")
        XCTAssertFalse(app.textFields["composer.input"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["Copy answer"].exists)
        orb.tap()
        XCTAssertTrue(transcribing.waitForExistence(timeout: 10))
        let input = app.textFields["composer.input"]
        XCTAssertTrue(input.waitForExistence(timeout: 12))
        XCTAssertEqual(input.value as? String, "Help me make room for focused work this week")
        XCTAssertFalse(app.buttons["Copy answer"].exists)
        capture(app, "STT — successful result remains an editable draft")
    }

    /// `--speech-hold-fixture`: the first speech request never answers, so the orb is still preparing
    /// when the cancelling tap lands, however slow the machine (with the 4 s delay alone the reading
    /// had started before a slow runner's tap, which then opened the microphone: run 46326632345).
    /// The second request answers after the delay fixture's 4 s.
    @MainActor func testSpeechPreparationOrbCancelsWithoutStartingMicrophoneAndCanPlayAgain() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--history-fixture", "--speech-delay-fixture", "--speech-hold-fixture", "--screen", "history"]; app.launch()
        let reader = app.buttons["Read answer aloud"].firstMatch
        XCTAssertTrue(reader.waitForExistence(timeout: 15)); reader.tap()
        let preparing = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label == 'Preparing speech. Tap to cancel'")).firstMatch
        XCTAssertTrue(preparing.waitForExistence(timeout: 5))
        capture(app, "TTS — geodesic while awaiting speech")
        preparing.tap()
        XCTAssertEqual(app.buttons["voice.orb"].label, "Tap to speak")
        XCTAssertFalse(app.staticTexts["Listening"].exists)
        XCTAssertFalse(app.buttons["Stop reading"].waitForExistence(timeout: 5))
        reader.tap()
        XCTAssertTrue(preparing.waitForExistence(timeout: 5))
        let speaking = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label == 'Reading aloud. Tap to speak'")).firstMatch
        XCTAssertTrue(speaking.waitForExistence(timeout: 10))
        capture(app, "TTS — geodesic returns to voice-reactive playback")
        app.buttons["Stop reading"].firstMatch.tap()
    }

    /// Operator 2026-11-02: the reading must not stop because the iPhone goes into a pocket. The app
    /// leaves the screen mid-reading (between its two chunks, so the second one arrives while it is
    /// away): it keeps running in the background (the `audio` mode), the reading is still under way
    /// when it comes back, and it ends by itself.
    @MainActor func testAReadingGoesOnWhileTheAppIsInTheBackground() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--history-fixture", "--speech-delay-fixture", "--screen", "history"]; app.launch()
        let reader = app.buttons["Read answer aloud"].firstMatch
        XCTAssertTrue(reader.waitForExistence(timeout: 15)); reader.tap()
        let speaking = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label == 'Reading aloud. Tap to speak'")).firstMatch
        XCTAssertTrue(speaking.waitForExistence(timeout: 10))
        XCUIDevice.shared.press(.home)
        XCTAssertTrue(app.wait(for: .runningBackground, timeout: 5))
        sleep(4)                                             // the second chunk arrives while the app is away
        XCTAssertEqual(app.state, .runningBackground, "the app was suspended mid-reading")
        app.activate()
        // How it ended, measured by the voice controller (not a moment on the clock): the whole reading
        // played, both chunks (2.4 s + 2.0 s), and it reached its end rather than being stopped.
        let ended = app.descendants(matching: .any)["voice.lastReading"]
        XCTAssertTrue(ended.waitForExistence(timeout: 20), "the reading did not end by itself")
        XCTAssertEqual(ended.label, "4.4 s, completed", "the reading stopped when the app left the screen")
        XCTAssertFalse(app.buttons["Stop reading"].firstMatch.exists)
        XCTAssertFalse(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'interrupted' OR label CONTAINS 'stopped early'")).firstMatch.exists)
    }

    @MainActor func testFailedRunAndLostConnectionHaveDistinctFeedback() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--activity=failure", "--screen", "conversation"]; app.launch()
        XCTAssertTrue(app.staticTexts["Couldn’t finish"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.staticTexts["activity.failure"].exists)
        capture(app, "Activity — failure preserved")
        app.terminate(); app.launchArguments = ["--demo", "--ui-test", "--activity=offline", "--screen", "conversation"]; app.launch()
        XCTAssertTrue(app.buttons["Reconnect activity"].waitForExistence(timeout: 15))
        XCTAssertFalse(app.staticTexts["Couldn’t finish"].exists)
        capture(app, "Activity — connection lost")
    }
    @MainActor func testConversationAndNavigation() throws {
        let app = XCUIApplication()
        app.launchArguments = ["--demo", "--ui-test"]
        app.launch()
        XCTAssertTrue(app.staticTexts["What’s on your mind?"].waitForExistence(timeout: 10))
        capture(app, "Assistant")
        app.buttons["Find a little focus"].firstMatch.tap()
        app.buttons["Send message"].tap()
        XCTAssertTrue(app.buttons["Copy answer"].firstMatch.waitForExistence(timeout: 30))
        let finished = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == %@", "Tap to speak"), object: app.buttons["voice.orb"])
        XCTAssertEqual(XCTWaiter.wait(for: [finished], timeout: 30), .completed)
        XCTAssertTrue(app.buttons["voice.orb"].exists)
        XCTAssertFalse(app.buttons["answer.files"].exists)
        XCTAssertTrue(app.buttons["Settings"].isHittable)
        XCTAssertTrue(app.buttons["voice.orb"].isHittable)
        capture(app, "Conversation")
        app.tabBars.buttons["Inbox"].tap()
        XCTAssertTrue(app.staticTexts["RECENT ACTIVITY"].exists)
        capture(app, "Inbox")
        app.tabBars.buttons["Automations"].tap()
        XCTAssertTrue(app.staticTexts["Morning digest"].exists)
        capture(app, "Automations")
    }
    @MainActor func testWorkingOrbIsTheOnlyStopAndReturnsAfterCancellation() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        XCTAssertTrue(app.buttons["Find a little focus"].firstMatch.waitForExistence(timeout: 10))
        app.buttons["Find a little focus"].firstMatch.tap(); app.buttons["Send message"].tap()
        let orb = app.buttons["voice.orb"]
        let working = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == %@ AND enabled == true", "Stop assistant"), object: orb)
        XCTAssertEqual(XCTWaiter.wait(for: [working], timeout: 10), .completed)
        XCTAssertFalse(app.staticTexts["Waiting for your assistant…"].exists)
        XCTAssertFalse(app.buttons["Stop"].exists)
        XCTAssertFalse(app.staticTexts["Your assistant needs you"].exists) // Unrelated Inbox waits stay in Inbox.
        XCTAssertTrue(app.buttons["activity.toggle"].exists)
        capture(app, "Working orb — single progress indicator")
        orb.tap()
        let restored = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == %@ AND enabled == true", "Tap to speak"), object: orb)
        XCTAssertEqual(XCTWaiter.wait(for: [restored], timeout: 10), .completed)
        XCTAssertTrue(app.staticTexts["Run stopped."].exists)
        XCTAssertTrue(app.buttons["composer.keyboard"].isEnabled)
        XCTAssertFalse(app.staticTexts["Your assistant is working…"].exists)
        capture(app, "Orb restored after stop")
    }
    @MainActor func testStoppedRequestCanBeEditedAndResentWithoutChangingOriginal() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        XCTAssertTrue(app.buttons["Find a little focus"].firstMatch.waitForExistence(timeout: 10))
        app.buttons["Find a little focus"].firstMatch.tap(); app.buttons["Send message"].tap()
        let orb = app.buttons["voice.orb"]
        let working = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == %@ AND enabled == true", "Stop assistant"), object: orb)
        XCTAssertEqual(XCTWaiter.wait(for: [working], timeout: 10), .completed); orb.tap()
        let edit = app.buttons["Edit and resend"].firstMatch
        XCTAssertTrue(edit.waitForExistence(timeout: 10)); edit.tap()
        let field = app.textFields["request.edit.text"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        let original = "Help me make room for focused work this week."
        XCTAssertEqual(field.value as? String, original)
        app.buttons["Cancel"].tap()
        XCTAssertTrue(edit.waitForExistence(timeout: 5)); edit.tap()
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: original.count))
        XCTAssertFalse(app.buttons["request.edit.send"].isEnabled)
        field.typeText("Help me focus tomorrow instead.")
        capture(app, "Edit stopped request")
        app.buttons["request.edit.send"].tap()
        XCTAssertTrue(app.staticTexts["Help me focus tomorrow instead."].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts[original].exists)
        XCTAssertEqual(XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == %@", "Stop assistant"), object: orb)], timeout: 10), .completed)
        capture(app, "Resent request preserves stopped history")
        orb.tap()
    }
    @MainActor func testApprovalShowsActionAndReturnsToInbox() throws {
        let app = XCUIApplication()
        app.launchArguments = ["--demo", "--ui-test", "--screen", "inbox"]
        app.launch()
        let permission = app.buttons.containing(.staticText, identifier: "Permission to proceed").firstMatch
        XCTAssertTrue(permission.waitForExistence(timeout: 10)); permission.tap()
        XCTAssertTrue(app.buttons["Approve"].waitForExistence(timeout: 10))
        capture(app, "Approval")
        app.buttons["Deny"].tap()
        XCTAssertTrue(app.staticTexts["RECENT ACTIVITY"].waitForExistence(timeout: 10))
    }
    @MainActor func testVoiceSettingsAndWorkflowAreAvailable() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        openSettings(app)
        app.buttons["Voice & reading"].tap()
        XCTAssertTrue(app.switches["voice.readAloud"].waitForExistence(timeout: 10))
        // iOS exposes the whole labelled row as a switch; tap the actual trailing control.
        app.switches["voice.readAloud"].coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        let enabled = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == '1'"), object: app.switches["voice.readAloud"])
        XCTAssertEqual(XCTWaiter.wait(for: [enabled], timeout: 5), .completed)
        XCTAssertTrue(app.buttons["voice.choices"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["Preview voice"].exists)
        capture(app, "Voice settings")
        app.buttons["voice.choices"].tap()
        let choice = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Supertonic · M1'")).firstMatch
        XCTAssertTrue(choice.waitForExistence(timeout: 5)); choice.tap()
        XCTAssertTrue(app.buttons["Stop sample"].waitForExistence(timeout: 5))
        app.buttons["Stop sample"].tap()
        capture(app, "Voice choices")
        app.navigationBars.buttons.firstMatch.tap()
        app.buttons["1.5×"].tap()
        XCTAssertTrue(app.buttons["Stop sample"].waitForExistence(timeout: 5))
        app.buttons["Stop sample"].tap()
        let stopped = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: app.buttons["Stop sample"])
        XCTAssertEqual(XCTWaiter.wait(for: [stopped], timeout: 5), .completed)
        capture(app, "Speaking speed")
        app.buttons["voice.transcription"].tap()
        XCTAssertTrue(app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'large-v3-turbo'")).firstMatch.waitForExistence(timeout: 5))
        capture(app, "Speech recognition")
        app.navigationBars.buttons.firstMatch.tap()
        app.navigationBars.buttons.firstMatch.tap()
        app.buttons["Workflow"].tap()
        XCTAssertTrue(app.buttons["Save workflow"].waitForExistence(timeout: 10))
        capture(app, "Workflow settings")
    }
    /// The gateway's voice library (sample gateway): voices in groups with their language, the
    /// "Voices that speak…" filter, the chosen voice's description, rename and delete on one's own
    /// voices only, and Create a voice from a description and from a recording.
    @MainActor func testVoiceLibraryGroupsFilterManageAndCreate() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        openSettings(app)
        app.buttons["Voice & reading"].tap()
        XCTAssertTrue(app.buttons["voice.choices"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.buttons["voice.create"].exists, "Create a voice is reachable from Voice settings")
        app.buttons["voice.choices"].tap()
        let header = { (title: String) in app.staticTexts.matching(NSPredicate(format: "label ==[c] %@", title)).firstMatch }
        for title in ["Your voices", "Engine voices", "Shared voices"] {
            XCTAssertTrue(header(title).waitForExistence(timeout: 5), "no \(title) section:\n\(app.debugDescription)")
        }
        let row = { (title: String) in app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", title)).firstMatch }
        XCTAssertTrue(row("My narrator").exists && row("Camille").exists)
        XCTAssertTrue(row("Camille").label.contains("French"), "a voice shows its language: \(row("Camille").label)")
        capture(app, "Voice library — groups")

        // Voices that speak French: the shared French voice stays, the English ones go.
        app.buttons["voice.language"].tap()
        app.buttons["French"].firstMatch.tap()
        XCTAssertTrue(row("Camille").waitForExistence(timeout: 5))
        XCTAssertFalse(row("Supertonic · M1").exists, "the filter keeps only the voices that speak French")
        capture(app, "Voice library — French voices")
        app.buttons["voice.language"].tap()
        app.buttons["Any language"].firstMatch.tap()
        XCTAssertTrue(row("Supertonic · M1").waitForExistence(timeout: 5))

        // The chosen voice shows its description.
        row("Camille").tap()
        XCTAssertTrue(app.staticTexts["voice.choice.description"].waitForExistence(timeout: 5))
        if app.buttons["Stop sample"].waitForExistence(timeout: 3) { app.buttons["Stop sample"].tap() }

        // Shared voices are read-only: no swipe actions.
        row("Camille").swipeLeft()
        XCTAssertFalse(app.buttons["Delete"].waitForExistence(timeout: 1.5), "a shared voice offers Delete")
        XCTAssertTrue(row("Camille").exists, "still on the voice list")

        // One's own voice: rename, then delete (back at the top of the list first).
        for _ in 0..<3 where !(row("My narrator").exists && row("My narrator").isHittable) { app.swipeDown() }
        XCTAssertTrue(row("My narrator").waitForExistence(timeout: 3), app.debugDescription)
        row("My narrator").swipeLeft()
        XCTAssertTrue(app.buttons["Rename"].waitForExistence(timeout: 3)); app.buttons["Rename"].tap()
        let field = app.alerts.textFields.firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 3), app.debugDescription)
        XCTAssertEqual(field.value as? String, "My narrator", "the field starts from the current name")
        field.tap(); field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 14) + "Story voice")
        app.alerts.buttons["Save"].tap()
        XCTAssertTrue(row("Story voice").waitForExistence(timeout: 5), app.debugDescription)
        row("Story voice").swipeLeft()
        XCTAssertTrue(app.buttons["Delete"].waitForExistence(timeout: 3)); app.buttons["Delete"].tap()
        XCTAssertTrue(app.buttons["Delete voice"].waitForExistence(timeout: 3)); app.buttons["Delete voice"].tap()
        let gone = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: row("Story voice"))
        XCTAssertEqual(XCTWaiter.wait(for: [gone], timeout: 5), .completed)

        for _ in 0..<4 where !app.buttons["voice.choices.create"].isHittable { app.swipeUp() }
        // Create a voice from a description: progress, then the voice in Your voices. The assistant
        // speaks with Camille (qwen3-tts), the engine the design uses: the new voice is selected.
        app.buttons["voice.choices.create"].tap()
        let description = app.textViews["voice.create.description"].exists ? app.textViews["voice.create.description"] : app.textFields["voice.create.description"]
        XCTAssertTrue(description.waitForExistence(timeout: 5)); description.tap(); description.typeText("A calm, warm adult voice")
        app.textFields["voice.create.name"].tap(); app.textFields["voice.create.name"].typeText("Calm narrator")
        app.buttons["voice.create.submit"].tap()
        let designing = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label BEGINSWITH 'Designing the voice'"), object: app.buttons["voice.create.submit"])
        XCTAssertEqual(XCTWaiter.wait(for: [designing], timeout: 3), .completed, "no progress while the voice is made:\n\(app.debugDescription)")
        let outcome = app.staticTexts["voice.create.outcome"].firstMatch
        XCTAssertTrue(outcome.waitForExistence(timeout: 10), app.debugDescription)
        XCTAssertTrue(outcome.label.contains("Calm narrator"), outcome.label)
        XCTAssertTrue(outcome.label.contains("is now your assistant’s voice"), outcome.label)
        capture(app, "Create a voice — from a description")
        // From a recording: the language is detected unless chosen.
        app.buttons["From a recording"].tap()
        XCTAssertTrue(app.buttons["voice.create.cloneLanguage"].waitForExistence(timeout: 3))
        XCTAssertTrue(app.buttons["voice.create.cloneLanguage"].label.contains("Detect from the recording"), app.buttons["voice.create.cloneLanguage"].label)
        XCTAssertFalse(app.buttons["voice.create.submit"].isEnabled, "nothing to send before a recording")
        capture(app, "Create a voice — from a recording")
        app.navigationBars.buttons.firstMatch.tap()
        for _ in 0..<3 where !row("Calm narrator").exists { app.swipeDown() }
        XCTAssertTrue(row("Calm narrator").waitForExistence(timeout: 5), "the new voice is listed")
        XCTAssertTrue(row("Calm narrator").isSelected, "the new voice is the assistant's voice")
    }
    @MainActor func testCreateAutomationOnThePhone() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--screen", "automations"]; app.launch()
        XCTAssertTrue(app.buttons["New automation"].waitForExistence(timeout: 10)); app.buttons["New automation"].tap()
        let title = app.textFields["automation.title"]; XCTAssertTrue(title.waitForExistence(timeout: 5)); title.tap(); title.typeText("Daily briefing")
        let field = app.textFields["automation.task"].exists ? app.textFields["automation.task"] : app.textViews["automation.task"]
        XCTAssertTrue(field.waitForExistence(timeout: 10)); field.tap(); field.typeText("My phone daily briefing")
        app.staticTexts["What should it do?"].tap()
        capture(app, "New automation")
        let create = app.buttons["automation.create"]
        for _ in 0..<4 { if create.isHittable { break }; app.swipeUp() }
        XCTAssertTrue(create.isHittable); create.tap()
        XCTAssertTrue(app.staticTexts["Daily briefing"].firstMatch.waitForExistence(timeout: 20))
        capture(app, "Created automation")
    }
    @MainActor func testConversationFilesAreVisible() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        XCTAssertTrue(app.buttons["Conversation files"].waitForExistence(timeout: 10)); app.buttons["Conversation files"].tap()
        XCTAssertTrue(app.staticTexts["A little focus.txt"].waitForExistence(timeout: 10))
        capture(app, "Conversation files")
    }
    @MainActor func testKeyboardExpandsInputHidesOrbAndOutsideTapRestoresButtons() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        let input = app.textFields["composer.input"]
        let keyboard = app.buttons["composer.keyboard"]
        let orb = app.buttons["voice.orb"]
        let attachment = app.buttons["Add attachment"]
        XCTAssertTrue(orb.waitForExistence(timeout: 10))
        XCTAssertTrue(keyboard.isHittable)
        XCTAssertFalse(input.exists)
        XCTAssertLessThan(abs(keyboard.frame.midY - attachment.frame.midY), 3)
        XCTAssertLessThan(abs(keyboard.frame.midY - orb.frame.midY), 3)
        XCTAssertGreaterThan(orb.frame.midX, app.frame.width * 0.75)
        capture(app, "Floating controls")
        keyboard.tap()
        XCTAssertTrue(input.waitForExistence(timeout: 5)); input.typeText("Keep this typed draft")
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5))
        XCTAssertFalse(orb.exists)
        XCTAssertFalse(keyboard.exists)
        XCTAssertGreaterThan(input.frame.width, app.frame.width * 0.5)
        XCTAssertTrue(attachment.isHittable)
        XCTAssertTrue(app.buttons["Send message"].isHittable)
        XCTAssertFalse(app.buttons["Done"].exists)
        capture(app, "Keyboard composer")
        input.tap() // Caret and input taps keep editing active.
        XCTAssertTrue(app.keyboards.firstMatch.exists)
        app.staticTexts["What’s on your mind?"].tap()
        let dismissed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: app.keyboards.firstMatch)
        XCTAssertEqual(XCTWaiter.wait(for: [dismissed], timeout: 5), .completed)
        XCTAssertTrue(orb.isHittable)
        XCTAssertTrue(keyboard.isHittable)
        XCTAssertFalse(input.exists)
        XCTAssertEqual(keyboard.value as? String, "Draft saved")
        capture(app, "Minimized draft")
        keyboard.tap()
        XCTAssertTrue(input.waitForExistence(timeout: 5))
        XCTAssertEqual(input.value as? String, "Keep this typed draft")
        app.buttons["Send message"].tap()
        XCTAssertTrue(app.staticTexts["Keep this typed draft"].waitForExistence(timeout: 10))
        XCTAssertTrue(orb.waitForExistence(timeout: 5))
    }
    @MainActor func testOutsideTapPreservesTheAttachmentButtonAction() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        XCTAssertTrue(app.buttons["composer.keyboard"].waitForExistence(timeout: 10))
        app.buttons["composer.keyboard"].tap()
        app.textFields["composer.input"].typeText("A draft")
        app.buttons["Add attachment"].tap()
        XCTAssertTrue(app.buttons["Choose a file"].waitForExistence(timeout: 5))
        let dismissed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: app.keyboards.firstMatch)
        XCTAssertEqual(XCTWaiter.wait(for: [dismissed], timeout: 5), .completed)
    }
    @MainActor func testKeyboardSwitchCancelsLocalVoice() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--voice-fixture"]; app.launch()
        let orb = app.buttons["voice.orb"]
        XCTAssertTrue(orb.waitForExistence(timeout: 10)); orb.tap()
        XCTAssertTrue(app.staticTexts["Listening"].waitForExistence(timeout: 5))
        app.buttons["composer.keyboard"].tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5))
        XCTAssertFalse(orb.exists)
        XCTAssertFalse(app.staticTexts["Listening"].exists)
        XCTAssertFalse(app.buttons["Copy answer"].waitForExistence(timeout: 5))
    }
    @MainActor func testSuggestionSwitchCancelsLocalVoice() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--voice-fixture"]; app.launch()
        let orb = app.buttons["voice.orb"]
        XCTAssertTrue(orb.waitForExistence(timeout: 10)); orb.tap()
        XCTAssertTrue(app.staticTexts["Listening"].waitForExistence(timeout: 5))
        app.buttons["Find a little focus"].firstMatch.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5))
        XCTAssertFalse(orb.exists)
        XCTAssertEqual(app.textFields["composer.input"].value as? String, "Help me make room for focused work this week.")
        XCTAssertFalse(app.buttons["Copy answer"].waitForExistence(timeout: 5))
    }
    @MainActor func testVoiceMessagesOpenAnEditableDraftByDefaultAndPreserveTypedText() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--voice-fixture"]; app.launch()
        XCTAssertTrue(app.buttons["composer.keyboard"].waitForExistence(timeout: 10))
        openSettings(app); app.buttons["Voice & reading"].tap()
        let automatic = app.switches["voice.autoSend"]
        XCTAssertTrue(automatic.waitForExistence(timeout: 5)); XCTAssertEqual(automatic.value as? String, "0")
        capture(app, "Review voice before sending is the default")
        app.navigationBars["Voice"].buttons.element(boundBy: 0).tap(); app.buttons["Done"].tap()
        let input = app.textFields["composer.input"]
        app.buttons["composer.keyboard"].tap(); input.typeText("Keep my typed introduction")
        app.staticTexts["What’s on your mind?"].tap()
        let orb = app.buttons["voice.orb"]; XCTAssertTrue(orb.waitForExistence(timeout: 5)); orb.tap()
        let countdown = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label BEGINSWITH 'Preparing text in '")).firstMatch
        XCTAssertTrue(countdown.waitForExistence(timeout: 6))
        XCTAssertTrue(input.waitForExistence(timeout: 20))
        let expected = "Keep my typed introduction\nHelp me make room for focused work this week"
        XCTAssertEqual(input.value as? String, expected)
        XCTAssertTrue(app.keyboards.firstMatch.exists)
        XCTAssertFalse(app.buttons["Copy answer"].waitForExistence(timeout: 3))
        XCTAssertFalse(app.buttons["activity.toggle"].exists)
        input.typeText(". Please keep it short.")
        capture(app, "Voice transcription is editable before sending")
        app.buttons["Send message"].tap()
        XCTAssertTrue(app.staticTexts[expected + ". Please keep it short."].waitForExistence(timeout: 10))
        XCTAssertTrue(app.buttons["Copy answer"].firstMatch.waitForExistence(timeout: 30))
    }
    @MainActor func testTapSilenceCancelAndAutomaticVoiceSend() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--voice-fixture"]; app.launch()
        openSettings(app); app.buttons["Voice & reading"].tap()
        let automatic = app.switches["voice.autoSend"]
        XCTAssertTrue(automatic.waitForExistence(timeout: 5)); XCTAssertEqual(automatic.value as? String, "0")
        automatic.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertEqual(automatic.value as? String, "1")
        capture(app, "Automatic voice sending enabled")
        app.navigationBars["Voice"].buttons.element(boundBy: 0).tap(); app.buttons["Done"].tap()
        let orb = app.buttons["voice.orb"]
        XCTAssertTrue(orb.waitForExistence(timeout: 10))
        let input = app.textFields["composer.input"]
        app.buttons["composer.keyboard"].tap(); input.typeText("Keep my keyboard draft")
        app.staticTexts["What’s on your mind?"].tap()
        orb.tap()
        let countdown = app.buttons.matching(NSPredicate(format: "identifier == 'voice.orb' AND label BEGINSWITH 'Sending in '")).firstMatch
        XCTAssertTrue(countdown.waitForExistence(timeout: 6))
        XCTAssertTrue(app.staticTexts["Listening"].exists)
        XCTAssertFalse(app.buttons["Cancel voice message"].exists)
        XCTAssertFalse(app.buttons["Cancel"].exists)
        // Touch DOWN cancels even when it lifts after the previous silence deadline.
        orb.press(forDuration: 3.2)
        XCTAssertFalse(app.staticTexts["Listening"].exists)
        XCTAssertFalse(app.buttons["Copy answer"].waitForExistence(timeout: 4))
        orb.tap()
        XCTAssertTrue(countdown.waitForExistence(timeout: 6))
        capture(app, "Voice listening")
        XCTAssertTrue(app.staticTexts["Help me make room for focused work this week"].firstMatch.waitForExistence(timeout: 30))
        XCTAssertTrue(app.buttons["Copy answer"].firstMatch.waitForExistence(timeout: 30))
        XCTAssertTrue(orb.exists)
        // A partial answer appears before the gateway run completes; editing requires ready.
        let keyboard = app.buttons["composer.keyboard"]
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true AND hittable == true"), object: keyboard)
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 15), .completed)
        keyboard.tap()
        XCTAssertTrue(input.waitForExistence(timeout: 5))
        XCTAssertEqual(input.value as? String, "Keep my keyboard draft")
    }
    @MainActor func testEmptyAutomationHasOnePaddedCreateAction() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--empty-automations", "--screen", "automations"]; app.launch()
        XCTAssertTrue(app.staticTexts["No automations yet"].waitForExistence(timeout: 10))
        let create = app.buttons["automations.create"]
        XCTAssertEqual(app.buttons.matching(NSPredicate(format: "label == 'New automation'")).count, 1)
        XCTAssertGreaterThanOrEqual(create.frame.height, 50)
        XCTAssertGreaterThan(create.frame.minX, 20)
        XCTAssertLessThan(create.frame.maxX, app.frame.width - 20)
        capture(app, "Empty automations")
        create.tap(); XCTAssertTrue(app.textFields["automation.task"].waitForExistence(timeout: 5))
    }
    @MainActor func testDirectToolbarRemainsReachableWithALongEntityName() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        let chooser = app.buttons["Choose who answers"]
        XCTAssertTrue(chooser.waitForExistence(timeout: 10)); chooser.tap(); app.buttons["entities.new"].tap()
        let name = app.textFields["entity.name"]
        XCTAssertTrue(name.waitForExistence(timeout: 5)); name.tap(); name.typeText("My research and writing companion")
        let create = app.buttons["entity.create"]
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true AND hittable == true"), object: create)
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 10), .completed); create.tap()
        let opened = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == 'My research and writing companion'"), object: chooser)
        XCTAssertEqual(XCTWaiter.wait(for: [opened], timeout: 15), .completed)
        XCTAssertTrue(app.buttons["chat.files"].isHittable && app.buttons["chat.share"].isHittable && app.buttons["chat.settings"].isHittable && app.buttons["chat.tools"].isHittable)
        XCTAssertGreaterThanOrEqual(chooser.frame.minY, app.buttons["chat.settings"].frame.maxY)
        capture(app, "Navigation — long responder beneath three islands")
        app.buttons["chat.conversations"].tap(); app.buttons["New conversation"].tap()
        XCTAssertEqual(chooser.value as? String, "My research and writing companion")
    }
    @MainActor func testEntitiesCanBeListedSelectedAndCreated() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        let chooser = app.buttons["Choose who answers"]
        XCTAssertTrue(chooser.waitForExistence(timeout: 10)); chooser.tap()
        XCTAssertTrue(app.buttons["Talk with Castor"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.buttons["Talk with Assistant"].exists)
        capture(app, "Entities")
        app.buttons["Talk with Castor"].tap()
        XCTAssertEqual(chooser.value as? String, "Castor")
        capture(app, "Entity conversation")
        chooser.tap(); app.buttons["entities.new"].tap()
        let name = app.textFields["entity.name"]
        XCTAssertTrue(name.waitForExistence(timeout: 5)); name.tap(); name.typeText("Atlas One")
        let create = app.buttons["entity.create"]
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true AND hittable == true"), object: create)
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 10), .completed)
        capture(app, "New entity")
        create.tap()
        let opened = XCTNSPredicateExpectation(predicate: NSPredicate(format: "value == 'Atlas One'"), object: chooser)
        XCTAssertEqual(XCTWaiter.wait(for: [opened], timeout: 15), .completed)
        chooser.tap(); XCTAssertTrue(app.buttons["Talk with Atlas One"].waitForExistence(timeout: 5))
        capture(app, "Created entity")
    }
    @MainActor func testIPhoneToolDefaultsAreEditableWithoutUnlockingAndCarryToNewChats() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults"]; app.launch()
        XCTAssertTrue(app.buttons["chat.tools"].waitForExistence(timeout: 10))
        capture(app, "Always-visible tools beside responder")
        openSettings(app); app.buttons["settings.tools"].tap()
        searchTools(app, for: "read_file")
        let read = app.segmentedControls["tool.read_file"]
        XCTAssertTrue(read.waitForExistence(timeout: 5)); XCTAssertTrue(read.isEnabled)
        read.buttons["Ask"].tap()
        XCTAssertEqual(app.switches["tools.defaults"].value as? String, "0")
        capture(app, "Settings defaults for all sessions")
        app.buttons["tools.save"].tap()
        app.buttons["Done"].tap()
        startNewConversation(app)
        openTools(app)
        XCTAssertEqual(app.switches["tools.defaults"].value as? String, "1")
        searchTools(app, for: "read_file"); XCTAssertTrue(read.buttons["Ask"].isSelected)
        read.buttons["Off"].tap()
        capture(app, "Session override of Settings defaults")
        app.buttons["tools.save"].tap()
        openTools(app); searchTools(app, for: "read_file"); XCTAssertTrue(read.buttons["Off"].isSelected)
        app.buttons["tools.close"].tap()
        startNewConversation(app)
        openTools(app); searchTools(app, for: "read_file"); XCTAssertTrue(read.buttons["Ask"].isSelected)
    }
    @MainActor func testReloadRestoresAllAssistantRepliesWithoutSpeaking() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--history-fixture", "--screen", "history"]; app.launch()
        XCTAssertTrue(app.staticTexts["Restored reply 3: your conversation is here."].waitForExistence(timeout: 10))
        capture(app, "Restored latest reply above floating composer")
        app.swipeDown(); app.swipeDown()
        XCTAssertTrue(app.staticTexts["Restored reply 1: your conversation is here."].exists)
        XCTAssertTrue(app.staticTexts["Restored reply 2: your conversation is here."].exists)
        XCTAssertFalse(app.buttons["Stop reading"].exists)
        capture(app, "Restored earlier assistant replies")
        app.terminate(); app.launch()
        XCTAssertTrue(app.staticTexts["Restored reply 3: your conversation is here."].waitForExistence(timeout: 10))
        app.swipeDown(); app.swipeDown()
        XCTAssertTrue(app.staticTexts["Restored reply 1: your conversation is here."].exists)
        XCTAssertTrue(app.staticTexts["Restored reply 2: your conversation is here."].exists)
    }
    @MainActor func testAutomationToolsCanOverrideSettingsAndPersistOnTheDefinition() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults", "--screen", "automations"]; app.launch()
        XCTAssertTrue(app.buttons["New automation"].waitForExistence(timeout: 10)); app.buttons["New automation"].tap()
        let title = app.textFields["automation.title"]; XCTAssertTrue(title.waitForExistence(timeout: 5)); title.tap(); title.typeText("Read my workspace every morning")
        let task = app.textFields["automation.task"]; XCTAssertTrue(task.waitForExistence(timeout: 5)); task.tap(); task.typeText("Read my workspace every morning")
        app.staticTexts["What should it do?"].tap()
        app.swipeUp()
        app.buttons["automation.tools"].tap()
        searchTools(app, for: "read_file")
        app.segmentedControls["tool.read_file"].buttons["Ask"].tap()
        XCTAssertLessThan(app.segmentedControls["tool.read_file"].frame.maxY, app.keyboards.firstMatch.frame.minY)
        capture(app, "Automation tool override")
        app.buttons["tools.save"].tap()
        app.buttons["automation.create"].tap()
        XCTAssertTrue(app.buttons["Run now"].waitForExistence(timeout: 12))
        app.buttons["automation.tools"].tap(); searchTools(app, for: "read_file")
        XCTAssertTrue(app.segmentedControls["tool.read_file"].buttons["Ask"].isSelected)
        app.segmentedControls["tool.read_file"].buttons["Off"].tap(); app.buttons["tools.save"].tap()
        XCTAssertTrue(app.buttons["Run now"].waitForExistence(timeout: 8))
        app.buttons["automation.tools"].tap(); searchTools(app, for: "read_file")
        XCTAssertTrue(app.segmentedControls["tool.read_file"].buttons["Off"].isSelected)
        capture(app, "Persisted automation tool changes")
    }
    @MainActor func testAutomationInheritsSettingsInsteadOfCurrentSessionTools() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults"]; app.launch()
        openSettings(app); app.buttons["settings.tools"].tap(); searchTools(app, for: "read_file")
        app.segmentedControls["tool.read_file"].buttons["Ask"].tap(); app.buttons["tools.save"].tap(); app.buttons["Done"].tap()
        openTools(app); searchTools(app, for: "read_file")
        app.segmentedControls["tool.read_file"].buttons["Off"].tap(); app.buttons["tools.save"].tap()
        app.tabBars.buttons["Automations"].tap()
        app.buttons["New automation"].tap()
        let title = app.textFields["automation.title"]; XCTAssertTrue(title.waitForExistence(timeout: 5)); title.tap(); title.typeText("Read a file on schedule")
        let task = app.textFields["automation.task"]; XCTAssertTrue(task.waitForExistence(timeout: 5))
        task.tap(); task.typeText("Read a file on schedule"); app.staticTexts["What should it do?"].tap(); app.swipeUp()
        app.buttons["automation.tools"].tap(); searchTools(app, for: "read_file")
        XCTAssertEqual(app.switches["tools.defaults"].value as? String, "1")
        XCTAssertTrue(app.segmentedControls["tool.read_file"].buttons["Ask"].isSelected)
        app.buttons["tools.save"].tap(); app.buttons["automation.create"].tap()
        XCTAssertTrue(app.buttons["Run now"].waitForExistence(timeout: 12))
        app.buttons["automation.tools"].tap(); searchTools(app, for: "read_file")
        XCTAssertTrue(app.segmentedControls["tool.read_file"].buttons["Ask"].isSelected)
        capture(app, "Automation saved Settings grant independently of session override")
    }
    @MainActor func testToolsRemainVisibleAndEditableWhileAgentIsWorking() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--activity=running", "--screen", "conversation"]; app.launch()
        XCTAssertTrue(app.buttons["activity.toggle"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.buttons["chat.tools"].isEnabled); openTools(app)
        searchTools(app, for: "read_file")
        XCTAssertTrue(app.segmentedControls["tool.read_file"].isEnabled)
        app.segmentedControls["tool.read_file"].buttons["Off"].tap()
        XCTAssertTrue(app.buttons["tools.save"].isEnabled); app.buttons["tools.save"].tap()
        XCTAssertTrue(app.buttons["voice.orb"].exists)
        XCTAssertTrue(app.buttons["chat.tools"].exists)
        capture(app, "Tools remain reachable during work")
    }
    @MainActor func testToolsSaveOnlyForTheCurrentConversation() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults"]; app.launch()
        openTools(app)
        let defaults = app.switches["tools.defaults"]
        XCTAssertTrue(defaults.waitForExistence(timeout: 10)); XCTAssertEqual(defaults.value as? String, "1")
        XCTAssertTrue(app.buttons["tools.category.files"].exists)
        XCTAssertFalse(app.segmentedControls["tool.read_file"].exists)
        capture(app, "Grouped conversation tools")
        defaults.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        searchTools(app, for: "read_file")
        let read = app.segmentedControls["tool.read_file"]
        XCTAssertTrue(read.waitForExistence(timeout: 5)); read.buttons["Off"].tap()
        searchTools(app, for: "fetch_url"); app.segmentedControls["tool.fetch_url"].buttons["Auto"].tap()
        searchTools(app, for: "execute_command"); app.segmentedControls["tool.execute_command"].buttons["Ask"].tap()
        XCTAssertTrue(app.buttons["tools.save"].isHittable)
        capture(app, "Saving filtered tool choices")
        app.buttons["tools.save"].tap()
        openTools(app)
        XCTAssertEqual(defaults.value as? String, "0")
        searchTools(app, for: "read_file"); XCTAssertTrue(read.buttons["Off"].isSelected)
        searchTools(app, for: "fetch_url"); XCTAssertTrue(app.segmentedControls["tool.fetch_url"].buttons["Auto"].isSelected)
        searchTools(app, for: "execute_command"); XCTAssertTrue(app.segmentedControls["tool.execute_command"].buttons["Ask"].isSelected)
        searchTools(app, for: "read_file")
        defaults.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertTrue(read.buttons["Auto"].isSelected)
        defaults.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertTrue(read.buttons["Off"].isSelected)
        app.buttons["tools.close"].tap()
        startNewConversation(app)
        openTools(app)
        XCTAssertTrue(defaults.waitForExistence(timeout: 5)); XCTAssertEqual(defaults.value as? String, "1")
        defaults.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        searchTools(app, for: "read_file"); XCTAssertTrue(read.buttons["Auto"].isSelected)
    }
    @MainActor func testToolCategoriesExpandSearchAndRespectGatewayDisabledTools() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults"]; app.launch(); openTools(app)
        let comms = app.buttons["tools.category.comms"]
        XCTAssertTrue(comms.waitForExistence(timeout: 10)); XCTAssertEqual(comms.value as? String, "Collapsed, Available")
        comms.tap(); XCTAssertTrue(app.segmentedControls["tool.send_email"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Reaches outside"].exists)
        app.switches["tools.defaults"].coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertTrue(app.segmentedControls["tool.send_email"].isEnabled)
        capture(app, "Expanded communication tools")
        comms.tap(); XCTAssertFalse(app.segmentedControls["tool.send_email"].exists)
        searchTools(app, for: "camera")
        let camera = app.segmentedControls["tool.capture_camera"]
        XCTAssertTrue(camera.waitForExistence(timeout: 5)); XCTAssertFalse(camera.isEnabled)
        XCTAssertTrue(camera.buttons["Off"].isSelected)
        XCTAssertTrue(app.staticTexts["The gateway camera is not enabled."].exists)
        capture(app, "Gateway-disabled tool")
        searchTools(app, for: "No such tool"); XCTAssertTrue(app.staticTexts["No tools match your search."].waitForExistence(timeout: 5))
    }
    /// Scrolls the screen's list in short drags until `element` is on screen, between the navigation
    /// bar and the keyboard (or the screen's end): down the list while it is below the middle or not
    /// rendered yet (a Form renders only the rows near the screen), else up.
    /// Where the element is comes from a snapshot, never from `isHittable`: the app gives a form row a
    /// new accessibility element when it redraws the row, and a hit-point query caught by that ends
    /// the test at once ("Failed to determine hittability", upload run 46326632345, where this helper
    /// asked eleven times a call). A snapshot caught by a redraw throws, and the row is read again.
    @MainActor private func reveal(_ element: XCUIElement, in app: XCUIApplication) {
        let screen = app.frame, bars = app.navigationBars, keyboard = app.keyboards.firstMatch
        let top = bars.count > 0 ? bars.element(boundBy: bars.count - 1).frame.maxY : screen.minY   // the front screen's bar
        for _ in 0..<12 {
            var below = true
            if element.exists {
                guard let frame = try? element.snapshot().frame else { continue }
                // A keyboard on its way out may be gone before it is read: then nothing covers the list.
                let keys = keyboard.exists ? (try? keyboard.snapshot().frame) : nil
                let end = min(screen.maxY, keys.flatMap { $0.height > 0 ? $0.minY : nil } ?? screen.maxY)
                if frame.height > 0, frame.minY >= top, frame.maxY <= end { return }
                below = frame.midY > screen.midY
            }
            let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: below ? 0.7 : 0.3))
            start.press(forDuration: 0.05, thenDragTo: start.withOffset(CGVector(dx: 0, dy: below ? -160 : 160)))
        }
        XCTFail("\(element) is not on screen")
    }
    @MainActor private func searchTools(_ app: XCUIApplication, for text: String) {
        let field = app.searchFields.firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 5)); field.tap()
        if field.buttons["Clear text"].exists { field.buttons["Clear text"].tap() }
        field.typeText(text)
    }
    @MainActor func testAnswerStatisticsAreOptionalAndCanBeHiddenAgain() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        openSettings(app)
        let toggle = app.switches["settings.messageStats"]
        XCTAssertTrue(toggle.waitForExistence(timeout: 5))
        if toggle.value as? String == "1" { toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap() }
        app.buttons["Done"].tap()
        app.buttons["Find a little focus"].firstMatch.tap(); app.buttons["Send message"].tap()
        XCTAssertTrue(app.buttons["Copy answer"].firstMatch.waitForExistence(timeout: 30))
        let keyboard = app.buttons["composer.keyboard"]
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true AND hittable == true"), object: keyboard)
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 30), .completed)
        let stats = app.descendants(matching: .any).matching(identifier: "message.stats").firstMatch
        XCTAssertFalse(stats.exists)
        openSettings(app)
        toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertEqual(toggle.value as? String, "1")
        app.buttons["Done"].tap()
        XCTAssertTrue(stats.waitForExistence(timeout: 10))
        XCTAssertTrue(stats.label.contains("Input:")); XCTAssertTrue(stats.label.contains("Output:"))
        XCTAssertTrue(stats.label.contains("tool calls"))
        capture(app, "Answer statistics")
        openSettings(app); toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap(); app.buttons["Done"].tap()
        let hidden = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: stats)
        XCTAssertEqual(XCTWaiter.wait(for: [hidden], timeout: 5), .completed)
    }
    @MainActor func testGrowingAutomationBudgetValidatesAndInheritsByDefault() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--screen", "automations"]; app.launch()
        XCTAssertTrue(app.buttons["New automation"].waitForExistence(timeout: 10)); app.buttons["New automation"].tap()
        let title = app.textFields["automation.title"]; XCTAssertTrue(title.waitForExistence(timeout: 5)); title.tap(); title.typeText("My inherited history briefing")
        let task = app.textFields["automation.task"]
        XCTAssertTrue(task.waitForExistence(timeout: 10)); task.tap(); task.typeText("My inherited history briefing")
        app.staticTexts["What should it do?"].tap()
        let growing = app.switches["automation.growing"]
        let budget = app.textFields["automation.historyBudget"]
        XCTAssertFalse(budget.exists)
        growing.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertTrue(budget.waitForExistence(timeout: 5))
        XCTAssertTrue((budget.value as? String ?? "").contains("50,000"))
        let label = app.staticTexts["History token budget"]
        budget.tap(); budget.typeText("0"); label.tap()
        // Create sits at the end of the form, below the Tools section (1081): the form renders its rows
        // near the screen only, so each check first brings the control into view.
        let create = app.buttons["automation.create"]
        reveal(create, in: app); XCTAssertFalse(create.isEnabled)
        reveal(budget, in: app); budget.tap(); budget.typeText(XCUIKeyboardKey.delete.rawValue + "24000")
        reveal(label, in: app); label.tap()
        reveal(create, in: app); XCTAssertTrue(create.isEnabled)
        capture(app, "Custom history budget")
        reveal(growing, in: app); growing.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertFalse(budget.exists)
        growing.coordinate(withNormalizedOffset: CGVector(dx: 0.88, dy: 0.5)).tap()
        XCTAssertTrue(budget.waitForExistence(timeout: 5)); XCTAssertEqual(budget.value as? String, "24000")
        reveal(budget, in: app); budget.tap(); budget.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 5))
        reveal(label, in: app); label.tap()
        XCTAssertTrue((budget.value as? String ?? "").contains("50,000"))
        reveal(create, in: app); XCTAssertTrue(create.isEnabled)
        capture(app, "Inherited history budget")
        create.tap()                                         // on screen (reveal); the tap itself fails if it cannot land
        XCTAssertTrue(app.staticTexts["My inherited history briefing"].firstMatch.waitForExistence(timeout: 20))
    }
    @MainActor func testAutomationCanConfigureANonAssistantWorkflowWithMintCreateAction() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--screen", "automations"]; app.launch()
        XCTAssertTrue(app.buttons["New automation"].waitForExistence(timeout: 10)); app.buttons["New automation"].tap()
        let title = app.textFields["automation.title"]; XCTAssertTrue(title.waitForExistence(timeout: 5)); title.tap(); title.typeText("Hourly CSV report")
        let task = app.textFields["automation.task"]; task.tap(); task.typeText("Prepare the report")
        app.staticTexts["What should it do?"].tap()
        app.buttons["automation.workflow"].tap()
        XCTAssertTrue(app.buttons["CSV report"].waitForExistence(timeout: 5)); app.buttons["CSV report"].tap()
        let source = app.textFields["automation.input.source_url"]
        XCTAssertTrue(source.waitForExistence(timeout: 10))
        XCTAssertFalse(app.textFields["automation.task"].exists)
        source.tap(); source.typeText("https://example.org/report.csv")
        app.staticTexts["Source URL · Required"].tap()
        let count = app.textFields["automation.input.row_limit"]
        XCTAssertEqual(count.value as? String, "25")
        capture(app, "Automation — non-Assistant workflow inputs")
        let create = app.buttons["automation.create"]
        for _ in 0..<5 { if create.isHittable { break }; app.swipeUp() }
        XCTAssertTrue(create.isHittable); XCTAssertTrue(create.isEnabled)
        capture(app, "Automation — mint primary creation action")
        create.tap()
        XCTAssertTrue(app.staticTexts["Hourly CSV report"].firstMatch.waitForExistence(timeout: 20))
    }

    @MainActor func testOnlyTheSpeakingAnswerShowsStop() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test"]; app.launch()
        for index in 1...2 {
            let keyboard = app.buttons["composer.keyboard"]
            XCTAssertTrue(keyboard.waitForExistence(timeout: 10))
            let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true AND hittable == true"), object: keyboard)
            XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 30), .completed)
            keyboard.tap(); app.textFields["composer.input"].typeText("Answer \(index)"); app.buttons["Send message"].tap()
            let done = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true"), object: keyboard)
            XCTAssertEqual(XCTWaiter.wait(for: [done], timeout: 30), .completed)
        }
        let readers = app.buttons.matching(identifier: "Read answer aloud")
        XCTAssertEqual(readers.count, 2)
        readers.element(boundBy: 1).tap()
        XCTAssertTrue(app.buttons["Stop reading"].firstMatch.waitForExistence(timeout: 5))
        XCTAssertEqual(app.buttons.matching(identifier: "Stop reading").count, 1)
        XCTAssertEqual(app.buttons.matching(identifier: "Read answer aloud").count, 1)
        capture(app, "Isolated answer playback")
        app.buttons["Stop reading"].tap()
        XCTAssertEqual(app.buttons.matching(identifier: "Read answer aloud").count, 2)
    }
    @MainActor func testSettingsOpensGlobalToolDefaults() throws {
        let app = XCUIApplication(); app.launchArguments = ["--demo", "--ui-test", "--reset-tool-defaults"]; app.launch()
        openSettings(app)
        app.buttons["settings.tools"].tap()
        XCTAssertTrue(app.switches["tools.defaults"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Defaults for sessions and automations"].exists)
        app.buttons["tools.close"].tap()
        XCTAssertTrue(app.switches["settings.messageStats"].waitForExistence(timeout: 5))
    }
    @MainActor private func openTools(_ app: XCUIApplication) {
        XCTAssertTrue(app.buttons["chat.tools"].waitForExistence(timeout: 10)); app.buttons["chat.tools"].tap()
    }
    @MainActor private func startNewConversation(_ app: XCUIApplication) {
        let history = app.buttons["chat.conversations"]
        XCTAssertTrue(history.waitForExistence(timeout: 10)); history.tap()
        let create = app.buttons["New conversation"]
        XCTAssertTrue(create.waitForExistence(timeout: 5)); create.tap()
        XCTAssertTrue(app.buttons["composer.keyboard"].waitForExistence(timeout: 5))
    }
    /// A short drag toward the latest messages, which shows the jump buttons for a moment.
    @MainActor private func revealJumpButtons(_ transcript: XCUIElement) {
        let start = transcript.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
        start.press(forDuration: 0.05, thenDragTo: start.withOffset(CGVector(dx: 0, dy: -30)))
    }

    @MainActor private func openSettings(_ app: XCUIApplication) {
        XCTAssertTrue(app.buttons["Settings"].waitForExistence(timeout: 10)); app.buttons["Settings"].tap()
    }
    @MainActor private func capture(_ app: XCUIApplication, _ name: String) {
        Thread.sleep(forTimeInterval: 0.7) // Capture settled native navigation, not an intermediate animation frame.
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name; attachment.lifetime = .keepAlways; add(attachment)
    }
}

final class OfflineSignOutPhoneUITests: XCTestCase {
    @MainActor func testOfflineSessionKeepSurvivesRelaunchAndForgetRemovesIt() { exerciseOfflineSignOut(session: true) }
    @MainActor func testOfflineTokenKeepSurvivesRelaunchAndForgetRemovesIt() { exerciseOfflineSignOut(session: false) }
    @MainActor private func exerciseOfflineSignOut(session: Bool) {
        let app = XCUIApplication()
        app.launchArguments = ["--ui-test", "--offline-signout-fixture"] + (session ? ["--session-fixture"] : [])
        app.launch()
        signOut(app, keep: true)
        XCTAssertTrue(app.buttons["signin.kept"].firstMatch.waitForExistence(timeout: 10))
        app.terminate()
        app.launchArguments = ["--ui-test"]
        app.launch()
        let kept = app.buttons["signin.kept"].firstMatch
        XCTAssertTrue(kept.waitForExistence(timeout: 10), "Keep should survive relaunch without signing back in")
        kept.tap()
        XCTAssertTrue(app.buttons["Settings"].firstMatch.waitForExistence(timeout: 15))
        app.buttons["Settings"].firstMatch.tap()
        signOut(app, keep: false)
        XCTAssertTrue(app.buttons["Connect"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["signin.kept"].exists)
        app.terminate(); app.launch()
        XCTAssertTrue(app.buttons["Connect"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["signin.kept"].exists)
    }
    @MainActor private func signOut(_ app: XCUIApplication, keep: Bool) {
        let button = app.buttons["settings.signout"]
        XCTAssertTrue(app.navigationBars["Settings"].waitForExistence(timeout: 10))
        for _ in 0..<7 where !button.exists || !button.isHittable { app.swipeUp() }
        XCTAssertTrue(button.exists && button.isHittable)
        XCTAssertEqual(button.label, "Sign out")
        let shot = XCTAttachment(screenshot: app.screenshot()); shot.name = "Settings — Sign out"; shot.lifetime = .keepAlways; add(shot)
        button.tap()
        XCTAssertTrue(app.staticTexts["Sign out?"].waitForExistence(timeout: 5))
        let choice = app.buttons[keep ? "Keep my sign-in" : "Sign out and forget"].firstMatch
        XCTAssertTrue(choice.waitForExistence(timeout: 5))
        choice.tap()
    }
}
