#!/bin/bash
# PC Monitor TFT - Installation script
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "=== PC Monitor TFT Installer ==="
echo

# 1. Add user to dialout group
if ! groups "$USER" | grep -q dialout; then
    echo "[1/4] Adding $USER to dialout group..."
    sudo usermod -aG dialout "$USER"
    echo "  -> You'll need to log out and back in for this to take effect."
else
    echo "[1/4] User already in dialout group. OK."
fi

# 2. Allow RAPL energy reading without root
echo "[2/4] Setting up RAPL permissions..."
UDEV_RULE='/etc/udev/rules.d/99-rapl.rules'
if [ ! -f "$UDEV_RULE" ]; then
    echo 'SUBSYSTEM=="powercap", ACTION=="add", RUN+="/bin/chmod o+r /sys/class/powercap/intel-rapl:0/energy_uj"' | sudo tee "$UDEV_RULE" > /dev/null
    sudo chmod 644 /sys/class/powercap/intel-rapl:0/energy_uj 2>/dev/null || true
    echo "  -> RAPL udev rule created."
else
    echo "  -> RAPL udev rule already exists."
fi

# 3. Install Python dependencies
echo "[3/4] Checking Python dependencies..."
python3 -c "import serial, psutil, PIL" 2>/dev/null || {
    echo "  Installing missing packages..."
    pip3 install --user pyserial psutil Pillow
}
echo "  -> Dependencies OK."

# 4. Install systemd service
echo "[4/4] Installing systemd service..."
SERVICE_FILE="$HOME/.config/systemd/user/pc-monitor-tft.service"
mkdir -p "$HOME/.config/systemd/user"
cat > "$SERVICE_FILE" << EOF
[Unit]
Description=PC Monitor TFT Display
After=default.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 ${SCRIPT_DIR}/main.py
WorkingDirectory=${SCRIPT_DIR}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
echo "  -> Service installed."
echo

echo "=== Installation complete ==="
echo
echo "Usage:"
echo "  Preview:    python3 ${SCRIPT_DIR}/main.py --preview"
echo "  Detect:     python3 ${SCRIPT_DIR}/main.py --detect"
echo "  Run:        python3 ${SCRIPT_DIR}/main.py"
echo
echo "  Start service:   systemctl --user start pc-monitor-tft"
echo "  Auto-start:      systemctl --user enable pc-monitor-tft"
echo "  Check status:    systemctl --user status pc-monitor-tft"
echo "  View logs:       journalctl --user -u pc-monitor-tft -f"
echo
echo "NOTE: Log out and back in if you just got added to the dialout group."
