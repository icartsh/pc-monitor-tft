"""Render system information to an image for the TFT display.

Layout is designed for 170x320 portrait view, then rotated 90 degrees CCW
to produce 320x170 for the display hardware (which is mounted vertically).
"""

from PIL import Image, ImageDraw, ImageFont

# Visual dimensions (portrait layout as user sees it)
LAYOUT_WIDTH = 170
LAYOUT_HEIGHT = 320

# Display hardware dimensions (what we send over USB)
SCREEN_WIDTH = 320
SCREEN_HEIGHT = 170


def get_bar_color(percent: float, theme: dict) -> tuple:
    colors = theme["bar_colors"]
    if percent >= 80:
        return tuple(colors["high"])
    elif percent >= 50:
        return tuple(colors["mid"])
    return tuple(colors["low"])


def draw_progress_bar(draw: ImageDraw, x: int, y: int, width: int, height: int,
                      percent: float, theme: dict):
    bg = tuple(theme["bar_bg_color"])
    fg = get_bar_color(percent, theme)
    draw.rounded_rectangle([x, y, x + width, y + height], radius=3, fill=bg)
    fill_w = int(width * min(percent, 100) / 100)
    if fill_w > 0:
        draw.rounded_rectangle([x, y, x + fill_w, y + height], radius=3, fill=fg)


def load_fonts():
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    try:
        font_large = ImageFont.truetype(paths[0], 18)
        font_medium = ImageFont.truetype(paths[1], 15)
        font_small = ImageFont.truetype(paths[1], 13)
    except OSError:
        font_large = ImageFont.load_default()
        font_medium = font_large
        font_small = font_large
    return font_large, font_medium, font_small


def render_frame(stats: dict, theme: dict) -> Image.Image:
    img = Image.new("RGB", (LAYOUT_WIDTH, LAYOUT_HEIGHT), tuple(theme["bg_color"]))
    draw = ImageDraw.Draw(img)
    font_large, font_medium, font_small = load_fonts()

    title_color = tuple(theme["title_color"])
    label_color = tuple(theme["label_color"])
    value_color = tuple(theme["value_color"])
    divider_color = tuple(theme["divider_color"])

    mx = 6  # margin x
    bar_w = LAYOUT_WIDTH - 2 * mx  # full width bars

    y = 4

    # === CPU ===
    cpu = stats.get("cpu", {})
    cpu_pct = cpu.get("overall", 0)
    draw.text((mx, y), "CPU", font=font_large, fill=title_color)
    draw.text((mx + 42, y), f"{cpu_pct:5.1f}%", font=font_large, fill=value_color)
    freq = cpu.get("freq_current", 0)
    if freq:
        draw.text((mx + 115, y + 2), f"{freq:.0f}M", font=font_small, fill=label_color)
    y += 20
    draw_progress_bar(draw, mx, y, bar_w, 9, cpu_pct, theme)
    y += 14

    # Per-core mini bars
    cores = cpu.get("per_core", [])
    if cores:
        core_bar_w = max(2, (bar_w - (len(cores) - 1) * 2) // len(cores))
        for i, cp in enumerate(cores):
            bx = mx + i * (core_bar_w + 2)
            draw_progress_bar(draw, bx, y, core_bar_w, 6, cp, theme)
    y += 11

    # Divider
    draw.line([(mx, y), (LAYOUT_WIDTH - mx, y)], fill=divider_color, width=1)
    y += 5

    # === TEMP ===
    temp = stats.get("temperature", {})
    pkg_temp = temp.get("package")
    draw.text((mx, y), "TEMP", font=font_large, fill=title_color)
    if pkg_temp is not None:
        temp_pct = min(pkg_temp / 105.0 * 100, 100)
        tc = get_bar_color(temp_pct, theme)
        draw.text((mx + 55, y), f"{pkg_temp:.0f}\u00b0C", font=font_large, fill=tc)
    else:
        draw.text((mx + 55, y), "N/A", font=font_large, fill=label_color)
    y += 20
    if pkg_temp is not None:
        draw_progress_bar(draw, mx, y, bar_w, 9, temp_pct, theme)
        y += 14

    # Divider
    draw.line([(mx, y), (LAYOUT_WIDTH - mx, y)], fill=divider_color, width=1)
    y += 5

    # === MEMORY ===
    mem = stats.get("memory", {})
    mem_pct = mem.get("percent", 0)
    mem_used = mem.get("used_gb", 0)
    mem_total = mem.get("total_gb", 0)
    draw.text((mx, y), "RAM", font=font_large, fill=title_color)
    draw.text((mx + 42, y), f"{mem_used:.1f}/{mem_total:.0f}G", font=font_medium, fill=value_color)
    draw.text((mx + 130, y + 1), f"{mem_pct:.0f}%", font=font_small, fill=label_color)
    y += 19
    draw_progress_bar(draw, mx, y, bar_w, 9, mem_pct, theme)
    y += 14

    # Divider
    draw.line([(mx, y), (LAYOUT_WIDTH - mx, y)], fill=divider_color, width=1)
    y += 5

    # === POWER ===
    power_w = stats.get("power_watts")
    draw.text((mx, y), "PWR", font=font_large, fill=title_color)
    if power_w is not None:
        draw.text((mx + 42, y), f"{power_w:.1f}W", font=font_large, fill=value_color)
        y += 20
        power_pct = min(power_w / 65.0 * 100, 100)
        draw_progress_bar(draw, mx, y, bar_w, 8, power_pct, theme)
        y += 13
    else:
        draw.text((mx + 42, y), "N/A", font=font_large, fill=label_color)
        y += 20

    # Divider
    draw.line([(mx, y), (LAYOUT_WIDTH - mx, y)], fill=divider_color, width=1)
    y += 5

    # === NETWORK ===
    net = stats.get("network", {})
    net_up = net.get("upload_speed", 0)
    net_dn = net.get("download_speed", 0)
    draw.text((mx, y), f"\u2191{format_bytes(net_up)}/s", font=font_medium, fill=(100, 200, 255))
    draw.text((mx + 82, y), f"\u2193{format_bytes(net_dn)}/s", font=font_medium, fill=(100, 255, 150))
    y += 17
    # IP address
    ip_addr = stats.get("ip_address", "")
    if ip_addr:
        draw.text((mx, y), ip_addr, font=font_small, fill=label_color)
        y += 15

    # Divider
    draw.line([(mx, y), (LAYOUT_WIDTH - mx, y)], fill=divider_color, width=1)
    y += 5

    # === DISK ===
    disk = stats.get("disk", {})
    disk_used = disk.get("used_gb", 0)
    disk_total = disk.get("total_gb", 0)
    disk_pct = disk.get("percent", 0)
    draw.text((mx, y), "DISK", font=font_large, fill=title_color)
    draw.text((mx + 55, y), f"{disk_used:.0f}/{disk_total:.0f}G", font=font_medium, fill=value_color)
    draw.text((mx + 130, y + 1), f"{disk_pct:.0f}%", font=font_small, fill=label_color)
    y += 19
    draw_progress_bar(draw, mx, y, bar_w, 9, disk_pct, theme)
    y += 14

    # Divider
    draw.line([(mx, y), (LAYOUT_WIDTH - mx, y)], fill=divider_color, width=1)
    y += 5

    # === DATE & TIME ===
    from datetime import datetime
    try:
        font_time = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 40)
        font_date = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    except OSError:
        font_time = font_large
        font_date = font_large
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")
    # Center date
    date_bbox = draw.textbbox((0, 0), date_str, font=font_date)
    date_w = date_bbox[2] - date_bbox[0]
    draw.text(((LAYOUT_WIDTH - date_w) // 2, y), date_str, font=font_date, fill=label_color)
    y += 30
    # Center time
    time_bbox = draw.textbbox((0, 0), time_str, font=font_time)
    time_w = time_bbox[2] - time_bbox[0]
    draw.text(((LAYOUT_WIDTH - time_w) // 2, y), time_str, font=font_time, fill=value_color)

    # Rotate 90 degrees CCW to match display hardware orientation (320x170)
    return img.rotate(90, expand=True)


def format_bytes(b: float) -> str:
    if b < 1024:
        return f"{b:.0f}B"
    elif b < 1024 * 1024:
        return f"{b / 1024:.1f}K"
    elif b < 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024):.1f}M"
    return f"{b / (1024 * 1024 * 1024):.1f}G"


def image_to_rgb565_list(img: Image.Image) -> list[int]:
    """Convert PIL Image to list of RGB565 16-bit values."""
    pixels = img.load()
    w, h = img.size
    result = []
    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y][:3]
            rgb565 = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            result.append(rgb565)
    return result
