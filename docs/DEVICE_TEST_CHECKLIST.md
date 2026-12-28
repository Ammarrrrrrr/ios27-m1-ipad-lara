# Device test checklist — M1 iPad (iPad13,4 / 24A446)

The PTOV port and rebuilt v1.0.31 artifacts have **not yet been verified on
device**. This checklist should be run on the iPad without updating iPadOS.

## Preconditions

- iPad: `iPad13,4` (J517AP), iPadOS **27.0.1 (24A446)**. Do not update.
- Reboot before a fresh test and wait ~2 minutes after unlocking. A full lara
  run uses roughly 75 ANE model loads; retrying in the same boot after a
  failure can exhaust ANE resources (observed around ~200 loads).
- Install through SideInstaller; do not re-sign the main app binaries manually.
- Confirm the published artifacts match [STATUS.md](STATUS.md):

  ```bash
  shasum -a 256 lara-f2-v1.0.31-patched.ipa FilzaLara-v31.ipa \
    Cyanide-lara-v31.ipa FilzaApplySandboxExt.dylib
  ```

- Optional Mac-side helpers:

  ```bash
  cd /path/to/lara-f2-patched && python3 -m http.server 8000
  python3 /path/to/FilzaJailed27-m1/bridge_server.py
  ```

  The debug bridge expects Mac IP `192.168.1.132` and device IP
  `192.168.1.110`; adapt `BRIDGE_HOST` in `Tweak.m` if the network changed. The
  exploit itself is local (ANE) and does not require VPN/loopback.

## 1. Standalone lara v1.0.31

Artifact: `lara-f2-v1.0.31-patched.ipa` (48,807,598 B, SHA `a9ea713a…`)

1. Install via SideInstaller.
2. After install, confirm version **1.0.31** (build 32), bundle ID
   `com.example.calk1.lara` (local patch; upstream is `com.roooot.lara`).
3. Launch and run the exploit (Run Exploit).
4. Copy the log and verify:
   - profile selected for `machine=iPad13,4 build=24A446`, `va_bits=42`;
   - KASLR slide via cache hit or leak;
   - `PTOV table ready count=16`;
   - `socket page selected ...`;
   - `SOCKET_CARRIER ACTIVE page_pa=0x8a467c000 ...` (low bits/page may vary
     per boot; presence and carrier activation are what matter);
   - `init done in ... ms` with total ANE loads around 75 (not 248);
   - selftest PASS for 64/32/16/8-bit reads, writes, and restore;
   - sandbox escaped / VFS ready if the UI reports it.
5. Note that `xpf start error: Failed to open kernelcache` is non-fatal when
   the kernelcache is not deployed. Use **Fetch Kernel Cache** if testing that
   path.
6. Confirm no panic and that the app does not report kcall/unsupported features.

Record the full log (timestamped) outside the repo if it contains addresses.

## 2. Filza (`FilzaLara-v31.ipa`)

Artifact: `FilzaLara-v31.ipa` (28,587,403 B, SHA `9ad51a65…`) and OTA dylib
`FilzaApplySandboxExt.dylib` (8,169,312 B, SHA `1124ae2d…`)

1. If testing a fresh exploit path on the same boot, remove any previous
   cached tokens (reinstall the app or delete `Documents/.terminus_tokens` in
   Filza's container via a previous sandbox escape).
2. Install via SideInstaller; verify bundle ID remains `com.34306.filza5` and
   the main Filza binary was not re-signed.
3. Launch Filza; confirm the exploit panel is unchanged: **Run Exploit**,
   **Fetch Kernel Cache**, **Copy Log**, **Skip**.
4. Run Exploit and confirm the same lara PTOV/carrier markers plus:
   - sandbox tokens issued for `/` and `/private/var`;
   - `.terminus_tokens` written keyed to `kern.bootsessionuuid`;
   - Filza can browse `/` and `/private/var` (e.g. open `/var/mobile`).
5. Copy Log and confirm no crash/panic.
6. Relaunch Filza in the same boot: the cached-token fast path should skip the
   exploit (no new ANE loads).
7. Optional bridge/OTA check: send `update_dylib` from `bridge_server.py`,
   confirm the device fetches the dylib from the Mac web root, then `relaunch`
   and confirm the updated dylib loads. Before escape the dylib can only fall
   back to `Documents/`; this is expected.

## 3. Cyanide (`Cyanide-lara-v31.ipa`)

Artifact: `Cyanide-lara-v31.ipa` (19,625,896 B, SHA `77fa31a8…`)

1. Install via SideInstaller; verify bundle ID remains
   `com.zeroxjf.ios-cyanide1`.
2. Launch Cyanide and trigger a feature that starts the KRW backend.
3. Verify logs show:
   - `[TERMINUS] M1/H13 target — using lara KRW backend`
   - `[LARA] Deploying embedded data...`
   - `[LARA] Initializing offsets profile...`
   - `[LARA] Starting KRW init...`
   - `PTOV table ready count=16`
   - `socket page selected ...`
   - `SOCKET_CARRIER ACTIVE ...`
   - `[LARA] ready base=0x... slide=0x...`
4. Confirm Cyanide's KRW-backed functions complete without errors and that
   shutdown/relaunch does not crash.
5. Remember Cyanide does not persist sandbox tokens; a fresh launch starts the
   lara backend again, so respect the ANE budget between attempts.

## If something fails

- **No PTOV lines:** capture the full log; check that the binary contains the
  PTOV strings (`PTOV table ready`, `socket page selected`, `PTOV walk fail`,
  `socket debug=`) and that the asset profile matches `iPad13,4`/`24A446`.
- **ANE resources transient / init failure:** reboot, wait ~2 minutes after
  unlocking, and run only once per boot.
- **Panic:** collect the panic log and compare against the pre-PTOV backups in
  `/Users/ammar/ios27-lab/work/backup-v31-old/*.pre-ptov.*` before changing
  code.
- Record which artifact hash and which build was tested; do not overwrite the
  working backups or the original base IPAs.
