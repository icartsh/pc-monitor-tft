# Architecture & Protocol Documentation

## Overview

This program collects system stats, renders them as a 170x320 portrait image using PIL, rotates it 90 degrees to 320x170, converts to RGB565, and sends it to the TFT display over USB HID.

```
System Stats → PIL Image (170x320) → Rotate 90° → RGB565 (320x170) → USB HID → Display
```

## Display Hardware

The ACEMAGIC S1 front panel display is a 320x170 pixel TFT LCD connected via an internal USB cable. It appears as a Holtek HID device:

- **VID:PID**: `04d9:fd01`
- **3 USB Interfaces**:
  - Interface 0: HID Boot (EP 0x81 IN) - keyboard/consumer control, not used
  - Interface 1: HID Vendor (EP 0x02 OUT) - **display data channel**
  - Interface 2: HID Vendor (EP 0x83 IN + EP 0x04 OUT) - bidirectional, not used
- The display is physically mounted in portrait orientation (170px wide, 320px tall)

## USB Protocol

### Packet Format

Every packet is **4104 bytes**: 8-byte header + 4096-byte data payload.

```
Byte 0: 0x55       (signature, always)
Byte 1: command     (0xA1=config, 0xA2=refresh, 0xA3=redraw)
Byte 2: sub-command
Byte 3-7: command-specific parameters
Byte 8+: pixel data (for redraw/refresh)
```

### Important: No Report ID with pyusb

When writing directly to the USB endpoint via pyusb, do **NOT** prepend a HID report ID byte. The report ID is a HID-layer concept used by `hidraw`/`node-hid`, which strip it before sending. With pyusb we bypass the HID layer, so the device should receive the raw 4104-byte buffer starting with `0x55`.

This was the critical bug that prevented display output initially. Other implementations (node-hid, hidapi) go through the HID layer which strips the report ID automatically.

### Commands

#### Set Orientation (0xA1, 0xF1)
```
[0x55] [0xA1] [0xF1] [mode] [0x00 x4]
mode: 0x01 = landscape, 0x02 = portrait
```

#### Heartbeat / Set Time (0xA1, 0xF2)
```
[0x55] [0xA1] [0xF2] [hour] [minute] [second] [0x00 x2]
```
Must be sent at least every ~2 seconds to keep the display active. Without it, the display shows a "Disconnection" warning.

#### Full Redraw (0xA3)
Sends a complete 320x170 frame as 27 chunked packets:

```
Chunk header:
[0x55] [0xA3] [phase] [seq] [0x00] [offset_hi] [offset_lo] [size_hi] [size_lo]

phase:  0xF0 = first chunk, 0xF1 = middle chunks, 0xF2 = last chunk
seq:    1-27 (1-based chunk index)
offset: byte offset into the framebuffer (big-endian uint16, wraps at 16-bit)
size:   chunk data size in bytes (big-endian uint16)
```

- Chunks 1-26: 4096 bytes of pixel data each
- Chunk 27: 2304 bytes (final partial chunk)
- Total: 26 * 4096 + 2304 = 108,800 bytes = 54,400 pixels = 320 * 170

Note: The size field's low byte overlaps with the first pixel data byte (the tjaworski reference implementation has the same behavior). The firmware appears to use the phase byte to determine chunk boundaries rather than the size field.

#### Partial Refresh (0xA2)
```
[0x55] [0xA2] [x_lo] [x_hi] [y_lo] [y_hi] [width] [height]
Followed by pixel data (width * height * 2 bytes)
```
Coordinates are little-endian uint16. Currently not used (full redraw is used instead).

### Pixel Format

- **RGB565**: 16 bits per pixel
  - Red: 5 bits (bits 15-11)
  - Green: 6 bits (bits 10-5)
  - Blue: 5 bits (bits 4-0)
- **Byte order**: Big-endian (high byte first in the packet)
- **Scan order**: Left to right, top to bottom (in the display's native landscape 320x170 orientation)

## Software Architecture

### main.py - Entry Point

- Parses CLI args (`--preview` for PNG output)
- Main loop: collect stats → render → convert → send, every `update_interval` seconds
- Heartbeat sent every 1 second to keep display alive
- Signal handling for graceful shutdown

### display.py - USB HID Driver

- `TftDisplay` class manages the USB connection
- `open()`: finds device, detaches kernel drivers, claims Interface 1
- `_write(data)`: sends raw bytes to EP 0x02 (no report ID prefix)
- `heartbeat()`: sends time to keep connection alive
- `redraw(pixels)`: sends full frame as 27 chunks
- `close()`: releases USB resources

### renderer.py - Image Rendering

- Renders to 170x320 PIL image (portrait layout as user sees it)
- Rotates 90 degrees CCW → 320x170 (display hardware orientation)
- `render_frame(stats, theme)` → PIL Image
- `image_to_rgb565_list(img)` → list of uint16 RGB565 values
- Layout sections: CPU → TEMP → RAM → PWR → NET → IP → Date/Time

### system_info.py - Data Collection

- `get_cpu_usage()`: psutil CPU percent (overall + per-core) and frequency
- `get_cpu_temperature()`: psutil sensors or direct hwmon sysfs reading
- `get_memory_usage()`: psutil virtual memory
- `get_power_usage()` / `PowerTracker`: Intel RAPL energy counters → watts
- `get_network_usage()`: psutil network I/O counters
- `get_ip_address()`: primary local IP via UDP socket trick
- `get_uptime()`: boot time calculation (currently unused in display)

## Rendering Pipeline

```
1. collect_stats()         → dict with all sensor values
2. render_frame(stats)     → PIL Image 170x320 (portrait)
3. img.rotate(90)          → PIL Image 320x170 (landscape for HW)
4. image_to_rgb565_list()  → [uint16, uint16, ...] (54400 values)
5. display.redraw(pixels)  → 27 USB HID packets sent
```

## Modifying the Layout

To change what's displayed, edit `renderer.py`:

1. The layout is drawn top-to-bottom on a 170x320 canvas
2. `y` tracks the current vertical position
3. Each section draws its content and advances `y`
4. Divider lines separate sections
5. After all sections, the image is rotated 90 degrees for the display

To add new data:
1. Add collection function in `system_info.py`
2. Include it in `collect_stats()` in `main.py`
3. Add rendering code in `render_frame()` in `renderer.py`

## Troubleshooting

- **"Resource busy"**: Another process is using the USB device. Kill it first.
- **"Display not found"**: Check `lsusb` for `04d9:fd01`. Run with `sudo`.
- **Disconnect message on display**: Heartbeat not reaching the device. Check USB connection.
- **Image appears but wrong orientation**: Adjust the `img.rotate()` angle in `renderer.py` (90 or -90).
