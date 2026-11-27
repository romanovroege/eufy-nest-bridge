# Third-party notices

The MIT license in this repository covers original bridge code only. The source distribution does not bundle executable dependencies or node_modules. Installed dependencies retain their original terms. Review exact installed versions and transitive dependencies before distributing a binary bundle or container.

| Component | License / terms | Upstream |
|---|---|---|
| eufy-security-client 3.8.0 | MIT | https://github.com/bropat/eufy-security-client |
| go2rtc | MIT; dependencies have their own terms | https://github.com/AlexxIT/go2rtc |
| PyChromecast | MIT | https://github.com/home-assistant-libs/pychromecast |
| keyring | MIT | https://github.com/jaraco/keyring |
| FFmpeg | LGPL/GPL depending on build; libx264-enabled builds generally GPL | https://ffmpeg.org/legal.html |
| Python | Python Software Foundation license and bundled component notices | https://docs.python.org/3/license.html |
| Node.js | MIT and third-party notices | https://github.com/nodejs/node |

The earlier optional `oui.json` was derived from systemd 20-OUI.hwdb / IEEE MA-L, MA-M and MA-S registration data. It is not included in this repository because the precise snapshot and redistribution terms have not been verified. See https://github.com/systemd/systemd and https://standards.ieee.org/products-programs/regauth/.

No comprehensive transitive license or vulnerability audit has been completed. Keep upstream notices with any future redistribution of dependencies.

- Pillow: HPND license (see https://github.com/python-pillow/Pillow/blob/main/LICENSE). Installed separately by pip; not bundled in source.
