# Architecture

## lara KRW engine (data-only)

`lara/kexploit/libkrw.m` implements the exploit and kernel R/W primitives:

1. **Profile load** — `offsets_profile.m` selects the signed profile for the
   exact machine/build (`iPad13,4`, `24A446`) from the cache or bundled asset
   and populates kernel struct offsets, carrier offsets, and template metadata.
2. **KASLR slide** — `krw_pin_slide()` tries a cached slide (from the slide
   cache) and validates it by reading kernel text; on a miss it uses the ANE
   leak templates to derive the slide.
3. **ANE bootstrap** — load patched HWX models through the ANE user client
   (`IOConnectCallStructMethod` selector 0 / model loads) to perform initial
   reads and writes.
4. **Socket carrier** — set up a kernel socket whose buffers are steered by an
   ANE model and a mapped user page; steady-state reads/writes go through
   `recv()`/`send()` on the socket rather than loading a model per operation.
5. **Selftest** — verifies `kread64` of kernel text magic, 32/16/8-bit reads,
   scratch write/restore in 64/32/16/8-bit widths, and latency.

On M1/wide-VA kernels the page-table root and tables can reside in the PTOV
physical aperture; see [LARA_PTOV_PORT.md](LARA_PTOV_PORT.md).

### Scope boundaries

lara is a **data-only** kernel R/W toolbox. In this port:

- `ds_supports_kcall()` is false; kernel code execution / `kcall` is not used.
- Launchd stash/persistence paths are intentionally disabled.
- SpringBoard RemoteCall exists for Objective-C calls and limited runtime
  swizzles, but there is no code-signing bypass, trustcache injection, or
  persistent tweak loader.

## Filza integration

```text
FilzaApplySandboxExt.dylib (injected via Frameworks, SideInstaller-signed)
├── Tweak.m
│   ├── UI panel: Run Exploit / Fetch Kernel Cache / Copy Log / Skip
│   ├── TCP debug bridge (device → Mac 9000, commands 9001)
│   └── cached-token fast path on launch
├── lara_krw_adapter.m
│   ├── DeployEmbeddedData() → Documents/*.hwx + profile cache
│   ├── lara_profile_init()
│   ├── _lara_krw_init_internal() with stdout pipe capture → panel/bridge log
│   └── Terminus `krw.h` API (krw_init / krw_kreadbuf / krw_kwritebuf / …)
├── terminus_bridge.m
│   ├── boot cooldown / panic-loop guard
│   ├── run exploit → lara adapter
│   ├── krw_sandbox_issue_tokens(["/", "/private/var"])
│   └── cache/consume tokens keyed to kern.bootsessionuuid
├── terminus/krw/sandbox_token.m
│   └── walk allproc, read proc_ro/ucred/label sandbox, patch extension set,
│       issue sandbox_extension tokens
├── lara_kexploit/libkrw.m + offsets_profile.m + offsets.m
│   └── lara v1.0.31 with PTOV fixes (symbols renamed via -D)
└── lara_kexploit/pe, TaskRop, decrypt, ota, utils
    └── post-exploit VFS/APFS/RemoteCall/App Decrypt support code
```

Details are in [FILZA_INTEGRATION.md](FILZA_INTEGRATION.md).

## Cyanide integration

```text
Cyanide.app
└── terminus_backend.m
    ├── checks lara_backend_target_supported() (iPad13,* on 24A446)
    ├── starts lara_backend → _lara_krw_init_internal()
    ├── routes read/write/kmax64/kwrite64_exact/kbase/kslide/allproc to lara
    └── falls back to existing Terminus helper path on other devices
```

`Cyanide/kexploit/lara_backend.m` deploys embedded HWX/profile data and exposes
the lara symbols via renamed `_lara_*` wrappers. Details are in
[CYANIDE_INTEGRATION.md](CYANIDE_INTEGRATION.md).

## Sandbox escape

Filza uses lara KRW only to issue sandbox extension tokens for `/` and
`/private/var`, allowing Filza's own file manager to browse the filesystem. The
tokens are cached for the current boot so subsequent launches do not need to
re-run the exploit. Cyanide starts lara's backend when it needs kernel R/W for
its features.
