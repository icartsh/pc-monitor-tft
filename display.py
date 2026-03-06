"""TFT display driver for CYX/AceMagic USB HID displays.

Protocol based on: https://github.com/tjaworski/AceMagic-S1-LED-TFT-Linux
Device: Holtek 04d9:fd01
"""

import usb.core
import usb.util
import struct
import time
from datetime import datetime

# Protocol constants
BUFFER_SIZE = 4104
HEADER_SIZE = 8
DATA_SIZE = 4096
REPORT_ID = 0x00

LCD_SIGNATURE = 0x55
LCD_CONFIG = 0xA1
LCD_REFRESH = 0xA2
LCD_REDRAW = 0xA3

LCD_ORIENTATION = 0xF1
LCD_SET_TIME = 0xF2

LCD_LANDSCAPE = 0x01
LCD_PORTRAIT = 0x02

LCD_REDRAW_START = 0xF0
LCD_REDRAW_CONTINUE = 0xF1
LCD_REDRAW_END = 0xF2

CHUNK_COUNT = 27
FINAL_CHUNK_INDEX = CHUNK_COUNT - 1
FINAL_CHUNK_SIZE = 2304

SCREEN_WIDTH = 320
SCREEN_HEIGHT = 170

USB_VID = 0x04D9
USB_PID = 0xFD01


class TftDisplay:
    """Driver for CYX/AceMagic USB HID TFT display."""

    def __init__(self):
        self.dev = None
        self.ep_out = None  # Interface 1, EP 0x02 OUT

    def open(self):
        self.dev = usb.core.find(idVendor=USB_VID, idProduct=USB_PID)
        if self.dev is None:
            raise RuntimeError("Display not found (04d9:fd01)")

        # Detach kernel drivers
        for i in range(3):
            try:
                if self.dev.is_kernel_driver_active(i):
                    self.dev.detach_kernel_driver(i)
            except Exception:
                pass

        self.dev.set_configuration()

        # Get Interface 1 OUT endpoint (image data channel)
        cfg = self.dev.get_active_configuration()
        intf1 = cfg[(1, 0)]
        self.ep_out = usb.util.find_descriptor(
            intf1,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT
        )
        if self.ep_out is None:
            raise RuntimeError("Could not find OUT endpoint on Interface 1")

    def close(self):
        if self.dev:
            for i in [0, 2]:
                try:
                    usb.util.dispose_resources(self.dev)
                    self.dev.attach_kernel_driver(i)
                except Exception:
                    pass
            self.dev = None

    def _write(self, data: bytes):
        """Write a packet directly to the USB endpoint.

        When using pyusb (direct endpoint write), we do NOT prepend the
        report ID. The report ID is a HID-layer concept that hidraw/node-hid
        strip before sending to the device. With pyusb we bypass the HID
        layer, so the device should receive the raw 4104-byte buffer
        starting with the 0x55 signature.
        """
        self.ep_out.write(data)

    def set_orientation(self, portrait: bool = False):
        buf = bytearray(BUFFER_SIZE)
        buf[0] = LCD_SIGNATURE
        buf[1] = LCD_CONFIG
        buf[2] = LCD_ORIENTATION
        buf[3] = LCD_PORTRAIT if portrait else LCD_LANDSCAPE
        self._write(bytes(buf))

    def heartbeat(self):
        now = datetime.now()
        buf = bytearray(BUFFER_SIZE)
        buf[0] = LCD_SIGNATURE
        buf[1] = LCD_CONFIG
        buf[2] = LCD_SET_TIME
        buf[3] = now.hour
        buf[4] = now.minute
        buf[5] = now.second
        self._write(bytes(buf))

    def redraw(self, image_rgb565: list[int]):
        """Send full screen redraw. image_rgb565 is a list of 16-bit RGB565 pixel values."""
        for chunk_idx in range(CHUNK_COUNT):
            buf = bytearray(BUFFER_SIZE)
            buf[0] = LCD_SIGNATURE
            buf[1] = LCD_REDRAW

            if chunk_idx == 0:
                buf[2] = LCD_REDRAW_START
            elif chunk_idx == FINAL_CHUNK_INDEX:
                buf[2] = LCD_REDRAW_END
            else:
                buf[2] = LCD_REDRAW_CONTINUE

            length = FINAL_CHUNK_SIZE if chunk_idx == FINAL_CHUNK_INDEX else DATA_SIZE

            buf[3] = 1 + chunk_idx
            # offset at bytes 5-6 (big-endian, wraps at 16-bit)
            struct.pack_into(">H", buf, 5, (chunk_idx * DATA_SIZE) & 0xFFFF)
            # length at bytes 7-8
            struct.pack_into(">H", buf, 7, length)

            # Copy pixel data
            pixel_start = (chunk_idx * DATA_SIZE) // 2
            pixel_count = length // 2
            offset = HEADER_SIZE
            for i in range(pixel_count):
                idx = pixel_start + i
                if idx < len(image_rgb565):
                    # Big-endian 16-bit write (same as DataView.setUint16 default)
                    struct.pack_into(">H", buf, offset, image_rgb565[idx])
                offset += 2

            self._write(bytes(buf))

    def refresh(self, x: int, y: int, width: int, height: int, image_rgb565: list[int]):
        """Send partial screen update."""
        buf = bytearray(BUFFER_SIZE)
        buf[0] = LCD_SIGNATURE
        buf[1] = LCD_REFRESH

        # x, y as little-endian 16-bit
        struct.pack_into("<H", buf, 2, x)
        struct.pack_into("<H", buf, 4, y)
        buf[6] = width
        buf[7] = height

        pixel_count = width * height
        offset = HEADER_SIZE
        for i in range(pixel_count):
            if i < len(image_rgb565):
                struct.pack_into(">H", buf, offset, image_rgb565[i])
            offset += 2

        self._write(bytes(buf))
