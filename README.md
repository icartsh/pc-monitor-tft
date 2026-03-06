# PC Monitor TFT

Linux system monitor for the **ACEMAGIC S1** (and similar CYX mini PCs) built-in front panel TFT display.

Replaces the proprietary Windows-only `CYX_TftTool` / `GetCpuInfo.exe` with an open-source alternative.

![Preview](preview.png)

## Features

- CPU usage (overall + per-core bars)
- CPU temperature
- Memory usage
- Power consumption (Intel RAPL)
- Network upload/download speed
- Local IP address
- Date & time clock
- 1-second refresh rate
- Auto-start via systemd

## Hardware

| Item | Detail |
|------|--------|
| Display | Built-in 320x170 TFT LCD (portrait-mounted) |
| USB Device | Holtek HID `04d9:fd01` |
| Interface | USB HID Interface 1, EP 0x02 OUT |
| Protocol | 4104-byte packets (8-byte header + 4096 data) |
| Pixel format | RGB565, big-endian |

Tested on:
- ACEMAGIC S1 (Intel N95)
- Ubuntu 24.04

## Quick Start

```bash
# Install dependencies
sudo apt install python3-psutil python3-pil python3-usb

# Preview (saves preview.png)
sudo python3 main.py --preview

# Run
sudo python3 main.py
```

## Install as Service

```bash
sudo cp pc-monitor-tft.service /etc/systemd/system/
# Edit ExecStart and WorkingDirectory paths in the service file if needed
sudo systemctl daemon-reload
sudo systemctl enable --now pc-monitor-tft
```

### Service Management

```bash
sudo systemctl status pc-monitor-tft    # Check status
sudo systemctl restart pc-monitor-tft   # Restart
sudo systemctl stop pc-monitor-tft      # Stop
sudo journalctl -u pc-monitor-tft -f    # View logs
```

## Configuration

Edit `config.json`:

```json
{
    "update_interval": 1.0,
    "theme": {
        "bg_color": [0, 0, 0],
        "title_color": [0, 200, 255],
        "label_color": [180, 180, 180],
        "value_color": [255, 255, 255],
        "bar_bg_color": [40, 40, 40],
        "bar_colors": {
            "low": [0, 255, 100],
            "mid": [255, 200, 0],
            "high": [255, 50, 50]
        },
        "divider_color": [60, 60, 60]
    }
}
```

- **update_interval**: Screen refresh interval in seconds
- **theme**: All colors are RGB arrays `[R, G, B]`
- **bar_colors**: Progress bar color thresholds - low (<50%), mid (50-80%), high (>80%)

## Project Structure

```
pc-monitor-tft/
  main.py          # Entry point, CLI, main loop
  display.py       # USB HID display driver (protocol implementation)
  renderer.py      # PIL image rendering (layout, fonts, bars)
  system_info.py   # System data collection (CPU, temp, RAM, power, network)
  config.json      # Theme and settings
  install.sh       # Legacy install helper
```

## How It Works

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed protocol documentation and design notes.

## Why?

The official `CYX_TftTool` is Windows-only and has been flagged as spyware by the community. This project provides a clean, open-source replacement for Linux users.

## Credits

- Protocol reverse-engineered based on [tjaworski/AceMagic-S1-LED-TFT-Linux](https://github.com/tjaworski/AceMagic-S1-LED-TFT-Linux)
- Also referenced: [ananthb/ht32-panel](https://github.com/ananthb/ht32-panel)

## License

MIT
