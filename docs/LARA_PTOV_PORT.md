# lara v1.0.31 PTOV port for iPad13,4 / 24A446

## Provenance

The working method came from the local modified `.25` source at
`lara-f2-1.0.25-full/lara/kexploit/libkrw.m` (not from a fresh upstream `.25`
clone and not from the H13-only family trim). The port to v1.0.31 keeps
upstream v1.0.31's changes and reapplies the PTOV aperture/canonicalization
delta on top.

- Base: lara v1.0.31, commit `235cc705d8e086f9c60e7cddf2c7d49f36d50d6c`.
- `lara/kexploit/libkrw.m`: 150 insertions / 30 deletions vs upstream v1.0.31.
- `lara/kexploit/offsets.m`: +10 lines (bundled kernelcache deployment).
- `lara/kexploit/offsets_profile.m`: +15 lines (bundled profile deployment).
- Patch: `patches/lara-f2-v1.0.31/lara-f2-v1.0.31-ipad13_4-24A446.patch`.
- Local bundle ID change (`com.roooot.lara` → `com.example.calk1.lara`) is
  split into `local-bundle-id.patch` because it is only a lab/SideInstaller
  convenience and should not be forced on upstream.

## Why the generic path failed on M1

The iPad13,4 / 24A446 kernel uses 42-bit wide VAs. Its physical aperture
(`PTOV`) appears at TTBR1 addresses such as `0xfffffdf…`. Those addresses have
low-42 bit 41 clear, while the generic profile pointer helpers treat bit 41 as
the sign-extension bit. That turns a valid physical-aperture virtual address
into a positive non-canonical value, which the wide-VA guard/`krw_is_kernel_va`
checks reject (`kread64`/`kwrite64` return `-2`; page-table walks fail).

The PTOV table populated during `krw_ptov_init()` maps physical addresses to
valid kernel VAs. The fix recognizes and canonicalizes PTOV-aperture VAs
against that live table instead of blindly applying the generic
sign-extension/normalization path.

## Code changes in `libkrw.m`

### Wide-VA helpers

```c
#define KRW_WIDE_VA_MASK42 0x3ffffffffffULL
#define KRW_WIDE_VA_TTBR1  0xfffffc0000000000ULL
static uint64_t krw_wide_ttbr1(uint64_t raw);
static int krw_ptov_aperture_va(uint64_t raw, uint64_t *canon_out);
static int krw_canon_kva(uint64_t raw, uint64_t *out);
```

- `krw_wide_ttbr1()` rebuilds a TTBR1 address from the low 42 bits.
- `krw_ptov_aperture_va()` only accepts inputs whose top nibble is `0xf`
  (logical wide-VA pointers; PAC callers canonicalize first). It rebuilds the
  TTBR1 address, then walks the live `gPtov[]` entries. For each entry it
  computes the span `(uint64_t)pages << 14`, checks that the low-42-bit address
  falls inside the entry, and returns the table-backed alias. Entries with
  zero span are skipped and the wrap check ensures the low 42 bits are
  preserved.
- `krw_canon_kva()` first tries `krw_ptov_aperture_va()`, then falls back to
  the generic `krw_norm_ptr()` / `krw_is_kptr()` path.

### `kread64()` / `kwrite64()`

Both routines now do:

1. Try `krw_ptov_aperture_va(T, &aperture)`. If matched, use the canonical
   PTOV alias directly.
2. Otherwise run the existing wide-VA guard (`lara_profile_preserve_ptr`,
   logical-kptr check, `krw_is_kernel_va`).

This allows reads/writes of PTOV-backed objects while preserving the refusal
of genuinely invalid wide-VA pointers for everything else.

### `krw_user_va_to_pa()`

The page-table walk previously required the pmap root and intermediate table
pages to resolve as ordinary kernel pointers. On M1 they can live in the PTOV
aperture. The updated walk:

- reads raw root TTE and TTEP (`pmap + 0x00`, `pmap + 0x08`);
- computes `krw_ptov(root_pa)` and canonicalizes it (or the raw root pointer)
  with `krw_canon_kva()`;
- verifies the canonical root VA's page offset matches `root_pa & 0x3fff`;
- derives the L1 index width from `lara_profile_va_bits()` (42 bits → 6 L1
  bits instead of hardcoded 3);
- canonicalizes each intermediate table pointer (`krw_ptov(t2_pa)`,
  `krw_ptov(t3_pa)`) before walking it;
- emits `PTOV walk fail …` diagnostics at root, L1, L2, and L3 stages with
  raw/PA/PTOV/VA values.

### Socket carrier setup (`krw_socket_setup()`)

- After `krw_ptov_init()`, logs the live table summary:
  `PTOV table ready count=%d range0 pa=… va=… pages=… loads=…`.
- On each socket-page attempt, the user page's PA is converted with
  `krw_ptov(pa)` and canonicalized with `krw_canon_kva()`. Failed attempts log
  `socket page attempt %d: alias unresolved …`.
- The marker read at `alias + 0x300` is verified; failures log observed vs.
  expected values. Success logs:
  `socket page selected attempt=%d va=… pa=… alias=… loads=…`.
- Adds verification of the profile's `socket_debug` field before using the
  carrier: a nonzero value fails setup with
  `SOCKET_CARRIER setup failed: socket debug=0x%x`.

### Upstream v1.0.31 changes retained

- `krw_suspend_carrier` / `krw_resume_carrier` and other v1.0.31 updates are
  kept.
- The family-selection table in `krw_pin_slide()` is upstream v1.0.31, not the
  H13-only trim tried earlier. In particular, `krw_load_template_family()` and
  the subtype handling are left as v1.0.31 ships them.

## Bundled profile and kernelcache deployment

These changes let the standalone unsigned IPA start from its own bundle
without requiring network access:

- `offsets_profile.m` adds `lara_deploy_bundled_profiles(cacheDir)`: for every
  `*.signed.v4.json` in the main bundle, copies it to the lara profile cache
  directory with `_` converted to `,` (e.g.
  `iPad13_4-24A446.signed.v4.json` → `iPad13,4-24A446.signed.v4.json`) if not
  already present. Called from `lara_profile_cache_dir()`.
- `offsets.m` adds `deploy_bundled_kernelcache(outpath)`: copies a bundled
  `kernelcache.release.ipad13` to the expected cache path if missing. Called
  from `dlkcache()`.

Bundled assets in the standalone build:

- `lara/assets/iPad13_4-24A446.signed.v4.json`
  (`6b3b592bcef4c1cb65581fefd2907193b1551f40a1825080d07cb83482e32ec5`, 18,318 B;
  a later signed revision of the same profile).
- `lara/assets/kernelcache.release.ipad13`
  (`6a7f75c046b7f8e4d6e6620ee58e4476a52e7b1b0e04667c3a289a54a4dfba59`,
  23,118,515 B; optional offline cache, not committed to this repo).

Filza and Cyanide cannot add bundle resources to their existing IPA layouts;
they embed the earlier signed profile and all 12 HWX templates as C arrays
instead (see [BUILD.md](BUILD.md#embedded-data-for-filza-and-cyanide)).

## Expected log markers

On a successful run with the PTOV fixes, expect lines of the form:

```text
(libkrw) PTOV table ready count=16 range0 pa=0x… va=0x… pages=0x… loads=61
(libkrw) socket page selected attempt=… va=0x… pa=0x8a467c000 alias=0x… loads=…
(libkrw) SOCKET_CARRIER ACTIVE page_pa=0x8a467c000 alias=0x… socket=0x… scratch=0x…
(libkrw) init done in 1906.8 ms
```

Exact addresses/timing vary per boot; key checks are that `PTOV table ready`
is present with `count=16`, the carrier reaches `SOCKET_CARRIER ACTIVE`, and
the selftest passes 64/32/16/8-bit reads, writes, and restore.
