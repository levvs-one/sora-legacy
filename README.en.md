<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/legacy-dark.svg">
  <img src="docs/images/legacy-light.svg" width="112" alt="Sora Legacy">
</picture>

# Sora Legacy

Sora for old systems: Windows 7, 8 and 8.1, Android 7.<br>The same look, engines and protection as regular Sora.

[Sora for current systems](https://github.com/levvs-one/sora/blob/main/README.en.md) &nbsp;&nbsp; [Docs](https://legacy.sora.it.com/en/docs/) &nbsp;&nbsp; [Русский](README.md)

<img src="docs/images/windows-7.png" width="640" alt="Sora on Windows 7 during a download through the VPN">

<img src="docs/images/android-7.png" width="640" alt="Sora on Android 7, before and after connecting">

</div>

## Install

**64-bit Windows 7 SP1, 8 and 8.1.** Download the `Sora-Legacy-Setup` file from the [releases page](https://github.com/levvs-one/sora-legacy/releases/latest) and run it.

**Android 7 and newer.** Download the `android-arm64.apk` file there, or `android-arm.apk` for a 32-bit phone, and open it on the phone.

The Windows installer has no certificate, so the system says the publisher is unknown. The [docs](https://legacy.sora.it.com/en/docs/) have the details and answers to common problems.

Sora Legacy and regular Sora are different apps. Each has its own releases and updates, and on a phone they install side by side.

## What is checked

| System | State |
| --- | --- |
| Windows 7 SP1, 64-bit | TUN, Proxy, Zapret, every engine, updating and removal work. Checked in a virtual machine |
| Windows 8 and 8.1, 64-bit | The same installer, not yet checked on the systems themselves |
| Android 7 | Connects, carries traffic and opens the extension catalog. Checked in an emulator with 1 GB of memory |
| Phones with 32-bit ARM | Support is added, not yet checked on a device |
| 32-bit Windows 7 and Android 5–6 | Not yet |

## The previous client, 0.2.4

This name used to belong to another client. It stays in the [releases](https://github.com/levvs-one/sora-legacy/releases/tag/v0.2.4) but is no longer developed and does not update itself to the new Sora Legacy. Details are in the [description of 0.2.4](docs/0.2.4.en.md).

## Help

Do you have a real Windows 7 machine or an old phone? Post the model and system version in [issues](https://github.com/levvs-one/sora-legacy/issues), it helps to check Sora on real hardware. Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## License

The code in this repository is under [GPL-3.0](LICENSE), [third-party components](THIRD-PARTY-NOTICES.md). The new version is under the [Sora terms](https://github.com/levvs-one/sora/blob/main/LICENSE).
