# auto-clipper

Werkzeuge für lokale Clip-Erstellung aus **ausdrücklich freigegebenen** YouTube-Videos und Twitch-Livestreams. Twitch-Monitoring prüft über Helix, ob ein freigegebener Kanal live ist, und zeichnet den Stream auf. Clips werden lokal geschnitten; Uploads führen vorab eine Claude-Inhaltsprüfung aus.

## Rechte und Sicherheitsgrenzen

Nur Quellen verarbeiten und veröffentlichen, für die Bearbeitungs- und Upload-Rechte vorliegen. Eine Streamer-Liste oder ein öffentlicher Stream ist keine Erlaubnis. Die Allowlist ist eine bewusste Selbstbestätigung und kein juristischer Rechtebeleg. Claude kann Inhalte auf erkennbare Sicherheits-/Policy-Risiken prüfen, aber Urheberrechte nicht feststellen. YouTube-Uploads bleiben privat; TikTok wird als Inbox-Entwurf hochgeladen und muss in TikTok geprüft/fertiggestellt werden. Keine automatische öffentliche Veröffentlichung.

## Installation

- Python 3.10+
- FFmpeg im PATH
- Twitch Developer App (Client ID und Secret)
- YouTube Data API OAuth Client-Datei für Upload
- TikTok OAuth Access Token mit Content Posting `video.upload`-Berechtigung
- Anthropic API-Key für vorgeschaltete Claude-Prüfung

```bash
pip install -r requirements.txt
cp .env.example .env
```

Speichere echte Schlüssel nur lokal in `.env`; `.env` und `credentials/` werden ignoriert. Zugangsdaten nicht committen.

## Quellen-Allowlist

In `channels.txt` nur Quellen mit bestätigten Rechten eintragen:

```text
https://www.youtube.com/@your_authorized_channel|approved=true|rights_confirmed=true
twitch|your_authorized_login|rights_confirmed=true
```

YouTube-VOD-Recherche/Verarbeitung kann über die Pipeline gestartet werden. Ein API-Key ist dafür nicht erforderlich; er ist keine Upload-Autorisierung:

```bash
python clip_pipeline.py --once
python clip_pipeline.py --once --max-videos 2 --dry-run
```

Die Datei channels.txt benötigt pro YouTube-Kanal beide expliziten Flags: approved=true|rights_confirmed=true. Der Trockenlauf lädt autorisierte Videos herunter und erstellt ein Analyse-Manifest, rendert aber keine Clips.

## Twitch-Livestreams mitschneiden

```bash
python twitch_live.py --once
python twitch_live.py --poll-seconds 60 --output recordings
```

`--once` prüft einmalig und wartet bei einem Live-Treffer, bis der Stream endet. Ohne `--once` überwacht der Prozess fortlaufend und startet die Aufzeichnung eines freigegebenen Kanals, sobald er live ist. `--max-seconds 3600` begrenzt eine einzelne Aufzeichnung auf eine Stunde. Aufzeichnungen werden nicht automatisch veröffentlicht.

## Claude-Prüfung und Upload

Für beide Uploads ist ein Transkript erforderlich; das kann ein Transkript aus deinem autorisierten Clip-Prozess sein. Uploads benötigen außerdem die explizite Rechtebestätigung:

```bash
python upload_youtube.py clip.mp4 --title "Titel" --description "Beschreibung" --transcript transcript.txt --source-url "https://..." --rights-confirmed
python upload_tiktok.py clip.mp4 --title "Titel" --description "Beschreibung" --transcript transcript.txt --source-url "https://..." --rights-confirmed
```

YouTube wird privat hochgeladen. TikTok verwendet den Inbox/Draft-Weg, sofern dein TikTok-App-Zugang für `video.upload` eingerichtet ist; die Fertigstellung erfolgt in TikTok. API-Key allein genügt nicht: OAuth, Nutzerzustimmung und ggf. Plattformfreigaben sind erforderlich.

## Tests

```bash
python -m unittest discover -s tests
```

Die Integration benötigt lokale Laufzeit, Plattform-OAuth und Freigaben; diese API-/Medientests müssen in deiner Umgebung durchgeführt werden.

## Automatische Quellensuche (GTA 6 / Gaming)

Die Quellensuche findet YouTube-Metadaten zu GTA 6 und Gaming-Videos, die von YouTube als
Creative Commons gekennzeichnet sind. Sie lädt **nichts** herunter und schaltet keine Quelle
automatisch frei:

```bash
python auto_clipper.py --discover-sources
python auto_clipper.py --discover-sources --source-query "GTA 6 gameplay" --source-query "GTA VI streamer highlights" --source-results 20
```

Ergebnis: `source_candidates.json`. Jeder Treffer bleibt auf
`rights_status=review_required` und `download_allowed=false`. Vor einer Verarbeitung
müssen Uploader-Identität, Rechte an Musik/Gameplay/sonstigen Drittinhalten, Lizenzbedingungen
und kommerzielle Nutzung geprüft werden. Eine Creative-Commons-Kennzeichnung allein ist
keine Garantie, dass alle Bestandteile des Videos freigegeben sind.

Für Streamer-Kanäle ist eine ausdrückliche schriftliche Erlaubnis für Bearbeitung,
Plattformen, Monetarisierung und Laufzeit erforderlich. Twitch erlaubt Streamern,
die Clip-Erstellung und das Teilen auf externe Social-Media-Konten einzuschränken.
Öffentliche Verfügbarkeit oder ein aktiver Clip-Button ist keine allgemeine
Weiterveröffentlichungs- oder Monetarisierungslizenz. Erst nach dokumentierter Prüfung
darf eine Quelle manuell in `channels.txt` aufgenommen werden.

## iOS Creator-App mit PC-Backend (MVP)

Die iOS-App ist ein SwiftUI-Projekt unter `ios/`. Das iPhone dient als Steuerzentrale;
Videoanalyse, Whisper und Rendering laufen lokal auf dem PC. Der erste Stand unterstützt
Video-Upload, Jobstart, Jobstatus sowie die Rechtebestätigung in der Clip-Warteschlange.

### PC-Backend starten

1. Installiere Python 3.10+, FFmpeg und die Projektabhängigkeiten:

```bash
python -m pip install -r requirements.txt
```

2. Erzeuge ein starkes API-Token:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

3. Setze das Token in deiner lokalen Shell (PowerShell):

```powershell
$env:AUTO_CLIPPER_API_TOKEN="HIER_DEIN_LANGES_TOKEN"
uvicorn pc_backend:app --host 127.0.0.1 --port 8000
```

Das Backend bindet standardmäßig nur an localhost. Für den sicheren Fernzugriff
Tailscale Serve mit HTTPS vor den lokalen Port 8000 schalten und die angezeigte
private Tailnet-HTTPS-Adresse in der iOS-App eintragen. **Keine Router-Portfreigabe
und kein öffentliches Exponieren des Backend-Ports.** Das API-Token gehört nur in
die iPhone-App-Einstellungen (Keychain) und die lokale PC-Umgebung, niemals ins Git.

Videos werden unter `media/inbox/` abgelegt; Clips und Warteschlange bleiben lokal.
Der Jobstatus ist im aktuellen MVP bis zum Neustart des Backend-Prozesses im Speicher.
Die Rechtebestätigung bleibt ein separater, bewusster Schritt; eine App-Freigabe
beweist nicht selbst die Rechtslage.

### iOS-App bauen

Voraussetzungen: macOS, Xcode 15 oder neuer und XcodeGen. Im Ordner `ios/`:

```bash
brew install xcodegen
cd ios
xcodegen generate
open AutoClipper.xcodeproj
```

In Xcode ein eigenes Signing Team auswählen und die App auf einem iPhone oder Simulator
starten. Unter Einstellungen die private HTTPS-Adresse des PCs und das API-Token
hinterlegen. Für TestFlight/App-Store-Verteilung werden ein Apple Developer Account,
Signing und ein abschließender Geräte-/Datenschutztest benötigt.

### NVIDIA RTX

Die bestehende Analyse kann Whisper auf CUDA ausführen, wenn eine passende
CUDA-fähige PyTorch/CTranslate2-Umgebung eingerichtet ist. Das aktuelle Rendering
verwendet noch FFmpeg/libx264 als kompatiblen Standard. NVENC-Hardware-Encoding
und GPU-gestützte Verarbeitung sind als nächster Performance-Schritt vorgesehen;
sie werden nicht allein durch den Besitz einer RTX-Karte automatisch aktiviert.

### Backend-Tests

```bash
python -m unittest discover -s tests -p test_pc_backend.py -v
```

### RTX-Hardware-Encoding aktivieren

Wenn dein FFmpeg-Build NVENC enthält und der NVIDIA-Treiber korrekt installiert ist,
kannst du in deiner lokalen `.env` Folgendes setzen:

```dotenv
FFMPEG_VIDEO_ENCODER=h264_nvenc
NVENC_PRESET=p5
NVENC_CQ=20
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=float16
```

Whisper-CUDA nur aktivieren, wenn die installierte CUDA-/CTranslate2-Umgebung dazu passt.
Für FFmpeg muss `h264_nvenc` in `ffmpeg -encoders` erscheinen. Ohne diese Voraussetzungen
bleibt `libx264` der Standard. Die App wählt den Encoder nicht selbst; die Konfiguration
liegt sicherheitshalber auf dem PC.
