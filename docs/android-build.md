# Building rMoney for Android

This guide covers setting up your environment and producing a signed `.apk` /
`.aab` for rMoney using Tauri v2's Android support.

---

## Prerequisites

| Tool | Version | Download |
|------|---------|----------|
| Android Studio | Meerkat (2024.3) or newer | [developer.android.com/studio](https://developer.android.com/studio) |
| Android SDK | API 24+ (Android 7.0) | via Android Studio SDK Manager |
| Android NDK | r27 or newer | via Android Studio SDK Manager |
| JDK | 17 (bundled with Android Studio) | — |
| Rust Android targets | See below | `rustup` |

### Install Rust Android targets

```powershell
rustup target add aarch64-linux-android
rustup target add armv7-linux-androideabi
rustup target add i686-linux-android
rustup target add x86_64-linux-android
```

### Set required environment variables

Add these to your system/user environment variables (or set them in each
terminal session before building):

```powershell
$env:JAVA_HOME  = "C:\Program Files\Android\Android Studio\jbr"
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
$env:NDK_HOME   = "$env:ANDROID_HOME\ndk\<version>"   # e.g. 27.2.12479018
```

---

## One-time Tauri Android project initialisation

Run this **once** from `frontends/app-full/`:

```powershell
npm run tauri android init
```

This creates `src-tauri/gen/android/` with the Gradle project. Commit the
generated files.

---

## Development (hot-reload on device / emulator)

1. Start an Android emulator from Android Studio, or connect a physical device
   with USB debugging enabled.
2. From `frontends/app-full/`:

```powershell
npm run tauri android dev
```

The app will be built, pushed to the device, and will reload on code changes.

---

## Production build

```powershell
npm run tauri android build
```

Outputs (unsigned by default):
- `src-tauri/gen/android/app/build/outputs/apk/universal/release/app-universal-release-unsigned.apk`
- `src-tauri/gen/android/app/build/outputs/bundle/universalRelease/app-universal-release.aab`

### Signing the APK / AAB

1. Generate a keystore (one-time):

```powershell
keytool -genkey -v -keystore rmoney.jks -alias rmoney -keyalg RSA -keysize 2048 -validity 10000
```

2. Sign the APK:

```powershell
$env:KEYSTORE_PATH = "path\to\rmoney.jks"
$env:KEY_ALIAS     = "rmoney"
$env:KEY_PASSWORD  = "your-password"   # store in a secret manager, not source control

jarsigner -verbose -sigalg SHA256withRSA -digestalg SHA-256 `
  -keystore $env:KEYSTORE_PATH `
  app-universal-release-unsigned.apk $env:KEY_ALIAS

# Optimise (optional but recommended for Play Store)
zipalign -v 4 app-universal-release-unsigned.apk rmoney.apk
```

3. Or, configure the keystore in `src-tauri/gen/android/app/build.gradle`
   under the `signingConfigs` block and build a signed release directly:

```powershell
npm run tauri android build -- --apk
```

---

## Backend on Android

The Python backend is **not** bundled inside the Android app. On Android,
rMoney connects to a backend running on the same local network (e.g. a NAS or
a PC running `rMoney-backend.exe`).

The user sets the backend URL in **Settings → Connection** inside the app.
This is the intended architecture for the v1.0 release — a bundled backend for
Android is planned for a future version.

---

## Troubleshooting

| Error | Fix |
|-------|-----|
| `SDK location not found` | Set `$env:ANDROID_HOME` or create `frontends/app-full/src-tauri/gen/android/local.properties` with `sdk.dir=...` |
| `NDK not found` | Set `$env:NDK_HOME` or install NDK via Android Studio's SDK Manager |
| `linker not found` | Ensure all four Rust Android targets are installed via `rustup` |
| Gradle sync fails | Open `src-tauri/gen/android/` in Android Studio and let it sync dependencies |
