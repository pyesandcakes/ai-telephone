# SUNMI APKs

| Version | Download | Checksums and validation |
| --- | --- | --- |
| 0.4.0 (versionCode 4) | [Operator utility APK](0.4.0/AI-Telephone-SUNMI-0.4.0.apk) | [SHA256](0.4.0/SHA256SUMS) · [Validation](0.4.0/VALIDATION.txt) |
| 0.3.0 (versionCode 3) | [Installed/tested APK](0.3.0/AI-Telephone-SUNMI-0.3.0.apk) | [SHA256](0.3.0/SHA256SUMS) · [Validation](0.3.0/VALIDATION.txt) |

On GitHub, open the APK and choose **Download raw file**. Install as an update:

```sh
adb install -r AI-Telephone-SUNMI-0.4.0.apk
```

This is the tested, sideloaded development build for Android 7.1.2/API 25 and newer,
not a Play Store release. It includes multi-selection, the fullscreen printing
animation, native scanner/printer integration, and the original local sound set.
Existing encrypted pairing and app settings are retained by a matching-signature
update. Receipt content and typography are rendered by the PC backend.

The APK is signed with the existing development signing identity. Rebuilding on a
new machine with a different default debug key cannot update the installed copy.
Keep the signing identity privately; do not commit a keystore or private keys.
Build caches, environments and installed app data are excluded from Git.

Release source is the corresponding repository commit. No duplicate Android
source ZIP or old Mac/Windows installer bundle is required inside this folder.

Version 0.4.0 adds [operator-only recent history and bounded paper feed](../docs/OPERATOR-UTILITY.md).
History requires the small [PC update](../pc-updates/operator-utility/APPLY.txt); local paper feed does not.
