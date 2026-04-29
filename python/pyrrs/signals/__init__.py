"""Per-locomotive signal index presets for ``feedback_signals_t``.

The pybridge plugin is universal — it streams the raw 1000-element array
without naming. These modules provide the index → name mapping defined in
the corresponding RRS addon (e.g. ``addons/vl60/vl60-equipment/include/
vl60-signals.h``) so user code does not have to hardcode magic numbers.
"""

from . import vl60  # noqa: F401

__all__ = ["vl60"]
