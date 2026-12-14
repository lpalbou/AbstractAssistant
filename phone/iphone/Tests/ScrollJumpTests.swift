import XCTest
import SwiftUI
@testable import AbstractAssistantPhone

/// The jump buttons' rules (operator 2026-11-28): each hidden at its end, only the person's own
/// scrolling shows them, the web kit's words and delay.
@MainActor final class ScrollJumpTests: XCTestCase {
    /// 1000 pt of content in an 800 pt container, under a 100 pt bar and above a 150 pt composer
    /// plus the 44 pt band (bottom inset 194), in both readings of `visibleRect`: spanning the insets
    /// (UIKit's bounds: the offset runs from -100 to 394) or inside them (the visible part runs from
    /// 0 to 1000 over a 506 pt window). Each end is found in both.
    private func spanning(offset: CGFloat) -> ScrollJump.Edges {
        .init(visibleMinY: offset, visibleMaxY: offset + 800, contentHeight: 1000)
    }
    private func inside(top: CGFloat) -> ScrollJump.Edges {
        .init(visibleMinY: top, visibleMaxY: top + 506, contentHeight: 1000)
    }

    func testEachButtonIsHiddenAtItsEndWhateverTheInsets() {
        XCTAssertEqual(spanning(offset: -100), .init(top: true, bottom: false))
        XCTAssertEqual(spanning(offset: 200), .init(top: false, bottom: true), "the end reaches the bottom edge: as following reads it")
        XCTAssertEqual(spanning(offset: 100), .init(top: false, bottom: false))
        XCTAssertEqual(spanning(offset: 394), .init(top: false, bottom: true))
        XCTAssertEqual(spanning(offset: 460), .init(top: false, bottom: true), "rubber banding past the end")
        XCTAssertEqual(spanning(offset: -160), .init(top: true, bottom: false), "rubber banding past the top")
        XCTAssertEqual(inside(top: 0), .init(top: true, bottom: false))
        XCTAssertEqual(inside(top: ScrollJump.tolerance), .init(top: true, bottom: false))
        XCTAssertEqual(inside(top: ScrollJump.tolerance + 1), .init(top: false, bottom: false))
        XCTAssertEqual(inside(top: 494), .init(top: false, bottom: true))
        XCTAssertEqual(inside(top: 494 - ScrollJump.tolerance), .init(top: false, bottom: true))
        XCTAssertEqual(inside(top: 494 - ScrollJump.tolerance - 1), .init(top: false, bottom: false))
    }

    /// The one definition shared with following the bottom: 0 at and past the end.
    func testDistanceToBottomIsTheFollowLogics() {
        XCTAssertEqual(ScrollJump.distanceToBottom(contentHeight: 1000, visibleMaxY: 1000), 0)
        XCTAssertEqual(ScrollJump.distanceToBottom(contentHeight: 1000, visibleMaxY: 1194), 0)
        XCTAssertEqual(ScrollJump.distanceToBottom(contentHeight: 1000, visibleMaxY: 900), 100)
    }

    func testShortContentShowsNeitherButton() {
        XCTAssertEqual(ScrollJump.Edges(visibleMinY: -100, visibleMaxY: 700, contentHeight: 300), .init(top: true, bottom: true))
        XCTAssertEqual(ScrollJump.Edges(visibleMinY: 0, visibleMaxY: 506, contentHeight: 300), .init(top: true, bottom: true))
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
