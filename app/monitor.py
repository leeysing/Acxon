"""Live system usage on Windows, without extra packages."""
import ctypes
import json
import shutil
import subprocess
from ctypes import wintypes

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_previous = None


class _Memory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD),
                ("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong),
                ("total_page", ctypes.c_ulonglong), ("free_page", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong), ("free_virtual", ctypes.c_ulonglong),
                ("free_extended", ctypes.c_ulonglong)]


def cpu_percent():
    """Busy share since the previous call (None on the first one)."""
    global _previous
    idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    now = tuple((t.dwHighDateTime << 32) | t.dwLowDateTime for t in (idle, kernel, user))
    before, _previous = _previous, now
    if not before:
        return None
    idle_d, kernel_d, user_d = (a - b for a, b in zip(now, before))
    total = kernel_d + user_d  # kernel time already includes idle time
    return max(0, min(100, round(100 * (total - idle_d) / total))) if total else None


def memory():
    status = _Memory()
    status.length = ctypes.sizeof(status)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    gib = 2**30
    return {"used": round((status.total - status.free) / gib, 1), "total": round(status.total / gib, 1),
            "percent": status.load}


def gpu():
    try:
        line = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10, check=True, creationflags=NO_WINDOW,
        ).stdout.splitlines()[0]
        util, used, total, temp, power = (part.strip() for part in line.split(","))
        return {"percent": int(util), "used": round(int(used) / 1024, 1), "total": round(int(total) / 1024, 1),
                "temp": int(temp), "power": round(float(power))}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def disks():
    result = []
    for letter in "CDE":
        try:
            usage = shutil.disk_usage(f"{letter}:\\")
        except OSError:
            continue
        result.append({"name": f"{letter}:", "free": round(usage.free / 2**30),
                       "percent": round(100 * usage.used / usage.total)})
    return result


def sample():
    return {"cpu": cpu_percent(), "ram": memory(), "gpu": gpu(), "disks": disks()}


_TOP = r"""
$gpu = @{}
(Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue).CounterSamples | ForEach-Object {
  if ($_.InstanceName -match '^pid_(\d+)_') { $gpu[[int]$Matches[1]] += $_.CookedValue }
}
$all = Get-Process | Select-Object Id, ProcessName, WorkingSet64
$all | ForEach-Object { [pscustomobject]@{ name = $_.ProcessName; ram = $_.WorkingSet64; vram = [double]$gpu[$_.Id] } } |
  Group-Object name | ForEach-Object { [pscustomobject]@{ name = $_.Name
    ram = ($_.Group | Measure-Object ram -Sum).Sum; vram = ($_.Group | Measure-Object vram -Sum).Sum } } |
  Sort-Object { $_.vram * 3 + $_.ram } -Descending | Select-Object -First 8 | ConvertTo-Json -Compress
"""


def top_processes():
    """The programs holding the most GPU memory and RAM. Takes a second or two."""
    try:
        out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _TOP],
                             capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW).stdout
        rows = json.loads(out)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return []
    rows = rows if isinstance(rows, list) else [rows]
    return [{"name": r["name"], "ram": round(r["ram"] / 2**30, 1), "vram": round(r["vram"] / 2**30, 1)} for r in rows]
