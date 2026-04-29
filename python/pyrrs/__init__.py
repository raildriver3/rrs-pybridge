"""pyrrs - thin Python client for the RRS pybridge plugin.

Connects over UDP (telemetry) and TCP (control) to a running RRS instance
that has the ``pybridge`` plugin loaded as control panel. See
``simulator/pybridge/README.md`` in the RRS repo for the protocol.

Example
-------

    from pyrrs import RRSClient
    from pyrrs.signals import vl60 as sig

    rrs = RRSClient()
    while True:
        v   = rrs.get(sig.CAB1_3SL2M_SPEED)
        bp  = rrs.get(sig.CAB1_PRESSURE_BP)
        print(f"{v:5.1f} км/ч  ТМ={bp:.2f} МПа")
"""

from .client import RRSClient, FeedbackFrame

__all__ = ["RRSClient", "FeedbackFrame"]
__version__ = "0.1.0"
