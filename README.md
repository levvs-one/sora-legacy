# Flutter engine for Windows 7 SP1, 8 and 8.1

Builds the 64-bit release engine of Flutter 3.47.6 so that it starts on Windows older than 10. The workflow takes the
official sources, applies the patches from `patches/` and links [YY-Thunks](https://github.com/Chuyu-Team/YY-Thunks)
(MIT), which stands in for the functions these systems lack.

| Patch | Why |
|---|---|
| `flutter.patch` | Marks the DLL for Windows 6.1, links YY-Thunks, draws with Skia below Windows 10 and in software when there is no graphics driver, fixes a check for missing DPI functions and an offset in the software compositor |
| `angle.patch` | Works without DXGI 1.2 and without KB2533623 |
| `skia.patch` | Finds DirectWrite without KB2533623 |
| `boringssl.patch` | Takes random bytes from `RtlGenRandom` where `ProcessPrng` is missing |

`imports.py` fails the build if the DLL still imports something Windows 7 does not have.

Flutter, ANGLE and Skia are under BSD licences, BoringSSL is under Apache 2.0. The patches follow the licence of the
project they change.
