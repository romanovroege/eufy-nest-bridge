# Eufy Nest Bridge

**Experimental Windows bridge for Eufy doorbells, Google Nest displays and DLNA TVs — without Home Assistant.**

![Version](https://img.shields.io/badge/version-0.27.6-blue) ![Platform](https://img.shields.io/badge/platform-Windows-blue) ![License](https://img.shields.io/badge/license-MIT-green)

When someone rings your Eufy doorbell, the bridge starts a camera session and sends the live video to selected displays on your home network. One camera session can serve multiple destinations.

## Features

- Automatic doorbell events through the Eufy SDK; manual preview and casting tests.
- Google Cast via PyChromecast, with go2rtc MP4 and HLS modes.
- DLNA/UPnP MP4 and MPEG-TS destinations.
- Local P2P preference, network discovery and camera preview.
- Persistent settings and optional Windows DPAPI password storage.
- No changes to camera firmware or HomeBase settings.

## Compatibility

The project owner reported successful tests with an Eufy S330 Dual doorbell, HomeBase 1, Google Nest Hub and Philips 65OLED854/12 via DLNA MP4 and TS, including multiple displays. These are individual tests, not a general compatibility guarantee. The GitHub packaging revision has not been tested on physical devices.

## Install on Windows

1. Install Python 3 (with tkinter and the `py` launcher; 3.12/3.13 recommended), Node.js 22 LTS, and FFmpeg with libx264 on PATH (`winget install Gyan.FFmpeg`).
2. Download or clone this repository and extract it to a writable folder.
3. Run `INSTALLEREN.bat` to install Python and Node dependencies. It also attempts to fetch go2rtc from its official GitHub release and checks the published SHA-256 digest.
4. Run `START.bat`. Use a separate shared Eufy account if supported by your devices. Complete any authentication prompts.
5. Choose the doorbell and desired displays. Select go2rtc MP4 and click **Test livebeeld → CAST**. For Philips TV, enable DMR and select either the DLNA or DLNA TS entry, not both for the same TV.
6. Enable **Automatisch bij aanbellen**, save settings and test a physical ring. The desktop application must remain running.

For HLS buffering, use the stable profile. For P2P issues, try the automatic connection mode. If go2rtc installation fails, HLS remains available. Do not run two bridge instances simultaneously.

## Architecture

```text
Eufy account (authentication / push events)
                    |
Doorbell / HomeBase -- P2P --> Node.js Eufy client
                              | FFmpeg
                              +--> Windows preview
                              +--> go2rtc / HLS --> Google Cast displays
                              +--> MP4 / MPEG-TS --> DLNA televisions
```

`app.py` provides the Tk dashboard and orchestration; `bridge.cjs` connects to Eufy; `media.cjs` handles FFmpeg; `localstream.py` manages go2rtc; `dlna.py` handles UPnP; `settings.py` persists settings; `lan.py` discovers local devices.

## Privacy and limitations

Use on a trusted LAN only. Do not port-forward the media server. Stream URLs use random tokens, not HTTPS; anyone who obtains a live URL may access it while active. go2rtc API and RTSP are bound to loopback. Account authentication and push events depend on Eufy cloud; local P2P mode is not accountless or guaranteed offline. Settings, DPAPI credentials and SDK session cache are kept under `%LOCALAPPDATA%/EufyNestBridge`. Treat the session cache as sensitive. DPAPI protects against other Windows users, not all programs running as your user. Temporary video segments may be written to disk; no intentional permanent recording. This release has no doorbell audio or talkback. See [SECURITY.md](SECURITY.md).

The optional full OUI database from the previous private ZIP is excluded pending redistribution review. Manufacturer names may be unknown unless a compatible `oui.json` is supplied locally; Eufy candidate prefix checks still work. MAC matches are not proof of device identity.

## Roadmap

- Windows background service and service-safe credential handling (planned v0.28).
- Linux/Docker edition (AMD64/ARM64), web dashboard.
- Incoming audio; opt-in talkback research.
- Android TV picture-in-picture companion app and media controls.

None of these roadmap items are implemented in v0.27.

## License

Original project code: [MIT](LICENSE). Dependencies have separate licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Unofficial community project, not affiliated with Eufy, Google or Philips.

## Windows installer (packaging preview 0.27.5)

Run `INSTALL-ONE-CLICK.bat` from a writable extracted directory, or build the Inno Setup installer using the GitHub Actions workflow **Build Windows installer**. The installer downloads missing prerequisites using Windows Package Manager (internet access and possibly elevation required). It launches dependency installation visibly; `OPEN.vbs` subsequently starts the dashboard without a Python console. Optional startup runs at user sign-in only. This is not a Windows service, and the dashboard must remain running. Close existing bridge instances before updating. The installer is unsigned and has not yet been compiled or tested on Windows in this packaging revision.

## Display selection and responsive preview (0.27.5)

One physical display is grouped by its discovered local IP address. Select its preferred protocol in the dropdown and click the device row to enable or disable it. The selected route is saved locally. Scroll the device list with the mouse wheel or scrollbar. The PC preview fits the available window while preserving the incoming source aspect ratio; the existing streaming output remains unchanged at 640 × 360. Install the new Pillow dependency by rerunning INSTALL-ONE-CLICK.bat.

### Optional fast start (0.27.5)
Enable **Snelle start: go2rtc gereedhouden** in Network & streaming with go2rtc selected. This starts an idle loopback-only process, not the camera. The process is reused for one session and closed afterwards; a fresh idle process is prepared after stopping. Disable the option to use the original cold start. Compare the Performance log entries, first frame and PLAYING timings. No camera wake-up or receiver playback API changes are included.

## Smart profiles (0.27.6)
Dashboard, Settings and Advanced tabs. Fast uses prewarmed MP4; Balanced and Stable use 9/15-second HLS buffers for Cast-only targets. DLNA retains MP4 for all presets. Resolution and bitrate are unchanged. Existing settings remain until a preset is selected.
