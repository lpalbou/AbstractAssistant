import SwiftUI
import AssistantKit

struct SettingsScreen: View {
    var onDisconnect: (Bool) -> Void
    var notice: String?
    @Environment(AssistantStore.self) private var store
    @Environment(\.dismiss) private var dismiss
    @State private var confirm = false
    @State private var tools = false
    var body: some View {
        @Bindable var preferences = store.preferences
        NavigationStack {
            List {
                Section("Assistant") {
                    NavigationLink("Voice & reading") { VoiceSettingsScreen() }
                    NavigationLink("Workflow") { WorkflowSettingsScreen() }
                    Button { tools = true } label: {
                        HStack { Text("Default tools"); Spacer(); Image(systemName: "chevron.right").font(.caption).foregroundStyle(PhoneTheme.secondary) }
                    }.disabled(!store.canEditToolPreferences).accessibilityIdentifier("settings.tools")
                }
                Section {
                    Toggle("Show answer statistics", isOn: $preferences.showMessageStats)
                        .accessibilityIdentifier("settings.messageStats")
                } footer: { Text("Show time, tokens and tool calls when available. Saved for this account on this iPhone.") }
                Section("Account") {
                    if let notice { ErrorBanner(message: notice) }
                    LabeledContent("Signed in as", value: store.connection?.user ?? "Sample account")
                    DisclosureGroup("Connection") {
                        if let gateway = store.connection?.gateway { Text(gateway.absoluteString).font(.footnote).textSelection(.enabled) }
                        else { Text("Demo · no requests leave this iPhone").font(.footnote).foregroundStyle(PhoneTheme.mint) }
                        if let date = store.lastRefresh { LabeledContent("Last checked") { Text(date, style: .relative).foregroundStyle(PhoneTheme.secondary) } }
                        Button("Refresh now") { Task { await store.refresh() } }.disabled(store.isRefreshing)
                        if let url = store.connection?.gateway.appending(path: "console") { Link("Open gateway console", destination: url) }
                    }
                }
                Section("App") {
                    LabeledContent("Version", value: InstalledPhoneApp.metadata.installedVersion).accessibilityIdentifier("settings.version")
                    NavigationLink { AppUpdatesScreen() } label: { Label("Version & updates", systemImage: "arrow.down.circle") }.accessibilityIdentifier("settings.updates")
                }
                Section("AbstractAssistant") {
                    Link("AbstractFramework", destination: URL(string: "https://abstractframework.ai")!)
                    Link("Source & community", destination: URL(string: "https://github.com/lpalbou/AbstractAssistant")!)
                    Link("Get in touch", destination: URL(string: "mailto:contact@abstractframework.ai")!)
                }
                // The same red button as on the watch, standing on its own below the last card.
                Section {
                    Button(store.isDemo ? "Leave demo" : "Sign out", role: .destructive) { confirm = true }
                        .buttonStyle(FilledCapsuleButtonStyle(fill: PhoneTheme.redButton))
                        .accessibilityIdentifier("settings.signout")
                        .listRowInsets(EdgeInsets()).listRowBackground(Color.clear)
                }
            }.scrollContentBackground(.hidden).background(PhoneTheme.ground).navigationTitle("Settings").navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
                .sheet(isPresented: $tools) { ConversationToolsScreen(scope: .settings) }
                .confirmationDialog(store.isDemo ? "Leave the demo?" : "Sign out?", isPresented: $confirm, titleVisibility: .visible) {
                    if !store.isDemo {
                        Button("Keep my sign-in") { onDisconnect(true) }.accessibilityIdentifier("signout.keep")
                    }
                    Button(store.isDemo ? "Leave demo" : "Sign out and forget", role: .destructive) { onDisconnect(false) }
                        .accessibilityIdentifier("signout.forget")
                } message: { Text("Keep your sign-in on this iPhone to reconnect later. Your gateway conversations and automations are kept.") }
        }
    }
}
