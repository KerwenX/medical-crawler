"""Hardware detection for auto-configuring concurrency.

Detects CPU count and available memory, then computes a recommended
concurrency level for I/O-bound Playwright crawling.

Two modes:
  auto         — aggressive, for dedicated crawl machines
  conservative — leaves headroom for daily work alongside the crawl

Each Playwright page uses ~100-200 MB. A chromium browser instance
needs ~1 GB baseline.
"""

from __future__ import annotations

import os
import sys


def detect_cpu_count() -> int:
    """Logical CPU core count, clamped to [1, 64]."""
    try:
        n = os.cpu_count()
        if n is not None and n > 0:
            return min(n, 64)
    except Exception:
        pass
    return 4


def detect_memory_gb() -> float:
    """Available physical memory in GB. Returns 4.0 on failure."""
    if sys.platform == "win32":
        return _detect_memory_windows()
    return _detect_memory_posix()


def _detect_memory_windows() -> float:
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
        return mem.ullAvailPhys / (1024 ** 3)
    except Exception:
        return 4.0


def _detect_memory_posix() -> float:
    try:
        import resource
        # On Linux, get resident set limit or available memory
        rusage = resource.getrusage(resource.RUSAGE_SELF)
        # Fallback: read /proc/meminfo
        try:
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemAvailable"):
                        parts = line.split()
                        kb = int(parts[1])
                        return kb / (1024 * 1024)
        except Exception:
            pass
    except Exception:
        pass
    return 4.0


def suggest_concurrency(
    cpu_count: int | None = None,
    memory_gb: float | None = None,
    mode: str = "auto",
) -> int:
    """Suggest a concurrency level for I/O-bound crawling.

    Modes:
      auto         — 2x CPU,  5 pages/GB, floor 4,  cap 32
      conservative — 1x CPU,  3 pages/GB, floor 2,  cap 16

    Returns:
        int — suggested concurrency.
    """
    cpu = cpu_count or detect_cpu_count()
    mem = memory_gb or detect_memory_gb()

    if mode == "conservative":
        cpu_mult, mem_pages_per_gb, floor_val, cap_val = 1, 3, 2, 16
    else:
        cpu_mult, mem_pages_per_gb, floor_val, cap_val = 2, 5, 4, 32

    concurrency = min(cpu_mult * cpu, int(mem * mem_pages_per_gb))
    return max(floor_val, min(concurrency, cap_val))


def hardware_summary(mode: str = "auto") -> str:
    """Human-readable summary of detected hardware and suggestion."""
    cpu = detect_cpu_count()
    mem = detect_memory_gb()
    concurrency = suggest_concurrency(cpu, mem, mode=mode)
    return (
        f"CPU cores={cpu}, available memory={mem:.1f} GB, "
        f"mode={mode}, suggested concurrency={concurrency}"
    )
