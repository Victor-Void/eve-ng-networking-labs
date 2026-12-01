#!/usr/bin/env python3
"""Preflight check for the generated labs — run this ON the EVE-NG box.

    python3 tools/eve/verify_eve.py
    python3 tools/eve/verify_eve.py --dir "/opt/unetlab/labs/EVE-NG Labs"

Catches, before you click anything in the GUI:

  * a qemu image the .unl files reference but the box does not have
  * an image whose name would be rejected by EVE's `^<template>-` rule
    (this is the PA-VM `pavm-*` trap) and prints the exact rename
  * a missing qemu template for a node's `template=`
  * a `template="linux"` node with no `firstmac` (EVE's PHP fatal, lab will
    not open at all)
  * any .unl that EVE's own `Lab` class refuses to parse

The last check is the important one: `unl_wrapper` is a different code path
from the GUI, so a .unl that `unl_wrapper` accepts can still fail to open.
This parses through the same PHP class the GUI uses.

Exit code 0 = ready to open. Anything else = fix the reported line.
Requires root (reads /opt/unetlab) and `php` for the parser check.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path("/opt/unetlab")
DEFAULT_DIR = BASE / "labs" / "EVE-NG Labs"
NEED_ROOT_FOR = ("addons", "html")


def template_names() -> set[str]:
    out = set()
    for arch in ("intel", "amd"):
        d = BASE / "html" / "templates" / arch
        if d.is_dir():
            out |= {p.stem for p in d.glob("*.yml")}
    return out


def image_dir(name: str) -> Path:
    return BASE / "addons" / "qemu" / name


def has_disk(d: Path) -> bool:
    return any(d.glob("virtioa*.qcow2"))


def check_static(labs_dir: Path) -> list[str]:
    problems: list[str] = []
    if not labs_dir.is_dir():
        return ["no lab directory at %s — pass --dir, or copy eve-labs/*.unl there"
                % labs_dir]
    files = sorted(labs_dir.glob("*.unl"))
    if not files:
        return ["no .unl files in %s" % labs_dir]

    templates = template_names()
    if not templates:
        print("  note: cannot read %s — run as root, skipping the template check"
              % (BASE / "html" / "templates"), file=sys.stderr)

    seen: dict[tuple[str, str], list[str]] = {}
    for f in files:
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError as exc:
            problems.append("%s: not valid XML (%s)" % (f.name, exc))
            continue

        for node in root.iter("node"):
            tpl, img = node.get("template"), node.get("image")
            name, kind = node.get("name"), node.get("type")

            if not tpl or not img:
                problems.append("%s/%s: missing template or image" % (f.name, name))
                continue

            seen.setdefault((tpl, img), []).append("%s/%s" % (f.name, name))

            if templates and tpl not in templates:
                problems.append("%s/%s: template %r is not on this box"
                                % (f.name, name, tpl))

            # EVE checkNodeImage() only accepts "^<template>-"
            if not img.startswith(tpl + "-"):
                tail = img.split("-", 1)[1] if "-" in img else "<version>"
                want = "%s-%s" % (tpl, tail)
                problems.append(
                    "%s/%s: image %r does not start with %r, so EVE drops it and the "
                    "node gets no disk.\n        fix: cd %s && mv %s %s"
                    % (f.name, name, img, tpl + "-", image_dir(""), img, want))

            d = image_dir(img)
            if not d.is_dir():
                problems.append("%s/%s: image directory %s does not exist"
                                % (f.name, name, d))
            elif kind == "qemu" and not has_disk(d):
                problems.append("%s/%s: %s has no virtioa*.qcow2" % (f.name, name, d))

            if tpl == "linux" and not node.get("firstmac"):
                problems.append(
                    "%s/%s: template=linux with no firstmac — EVE's __lab.php divides a "
                    "string by an int and the LAB WILL NOT OPEN" % (f.name, name))

    return problems


def check_php_parse(labs_dir: Path) -> list[str]:
    """Parse every .unl through EVE's own Lab class — the GUI's code path."""
    script = (
        "<?php\n"
        "require_once '%s';\n"
        "$ok = 0; $bad = 0;\n"
        "foreach (glob('%s/*.unl') as $f) {\n"
        "  try { $lab = new Lab($f, 0); $ok++; }\n"
        "  catch (Throwable $e) { $bad++; echo 'FAIL '.basename($f).': '.$e->getMessage().\"\\n\"; }\n"
        "}\n"
        "echo \"$ok ok, $bad failed\\n\";\n"
        "exit($bad ? 1 : 0);\n" % (BASE / "html" / "includes" / "init.php", labs_dir)
    )
    tmp = Path("/tmp/_eve_verify.php")
    tmp.write_text(script, encoding="utf-8")
    try:
        r = subprocess.run(["php", str(tmp)], capture_output=True, text=True)
    except FileNotFoundError:
        return ["php not found — cannot run the GUI parser check"]
    finally:
        tmp.unlink(missing_ok=True)

    if r.returncode == 0:
        print("  GUI parser: %s" % r.stdout.strip())
        return []
    fails = ["GUI parser rejected a lab: %s" % ln for ln in r.stdout.splitlines()
             if ln.startswith("FAIL")]
    return fails or ["GUI parser failed: %s" % (r.stderr.strip() or r.stdout.strip())]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Preflight the generated labs on EVE-NG.")
    ap.add_argument("--dir", default=str(DEFAULT_DIR), help="lab directory on this box")
    ap.add_argument("--skip-php", action="store_true", help="skip the GUI parser check")
    args = ap.parse_args(argv)

    # keep info lines and PROBLEM lines in order when the output is piped
    sys.stdout.reconfigure(line_buffering=True)

    labs_dir = Path(args.dir)
    print("labs:      %s (%d .unl)" % (labs_dir, len(list(labs_dir.glob("*.unl")))))

    problems = check_static(labs_dir)
    if not args.skip_php and labs_dir.is_dir():
        problems += check_php_parse(labs_dir)

    kvm = Path("/dev/kvm")
    print("kvm:       %s" % ("present" if kvm.exists() else "MISSING — no nested virt"))
    if not kvm.exists():
        problems.append("/dev/kvm missing — enable VT-x/EPT on the VMware VM and reboot")

    for p in problems:
        print("PROBLEM:", p, file=sys.stderr)
    if problems:
        print("\n%d problem(s) — fix these before opening the labs" % len(problems),
              file=sys.stderr)
        return 1

    print("\nready: open the EVE-NG GUI, the labs are in this folder.")
    print("boot check: start CORE1 in S1 — expect a telnet console within ~2 min.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
