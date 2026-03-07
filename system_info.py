"""System information collector for CPU, memory, temperature, etc."""

import psutil
import os
import glob


def get_cpu_usage() -> dict:
    """Get CPU usage per core and overall."""
    per_core = psutil.cpu_percent(interval=None, percpu=True)
    overall = psutil.cpu_percent(interval=None)
    freq = psutil.cpu_freq()
    return {
        "overall": overall,
        "per_core": per_core,
        "freq_current": freq.current if freq else 0,
        "freq_max": freq.max if freq else 0,
        "core_count": psutil.cpu_count(logical=True),
    }


def get_cpu_temperature() -> dict:
    """Get CPU temperature from multiple sources."""
    temps = {"package": None, "cores": []}

    # Try psutil sensors_temperatures first
    try:
        sensor_temps = psutil.sensors_temperatures()
        if sensor_temps:
            for name, entries in sensor_temps.items():
                if name in ("coretemp", "k10temp", "zenpower"):
                    for entry in entries:
                        if "package" in entry.label.lower() or "tctl" in entry.label.lower():
                            temps["package"] = entry.current
                        elif "core" in entry.label.lower():
                            temps["cores"].append(entry.current)
                    if temps["package"] is None and temps["cores"]:
                        temps["package"] = max(temps["cores"])
                    break
    except Exception:
        pass

    # Fallback: read hwmon sysfs directly
    if temps["package"] is None:
        try:
            for hwmon in glob.glob("/sys/class/hwmon/hwmon*"):
                name_file = os.path.join(hwmon, "name")
                if os.path.exists(name_file):
                    with open(name_file) as f:
                        name = f.read().strip()
                    if name in ("coretemp", "k10temp"):
                        for temp_input in sorted(glob.glob(os.path.join(hwmon, "temp*_input"))):
                            with open(temp_input) as f:
                                val = int(f.read().strip()) / 1000.0
                            label_file = temp_input.replace("_input", "_label")
                            label = ""
                            if os.path.exists(label_file):
                                with open(label_file) as f:
                                    label = f.read().strip().lower()
                            if "package" in label or temps["package"] is None:
                                if "package" in label:
                                    temps["package"] = val
                                elif "core" in label:
                                    temps["cores"].append(val)
                        if temps["package"] is None and temps["cores"]:
                            temps["package"] = max(temps["cores"])
                        break
        except Exception:
            pass

    return temps


def get_memory_usage() -> dict:
    """Get RAM usage."""
    mem = psutil.virtual_memory()
    return {
        "total_gb": mem.total / (1024 ** 3),
        "used_gb": mem.used / (1024 ** 3),
        "percent": mem.percent,
    }


def get_power_usage() -> dict:
    """Get power consumption from RAPL (Running Average Power Limit)."""
    power = {"package": None, "cores": None}

    rapl_base = "/sys/class/powercap"
    if not os.path.exists(rapl_base):
        return power

    try:
        for domain in sorted(glob.glob(os.path.join(rapl_base, "intel-rapl:*"))):
            name_file = os.path.join(domain, "name")
            energy_file = os.path.join(domain, "energy_uj")
            if os.path.exists(name_file) and os.path.exists(energy_file):
                with open(name_file) as f:
                    name = f.read().strip()
                with open(energy_file) as f:
                    energy = int(f.read().strip())
                if name == "package-0":
                    power["package"] = energy
                elif name == "core":
                    power["cores"] = energy
    except PermissionError:
        pass

    return power


class PowerTracker:
    """Track power consumption over time using RAPL energy counters."""

    def __init__(self):
        self._last_energy = None
        self._last_time = None

    def get_watts(self) -> float | None:
        import time
        current = get_power_usage()
        current_time = time.time()

        if current["package"] is None:
            return None

        current_energy = current["package"]

        if self._last_energy is not None and self._last_time is not None:
            dt = current_time - self._last_time
            if dt > 0:
                # energy_uj is in microjoules
                de = current_energy - self._last_energy
                if de < 0:  # counter wrapped
                    de += 2**32
                watts = (de / 1_000_000.0) / dt
                self._last_energy = current_energy
                self._last_time = current_time
                return round(watts, 1)

        self._last_energy = current_energy
        self._last_time = current_time
        return None


def get_network_usage() -> dict:
    """Get network I/O counters."""
    net = psutil.net_io_counters()
    return {
        "bytes_sent": net.bytes_sent,
        "bytes_recv": net.bytes_recv,
    }


def get_ip_address() -> str:
    """Get the primary local IP address."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return ""


def get_disk_usage(path: str = "/") -> dict:
    """Get disk usage for the given mount point."""
    disk = psutil.disk_usage(path)
    return {
        "total_gb": disk.total / (1024 ** 3),
        "used_gb": disk.used / (1024 ** 3),
        "percent": disk.percent,
    }


def get_uptime() -> str:
    """Get system uptime as human-readable string."""
    import time
    boot_time = psutil.boot_time()
    uptime_sec = int(time.time() - boot_time)
    days = uptime_sec // 86400
    hours = (uptime_sec % 86400) // 3600
    mins = (uptime_sec % 3600) // 60
    if days > 0:
        return f"{days}d {hours}h {mins}m"
    return f"{hours}h {mins}m"
