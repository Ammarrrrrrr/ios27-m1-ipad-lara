# Build and packaging

## Prerequisites

- **Xcode 26.3** with the **iOS 26.2 SDK** (the local builds used this pairing).
- `scripts/ios27_sdk_compat.h` on the include path for code built outside
  lara itself. It widens `vm_statistics64_data_t` to the iOS 27
  `HOST_VM_INFO64` size (0x1a0 bytes / 104 words) so old SDK headers match the
  newer kernel ABI.
- **Theos** (`THEOS=~/theos`) for Filza's tweak build.
- No code-signing identities are needed for the build: all binaries are
  unsigned and signed by SideInstaller on the iPad.
- A known-good base IPA for in-place `zip -0` updates (see
  [IPA packaging rules](#ipa-packaging-rules)).

Clone URLs and pinned commits:

| Project | Upstream | Base commit |
|---|---|---|
| lara-f2 | `https://github.com/Ping-2o/lara-f2.git` | tag `v1.0.31` = `235cc705d8e086f9c60e7cddf2c7d49f36d50d6c` |
| FilzaJailed27 | `https://github.com/34306/FilzaJailed27.git` | `90f907273ab1dd300139e0310097b73462a4c0d1` |
| Cyanide-terminus | `https://github.com/kolbicz/Cyanide-terminus.git` | `b068b6151e111feb7f6e4a3a83774b51c9ce54e4` |

## 1. lara v1.0.31

```bash
git clone https://github.com/Ping-2o/lara-f2.git lara-f2
cd lara-f2
git checkout v1.0.31

# Main M1 iPad patch: PTOV aperture fixes + bundled asset deployment.
git apply /path/to/repo/patches/lara-f2-v1.0.31/lara-f2-v1.0.31-ipad13_4-24A446.patch

# Optional: local bundle ID for SideInstaller lab builds.
# Upstream bundle ID is com.roooot.lara; this changes it to com.example.calk1.lara.
git apply /path/to/repo/patches/lara-f2-v1.0.31/local-bundle-id.patch

# Profile required by the bundled-profile deployment code.
cp /path/to/repo/patches/lara-f2-v1.0.31/assets/iPad13_4-24A446.signed.v4.json \
   lara/assets/

# Optional but used by the current local IPA: offline kernelcache for
# "Fetch Kernel Cache" (IM4P kernelcache from iPad13,4 27.0.1 24A446).
# Without it, startup still uses the signed profile + slide cache; only the
# xpf/offsets UI path logs "Failed to open kernelcache" (non-fatal).
cp /path/to/kernelcache.release.ipad13 lara/assets/
```

Build (Release, unsigned, arm64e):

```bash
xcodebuild -project lara.xcodeproj -scheme lara \
  -configuration Release \
  -derivedDataPath build/DerivedData \
  -destination 'generic/platform=iOS' \
  CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO \
  CODE_SIGN_IDENTITY="" CODE_SIGN_ENTITLEMENTS="" \
  build
```

The app is at `build/DerivedData/Build/Products/Release-iphoneos/lara.app`.

## 2. Filza (`FilzaJailed27-m1`)

```bash
git clone https://github.com/34306/FilzaJailed27.git FilzaJailed27-m1
cd FilzaJailed27-m1
git checkout 90f9072

git apply /path/to/repo/patches/FilzaJailed27-m1/filza-jailed27-m1.patch

# Required before building: regenerate the generated C arrays.
python3 /path/to/repo/scripts/gen_embedded_data.py \
  --hwx-dir lara_kexploit \
  --profile /path/to/repo/lara-device-logs/iPad13,4-24A446.signed.v4.json \
  --out lara_embedded_data.m
```

Build:

```bash
export THEOS=~/theos
# The patch's Makefile has:
#   -include /Users/ammar/ios27-lab/local/ios27_sdk_compat.h
# Either place scripts/ios27_sdk_compat.h at that path or edit the include
# path to your copy before building.
make package FINALPACKAGE=1
```

The dylib is packaged in
`packages/com.local.filzaescaped_2.0.0_iphoneos-arm64.deb` (or in `.theos/`).
The main Filza binary must not be re-signed by the build process; only the
dylib in `Frameworks/` is ours. SideInstaller signs the IPA on install.

See [FILZA_INTEGRATION.md](FILZA_INTEGRATION.md) for the runtime flow and
[IPA packaging rules](#ipa-packaging-rules) for updating the IPA.

## 3. Cyanide (`Cyanide-terminus`)

```bash
git clone https://github.com/kolbicz/Cyanide-terminus.git Cyanide-terminus
cd Cyanide-terminus
git checkout b068b61

git apply /path/to/repo/patches/Cyanide-terminus/cyanide-terminus-m1.patch

# Required before building: regenerate the generated C arrays.
python3 /path/to/repo/scripts/gen_embedded_data.py \
  --hwx-dir Cyanide/lara_kexploit \
  --profile /path/to/repo/lara-device-logs/iPad13,4-24A446.signed.v4.json \
  --out Cyanide/lara_kexploit/lara_embedded_data.m
```

Build with Xcode 26.3 / iOS 26.2 SDK using the `Cyanide` scheme. The upstream
`scripts/build.sh` defaults to Debug; pass `CONFIG=Release` for a release
build:

```bash
CONFIG=Release ./scripts/build.sh
```

The script produces `build/Cyanide-2.0.2.ipa`. For the lab web root, copy the
previous published IPA and replace existing entries with `zip -0` (do not add
new entries or run a fresh recursive zip). See [CYANIDE_INTEGRATION.md](CYANIDE_INTEGRATION.md).

## Embedded data for Filza and Cyanide

Both Filza and Cyanide ship lara's 12 HWX templates and the signed
`iPad13,4/24A446` profile as C arrays so no extra bundle entries are needed in
IPAs that SideInstaller may reject if the entry list changes.

`scripts/gen_embedded_data.py` reads:

- `f2leak_tpl{,_h13,_h14,_h15,_h16,_h18}.hwx`
- `leak23{,_h13,_h14,_h15,_h16,_h18}.hwx`
- the signed profile JSON

and writes `lara_embedded_data.m` with the same 13 arrays and formatting as
the working build. The generated file is ~22 MB and is not committed. The
Filza and Cyanide trees embed the earlier signed profile
(`lara-device-logs/iPad13,4-24A446.signed.v4.json`, SHA-256
`9e482d93e836c991be2aa5155121dd614628227d2acd90ef1581afb5a94becff`);
the generator reproduces the exact working `lara_embedded_data.m` with SHA-256
`38f4f632e7b36cc648566f9815cadf1f9f9814760dc36a12e2c9f207b81452f6`.

The profile is pre-verified and embedded at build time, so the integrations
compile `lara_ed25519_stub.m`, which returns true for valid-shaped signatures.
The standalone lara build uses the real profile verification path.

## IPA packaging rules

These rules come from the working SideInstaller workflow on this device:

1. **Start from an existing good IPA** (copy it; do not modify the base).
2. **Update only existing entries in place** with `zip -0`:

   ```bash
   cp Base.ipa Out.ipa
   mkdir -p Payload/Filza.app/Frameworks
   cp path/to/FilzaApplySandboxExt.dylib Payload/Filza.app/Frameworks/
   zip -0 Out.ipa Payload/Filza.app/Frameworks/FilzaApplySandboxExt.dylib
   ```

   Do **not** add new zip entries to an IPA that SideInstaller already accepts,
   and do not rebuild the archive with `ditto` or a fresh `zip -qr`. Verify the
   entry list is unchanged (`unzip -l Base.ipa` vs. `unzip -l Out.ipa`).
3. For Filza, the base is `Filza-H13-integrated.ipa` (bundle ID
   `com.34306.filza5`); update
   `Payload/Filza.app/Frameworks/FilzaApplySandboxExt.dylib`.
4. For the standalone lara IPA, update `Payload/lara.app/lara` in place (and
   any existing bundle resources when needed).
5. Never re-sign the main Filza binary during packaging. SideInstaller handles
   signing on-device.

For OTA iteration, updating the dylib over the debug bridge is faster than
reinstalling an IPA; see [FILZA_INTEGRATION.md](FILZA_INTEGRATION.md).

## Local web server and debug bridge

```bash
# Serve IPAs/dylib/dashboard
cd /Users/ammar/ios27-lab/work/lara-f2-patched
python3 -m http.server 8000

# Mac-side TCP bridge server (device connects to port 9000; commands port 9001)
python3 /path/to/FilzaJailed27-m1/bridge_server.py
```

The current device connects to the hardcoded Mac IP `192.168.1.132`; adjust it
in `Tweak.m` (`BRIDGE_HOST`) for a different lab network.
