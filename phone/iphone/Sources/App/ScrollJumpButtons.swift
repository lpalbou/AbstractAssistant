import SwiftUI

/// The jump buttons of a scroll view (operator 2026-11-28; the web kit's `ChatThread` has the same):
/// two round buttons at the bottom trailing edge, "Go to the beginning" then "Go to the latest",
/// shown while the person scrolls and `hideAfter` after, kept while pointed at, each hidden when the
/// view is already at that end. Only the person's own scrolling shows them: programmatic scrolling
/// (following the bottom, `scrollTo`) never does. With VoiceOver on they stay available (its
/// scrolling is not a drag), still hidden at their end.
///
/// The kit's narrow-thread layout (a thread under 480 px, which every iPhone is): the two buttons
/// side by side in a band at the bottom edge, just above the composer, the screen's ground behind
/// them while they show, so they never sit over a message's words or controls. The scroll view keeps
/// the band's height free after its content, so its last row always scrolls clear of the band.
enum ScrollJump {
    static let beginningWords = "Go to the beginning"
    static let latestWords = "Go to the latest"
    /// How long the buttons stay after the person stops scrolling (the web's `CHAT_JUMP_HIDE_MS`).
    static let hideAfter: Duration = .milliseconds(1400)
    /// Points from an end that still count as at it (rounding, rubber banding).
    static let tolerance: CGFloat = 8
    /// One button's tap area, and the band's height.
    static let tapSize: CGFloat = 44
    /// Room kept after the content, so its last row (and its controls) scrolls clear of the band.
    static let band: CGFloat = tapSize

    /// Whether the view is at its top and at its bottom, from the scroll offset and the container's
    /// size with the insets added explicitly: right whatever `visibleRect` is relative to the insets.
    /// At the top the offset is `-insetTop`; at the bottom it is `contentHeight + insetBottom -
    /// containerHeight`.
    struct Edges: Equatable {
        var top = true
        var bottom = true
        init(top: Bool = true, bottom: Bool = true) { self.top = top; self.bottom = bottom }
        init(offsetY: CGFloat, containerHeight: CGFloat, contentHeight: CGFloat, insetTop: CGFloat, insetBottom: CGFloat) {
            top = offsetY + insetTop <= ScrollJump.tolerance
            bottom = contentHeight + insetBottom - offsetY - containerHeight <= ScrollJump.tolerance
        }
        init(_ geometry: ScrollGeometry) {
            self.init(offsetY: geometry.contentOffset.y, containerHeight: geometry.containerSize.height,
                      contentHeight: geometry.contentSize.height,
                      insetTop: geometry.contentInsets.top, insetBottom: geometry.contentInsets.bottom)
        }
    }

    /// The person's own scrolling: a drag and its deceleration. Not `.tracking` (a finger resting on
    /// the content, as a tap does) and not `.animating` (programmatic scrolling).
    static func isPersonScrolling(_ phase: ScrollPhase) -> Bool { phase == .interacting || phase == .decelerating }
}

extension View {
    /// The jump buttons on this `ScrollView`, which jump with its own scroll position (animated unless
    /// Reduce Motion is on). For a plain scroll view that does not otherwise set its position.
    func scrollJumpButtons() -> some View { modifier(OwnScrollJumpPosition()) }

    /// The jump buttons on this `ScrollView`, whose owner decides what each jump does (a view that
    /// already manages its position, such as one following the bottom).
    func scrollJumpButtons(beginning: @escaping () -> Void, latest: @escaping () -> Void) -> some View {
        modifier(ScrollJumpButtons(beginning: beginning, latest: latest))
    }
}

private struct OwnScrollJumpPosition: ViewModifier {
    @State private var position = ScrollPosition()
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    func body(content: Content) -> some View {
        content.scrollPosition($position)
            .scrollJumpButtons(beginning: { jump(to: .top) }, latest: { jump(to: .bottom) })
    }
    private func jump(to edge: Edge) { withAnimation(reduceMotion ? nil : .smooth) { position.scrollTo(edge: edge) } }
}

private struct ScrollJumpButtons: ViewModifier {
    let beginning: () -> Void
    let latest: () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.accessibilityVoiceOverEnabled) private var voiceOver
    @State private var edges = ScrollJump.Edges()
    @State private var scrolling = false
    @State private var shown = false
    @State private var pointedAt = false
    /// Bumped when the buttons may hide later: restarts the hide timer.
    @State private var hideRequest = 0

    func body(content: Content) -> some View {
        content
            .contentMargins(.bottom, ScrollJump.band, for: .scrollContent)
            .onScrollGeometryChange(for: ScrollJump.Edges.self, of: { ScrollJump.Edges($0) }) { _, new in edges = new }
            .onScrollPhaseChange { _, phase in
                scrolling = ScrollJump.isPersonScrolling(phase)
                if scrolling { shown = true }
                hideRequest += 1
            }
            .task(id: hideRequest) {
                guard shown, !scrolling else { return }
                do { try await Task.sleep(for: ScrollJump.hideAfter) } catch { return }
                if !pointedAt { shown = false }
            }
            .overlay(alignment: .bottom) { buttons }
    }

    private var buttons: some View {
        let visible = shown || voiceOver
        let offered = visible && !(edges.top && edges.bottom)
        return HStack(spacing: 2) {
            Spacer(minLength: 0)
            if visible, !edges.top { button("arrow.up", ScrollJump.beginningWords, id: "chat.beginning", action: beginning) }
            if visible, !edges.bottom { button("arrow.down", ScrollJump.latestWords, id: "chat.latest", action: latest) }
        }
        .padding(.trailing, 4)
        .frame(maxWidth: .infinity, minHeight: ScrollJump.band, maxHeight: ScrollJump.band)
        // The band: the screen's ground behind the buttons while they show (what scrolls under it is
        // hidden, never covered by a button); nothing at all, not even for touches, while they don't.
        .background { if offered { PhoneTheme.ground } }
        .onHover { inside in pointedAt = inside; if !inside { hideRequest += 1 } }
        .animation(reduceMotion ? nil : .easeOut(duration: 0.18), value: visible)
        .animation(reduceMotion ? nil : .easeOut(duration: 0.18), value: edges)
    }

    private func button(_ symbol: String, _ words: String, id: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.footnote.weight(.semibold)).foregroundStyle(PhoneTheme.ink)
                .frame(width: 34, height: 34)
                .background(PhoneTheme.surface, in: Circle())
                .overlay(Circle().strokeBorder(PhoneTheme.stroke))
                .shadow(color: .black.opacity(0.25), radius: 4, y: 2)
                .frame(width: ScrollJump.tapSize, height: ScrollJump.tapSize)
                .contentShape(Circle())
        }
        .buttonStyle(.plain).transition(.opacity)
        .accessibilityLabel(words).accessibilityIdentifier(id)
    }
}
