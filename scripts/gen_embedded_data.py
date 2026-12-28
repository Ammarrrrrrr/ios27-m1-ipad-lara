#!/usr/bin/env python3
"""Regenerate lara_embedded_data.m for the Filza and Cyanide integrations.

The integrations compile lara's HWX templates and the signed iPad13,4/24A446
profile into the dylib/app so SideInstaller does not need extra bundle entries.
The generated file is intentionally not committed to the patch repository; run
this script after applying the corresponding patch.

Example:
  python3 scripts/gen_embedded_data.py \
      --hwx-dir /path/to/FilzaJailed27-m1/lara_kexploit \
      --profile device/iPad13,4-24A446.signed.v4.json \
      --out /path/to/FilzaJailed27-m1/lara_embedded_data.m
"""

import argparse
from pathlib import Path

HWX_FILES = [
    ("kLara_f2leak_tpl_hwx", "f2leak_tpl.hwx"),
    ("kLara_f2leak_tpl_h13_hwx", "f2leak_tpl_h13.hwx"),
    ("kLara_f2leak_tpl_h14_hwx", "f2leak_tpl_h14.hwx"),
    ("kLara_f2leak_tpl_h15_hwx", "f2leak_tpl_h15.hwx"),
    ("kLara_f2leak_tpl_h16_hwx", "f2leak_tpl_h16.hwx"),
    ("kLara_f2leak_tpl_h18_hwx", "f2leak_tpl_h18.hwx"),
]

LEAK_FILES = [
    ("kLara_leak23_hwx", "leak23.hwx"),
    ("kLara_leak23_h13_hwx", "leak23_h13.hwx"),
    ("kLara_leak23_h14_hwx", "leak23_h14.hwx"),
    ("kLara_leak23_h15_hwx", "leak23_h15.hwx"),
    ("kLara_leak23_h16_hwx", "leak23_h16.hwx"),
    ("kLara_leak23_h18_hwx", "leak23_h18.hwx"),
]


def emit_array(out, symbol: str, data: bytes) -> None:
    out.write(f"const unsigned char {symbol}[] = {{\n")
    for offset in range(0, len(data), 16):
        chunk = data[offset:offset + 16]
        out.write("    " + ", ".join(f"0x{b:02x}" for b in chunk) + ",\n")
    out.write("};\n")
    out.write(f"const unsigned long {symbol}_len = {len(data)};\n\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--hwx-dir",
        required=True,
        type=Path,
        help="directory containing the 12 lara .hwx templates",
    )
    parser.add_argument(
        "--profile",
        required=True,
        type=Path,
        help="signed iPad13,4/24A446 profile JSON to embed byte-for-byte",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="output .m path (e.g. lara_embedded_data.m)",
    )
    parser.add_argument(
        "--header",
        default="lara_embedded_data.h",
        help="header name used in the generated #import (default: lara_embedded_data.h)",
    )
    args = parser.parse_args()

    entries = [(symbol, args.hwx_dir / name) for symbol, name in HWX_FILES]
    entries.append(("kLara_profile_json", args.profile))
    entries.extend((symbol, args.hwx_dir / name) for symbol, name in LEAK_FILES)

    missing = [str(path) for _, path in entries if not path.is_file()]
    if missing:
        parser.error("missing input file(s):\n  " + "\n  ".join(missing))

    with args.out.open("w", encoding="ascii", newline="\n") as out:
        out.write(f'#import "{args.header}"\n\n')
        for symbol, path in entries:
            emit_array(out, symbol, path.read_bytes())

    total = sum(path.stat().st_size for _, path in entries)
    print(f"wrote {args.out} ({total} input bytes, {len(entries)} arrays)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
