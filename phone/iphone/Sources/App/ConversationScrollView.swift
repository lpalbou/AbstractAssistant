import SwiftUI

/// Follow measured transcript layout, without stealing the viewport while reading history.
struct ConversationScrollView<Content: View>: View {
    var conversationID: String
    var userTurnID: String?
    var latestID: String?
    var latestText: String?
    @ViewBuilder var content: () -> Content
    @State private var following = true
    @State private var userScrolling = false
    @State private var userDragging = false
    @State private var scrollRequest = 0
    @State private var extent = TranscriptExtent()
    /// Scrolls to the content's edges, measured: `ScrollViewReader.scrollTo` an id at the end of a
    /// lazy stack did nothing once the stack had grown below the rows it had laid out (iOS 26/27:
    /// a message sent while reading earlier ones stayed off screen, following on).
    @State private var position = ScrollPosition()

    var body: some View {
        ScrollView {
            content()
        }
        .scrollPosition($position)
        .accessibilityIdentifier("chat.transcript")
        .scrollDismissesKeyboard(.interactively)
        .defaultScrollAnchor(.bottom, for: .initialOffset)
        .defaultScrollAnchor(.top, for: .alignment)
        .onScrollPhaseChange { _, phase, context in
            if phase == .idle, userDragging {
                let geometry = context.geometry
                following = geometry.contentSize.height - geometry.visibleRect.maxY < 72
            }
            userScrolling = phase == .tracking || phase == .interacting || phase == .decelerating
            userDragging = phase == .interacting || phase == .decelerating
            if phase == .idle { requestIfFollowing() }
        }
        .onScrollGeometryChange(for: TranscriptExtent.self) { geometry in
            TranscriptExtent(height: geometry.contentSize.height.rounded(),
                viewport: geometry.containerSize.height.rounded(),
                bottomInset: geometry.contentInsets.bottom.rounded(),
                distance: max(0, geometry.contentSize.height - geometry.visibleRect.maxY))
        } action: { old, new in
            extent = new
            // Programmatic scrolling and layout changes must never opt out of following.
            if userDragging || new.distance < 72 { following = new.distance < 72 }
            if following, old.height != new.height || old.viewport != new.viewport || old.bottomInset != new.bottomInset {
                scrollRequest += 1
            }
        }
        .onChange(of: conversationID) { _, _ in resumeFollowing() }
        .onChange(of: userTurnID) { _, _ in resumeFollowing() }
        .onChange(of: latestID) { _, _ in requestIfFollowing() }
        .onChange(of: latestText) { _, _ in requestIfFollowing() }
        .onChange(of: following) { _, follow in if follow { scrollRequest += 1 } }
        .task(id: scrollRequest) {
            // Coalesce a streaming burst and let the row layout complete. Further measured
            // lazy-size changes request another correction, including image/inset changes.
            // A cooperative yield can resume before SwiftUI's next layout pass.
            // Coalesce through a display frame before asking the proxy for the bottom.
            try? await Task.sleep(for: .milliseconds(32))
            guard !Task.isCancelled, following, !userScrolling else { return }
            var transaction = Transaction(); transaction.disablesAnimations = true
            withTransaction(transaction) {
                // Keyboard dismissal can leave an offset from the smaller viewport behind.
                // Short transcripts need an explicit reset, not a skipped scroll correction.
                position.scrollTo(edge: extent.height <= extent.viewport ? .top : .bottom)
            }
        }
        // The person's scroll shows "Go to the beginning" / "Go to the latest" for a moment; this view's
        // own following never does. Both jumps are immediate, like following: an animated jump would
        // pass within the following distance and be pulled back to the bottom.
        .scrollJumpButtons(beginning: readFromBeginning, latest: resumeFollowing)
    }
    private func resumeFollowing() { userScrolling = false; userDragging = false; following = true; scrollRequest += 1 }
    private func readFromBeginning() {
        userScrolling = false; userDragging = false; following = false
        var transaction = Transaction(); transaction.disablesAnimations = true
        withTransaction(transaction) { position.scrollTo(edge: .top) }
    }
    private func requestIfFollowing() { if following { scrollRequest += 1 } }
}

private struct TranscriptExtent: Equatable {
    var height: CGFloat = 0
    var viewport: CGFloat = 0
    var bottomInset: CGFloat = 0
    var distance: CGFloat = 0
}
