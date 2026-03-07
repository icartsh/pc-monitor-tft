#!/usr/bin/env python3
"""PC Monitor TFT - System stats on CYX/AceMagic USB TFT display (320x170).

Usage:
    sudo python3 main.py                # Run monitor
    sudo python3 main.py --preview      # Save preview PNG only
"""

import json
import os
import sys
import time
import signal
import argparse

from system_info import (
    get_cpu_usage, get_cpu_temperature, get_memory_usage,
    get_network_usage, get_uptime, get_ip_address, get_disk_usage,
    PowerTracker,
)
from renderer import render_frame, image_to_rgb565_list, SCREEN_WIDTH, SCREEN_HEIGHT
from display import TftDisplay

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def load_config() -> dict:
    config_path = os.path.join(SCRIPT_DIR, "config.json")
    with open(config_path) as f:
        return json.load(f)


def collect_stats(power_tracker: PowerTracker, net_tracker: dict) -> dict:
    cpu = get_cpu_usage()
    temp = get_cpu_temperature()
    mem = get_memory_usage()
    power_w = power_tracker.get_watts()
    net = get_network_usage()
    uptime = get_uptime()

    now = time.time()
    upload_speed = 0
    download_speed = 0
    if net_tracker.get("last_time"):
        dt = now - net_tracker["last_time"]
        if dt > 0:
            upload_speed = (net["bytes_sent"] - net_tracker.get("last_sent", 0)) / dt
            download_speed = (net["bytes_recv"] - net_tracker.get("last_recv", 0)) / dt
    net_tracker["last_time"] = now
    net_tracker["last_sent"] = net["bytes_sent"]
    net_tracker["last_recv"] = net["bytes_recv"]

    return {
        "cpu": cpu,
        "temperature": temp,
        "memory": mem,
        "power_watts": power_w,
        "network": {
            "upload_speed": max(0, upload_speed),
            "download_speed": max(0, download_speed),
        },
        "uptime": uptime,
        "ip_address": get_ip_address(),
        "disk": get_disk_usage(),
    }


def run_preview(config: dict):
    import psutil
    psutil.cpu_percent(interval=None, percpu=True)
    power_tracker = PowerTracker()
    net_tracker = {}
    collect_stats(power_tracker, net_tracker)
    time.sleep(1)

    stats = collect_stats(power_tracker, net_tracker)
    img = render_frame(stats, config["theme"])

    preview_path = os.path.join(SCRIPT_DIR, "preview.png")
    img.save(preview_path)
    print(f"Preview saved: {preview_path} ({SCREEN_WIDTH}x{SCREEN_HEIGHT})")
    print(f"CPU: {stats['cpu']['overall']:.1f}%  "
          f"Temp: {stats['temperature'].get('package', 'N/A')}°C  "
          f"RAM: {stats['memory']['percent']:.0f}%  "
          f"Power: {stats.get('power_watts', 'N/A')}W")


def run_monitor(config: dict):
    import psutil

    interval = config.get("update_interval", 2.0)

    print(f"PC Monitor TFT ({SCREEN_WIDTH}x{SCREEN_HEIGHT})")
    print(f"Update interval: {interval}s")

    disp = TftDisplay()
    try:
        disp.open()
        print("Display connected.")
    except Exception as e:
        print(f"ERROR: {e}")
        print("Make sure the display is connected and run with sudo.")
        sys.exit(1)

    # Keep landscape orientation - display is physically mounted as portrait
    disp.set_orientation(portrait=False)
    time.sleep(0.1)

    # Initialize sensors
    psutil.cpu_percent(interval=None, percpu=True)
    power_tracker = PowerTracker()
    net_tracker = {}
    collect_stats(power_tracker, net_tracker)

    running = True

    def handle_signal(sig, frame):
        nonlocal running
        print("\nStopping...")
        running = False

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    print("Monitoring started. Ctrl+C to stop.")

    frame_count = 0
    last_heartbeat = 0

    while running:
        try:
            now = time.time()

            # Heartbeat every second
            if now - last_heartbeat >= 1.0:
                disp.heartbeat()
                last_heartbeat = now

            stats = collect_stats(power_tracker, net_tracker)
            img = render_frame(stats, config["theme"])
            pixels = image_to_rgb565_list(img)
            disp.redraw(pixels)

            frame_count += 1
            if frame_count % 10 == 0:
                pkg = stats["temperature"].get("package", "?")
                print(f"[{frame_count}] CPU:{stats['cpu']['overall']:.0f}% "
                      f"T:{pkg}°C RAM:{stats['memory']['percent']:.0f}% "
                      f"P:{stats.get('power_watts', 'N/A')}W")

            time.sleep(interval)

        except Exception as e:
            print(f"Error: {e}")
            time.sleep(1)

    disp.close()
    print("Stopped.")


def main():
    parser = argparse.ArgumentParser(description="PC Monitor for CYX USB TFT Display")
    parser.add_argument("--preview", action="store_true", help="Save preview PNG only")
    args = parser.parse_args()

    config = load_config()

    if args.preview:
        run_preview(config)
    else:
        run_monitor(config)


if __name__ == "__main__":
    main()
