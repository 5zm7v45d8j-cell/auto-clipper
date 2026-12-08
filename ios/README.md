# Auto-Clipper iOS App

SwiftUI companion app for the local Auto-Clipper PC backend.

## Generate the Xcode project

Requires macOS, Xcode 15+, and XcodeGen:

```sh
brew install xcodegen
xcodegen generate
open AutoClipper.xcodeproj
```

Choose your Apple development team in Signing & Capabilities, then run on an iPhone or simulator.

## Connect to the PC

- Run `pc_backend.py` via Uvicorn on the PC bound to localhost.
- Put Tailscale Serve (HTTPS) in front of the local service.
- Enter the private Tailnet HTTPS URL and API token in app settings.
- The API token is stored in the iOS Keychain.

Do not expose the backend port publicly. The app is an MVP and currently uploads a selected
video to the PC before starting analysis. Video processing stays on the PC.
