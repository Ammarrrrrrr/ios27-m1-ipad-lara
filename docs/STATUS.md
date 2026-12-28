# Status — M1 iPad (iPad13,4 / 24A446)

Last updated: 2026-12-29.

## Summary

| Target | Source state | Build state | Device test |
|---|---|---|---|
| lara v1.0.31 standalone | PTOV port + bundled profile/kernelcache deployment applied | Recompiled 2026-12-29 with Xcode 26.3 / iOS 26.2 SDK; IPA SHA `a9ea713a…` (48,807,598 B); binary SHA `2bdd078a…` (arm64e, unsigned, byte-identical to the prior v1.0.31 build); attached to release `v1.0.31-ipad13_4-24A446` | **Pending** |
| Filza (`FilzaLara-v31.ipa`) | lara v1.0.31 `libkrw.m` with PTOV; adapter, token cache, panel/bridge | Rebuilt; IPA SHA `9ad51a65…`, dylib SHA `1124ae2d…` | **Pending** |
| Cyanide (`Cyanide-lara-v31.ipa`) | lara backend + v1.0.31 `libkrw` with PTOV | Rebuilt; IPA SHA `77fa31a8…` | **Pending** |

All three rebuilt binaries were checked to contain the PTOV strings (`PTOV table ready`, `socket page selected`, `PTOV walk fail`, `socket debug=`).

## Prior working evidence (local `.25` PTOV method)

A working run on this iPad used the local `.25` tree's uncommitted PTOV aperture/canonicalization patch (not the erroneous H13 family trim). Recorded observations from that device run:

- `SLIDE_CACHE HIT slide=0x4270c000 C=0x3a800` → `SLIDE_CACHE VERIFIED`
- `PTOV table ready count=16 … loads=61`
- `socket page selected attempt=…` (socket page alias canonicalized through the PTOV table)
- `SOCKET_CARRIER ACTIVE page_pa=0x8a467c000 …`
- `init done in 1906.8 ms`; **75 total ANE loads** (not 248)
- selftest PASS for kread/kwrite 64/32/16/8
- sandbox escaped and VFS ready

The full working log was not saved as a file in this workspace; those are the key values captured from the run. The older `lara-device-logs/lara.log` present on the Mac is an earlier failed v1.0.25 attempt (carrier setup failed with `no PTOV-mapped locked page`, selftest FAIL) and is intentionally **not** tracked in this repo.

## What was ported to v1.0.31

- The `.25` PTOV changes were ported onto v1.0.31's `libkrw.m` (150 insertions / 30 deletions vs upstream v1.0.31), keeping v1.0.31's upstream family-selection logic (the H13-only family trim was reverted).
- `offsets.m` deploys a bundled `kernelcache.release.ipad13` if present (`deploy_bundled_kernelcache`).
- `offsets_profile.m` deploys bundled `*.signed.v4.json` profiles into the profile cache (`lara_deploy_bundled_profiles`).
- The local `libkrw.m` is byte-identical in all three trees:
  `f060ac94d97777a093ae332b3601ed13194e11886460817215caffe5ef7550b5`.
- Filza and Cyanide embed the earlier signed `iPad13,4` profile (`9e482d93…`), matching their generated `lara_embedded_data.m` (`38f4f632…`). The standalone lara asset uses the newer signed revision (`6b3b592b…`); both target the same machine/build and differ in `generated_at` and signature.

## Current local artifacts

Release: https://github.com/Ammarrrrrrr/ios27-m1-ipad-lara/releases/tag/v1.0.31-ipad13_4-24A446

The release asset `lara-f2-v1.0.31-ipad13_4-24A446.ipa` is the standalone lara
v1.0.31 build, unsigned for SideInstaller. It bundles the signed profile
(`6b3b592b…`) and kernelcache (`6a7f75c0…`). Rebuilt binary SHA-256:
`2bdd078ab080fdd9632267154406cdd568c4cb6b7798cd0f8fc9b58c28655f3e`.

From `/Users/ammar/ios27-lab/work/lara-f2-patched`:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `lara-f2-v1.0.31-patched.ipa` | 48,807,598 | `a9ea713a28ed9d85d343c8767230e7e72511bf2532f786f62c74d2b80da7788b` |
| `FilzaLara-v31.ipa` | 28,587,403 | `9ad51a654cb8b0a4cff6c9a90846c7b5248c722e4e3b7d09d43dbd44bc5286ed` |
| `Cyanide-lara-v31.ipa` | 19,625,896 | `77fa31a8944c17a318ab2b9c362dfe29b6a1484cafd23755abd05b3c99aebf37` |
| `FilzaApplySandboxExt.dylib` | 8,169,312 | `1124ae2d0649ac621b2baa3806cfef39fbc25395ea1df2de5429563dffb2bbde` |

Pre-PTOV backups are in `/Users/ammar/ios27-lab/work/backup-v31-old/*.pre-ptov.*`.

## Known issues and behavior

- **ANE exhaustion on retry within one boot.** A full run consumes roughly 75 ANE model loads. If the sandbox token cache misses and the exploit is retried in the same boot, the ANE daemon can fail around load ~200 with "no ANE resources (transient)". Workaround: reboot, wait about 2 minutes after unlocking, then run once.
- **Token cache.** Once Filza succeeds, `Documents/.terminus_tokens` is keyed to `kern.bootsessionuuid`; later launches in the same boot consume cached tokens without running the exploit. Cyanide does not persist tokens and starts the lara backend each time it needs KRW.
- **Memory pressure.** lara's lzfse squeeze allocates ~2.5 GB; jetsam risk rises if a prior attempt already consumed ANE resources.
- **`xpf start error: Failed to open kernelcache` is non-fatal.** Startup uses the bundled signed profile + slide cache. `emergencyfixfunctiontobereplacedlateronquestionmark()` calls `resolvekernoffsets()` without `deploy_bundled_kernelcache()`, so this is expected until the Fetch Kernel Cache path is used (or when the bundle lacks the kernelcache).
- **SideInstaller signing.** The main Filza binary is never re-signed by the build; SideInstaller handles signing. Keep bundle IDs unchanged (`com.34306.filza5` for Filza, `com.zeroxjf.ios-cyanide1` for Cyanide; the optional lara local patch uses `com.example.calk1.lara`).
- **Data-only scope.** `ds_supports_kcall()` remains false and launchd stash paths are intentionally disabled. See [TWEAK_INJECTION_AND_BOOTSTRAP.md](TWEAK_INJECTION_AND_BOOTSTRAP.md).

## Next steps

1. Follow [DEVICE_TEST_CHECKLIST.md](DEVICE_TEST_CHECKLIST.md) to confirm the v1.0.31 standalone lara build on device.
2. Verify Filza's exploit, sandbox token cache, and OTA dylib update.
3. Verify Cyanide's lara backend path on device.
