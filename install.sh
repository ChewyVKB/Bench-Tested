#!/usr/bin/env bash
# Installs Bench Tested for the current user, on Ubuntu/Debian (apt) or Arch/CachyOS (pacman).
# Asks for your password only to install missing system packages and to give you access
# to USB devices.
set -euo pipefail
cd "$(dirname "$0")"

LIB="$HOME/.local/share/bench-tested/lib"
BIN="$HOME/.local/bin/bench-tested"
APPS="$HOME/.local/share/applications"

echo "==> Checking requirements"
if command -v apt-get >/dev/null; then PM=apt
elif command -v pacman >/dev/null; then PM=pacman     # Arch, CachyOS, EndeavourOS, Manjaro
else PM=""
fi

if [ "$PM" = apt ]; then
    pkgs=()
    if ! python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' 2>/dev/null; then
        pkgs+=(python3-gi gir1.2-gtk-3.0)
    fi
    command -v lpstat >/dev/null || pkgs+=(cups-client)
    command -v zint >/dev/null || pkgs+=(zint)          # draws the barcode test codes
    command -v scanimage >/dev/null || pkgs+=(sane-utils)   # document scanners
    command -v arecord >/dev/null || pkgs+=(alsa-utils)     # dictation mic fallback
    command -v pw-dump >/dev/null || pkgs+=(pipewire-bin)   # finds each device's mic/speaker
    if ! python3 -c 'import gi; gi.require_version("Gst", "1.0"); from gi.repository import Gst' 2>/dev/null; then
        pkgs+=(gir1.2-gstreamer-1.0)
    fi
    pkgs+=(gstreamer1.0-plugins-good gstreamer1.0-pipewire)  # recording + live level meter (usually already there)
    pkgs+=(python3-gi-cairo)                                   # drawing signatures
    command -v v4l2-ctl >/dev/null || pkgs+=(v4l-utils)        # camera modes and controls
    pkgs+=(gstreamer1.0-plugins-base)                          # camera preview (usually already there)
    pkgs+=(python3-reportlab python3-pil)                     # test certificates (PDF)
    command -v notify-send >/dev/null || pkgs+=(libnotify-bin)   # "certificate created" notifications
    missing=()
    for p in "${pkgs[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
    if ((${#missing[@]})); then
        echo "    Installing: ${missing[*]}"
        for p in "${missing[@]}"; do      # one at a time, so one unavailable package can't block the rest
            sudo apt-get install -y "$p" >/dev/null || echo "    Couldn't install $p - the app still runs without it."
        done
    fi

elif [ "$PM" = pacman ]; then
    # the same things, by their Arch package names
    pkgs=(python python-gobject python-cairo gtk3          # the app and its window
          cups                                             # Dymo printers
          zint                                             # barcode test codes
          sane                                             # document scanners
          alsa-utils pipewire                              # each device's own mic and speaker
          gstreamer gst-plugins-base gst-plugins-good gst-plugin-pipewire   # recording, camera preview
          v4l-utils                                        # camera modes and controls
          python-reportlab python-pillow ttf-dejavu        # test certificates (PDF)
          libnotify                                        # "certificate created" notifications
          desktop-file-utils polkit)                       # app menu entry, password prompts
    missing=()
    for p in "${pkgs[@]}"; do pacman -Q "$p" >/dev/null 2>&1 || missing+=("$p"); done
    if ((${#missing[@]})); then
        echo "    Installing: ${missing[*]}"
        for p in "${missing[@]}"; do
            sudo pacman -S --needed --noconfirm "$p" >/dev/null || echo "    Couldn't install $p - the app still runs without it."
        done
    fi
    # Arch doesn't start the printing service by default
    if ! systemctl is-enabled cups.service >/dev/null 2>&1; then
        echo "    Turning on the printing service (CUPS)"
        sudo systemctl enable --now cups.service >/dev/null 2>&1 || echo "    Couldn't start CUPS - Dymo printing won't work until it runs."
    fi
    # Dymo's own driver is only in the AUR. Without it, CUPS's basic Dymo driver is used.
    if ! pacman -Q dymo-cups-drivers >/dev/null 2>&1 && ! pacman -Q dymo-cups-drivers-git >/dev/null 2>&1; then
        aur=$(command -v paru || command -v yay || true)
        if [ -n "$aur" ]; then
            echo "    Installing Dymo's printer driver from the AUR (dymo-cups-drivers) with $(basename "$aur")"
            "$aur" -S --needed --noconfirm dymo-cups-drivers >/dev/null 2>&1 \
                || echo "    Couldn't build dymo-cups-drivers - Dymos will use CUPS's basic driver."
        else
            echo "    Dymo's own printer driver is in the AUR (dymo-cups-drivers). Without an AUR helper"
            echo "    (paru or yay), Dymos use CUPS's basic driver, which also prints test labels."
        fi
    fi

else
    echo "    This system's package manager isn't supported by the installer. Make sure these are"
    echo "    installed: Python 3 with GTK 3 (PyGObject), CUPS, zint, SANE, GStreamer with the"
    echo "    good plugins and PipeWire support, v4l-utils, ReportLab, Pillow and libnotify."
fi

echo "==> Installing Bench Tested"
rm -rf "$LIB/benchtested"
mkdir -p "$LIB" "$(dirname "$BIN")" "$APPS"
cp -r benchtested "$LIB/"
find "$LIB/benchtested" -name '__pycache__' -prune -exec rm -rf {} +
install -m755 bench-tested "$BIN"
sed "s|@BIN@|$BIN|" bench-tested.desktop.in > "$APPS/bench-tested.desktop"

# replace the older Label Printer Tester (its settings carry over automatically)
rm -f "$HOME/.local/bin/label-printer-test" "$APPS/label-printer-test.desktop"
update-desktop-database "$APPS" 2>/dev/null || true

echo "==> Device access"
RULES=/etc/udev/rules.d/70-bench-tested.rules
if ! cmp -s 70-bench-tested.rules "$RULES" 2>/dev/null; then
    echo "    Letting you read dictation-mic buttons and signature pads, and reconnect Zebras (udev rule)"
    sudo install -m644 70-bench-tested.rules "$RULES"
    sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw --subsystem-match=tty --subsystem-match=usb
fi
relog=0
add_group() {   # group, reason
    if getent group "$1" >/dev/null && ! id -nG "$USER" | tr ' ' '\n' | grep -qx "$1"; then
        echo "    Adding $USER to '$1' - $2"
        sudo usermod -aG "$1" "$USER"
        relog=1
    fi
}
add_group lp      "talk to USB label printers"
add_group input   "see each scanner's scans and the dictation mic buttons"
# serial ports belong to 'dialout' on Debian/Ubuntu and to 'uucp' on Arch
if getent group dialout >/dev/null; then SERIAL=dialout; else SERIAL=uucp; fi
[ -e /dev/ttyS0 ] && g=$(stat -c %G /dev/ttyS0) && [ "$g" != root ] && SERIAL=$g
add_group "$SERIAL" "read serial-mode scanners and signature pads"

echo
echo "Done! Open 'Bench Tested' from your app menu, or run: bench-tested"
if ((relog)); then
    echo "IMPORTANT: log out and back in once so the new device access takes effect."
fi
