# Bootstrap and tweak injection on iPadOS 27.0.1 (iPad13,4)

This note records the assessment made while evaluating whether lara could be
extended into a more complete jailbreak-like environment. It describes what
the current lara/Filza/Cyanide stack can do, not a promise of future work.

## What lara provides here

lara is a **data-only kernel read/write toolbox** using the ANE exploit path:

- Arbitrary kernel read/write (`kread*` / `kwrite*`) over a kernel socket
  carrier after ANE bootstrap.
- KASLR slide and kernel base recovery.
- A `RemoteCall` facility that can call Objective-C methods in SpringBoard
  under lara's control.
- Post-exploit helper code used by Filza (VFS/APFS/PE/bridge, App Decrypt).
- `ds_supports_kcall()` is **false** in this port, and launchd stash paths are
  intentionally disabled.

It does **not** provide:

- `kcall` / arbitrary kernel code execution.
- PAC signing or PAC bypass.
- Kernel text/RO/SPTM/trustcache writes.
- Launchd persistence across reboot.
- Trustcache / AMFI / `csflags` bypass for arbitrary binaries or dylibs.
- A global dylib loader or tweak daemon that survives backgrounding/respring.

Filza uses lara only for long enough to issue sandbox extension tokens for `/`
and `/private/var` and cache them for the current boot. Cyanide uses lara as a
KRW backend for its features.

## Bootstrap / roothide assessment

The roothide Bootstrap package targets iOS 15.0–17.0 and ships its own
`basebin` / DarkSword kexploit components. It is not a drop-in addition to
lara and does not support iOS 27.0.1 (`24A446`):

- its bundled exploit does not match this kernel/build;
- it expects a kernel code-execution and PAC/trustcache environment that lara
  does not provide (`kcall` is unavailable, no RO/SPTM or trustcache writes);
- its bootstrap persistence model requires launchd takeover or a trusted
  launchd payload, which is outside the data-only scope.

So installing roothide Bootstrap as-is is not compatible with this setup. A
future bootstrap would need new kernel primitives and signing/persistence work
beyond what lara currently implements.

## Tweak injection

### What lara / RemoteCall can do

lara's SpringBoard RemoteCall support can run **compiled-in** tweak logic:

- swizzle methods to existing IMPs;
- make Objective-C calls in the target process;
- edit preferences, VFS files, and (with Filza-style helpers) APFS data;
- alter live state for the current process/session.

Limitations:

- Tweaks must be compiled into the injecting payload/client; there is no
  subsystem that loads arbitrary third-party `.dylib` files into arbitrary
  processes.
- State is not persistent: it is torn down on backgrounding/respring (and of
  course on reboot), so it is not an ElleKit/Substitute replacement.
- Only processes reachable through lara's RemoteCall path and available memory
  primitives are affected; it is not a system-wide loader.

### TrollFools-style per-app injection

TrollFools works at **install time**: it modifies an app's Mach-O/load commands
to add a dylib and relies on TrollStore/CoreTrust plus root/no-sandbox access
to install and run the modified app. Those prerequisites do not exist on
iPadOS 27.0.1, so TrollFools cannot be used as-is.

A per-app equivalent is technically possible within the current stack:

1. Use lara's App Decrypt / Filza helpers to obtain a decrypted app binary and
   inspect/repair its Mach-O load commands (e.g. ChOma or `insert_dylib`-style
   injection).
2. Add the desired dylib to the app bundle (`Frameworks/`) and rewrite the
   app's main binary to load it.
3. Re-sign/reinstall the modified IPA through SideInstaller.

Constraints:

- Only apps that can be decrypted and reinstalled with SideInstaller can be
  targeted; system apps and protected apps are not covered.
- Each app must be patched and reinstalled individually.
- It is still not system-wide injection and does not provide a persistent
  global tweak loader across all processes.
- The injected dylib's capabilities are limited to what the app can do with
  lara's existing data-only kernel access plus the app's own entitlements and
  sandbox state.

## Bottom line

- **Can do now:** kernel R/W, sandbox escape/token caching, Filza filesystem
  access, Cyanide features running on lara KRW, compiled-in SpringBoard
  RemoteCall tweaks for the active session.
- **Cannot do yet:** persistent jailbreak/bootstrap, global tweak injection,
  arbitrary `kcall`, PAC/SPTM/trustcache/AMFI bypass, or unmodified TrollFools
  installation.
