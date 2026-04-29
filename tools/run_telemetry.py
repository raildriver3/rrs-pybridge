#!/usr/bin/env python3
"""run_telemetry.py — one-shot demo.

Installs the pybridge plugin into the given RRS install (idempotent),
launches RRS, and starts printing speed/pressures from a connected
``RRSClient``. Stops everything cleanly on Ctrl+C.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO = HERE.parent

sys.path.insert(0, str(REPO / "python"))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("rrs_root", type=Path,
                   help="path to your RRS install")
    p.add_argument("--no-launch", action="store_true",
                   help="don't start RRS (assumes it's already running)")
    args = p.parse_args()

    # 1. install (this also patches control-panel.xml + drops pybridge.dll/.so)
    subprocess.check_call([
        sys.executable, str(HERE / "install.py"), str(args.rrs_root),
        *(() if args.no_launch else ("--launch",)),
    ])

    # 2. wait for RRS to come up
    print("[run_telemetry] waiting 5s for RRS to start streaming…")
    time.sleep(5)

    # 3. connect and print
    from pyrrs import RRSClient
    from pyrrs.signals import vl60 as sig

    with RRSClient() as rrs:
        try:
            while True:
                v   = rrs.get(sig.CAB1_3SL2M_SPEED)
                bp  = rrs.get(sig.CAB1_PRESSURE_BP)
                er  = rrs.get(sig.CAB1_PRESSURE_ER)
                bc  = rrs.get(sig.CAB1_PRESSURE_BC)
                fl  = rrs.get(sig.CAB1_PRESSURE_FL)
                kme = rrs.get(sig.CAB1_KM_MAIN_HANDLE_POS)
                print(f"V={v:5.1f}  ТМ={bp:.2f}  УР={er:.2f}  ТЦ={bc:.2f}  ГР={fl:.2f}  KM={kme:+.1f}")
                time.sleep(0.2)
        except KeyboardInterrupt:
            print("\n[run_telemetry] bye")


if __name__ == "__main__":
    main()
