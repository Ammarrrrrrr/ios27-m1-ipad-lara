# Cyanide integration (`Cyanide-lara-v31.ipa`)

Cyanide uses lara's KRW backend on M1 iPads (`iPad13,*`) running build
`24A446`, while leaving Cyanide's existing Terminus backend path intact for
other devices.

- Cyanide bundle ID: `com.zeroxjf.ios-cyanide1` (unchanged).
- Base upstream: `kolbicz/Cyanide-terminus` at
  `b068b6151e111feb7f6e4a3a83774b51c9ce54e4`.
- Patch: `patches/Cyanide-terminus/cyanide-terminus-m1.patch`.
- Version after this build: 2.0.2 (build 2000002).
- No main-app re-sign performed; SideInstaller signs the IPA on install.

## Source layout

| File / directory | Role |
|---|---|
| `Cyanide/kexploit/lara_backend.h` | Backend interface: target check, start/shutdown, read/write, base/slide, allproc |
| `Cyanide/kexploit/lara_backend.m` | Deploys embedded HWX/profile data, calls lara KRW, exposes adapters |
| `Cyanide/kexploit/terminus_backend.m` | Routes Cyanide's KRW surface to lara when the lara target check passes |
| `Cyanide/lara_kexploit/libkrw_impl.inc` | Byte-identical copy of lara v1.0.31 `libkrw.m` with the PTOV port |
| `Cyanide/lara_kexploit/lara_libkrw_compiled.m` | Renames lara symbols to `_lara_*` and `#include`s `libkrw_impl.inc` |
| `Cyanide/lara_kexploit/offsets_profile_impl.inc`, `lara_offsets_profile_compiled.m` | Embedded-profile loader with renamed offset symbols |
| `Cyanide/lara_kexploit/lara_missing_offsets.m` | Offset globals required by lara but owned elsewhere in Cyanide |
| `Cyanide/lara_kexploit/lara_ed25519_stub.m` | Signature pass-through for the pre-verified embedded profile |
| `Cyanide/lara_kexploit/libkrw.h`, `offsets.h`, `offsets_profile.h`, `offsets_pubkey.h` | Headers from lara v1.0.31 |
| `Cyanide/lara_kexploit/*.hwx` | 12 lara HWX templates (`f2leak_tpl*`, `leak23*`) |
| `Cyanide/lara_kexploit/lara_embedded_data.h` / generated `.m` | Generated C arrays for the 12 templates + signed profile (`.m` not committed) |
| `Cyanide.xcodeproj/project.pbxproj` | Adds `-framework IOKit` for device builds; synchronized groups pick up the new files |

The symbol rename wrappers avoid collisions with Cyanide's existing Terminus
KRW functions (`krw_init` → `_lara_krw_init_internal`, `kread_buf` →
`_lara_kread_buf`, `kslide` → `_lara_kslide`, and so on). `libkrw_impl.inc`
has the same SHA-256 as the standalone lara and Filza copies
(`f060ac94d97777a093ae332b3601ed13194e11886460817215caffe5ef7550b5`).

## Target gate and routing

`lara_backend_target_supported()` returns true when:

```text
hw.machine has prefix "iPad13,"  AND  kern.osversion == "24A446"
```

This covers all `iPad13,*` M1 iPads on 24A446 (the comment in the source notes
the intended M1 iPad family; it is not limited to `iPad13,4`). Other machines
or builds continue through the existing Terminus path.

When supported, `terminus_backend.m` routes these calls through
`gLaraBackendMode`:

- `terminus_backend_start()` → `lara_backend_start()` (logs
  `[TERMINUS] M1/H13 target — using lara KRW backend`)
- `terminus_backend_read()` / `terminus_backend_write()`
- `terminus_backend_kmax64()` / `terminus_backend_kwrite64_exact()`
- `terminus_backend_kernel_base()` / `terminus_backend_kernel_slide()`
- `terminus_backend_allproc()`

`terminus_backend_shutdown()` shuts down lara and clears the mode flag.

## Embedded data and profile

`lara_backend.m` deploys the embedded data at runtime before starting KRW:

1. Writes the 12 `.hwx` templates to `Documents/` if they do not exist.
2. Writes the embedded signed profile JSON to
   `Caches/profile.json` if it does not exist.
3. Calls `lara_profile_init()` and then `_lara_krw_init_internal()`.

The embedded profile is the original signed `iPad13,4` / `24A446` profile
(`lara-device-logs/iPad13,4-24A446.signed.v4.json`, SHA-256 `9e482d93…`), and
the embedded HWX/template set is identical to Filza's. The generator reproduces
the exact 22 MB `Cyanide/lara_kexploit/lara_embedded_data.m` used in the working
build (`38f4f632…`) and is run in place because the generated `.m` is not
committed.

The signature verification is a pass-through because the profile is embedded
at build time and pre-verified (`lara_ed25519_stub.m` returns true for a
64-byte signature). The standalone lara app uses the real verification path.

## Startup log markers

Expected lines on a supported device:

```text
[LARA] Deploying embedded data...
[LARA] Initializing offsets profile...
[LARA] Starting KRW init...
(libkrw) PTOV table ready count=16 ...
(libkrw) socket page selected ...
(libkrw) SOCKET_CARRIER ACTIVE ...
[LARA] ready base=0x... slide=0x...
```

The exact addresses and timings vary per boot; the PTOV/carrier lines are the
important checks. Cyanide does not persist sandbox tokens, so the lara backend
runs whenever Cyanide needs kernel access after a relaunch.

## Build and package

From [BUILD.md](BUILD.md#3-cyanide-cyanide-terminus):

```bash
git apply patches/Cyanide-terminus/cyanide-terminus-m1.patch
python3 scripts/gen_embedded_data.py \
  --hwx-dir Cyanide/lara_kexploit \
  --profile lara-device-logs/iPad13,4-24A446.signed.v4.json \
  --out Cyanide/lara_kexploit/lara_embedded_data.m
CONFIG=Release ./scripts/build.sh
```

`scripts/build.sh` produces `build/Cyanide-2.0.2.ipa`. For the lab web root,
copy the previously accepted IPA and replace only existing entries with
`zip -0`; do not add zip entries or rebuild with `ditto` / `zip -qr`.

Current local artifact (not committed):

- `Cyanide-lara-v31.ipa` — 19,625,896 B, SHA-256
  `77fa31a8944c17a318ab2b9c362dfe29b6a1484cafd23755abd05b3c99aebf37`
- PTOV strings verified present in the rebuilt binary.
- Device test of the v1.0.31 build is still pending.
