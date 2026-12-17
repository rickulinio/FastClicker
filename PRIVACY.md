# Privacy Policy – FastClicker

*Effective: [DATE]. Program version: 4.1 and later.*

**Summary:** FastClicker does not collect, send, or sell data about you. It has no accounts, advertising, telemetry, or usage analytics.

## Data stored by the Program (only on your computer)
The file `%APPDATA%\FastClicker\settings.json` contains your settings: click speed, profiles, recorded macros (cursor positions and clicks), theme, window position, and the name of the `.exe` file selected as the target window. This file is never sent anywhere. During uninstall, the installer asks whether to delete it; you can also delete the folder manually.

The Program locally reads the cursor position, shortcut-key state, and process name of the active window (for the "target window" feature). This information does not leave your computer and is not stored beyond the settings described above.

## Network connections
The Program connects only to GitHub over HTTPS:

- at startup and approximately every 6 hours, it requests the latest release from `api.github.com`;
- when an update is required, it downloads the installer from `github.com`;
- the setup launcher may download its installer icon from `raw.githubusercontent.com`.

During these connections, GitHub can see your IP address and a `User-Agent` header identifying the client (for example, `FastClicker/<version>` or `FastClicker-Setup/<version>`), according to its own privacy policy: https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement. The Program's Author does not have access to these logs; GitHub may provide the Author only with aggregate download counts.

## Your rights
The Author does not process your personal data, so there is no data to access, correct, or delete. For matters concerning GitHub, use its privacy tools. For questions: [EMAIL ADDRESS].
