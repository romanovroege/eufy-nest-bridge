# Changelog

## 0.27.6 — Smart profiles
- Dashboard, Settings and Advanced tabs.
- Fast, Balanced and Stable presets; unchanged video quality and DLNA MP4 compatibility.

## 0.27.5 — optional warm streaming server

- Optional idle go2rtc preparation, without opening a camera or receiver playback.
- Prepared server is consumed by one session and closed afterwards.
- Normal cold-start fallback and timing diagnostics.
- Existing video encoding and receiver protocols unchanged.

## 0.27.4 — accessible dashboard layout

- Scrollable settings column, adjustable divider and collapsible account/network sections.
- Improved contrast and preserved the right-side responsive preview.

## 0.27.3 — modern dashboard and troubleshooting log

- Moved the live video player to the right side as the main focus area.
- Replaced the always-visible activity log with a dedicated troubleshooting window.
- Refreshed the UI with a lighter, more app-like dashboard style inspired by modern camera apps.
- Preserved automatic preview scaling to match the incoming video feed.
- Kept device grouping and multi-target routing from 0.27.2.

## 0.27.2 — device management and responsive preview

- Group alternate Cast/DLNA routes by local device address, with a persistent protocol dropdown.
- Mouse-wheel and scrollbar navigation in the display list.
- Aspect-ratio-aware local preview; remove decoder padding using source metadata and fit to the available viewport.
- Streaming encoder and Eufy client unchanged.

## 0.27.0 — initial public release candidate

- Preserve the Windows camera decoder, Google Cast/go2rtc and multi-screen automation from v0.27.
- DLNA MP4 and MPEG-TS playback with extended timeout and status checks.
- DPAPI credentials and persistent device selections.
- Packaging: README, MIT license, third-party notices, contribution/security policies and ignore rules.
- Packaging: optional OUI database omitted pending redistribution review; graceful fallback to prefix detection.
- Correct package metadata version to 0.27.0.

Physical playback was reported working by the project owner in the original v0.27. Packaging changes have not been tested end-to-end on Windows.
