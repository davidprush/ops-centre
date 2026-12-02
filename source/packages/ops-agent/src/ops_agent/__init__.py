"""ops-agent: the per-Mac Ops Centre agent (read-only).

``ops-agent sample --json`` prints one ``ops-machine/1`` document, ``health --json`` collects app health with a
2-second limit per app, and ``act`` always refuses. The agent never listens on a port; the collector reaches it over
ssh with a restricted key. Importing this package starts nothing: no threads, no sockets, no files written.
"""

from __future__ import annotations

__version__ = "0.11.0"
LABEL = "net.secondbrain.ops-agent"

__all__ = ["LABEL", "__version__"]
