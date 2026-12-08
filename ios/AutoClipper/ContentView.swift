import SwiftUI
import PhotosUI

struct ContentView: View {
    @AppStorage("backendURL") private var backendURL = "https://pc-name.tailnet.ts.net"
    @State private var apiToken = KeychainStore.load()
    @State private var jobs: [Job] = []
    @State private var clips: [Clip] = []
    @State private var selection: PhotosPickerItem?
    @State private var title = "Creator"
    @State private var topic = "GTA 6"
    @State private var isWorking = false
    @State private var message: String?
    @State private var showingSettings = false

    private var client: APIClient? { try? APIClient(baseURL: backendURL, token: apiToken) }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    header
                    connectionCard
                    startCard
                    jobsSection
                    clipsSection
                }
                .padding(20)
            }
            .background(Color(red: 0.035, green: 0.045, blue: 0.065).ignoresSafeArea())
            .navigationBarHidden(true)
            .task { await refresh() }
            .refreshable { await refresh() }
            .onChange(of: selection) { _, item in
                guard let item else { return }
                Task { await upload(item) }
            }
            .sheet(isPresented: $showingSettings) { settingsSheet }
            .alert("Auto-Clipper", isPresented: Binding(get: { message != nil }, set: { if !$0 { message = nil } })) {
                Button("OK", role: .cancel) { message = nil }
            } message: { Text(message ?? "") }
        }
        .tint(Color(red: 0.45, green: 0.42, blue: 1.0))
    }

    private var header: some View {
        HStack(alignment: .center) {
            VStack(alignment: .leading, spacing: 5) {
                Text("AUTO").font(.system(size: 12, weight: .black, design: .rounded)).tracking(3).foregroundStyle(.purple)
                Text("CLIPPER").font(.system(size: 30, weight: .black, design: .rounded))
                Text("Creator Studio").font(.subheadline).foregroundStyle(.secondary)
            }
            Spacer()
            Button { showingSettings = true } label: {
                Image(systemName: "slider.horizontal.3").font(.title3.weight(.semibold))
                    .frame(width: 46, height: 46).background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 15))
            }
        }
        .padding(.top, 12)
    }

    private var connectionCard: some View {
        HStack(spacing: 12) {
            Image(systemName: "desktopcomputer").font(.title2).foregroundStyle(.purple)
            VStack(alignment: .leading, spacing: 3) {
                Text("PC-RECHENZENTRUM").font(.caption2.weight(.bold)).tracking(1.2).foregroundStyle(.secondary)
                Text(backendURL.isEmpty ? "Nicht verbunden" : "Backend konfiguriert").font(.headline)
            }
            Spacer()
            Circle().fill(client == nil || apiToken.isEmpty ? .orange : .green).frame(width: 9, height: 9)
        }
        .padding(16).background(.white.opacity(0.06), in: RoundedRectangle(cornerRadius: 18))
    }

    private var startCard: some View {
        VStack(alignment: .leading, spacing: 14) {
            sectionTitle("Neuen Clip-Job starten", icon: "sparkles")
            TextField("Creator / Kanalname", text: $title).textFieldStyle(.roundedBorder)
            TextField("Thema, z. B. GTA 6", text: $topic).textFieldStyle(.roundedBorder)
            PhotosPicker(selection: $selection, matching: .videos) {
                HStack {
                    Image(systemName: "video.badge.plus")
                    Text(isWorking ? "Video wird übertragen…" : "Video auswählen & analysieren")
                    Spacer()
                    Image(systemName: "arrow.up.right")
                }
                .font(.headline).foregroundStyle(.white).padding(16)
                .background(LinearGradient(colors: [.purple, Color(red: 0.28, green: 0.30, blue: 0.78)], startPoint: .leading, endPoint: .trailing), in: RoundedRectangle(cornerRadius: 15))
            }
            .disabled(isWorking || client == nil || apiToken.isEmpty)
            Text("Das iPhone sendet das Video an deinen PC. Analyse und Rendering laufen dort.")
                .font(.caption).foregroundStyle(.secondary)
        }
        .padding(18).background(.white.opacity(0.06), in: RoundedRectangle(cornerRadius: 20))
    }

    private var jobsSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            sectionTitle("Verarbeitung", icon: "waveform.path")
            if jobs.isEmpty { emptyState("Noch keine Jobs gestartet.") }
            ForEach(jobs) { job in
                HStack {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(job.title ?? "Clip-Job").font(.subheadline.weight(.semibold))
                        Text(job.created_at ?? "").font(.caption2).foregroundStyle(.secondary).lineLimit(1)
                    }
                    Spacer()
                    Text(job.status.uppercased()).font(.caption2.weight(.bold)).foregroundStyle(statusColor(job.status))
                        .padding(.horizontal, 10).padding(.vertical, 6).background(statusColor(job.status).opacity(0.13), in: Capsule())
                }
                .padding(14).background(.white.opacity(0.045), in: RoundedRectangle(cornerRadius: 14))
            }
        }
    }

    private var clipsSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            sectionTitle("Clip-Freigabe", icon: "checkmark.seal")
            if clips.isEmpty { emptyState("Fertige Clips erscheinen hier zur Prüfung.") }
            ForEach(clips) { clip in
                VStack(alignment: .leading, spacing: 9) {
                    Text(clip.title ?? clip.streamer ?? "Highlight").font(.subheadline.weight(.semibold))
                    HStack {
                        Text(String(format: "%.0f Sek.", clip.duration ?? 0)).font(.caption).foregroundStyle(.secondary)
                        Spacer()
                        Text((clip.approval_status ?? "pending").replacingOccurrences(of: "_", with: " ").uppercased())
                            .font(.caption2.weight(.bold)).foregroundStyle(.orange)
                    }
                    if clip.approval_status != "approved" {
                        Button {
                            Task {
                                do {
                                    try await client?.approve(clip, rightsConfirmed: true)
                                    await refresh()
                                } catch { message = error.localizedDescription }
                            }
                        } label: {
                            Label("Rechte bestätigen & freigeben", systemImage: "checkmark.shield")
                                .font(.caption.weight(.bold)).frame(maxWidth: .infinity).padding(11)
                                .background(.green.opacity(0.15), in: RoundedRectangle(cornerRadius: 11))
                        }
                    }
                }
                .padding(14).background(.white.opacity(0.045), in: RoundedRectangle(cornerRadius: 14))
            }
        }
    }

    private var settingsSheet: some View {
        NavigationStack {
            Form {
                Section("PC-Verbindung") {
                    TextField("Backend-URL (z. B. Tailscale-IP)", text: $backendURL)
                        .textInputAutocapitalization(.never).keyboardType(.URL).autocorrectionDisabled()
                    SecureField("API-Token", text: $apiToken)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                    Button("Verbindung speichern") {
                        KeychainStore.save(apiToken)
                        showingSettings = false
                        Task { await refresh() }
                    }
                }
                Section {
                    Text("Nutze eine private Tailscale-Adresse oder ein anderes VPN. Das Backend niemals offen ins öffentliche Internet stellen.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Einstellungen")
            .toolbar { ToolbarItem(placement: .topBarTrailing) { Button("Schließen") { showingSettings = false } } }
        }
        .preferredColorScheme(.dark)
    }

    private func sectionTitle(_ title: String, icon: String) -> some View {
        Label(title, systemImage: icon).font(.headline)
    }

    private func emptyState(_ text: String) -> some View {
        Text(text).font(.caption).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading).padding(14)
            .background(.white.opacity(0.035), in: RoundedRectangle(cornerRadius: 13))
    }

    private func statusColor(_ status: String) -> Color {
        switch status { case "completed": return .green; case "failed": return .red; case "processing": return .purple; default: return .orange }
    }

    @MainActor private func refresh() async {
        guard let client else { return }
        do {
            async let newJobs = client.jobs()
            async let newClips = client.clips()
            jobs = try await newJobs
            clips = try await newClips
        } catch { message = error.localizedDescription }
    }

    @MainActor private func upload(_ item: PhotosPickerItem) async {
        guard let client else { message = "Bitte zuerst PC-Backend und Token einrichten."; return }
        isWorking = true
        defer { isWorking = false; selection = nil }
        do {
            guard let pickedVideo = try await item.loadTransferable(type: PickedVideo.self) else {
                throw APIError.server("Video konnte nicht gelesen werden.")
            }
            defer { try? FileManager.default.removeItem(at: pickedVideo.url) }
            try await client.uploadAndStart(videoURL: pickedVideo.url, title: title, topic: topic)
            await refresh()
            message = "Video übertragen. Der PC hat den Clip-Job gestartet."
        } catch { message = error.localizedDescription }
    }
}
