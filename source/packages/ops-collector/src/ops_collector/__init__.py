"""ops-collector: polls the Ops Centre agents over ssh and keeps the fleet picture (read-only in 0.1.0).

Machine samples every 10 s while an Ops window is open and every 60 s otherwise; app health and the optional Grok Bot
status file every 5 minutes. State is written atomically (mode 0600) under the collector's
``~/Library/Application Support/ops-centre/``. No inbound port, no model calls. Importing it starts nothing.
"""

from __future__ import annotations

__version__ = "0.13.12"
LABEL = "net.secondbrain.ops-collector"

__all__ = ["LABEL", "__version__"]
