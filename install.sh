#!/usr/bin/env bash
# Pemasang ASG-Sim (Debian/Ubuntu/Mint). Jalankan: ./install.sh  (tanpa sudo)
set -euo pipefail

SUMBER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/assets"
TUJUAN="$HOME/Apps/ASG-Sim"
MENU="$HOME/.local/share/applications"

if [ "$(id -u)" -eq 0 ]; then
    echo "Jangan pakai sudo. Cukup ./install.sh" >&2
    exit 1
fi
for f in asg-sim.py asg-sim.png; do
    if [ ! -f "$SUMBER/$f" ]; then
        echo "File tidak ditemukan: $SUMBER/$f" >&2
        exit 1
    fi
done

echo "==> Memasang paket sistem (butuh password sudo)"
sudo apt-get update || echo "Peringatan: apt update bermasalah, pemasangan dilanjutkan."
sudo apt-get install -y python3 python3-venv ngspice libxcb-cursor0

echo "==> Menyalin aplikasi ke $TUJUAN"
mkdir -p "$TUJUAN" "$MENU"
cp "$SUMBER/asg-sim.py" "$SUMBER/asg-sim.png" "$TUJUAN/"

echo "==> Menyiapkan library Python"
python3 -m venv "$TUJUAN/.venv"
"$TUJUAN/.venv/bin/pip" install --upgrade numpy matplotlib PySide6_Essentials

echo "==> Membuat menu aplikasi"
cat > "$MENU/asg-sim.desktop" << DESKTOP
[Desktop Entry]
Type=Application
Name=ASG-Sim
Comment=Simulasi rangkaian elektronika (AC dan transient)
Exec="$TUJUAN/.venv/bin/python" "$TUJUAN/asg-sim.py"
Path=$TUJUAN
Icon=$TUJUAN/asg-sim.png
Terminal=false
Categories=Education;Electronics;
StartupWMClass=asg-sim.py
DESKTOP
update-desktop-database "$MENU" 2>/dev/null || true

echo "==> Selesai. Cari ASG-Sim di menu aplikasi."
