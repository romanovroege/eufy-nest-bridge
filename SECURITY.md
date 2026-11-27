# Security policy

This is experimental software for a trusted home network. No production security guarantee is offered. Only the current release is intended for reports. Use GitHub private vulnerability reporting if enabled; otherwise contact the maintainer privately. Do not post passwords, session files, tokens, stream URLs, serial numbers, IP addresses, MAC addresses or camera images in issues. Redact logs before sharing.

Never expose the media server or go2rtc ports to the internet. Use a separate shared Eufy account and Windows user-level DPAPI; do not assume DPAPI isolates secrets from all software running under the same user. The SDK session cache may contain authentication material. Keep Windows and dependencies updated. Turn off automatic casting and close the app if unexpected behavior occurs.
