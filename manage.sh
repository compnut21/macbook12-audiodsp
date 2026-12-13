#!/usr/bin/env bash
# ==============================================================================
# MacBook10,1 (12-inch Retina) Audio DSP Installer & Uninstaller
# ==============================================================================
# ARCHITECTURE:
#   - Global PipeWire DSP & Clock configs (`config/*.conf`) are installed
#     system-wide into `/etc/pipewire/pipewire.conf.d/` so speaker excursion
#     protection and 4-channel fan-out apply across all sessions and users.
#   - Tray controller (`src/macbook12_dsp_tray.py`), SVG icons, and systemd user
#     service (`systemd/macbook12-dsp.service`) are installed in userspace (`$HOME`).
#
# USAGE:
#   ./manage.sh -i    Install system-wide DSP and userspace tray service
#   ./manage.sh -u    Uninstall system-wide DSP and userspace tray service
# ==============================================================================
set -euo pipefail

# PipeWire and `systemctl --user` belong to the logged-in user session; running the
# whole script with sudo resolves $HOME to /root and breaks user service setup.
if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
  echo "Error: Do not run manage.sh with sudo or as root."
  echo "Run ./manage.sh -i as your normal user; sudo will be prompted only for /etc/pipewire."
  exit 1
fi

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SYS_PW_DIR="/etc/pipewire/pipewire.conf.d"
USER_PW_DIR="$HOME/.config/pipewire/pipewire.conf.d"
BIN_DIR="$HOME/.local/bin"
ICON_DIR="$HOME/.local/share/macbook12-dsp/assets"
SYSTEMD_DIR="$HOME/.config/systemd/user"

usage() {
  echo "Usage: $0 [-i | -u]"
  echo "  -i    Install system-wide PipeWire DSP (/etc/pipewire) & userspace tray controller"
  echo "  -u    Uninstall system-wide DSP config & userspace tray controller"
  exit 1
}

version_ge() {
  printf '%s\n%s\n' "$2" "$1" | sort -V -C
}

check_deps() {
  local dmi_model
  dmi_model=$(tr -d "\0\r\n" </sys/class/dmi/id/product_name 2>/dev/null || true)
  case "$dmi_model" in
    MacBook8,1|MacBook9,1|MacBook10,1) ;;
    *) echo "Error: Unsupported hardware '$dmi_model'. Allowed: MacBook8,1, MacBook9,1, MacBook10,1."; exit 1 ;;
  esac
  echo "[*] Verified supported hardware: $dmi_model"
  echo "[*] Checking system dependencies..."
  for cmd in pipewire wireplumber pw-cli pactl systemctl python3 sudo; do
    command -v "$cmd" >/dev/null 2>&1 || {
      echo "Error: '$cmd' is required but not installed."
      exit 1
    }
  done

  local pw_ver wp_ver
  pw_ver=$(pipewire --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1 || true)
  wp_ver=$(wireplumber --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1 || true)

  if [[ -n "$pw_ver" ]] && ! version_ge "$pw_ver" "1.0.0"; then
    echo "Warning: PipeWire $pw_ver detected (1.0.0+ recommended)."
  fi
  if [[ -n "$wp_ver" ]] && ! version_ge "$wp_ver" "0.5.0"; then
    echo "Warning: WirePlumber $wp_ver detected (0.5.0+ required for modern session rules)."
  fi

  # `-L` is required so `find` follows `/usr/lib64` symlinks on Fedora/Ultramarine
  for so in fast_lookahead_limiter_1913.so sc4_1882.so sc4m_1916.so sc3_1427.so harmonic_gen_1220.so; do
    if ! find -L /usr/lib /usr/lib64 /usr/local/lib -maxdepth 3 -name "$so" 2>/dev/null | grep -q .; then
      echo "Error: Required SWH LADSPA plugin ($so) not found."
    echo "  Fedora/Ultramarine: sudo dnf install ladspa-swh-plugins"
    echo "  Debian/Ubuntu:      sudo apt install swh-plugins"
      echo "  Arch Linux:         sudo pacman -S swh-plugins"
      exit 1
    fi
  done

  if ! python3 -c "import PyQt6" 2>/dev/null; then
    echo "Error: PyQt6 is required for the system tray controller."
    echo "  Fedora/Ultramarine: sudo dnf install python3-pyqt6"
    echo "  Debian/Ubuntu:      sudo apt install python3-pyqt6"
    echo "  Arch Linux:         sudo pacman -S python-pyqt6"
    exit 1
  fi
}

ensure_surround_profile() {
  local card
  card=$(pactl list cards short | awk '/pci-0000_00_(1b\.0|1f\.3)/ {print $2; exit}')
  if [[ -z "$card" ]]; then
    echo "Warning: Built-in Intel HDA audio card (00:1b.0 / 00:1f.3) not detected."
    return
  fi

  if ! pactl list cards | grep -q "output:analog-surround-40"; then
    echo "Warning: 4-channel speaker profile (output:analog-surround-40) not exposed by kernel."
    echo "Ensure leifliddy/macbook12-audio-driver is installed and active."
    return
  fi

  local cur_prof
  cur_prof=$(pactl list cards | awk -v c="$card" '$0 ~ c{f=1} f && /Active Profile:/{print $3; exit}')
  if [[ "$cur_prof" == output:analog-surround-40* ]]; then
    echo "[*] Keeping active 4-channel card profile ($cur_prof)..."
    return
  fi

  local target_prof="output:analog-surround-40"
  if pactl list cards | grep -q "output:analog-surround-40+input:analog-stereo"; then
    target_prof="output:analog-surround-40+input:analog-stereo"
  fi
  echo "[*] Setting $card profile to $target_prof..."
  pactl set-card-profile "$card" "$target_prof" 2>/dev/null || true
}

configure_kde_volume_step() {
  if [[ "${XDG_CURRENT_DESKTOP:-}" == *KDE* ]] && command -v kwriteconfig6 >/dev/null 2>&1; then
    echo "[*] Setting KDE Plasma volume step to 6.25% (16 ticks, matching macOS HUD)..."
    kwriteconfig6 --file plasmarc --group General --key VolumeStep 6.25 2>/dev/null || true
  fi
}

install_dsp() {
  check_deps
  ensure_surround_profile
  configure_kde_volume_step

  echo "[*] Installing system-wide PipeWire DSP configuration (requires sudo)..."
  # Remove any legacy user-level DSP config so PipeWire never loads a duplicate sink
  rm -f "$USER_PW_DIR/macbook12-dsp.conf"
  sudo mkdir -p "$SYS_PW_DIR"
  sudo cp "$REPO_DIR/config/macbook12-dsp.conf" "$SYS_PW_DIR/macbook12-dsp.conf"
  sudo cp "$REPO_DIR/config/99-macbook12-clock.conf" "$SYS_PW_DIR/99-macbook12-clock.conf"
  sudo chmod 644 "$SYS_PW_DIR/macbook12-dsp.conf" "$SYS_PW_DIR/99-macbook12-clock.conf"

  echo "[*] Installing userspace tray controller and systemd user unit..."
  mkdir -p "$BIN_DIR" "$ICON_DIR" "$SYSTEMD_DIR"
  cp "$REPO_DIR/assets/"*.svg "$ICON_DIR/"
  install -m 755 "$REPO_DIR/src/macbook12_dsp_tray.py" "$BIN_DIR/macbook12-dsp-tray"
  install -m 755 "$REPO_DIR/src/macbook12-dsp-cli" "$BIN_DIR/macbook12-dsp-cli"
  rm -rf "$BIN_DIR/macbook12_dsp"
  cp -r "$REPO_DIR/src/macbook12_dsp" "$BIN_DIR/macbook12_dsp"
  cp "$REPO_DIR/systemd/macbook12-dsp.service" "$SYSTEMD_DIR/"

  # Clear WirePlumber's cached default node so it immediately selects `effect_input.macbook12_dsp`
  rm -f "$HOME/.local/state/wireplumber/default-nodes"
  echo "[*] Restarting PipeWire and starting tray service..."
  systemctl --user restart pipewire pipewire-pulse wireplumber
  sleep 1.5

  if ! pactl list short sinks | grep -q "effect_input.macbook12_dsp"; then
    echo "Error: PipeWire failed to initialize 'effect_input.macbook12_dsp'."
    echo "Check logs with: journalctl --user -u pipewire -n 30"
    exit 1
  fi

  systemctl --user daemon-reload
  systemctl --user enable macbook12-dsp.service
  systemctl --user restart macbook12-dsp.service
  echo "[+] Install complete! System-wide DSP and userspace tray controller are active."
}

unconfigure_kde_volume_step() {
  if [[ "${XDG_CURRENT_DESKTOP:-}" == *KDE* ]] && command -v kwriteconfig6 >/dev/null 2>&1; then
    kwriteconfig6 --file plasmarc --group General --key VolumeStep --delete 2>/dev/null || true
  fi
}

uninstall_dsp() {
  echo "[*] Stopping and disabling userspace tray service..."
  systemctl --user disable --now macbook12-dsp.service 2>/dev/null || true

  echo "[*] Removing system-wide DSP config (requires sudo)..."
  sudo rm -f "$SYS_PW_DIR/macbook12-dsp.conf" "$SYS_PW_DIR/99-macbook12-clock.conf"

  echo "[*] Removing userspace files..."
  rm -f "$USER_PW_DIR/macbook12-dsp.conf" \
        "$BIN_DIR/macbook12-dsp-tray" \
        "$BIN_DIR/macbook12-dsp-cli" \
        "$SYSTEMD_DIR/macbook12-dsp.service" \
        "$HOME/.local/state/wireplumber/default-nodes"
  rm -rf "$HOME/.local/share/macbook12-dsp"
  unconfigure_kde_volume_step

  systemctl --user daemon-reload
  echo "[*] Restarting PipeWire and WirePlumber..."
  systemctl --user restart pipewire pipewire-pulse wireplumber
  echo "[+] Uninstall complete. Saved user preferences remain in ~/.config/macbook12-dsp/."
}

[[ $# -eq 0 ]] && usage

while getopts "iu" opt; do
  case "$opt" in
    i) install_dsp ;;
    u) uninstall_dsp ;;
    *) usage ;;
  esac
done
