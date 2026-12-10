"""Compare two build-book outputs file by file (HF-DEC-001 parity evidence).

Usage: python3 scripts/compare_builds.py BEFORE_DIR AFTER_DIR [--allow OLD=NEW ...]

Each file is compared by SHA-256; a ZIP or DOCX is compared member by member. A text member that
differs only by the allowed replacements (for example the toolkit version) is reported as
"equal after replacements". A checksum list (``SHA256SUMS.txt``) is compared without the lines of
files already reported equal after replacements, since their digests must change with them. The
exit code is 1 if any other difference remains.
"""

from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import sys
import zipfile


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _normalise(data: bytes, allow: list[tuple[bytes, bytes]]) -> bytes:
    for old, new in allow:
        data = data.replace(old, new)
    return data


def _compare_bytes(name: str, a: bytes, b: bytes, allow, report: list[str]) -> bool:
    if a == b:
        return True
    if zipfile.is_zipfile(io.BytesIO(a)) and zipfile.is_zipfile(io.BytesIO(b)):
        za, zb = zipfile.ZipFile(io.BytesIO(a)), zipfile.ZipFile(io.BytesIO(b))
        names_a, names_b = set(za.namelist()), set(zb.namelist())
        ok = names_a == names_b
        if not ok:
            report.append(f"- `{name}`: members differ: only before {sorted(names_a - names_b)[:5]}, "
                          f"only after {sorted(names_b - names_a)[:5]}")
        for member in sorted(names_a & names_b):
            ok = _compare_bytes(f"{name}!{member}", za.read(member), zb.read(member), allow, report) and ok
        if ok:
            report.append(f"- `{name}`: archive bytes differ, every member equal after replacements")
        return ok
    if _normalise(a, allow) == _normalise(b, allow):
        report.append(f"- `{name}`: equal after replacements")
        return True
    report.append(f"- `{name}`: DIFFERENT ({len(a)} B before, {len(b)} B after)")
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--allow", action="append", default=[], help="OLD=NEW text replacement")
    args = parser.parse_args(argv)
    allow = [tuple(item.encode().split(b"=", 1)) for item in args.allow]
    files_a = {p.relative_to(args.before).as_posix() for p in args.before.rglob("*") if p.is_file()}
    files_b = {p.relative_to(args.after).as_posix() for p in args.after.rglob("*") if p.is_file()}
    report: list[str] = []
    ok = files_a == files_b
    if not ok:
        report.append(f"- file sets differ: only before {sorted(files_a - files_b)}, "
                      f"only after {sorted(files_b - files_a)}")
    identical = 0
    replaced: set[str] = set()
    sums = [name for name in sorted(files_a & files_b) if name.endswith("SHA256SUMS.txt")]
    for name in sorted(files_a & files_b):
        if name in sums:
            continue
        a, b = (args.before / name).read_bytes(), (args.after / name).read_bytes()
        if a == b:
            identical += 1
            continue
        before = len(report)
        same = _compare_bytes(name, a, b, allow, report)
        ok = same and ok
        if same and len(report) > before:
            replaced.add(Path(name).name)
    for name in sums:
        a, b = (args.before / name).read_bytes(), (args.after / name).read_bytes()
        if a == b:
            identical += 1
            continue
        keep = lambda data: b"\n".join(
            line for line in data.splitlines()
            if line.split()[-1:] and line.split()[-1].lstrip(b"*").decode() not in replaced)
        if keep(a) == keep(b):
            report.append(f"- `{name}`: equal apart from the digests of {sorted(replaced)}")
        else:
            report.append(f"- `{name}`: DIFFERENT")
            ok = False
    print(f"### Build parity: {identical} of {len(files_a & files_b)} files byte-identical")
    print()
    print("\n".join(report) if report else "Every file is byte-identical.")
    print()
    print("Result: " + ("no difference beyond the allowed replacements" if ok else "DIFFERENCES FOUND"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
