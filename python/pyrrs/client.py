"""Network client for RRS pybridge plugin."""

from __future__ import annotations

import json
import socket
import threading
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Union


@dataclass
class FeedbackFrame:
    """One frame received from the RRS pybridge UDP feed."""

    t_ms: int = 0
    values: List[float] = field(default_factory=list)
    active: List[int] = field(default_factory=list)

    def __getitem__(self, idx: int) -> float:
        if 0 <= idx < len(self.values):
            return self.values[idx]
        return 0.0


class RRSClient:
    """Client for the RRS pybridge plugin.

    Parameters
    ----------
    udp_listen
        Address to bind for incoming telemetry. Default ``("0.0.0.0", 54321)``
        — must match the ``UdpPort`` in ``cfg/devices/pybridge/pybridge.xml``.
    tcp_target
        Address of the bridge's TCP control endpoint. Default
        ``("127.0.0.1", 54322)``.
    on_frame
        Optional callback invoked from the receiver thread on every feedback
        frame.
    """

    MAX_SIGNALS = 1000

    def __init__(
        self,
        udp_listen: tuple[str, int] = ("0.0.0.0", 54321),
        tcp_target: tuple[str, int] = ("127.0.0.1", 54322),
        on_frame: Optional[Callable[[FeedbackFrame], None]] = None,
    ) -> None:
        self._udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._udp.bind(udp_listen)

        self._tcp_target = tcp_target
        self._tcp: Optional[socket.socket] = None
        self._tcp_lock = threading.Lock()

        self._frame = FeedbackFrame()
        self._frame_lock = threading.Lock()
        self._on_frame = on_frame

        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._reader, name="pyrrs-udp", daemon=True
        )
        self._thread.start()

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def close(self) -> None:
        """Stop background threads and close sockets."""
        self._stop.set()
        try:
            self._udp.close()
        except OSError:
            pass
        with self._tcp_lock:
            if self._tcp is not None:
                try:
                    self._tcp.close()
                except OSError:
                    pass
                self._tcp = None

    @property
    def frame(self) -> FeedbackFrame:
        """Latest feedback frame (snapshot, safe to read from any thread)."""
        with self._frame_lock:
            return FeedbackFrame(
                t_ms=self._frame.t_ms,
                values=list(self._frame.values),
                active=list(self._frame.active),
            )

    def get(self, index: int) -> float:
        """Read a single feedback signal value by numeric index."""
        with self._frame_lock:
            if 0 <= index < len(self._frame.values):
                return self._frame.values[index]
        return 0.0

    def is_active(self, index: int) -> bool:
        """Whether the signal at ``index`` is marked active by RRS."""
        with self._frame_lock:
            return index in self._frame.active

    def send_control(self, mapping: Dict[Union[int, str], float]) -> None:
        """Push a batch of control_signals updates back to RRS.

        Keys may be either signal indices or strings parseable as int.
        Values must be numeric and are converted to ``float``.
        """
        payload = {"control": {str(int(k)): float(v) for k, v in mapping.items()}}
        line = (json.dumps(payload) + "\n").encode("utf-8")

        with self._tcp_lock:
            if self._tcp is None:
                self._tcp = socket.create_connection(
                    self._tcp_target, timeout=2.0
                )
                self._tcp.settimeout(None)
            try:
                self._tcp.sendall(line)
            except OSError:
                # reset and try once more
                try:
                    self._tcp.close()
                except OSError:
                    pass
                self._tcp = socket.create_connection(
                    self._tcp_target, timeout=2.0
                )
                self._tcp.sendall(line)

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------
    def _reader(self) -> None:
        while not self._stop.is_set():
            try:
                data, _ = self._udp.recvfrom(65535)
            except OSError:
                return

            try:
                msg = json.loads(data.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue

            values_field = msg.get("values", [])
            if isinstance(values_field, list):
                values = [float(x) for x in values_field]
            elif isinstance(values_field, dict):
                count = int(msg.get("count", self.MAX_SIGNALS))
                values = [0.0] * count
                for k, v in values_field.items():
                    try:
                        values[int(k)] = float(v)
                    except (ValueError, IndexError):
                        continue
            else:
                continue

            active = [int(x) for x in msg.get("active", []) if isinstance(x, int)]
            t_ms = int(msg.get("t", 0))

            with self._frame_lock:
                self._frame = FeedbackFrame(t_ms=t_ms, values=values, active=active)

            if self._on_frame is not None:
                try:
                    self._on_frame(self._frame)
                except Exception:  # noqa: BLE001
                    # never let user callback kill our reader
                    pass

    def __enter__(self) -> "RRSClient":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
