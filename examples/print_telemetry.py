"""Minimal demo: print speed and key pressures from a running RRS instance.

Prerequisites:
1. Build RRS with the pybridge plugin (it lives in simulator/pybridge).
2. Edit cfg/control-panel.xml::
       <Plugin>pybridge</Plugin>
       <ConfigDir>devices/pybridge</ConfigDir>
       <Allow>1</Allow>
3. Start a session in the simulator (any locomotive works; this example uses
   the VL60 signal preset).
4. Run this script:
       python example.py
"""

from __future__ import annotations

import time

from pyrrs import RRSClient
from pyrrs.signals import vl60 as sig


def main() -> None:
    with RRSClient() as rrs:
        try:
            while True:
                v_kmh = rrs.get(sig.CAB1_3SL2M_SPEED)
                p_bp  = rrs.get(sig.CAB1_PRESSURE_BP)
                p_er  = rrs.get(sig.CAB1_PRESSURE_ER)
                p_bc  = rrs.get(sig.CAB1_PRESSURE_BC)
                p_fl  = rrs.get(sig.CAB1_PRESSURE_FL)
                kme   = rrs.get(sig.CAB1_KM_MAIN_HANDLE_POS)
                print(
                    f"V={v_kmh:5.1f}  ТМ={p_bp:.2f}  УР={p_er:.2f}  "
                    f"ТЦ={p_bc:.2f}  ГР={p_fl:.2f}  KM={kme:+.1f}"
                )
                time.sleep(0.1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
