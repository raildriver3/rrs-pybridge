#!/usr/bin/env python3
"""install.py — drop-in installer for the pybridge RRS plugin.

Copies the right ``pybridge.{dll,so}`` for the host platform into the RRS
``plugins/`` folder, lays down the default ``cfg/devices/pybridge/pybridge.xml``,
and rewrites ``cfg/control-panel.xml`` so RRS loads pybridge as the active
control panel on the next launch. Optionally launches RRS afterwards.

Usage::

    python install.py /path/to/RRS                  # auto-detect platform
    python install.py /path/to/RRS --launch         # also start RRS
    python install.py /path/to/RRS --plugin custom.dll
    python install.py --uninstall /path/to/RRS      # disable pybridge

If you pass no path, the script checks the current directory and a few common
spots (``C:/Program Files/RRS``, ``D:/Games/RRS``, ``~/RRS``).
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent

PREBUILT_LINUX   = REPO_ROOT / "prebuilt" / "linux-x86_64-qt6" / "pybridge.so"
PREBUILT_WIN     = REPO_ROOT / "prebuilt" / "windows-x86_64-qt6" / "pybridge.dll"
DEFAULT_CFG_XML  = REPO_ROOT / "plugin" / "cfg" / "pybridge.xml"

CANDIDATE_RRS_DIRS = [
    Path.cwd(),
    Path.home() / "RRS",
    Path("C:/Program Files/RRS"),
    Path("C:/Games/RRS"),
    Path("D:/Games/RRS"),
]


def detect_rrs_root(explicit: Path | None) -> Path:
    """Return a directory that looks like an RRS install."""
    if explicit:
        if not explicit.exists():
            sys.exit(f"[install.py] '{explicit}' does not exist")
        return explicit

    for cand in CANDIDATE_RRS_DIRS:
        if (cand / "cfg" / "control-panel.xml").exists():
            print(f"[install.py] auto-detected RRS at {cand}")
            return cand

    sys.exit(
        "[install.py] cannot auto-detect RRS install. "
        "Pass the path: python install.py /path/to/RRS"
    )


def pick_prebuilt(custom: Path | None) -> Path:
    if custom:
        if not custom.exists():
            sys.exit(f"[install.py] custom plugin '{custom}' not found")
        return custom

    system = platform.system()
    if system == "Windows":
        if not PREBUILT_WIN.exists():
            sys.exit(
                "[install.py] no prebuilt windows pybridge.dll in "
                f"{PREBUILT_WIN}. Download it from the GitHub Actions "
                "artefacts of this repo or build locally."
            )
        return PREBUILT_WIN
    if system == "Linux":
        if not PREBUILT_LINUX.exists():
            sys.exit(
                f"[install.py] no prebuilt linux pybridge.so in {PREBUILT_LINUX}"
            )
        return PREBUILT_LINUX
    sys.exit(f"[install.py] unsupported platform: {system}")


def copy_with_log(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    print(f"[install.py] {src.name} -> {dst}")


def patch_control_panel(rrs: Path, *, enable: bool) -> None:
    """Set <Plugin>pybridge</Plugin> + <Allow>1</Allow> in control-panel.xml."""
    cp = rrs / "cfg" / "control-panel.xml"
    if not cp.exists():
        sys.exit(f"[install.py] {cp} not found, is this really an RRS install?")

    tree = ET.parse(cp)
    root = tree.getroot()
    panel = root.find("ControlPanel")
    if panel is None:
        panel = ET.SubElement(root, "ControlPanel")

    def _set(tag: str, value: str) -> None:
        node = panel.find(tag)
        if node is None:
            node = ET.SubElement(panel, tag)
        node.text = value

    if enable:
        _set("Allow",           "1")
        _set("Plugin",          "pybridge")
        _set("ConfigDir",       "devices/pybridge")
        _set("RequestInterval", "20")
        if panel.find("Vehicle") is None:
            _set("Vehicle", "0")
    else:
        _set("Allow", "0")

    # backup once
    backup = cp.with_suffix(".xml.bak")
    if not backup.exists():
        shutil.copy2(cp, backup)
        print(f"[install.py] backup -> {backup}")

    tree.write(cp, encoding="UTF-8", xml_declaration=True)
    print(f"[install.py] patched {cp}")


def install(rrs: Path, plugin_path: Path) -> None:
    plugins_dir = rrs / "plugins"
    plugins_dir.mkdir(exist_ok=True)
    copy_with_log(plugin_path, plugins_dir / plugin_path.name)

    cfg_dst = rrs / "cfg" / "devices" / "pybridge" / "pybridge.xml"
    if not cfg_dst.exists():
        copy_with_log(DEFAULT_CFG_XML, cfg_dst)
    else:
        print(f"[install.py] keep existing {cfg_dst}")

    patch_control_panel(rrs, enable=True)
    print("[install.py] OK — pybridge installed")


def uninstall(rrs: Path) -> None:
    patch_control_panel(rrs, enable=False)
    print("[install.py] OK — pybridge disabled (files kept)")


def maybe_launch_rrs(rrs: Path) -> None:
    candidates = [
        rrs / "bin" / "RRS.exe",
        rrs / "bin" / "RRS",
        rrs / "RRS.exe",
        rrs / "RRS",
    ]
    for exe in candidates:
        if exe.exists():
            print(f"[install.py] launching {exe}")
            subprocess.Popen([str(exe)], cwd=str(exe.parent))
            return
    print("[install.py] RRS executable not found — start it yourself")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("rrs_root", nargs="?", type=Path,
                   help="path to your RRS install (root that contains cfg/ and bin/)")
    p.add_argument("--plugin", type=Path,
                   help="path to a custom pybridge.dll/.so (overrides prebuilt/)")
    p.add_argument("--uninstall", action="store_true",
                   help="disable pybridge in control-panel.xml (keeps files)")
    p.add_argument("--launch", action="store_true",
                   help="start RRS after installing")
    args = p.parse_args()

    rrs = detect_rrs_root(args.rrs_root)

    if args.uninstall:
        uninstall(rrs)
        return

    install(rrs, pick_prebuilt(args.plugin))

    if args.launch:
        maybe_launch_rrs(rrs)


if __name__ == "__main__":
    main()
