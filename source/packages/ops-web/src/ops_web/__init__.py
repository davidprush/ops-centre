"""ops-web: the read-only Ops Centre fleet page.

Serves one HTML page (plus its CSS, JS, a refresh fragment and a JSON view) built from the ``ops-collector`` cache.
Every route answers ``GET`` / ``HEAD`` only; every other verb gets ``405``. It binds to loopback only
(``127.0.0.1:8090`` by default), never writes to the collector's state folder, and passes everything it shows through
the ``ops_core`` scrubber. Importing it starts nothing and reads nothing.
"""

from __future__ import annotations

__version__ = "0.13.10"
SOURCE = f"ops-web {__version__}"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8090

__all__ = ["DEFAULT_HOST", "DEFAULT_PORT", "SOURCE", "__version__"]
