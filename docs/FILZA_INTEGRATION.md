# Filza integration (`FilzaLara-v31.ipa`)

A modified Filza file manager with an injected `FilzaApplySandboxExt.dylib`
that runs lara's KRW, escapes the app sandbox via sandbox extension tokens, and
lets Filza browse the full filesystem on iPadOS 27.0.1.

- Filza bundle ID: `com.34306.filza5` (unchanged).
- Base upstream: `34306/FilzaJailed27` at `90f907272ab1dd300139e0310097b73462a4c0d1`
  (see `patches/FilzaJailed27-m1/`).
- Injected dylib path in IPA:
  `Payload/Filza.app/Frameworks/FilzaApplySandboxExt.dylib`.
- No re-sign of the main Filza binary; SideInstaller signs the IPA on install.
- Exploit panel UI is kept as-is: **Run Exploit**, **Fetch Kernel Cache**,
  **Copy Log**, **Skip**.

## Source layout

| File / directory | Role |
|---|---|
| `Tweak.m` | Entry point, panel UI, TCP debug bridge, cached-token fast path |
| `lara_krw_adapter.m` | Adapts lara's renamed `_lara_*` symbols to Terminus `krw.h` API; captures lara stdout into the panel log |
| `terminus_bridge.m` | Cooldown/panic guard, exploit orchestration, token issue/cache |
| `terminus/krw/sandbox_token.m` | Walks `allproc` and issues sandbox extension tokens |
| `lara_kexploit/libkrw.m` | lara v1.0.31 KRW + PTOV aperture method |
| `lara_kexploit/offsets_profile.m`, `offsets.m` | Signed profile loader and offset definitions |
| `lara_offsets_stub.m` | Provides offset globals and calls `lara_profile_init()` |
| `lara_ed25519_stub.m` | Passthrough ed25519 check (profile pre-verified and embedded) |
| `lara_embedded_data.h` / generated `lara_embedded_data.m` | 12 HWX templates + signed profile as C byte arrays (~22 MB source) |
| `lara_kexploit/` other sources | TaskRop/RemoteCall, pe (VFS/APFS/SBX), decrypt, ota, utils |
| `terminus/krw/*` | Modified Terminus KRW/transport/profile files kept in the tree |
| `auto-deploy.sh`, `bridge_server.py` | Lab build/deploy watcher and Mac debug bridge |

Symbol collisions with the old iOS 18 `kexploit/krw.m` are avoided by compiling
`lara_kexploit/libkrw.m` and `lara_kexploit/offsets_profile.m` with `-D` renames
(`krw_init` → `_lara_krw_init_internal`, `kread64` → `_lara_kread64`, etc.).
See the `LARA_RENAME` block in the patched `Makefile`.

## Runtime call flow

```text
TweakInit()
  ├─ open("/var/mobile/.sbx_check") — already escaped? skip exploit
  ├─ terminus_consume_cached_tokens() — same boot? consume tokens and skip
  └─ present exploit panel after UIApplicationDidFinishLaunching
       └─ Run Exploit → cmdRunExploit()
            → runExploit()
              → terminus_sandbox_escape()
                  → krw_init(logger)                      [lara_krw_adapter.m]
                      → DeployEmbeddedData()              write HWX + profile
                      → lara_profile_init()               signed profile
                      → _lara_krw_init_internal()         [libkrw.m, renamed]
                          KASLR slide pin → ANE bootstrap → PTOV/socket carrier → selftest
                  → krw_sandbox_issue_tokens(["/", "/private/var"])
                      kread allproc + slide → walk procs → find our pid
                      proc_ro → ucred → cr_label → sandbox profile
                      patch extension set → issue tokens
                  → krw_deinit() / ConsumeTokens() → cache tokens
```

After success, Filza's own file manager uses the consumed tokens; later
launches within the same boot skip the exploit.

## Why lara replaced Terminus on M1

Terminus's HOST_VM_INFO64 relay approach did not work on M1/H13: the ANE model
did not write the expected relay lanes, so bootstrap reads returned stale
`vm_stat` values rather than kernel data. lara uses a different transport:

1. KASLR slide discovery via a benign ANE model and leak templates.
2. IOKit selector 0 / ANE model loads for bootstrap reads/writes.
3. A kernel socket pair as a steady-state carrier, where an ANE model steers
   socket metadata and `recv()`/`send()` move kernel data. This avoids loading a
   new model per access and keeps total ANE loads around ~75 per full run.

The M1 PTOV fix (see [LARA_PTOV_PORT.md](LARA_PTOV_PORT.md)) is required for
wide-VA 42-bit page tables and physical-aperture pointers on this device.

## Embedded data and profile

HWX templates and the signed profile are compiled into the dylib because
SideInstaller rejects IPAs with added entries:

- 12 HWX templates: `f2leak_tpl{,_h13,_h14,_h15,_h16,_h18}.hwx` and
  `leak23{,_h13,_h14,_h15,_h16,_h18}.hwx`.
- Signed profile embedded: `lara-device-logs/iPad13,4-24A446.signed.v4.json`
  (`9e482d93…`, 18,318 B).

At runtime `DeployEmbeddedData()` writes the HWX files to `Documents/` and the
profile to the lara profile cache directory, then
`lara_profile_init()` loads it. For iPad13,4 (H13, `hwx_cpusubtype=4`), lara
selects `f2leak_tpl_h13.hwx` and `leak23_h13.hwx`.

Regenerate `lara_embedded_data.m` with `scripts/gen_embedded_data.py`; the
exact command is in [BUILD.md](BUILD.md#embedded-data-for-filza-and-cyanide).
The generator output is byte-identical to the working build
(`38f4f632…`).

## Sandbox token caching

After a successful exploit, tokens for `/` and `/private/var` are written to
`Documents/.terminus_tokens` with the current `kern.bootsessionuuid`. On later
launches in the same boot:

1. `terminus_consume_cached_tokens()` checks the cached boot UUID.
2. Calls `sandbox_extension_consume()` on each token.
3. Verifies filesystem access via `/var/mobile/.sbx_check`.
4. If valid, skips the exploit entirely.

The exploit therefore runs only once per boot on the happy path.

## Reliability notes

- **First run after boot:** wait roughly 2 minutes after unlocking; the bridge
  enforces a 90-second boot cooldown because ANE and kernel stack groom are
  unreliable while boot services are still settling.
- **Retry in the same boot:** a full exploit consumes ~75 ANE model loads. If
  the token cache misses and a second full run is attempted, the ANE daemon can
  refuse loads around ~200 ("no ANE resources (transient)"). Reboot and run
  once.
- **Memory pressure:** lara's lzfse squeeze allocates ~2.5 GB; avoid repeated
  attempts in one boot to reduce jetsam risk.
- **`xpf start error: Failed to open kernelcache`:** non-fatal. Startup uses
  bundled signed profile + slide cache. `lara.swift` calls
  `emergencyfixfunctiontobereplacedlateronquestionmark()`, which calls
  `resolvekernoffsets()` without `deploy_bundled_kernelcache()`; use Fetch
  Kernel Cache (or pre-populate the cache) to resolve offsets for the UI.

## Debug bridge and OTA dylib update

`Tweak.m` runs a TCP client to the hardcoded Mac address `192.168.1.132:9000`
(`BRIDGE_HOST` / `BRIDGE_PORT`):

- Device → Mac: `LOG <line>`, `STATUS <state>`, log replay on reconnect.
- Mac → device commands (port 9001 via `bridge_server.py`):
  `run_exploit`, `fetch_kcache`, `skip`, `ping`, `get_log`, `update_dylib`,
  `relaunch`.
- `update_dylib` downloads `http://192.168.1.132:8000/FilzaApplySandboxExt.dylib`
  and writes it to the app's `Frameworks/` directory. This works only after
  sandbox escape (the app bundle is read-only before that). `relaunch` exits
  the app so the next launch loads the updated dylib. Before escape, the dylib
  falls back to writing into `Documents/`, which is not loaded automatically.

This bridge is a lab convenience; the exploit itself is local via ANE and does
not need VPN/loopback networking.

## Build and package

See [BUILD.md](BUILD.md#2-filza-filzajailed27-m1). Summary:

```bash
git apply patches/FilzaJailed27-m1/filza-jailed27-m1.patch
python3 scripts/gen_embedded_data.py --hwx-dir lara_kexploit \
  --profile lara-device-logs/iPad13,4-24A446.signed.v4.json \
  --out lara_embedded_data.m
export THEOS=~/theos
make package FINALPACKAGE=1
```

Then update the existing `Payload/Filza.app/Frameworks/FilzaApplySandboxExt.dylib`
entry inside a copy of the base IPA with `zip -0` (no new entries, no `ditto` or
fresh recursive zip). Install via SideInstaller.

Current published artifacts (local, not committed):

- `FilzaLara-v31.ipa` — 28,587,403 B, SHA-256 `9ad51a65…`
- `FilzaApplySandboxExt.dylib` — 8,169,312 B, SHA-256 `1124ae2d…`
  (arm64 + arm64e)
- PTOV strings present in the rebuilt dylib.
- Device test of the v1.0.31 build is still pending.
