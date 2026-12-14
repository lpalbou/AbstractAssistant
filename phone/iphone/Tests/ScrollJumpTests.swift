import XCTest
import SwiftUI
@testable import AbstractAssistantPhone

/// The jump buttons' rules (operator 2026-11-28): each hidden at its end, only the person's own
/// scrolling shows them, the web kit's words and delay.
@MainActor final class ScrollJumpTests: XCTestCase {
    /// 1000 pt of content in an 800 pt container, under a 100 pt bar (top inset) and above a 150 pt
    /// composer plus the band (bottom inset 194): the offset runs from -100 (top) to 394 (bottom).
    private func edges(offset: CGFloat) -> ScrollJump.Edges {
        .init(offsetY: offset, containerHeight: 800, contentHeight: 1000, insetTop: 100, insetBottom: 194)
    }

    func testEachButtonIsHiddenAtItsEnd() {
        XCTAssertEqual(edges(offset: -100), .init(top: true, bottom: false))
        XCTAssertEqual(edges(offset: -100 + ScrollJump.tolerance), .init(top: true, bottom: false))
        XCTAssertEqual(edges(offset: -100 + ScrollJump.tolerance + 1), .init(top: false, bottom: false))
        XCTAssertEqual(edges(offset: 0), .init(top: false, bottom: false), "offset 0 is not the top under a bar")
        XCTAssertEqual(edges(offset: 200), .init(top: false, bottom: false))
        XCTAssertEqual(edges(offset: 394), .init(top: false, bottom: true))
        XCTAssertEqual(edges(offset: 394 - ScrollJump.tolerance), .init(top: false, bottom: true))
        XCTAssertEqual(edges(offset: 394 - ScrollJump.tolerance - 1), .init(top: false, bottom: false))
        // Without the bottom inset the end would read as reached 194 pt too early: it does not.
        XCTAssertEqual(edges(offset: 200 - ScrollJump.tolerance), .init(top: false, bottom: false))
        // Rubber banding past either end still counts as at it.
        XCTAssertEqual(edges(offset: -160), .init(top: true, bottom: false))
        XCTAssertEqual(edges(offset: 460), .init(top: false, bottom: true))
    }

    func testShortContentShowsNeitherButton() {
        let short = ScrollJump.Edges(offsetY: -100, containerHeight: 800, contentHeight: 300, insetTop: 100, insetBottom: 194)
        XCTAssertEqual(short, .init(top: true, bottom: true))
    }

    func testOnlyThePersonsScrollingShowsThem() {
        XCTAssertTrue(ScrollJump.isPersonScrolling(.interacting))
        XCTAssertTrue(ScrollJump.isPersonScrolling(.decelerating))
        XCTAssertFalse(ScrollJump.isPersonScrolling(.animating), "programmatic scrolling")
        XCTAssertFalse(ScrollJump.isPersonScrolling(.tracking), "a finger resting, as a tap does")
        XCTAssertFalse(ScrollJump.isPersonScrolling(.idle))
    }

    func testWordsAndDelayMatchTheWebKit() {
        XCTAssertEqual(ScrollJump.beginningWords, "Go to the beginning")
        XCTAssertEqual(ScrollJump.latestWords, "Go to the latest")
        XCTAssertEqual(ScrollJump.hideAfter, .milliseconds(1400))
    }
}
