"""Native macOS readings through libSystem (``sysctlbyname``, ``host_statistics``): no subprocess per sample.

Every function returns ``None`` when the call is unavailable or fails (another OS, a sandbox), and the caller then
uses the subprocess probe in ``probes``. Nothing here writes, listens or needs privileges.
"""

from __future__ import annotations

import ctypes
import sys
import threading
from typing import Any

HOST_CPU_LOAD_INFO = 3
HOST_VM_INFO64 = 4
_LOCK = threading.Lock()
_LIB: dict[str, Any] = {}


class _XswUsage(ctypes.Structure):
    _fields_ = [("total", ctypes.c_uint64), ("avail", ctypes.c_uint64), ("used", ctypes.c_uint64),
                ("pagesize", ctypes.c_uint32), ("encrypted", ctypes.c_bool)]


class _Timeval(ctypes.Structure):
    _fields_ = [("sec", ctypes.c_long), ("usec", ctypes.c_int32)]


class _VmStats64(ctypes.Structure):
    _fields_ = [("free_count", ctypes.c_uint32), ("active_count", ctypes.c_uint32),
                ("inactive_count", ctypes.c_uint32), ("wire_count", ctypes.c_uint32),
                ("zero_fill_count", ctypes.c_uint64), ("reactivations", ctypes.c_uint64),
                ("pageins", ctypes.c_uint64), ("pageouts", ctypes.c_uint64), ("faults", ctypes.c_uint64),
                ("cow_faults", ctypes.c_uint64), ("lookups", ctypes.c_uint64), ("hits", ctypes.c_uint64),
                ("purges", ctypes.c_uint64), ("purgeable_count", ctypes.c_uint32),
                ("speculative_count", ctypes.c_uint32), ("decompressions", ctypes.c_uint64),
                ("compressions", ctypes.c_uint64), ("swapins", ctypes.c_uint64), ("swapouts", ctypes.c_uint64),
                ("compressor_page_count", ctypes.c_uint32), ("throttled_count", ctypes.c_uint32),
                ("external_page_count", ctypes.c_uint32), ("internal_page_count", ctypes.c_uint32),
                ("total_uncompressed_pages_in_compressor", ctypes.c_uint64)]


def _lib() -> Any:
    with _LOCK:
        if "lib" not in _LIB:
            lib = None
            if sys.platform == "darwin":
                try:
                    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
                    lib.mach_host_self.restype = ctypes.c_uint32
                    _LIB["host"] = lib.mach_host_self()
                except (OSError, AttributeError):
                    lib = None
            _LIB["lib"] = lib
        return _LIB["lib"]


def _sysctl(name: str, out: Any) -> bool:
    lib = _lib()
    if lib is None:
        return False
    size = ctypes.c_size_t(ctypes.sizeof(out))
    try:
        rc = lib.sysctlbyname(name.encode(), ctypes.byref(out), ctypes.byref(size), None, ctypes.c_size_t(0))
    except (OSError, AttributeError, ctypes.ArgumentError):
        return False
    return bool(rc == 0)


def swap_used_mb() -> float | None:
    x = _XswUsage()
    return round(x.used / 1048576, 2) if _sysctl("vm.swapusage", x) else None


def memsize_bytes() -> int | None:
    v = ctypes.c_uint64()
    return int(v.value) if _sysctl("hw.memsize", v) and v.value > 0 else None


def boot_time() -> int | None:
    tv = _Timeval()
    return int(tv.sec) if _sysctl("kern.boottime", tv) and tv.sec > 0 else None


def page_size() -> int | None:
    v = ctypes.c_int64()
    return int(v.value) if _sysctl("hw.pagesize", v) and v.value > 0 else None


def _host_stats(flavor: int, buf: Any, fn: str) -> bool:
    lib = _lib()
    if lib is None:
        return False
    count = ctypes.c_uint32(ctypes.sizeof(buf) // 4)
    try:
        rc = getattr(lib, fn)(ctypes.c_uint32(_LIB["host"]), ctypes.c_int(flavor), ctypes.byref(buf),
                              ctypes.byref(count))
    except (OSError, AttributeError, KeyError, ctypes.ArgumentError):
        return False
    return bool(rc == 0)


def ram_mb() -> tuple[float, float] | None:
    """(used, total) MB: active + wired + compressor pages, as ``vm_stat`` reports them."""
    vm, total, page = _VmStats64(), memsize_bytes(), page_size()
    if total is None or page is None or not _host_stats(HOST_VM_INFO64, vm, "host_statistics64"):
        return None
    used = (vm.active_count + vm.wire_count + vm.compressor_page_count) * page / 1048576
    total_mb = total / 1048576
    return round(min(used, total_mb), 1), round(total_mb, 1)


def cpu_ticks() -> tuple[int, int] | None:
    """(busy, total) CPU ticks since boot, all cores (user + system + nice are busy)."""
    t = (ctypes.c_uint32 * 4)()
    if not _host_stats(HOST_CPU_LOAD_INFO, t, "host_statistics"):
        return None
    user, system, idle, nice = (int(x) for x in t)
    return user + system + nice, user + system + idle + nice


def cpu_pct_between(a: tuple[int, int] | None, b: tuple[int, int] | None) -> float | None:
    if a is None or b is None or b[1] <= a[1]:
        return None
    return round(max(0.0, min(100.0, 100.0 * (b[0] - a[0]) / (b[1] - a[1]))), 1)
