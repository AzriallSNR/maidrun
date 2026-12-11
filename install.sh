#!/usr/bin/env bash
# MAIDRUN installer for Linux (AppImage, per-user, no sudo).
#
#   Install:    curl -fsSL https://raw.githubusercontent.com/AzriallSNR/maidrun/main/install.sh | bash
#   Uninstall:  curl -fsSL https://raw.githubusercontent.com/AzriallSNR/maidrun/main/install.sh | bash -s -- --uninstall
#
# Installs the latest AppImage from GitHub Releases into ~/.local/share/maidrun/,
# links it as ~/.local/bin/maidrun and adds a menu entry. The AppImage updates
# itself from GitHub Releases.
# https://github.com/AzriallSNR/maidrun  -  MIT (code) / CC BY 4.0 (art), (c) 2026 AzriallSNR
set -euo pipefail

REPO="AzriallSNR/maidrun"
API="https://api.github.com/repos/${REPO}/releases/latest"
RAW="https://raw.githubusercontent.com/${REPO}/main"

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$DATA_HOME/maidrun"
# No version number in the file name on purpose: electron-updater then replaces
# this file in place when it updates, so the symlink and menu entry keep working.
APPIMAGE_PATH="$APP_DIR/maidrun.AppImage"
ICON_PATH="$APP_DIR/icon.png"
VERSION_PATH="$APP_DIR/version"
BIN_DIR="$HOME/.local/bin"
LINK_PATH="$BIN_DIR/maidrun"
DESKTOP_PATH="$DATA_HOME/applications/maidrun.desktop"

info() { printf '%s\n' "maidrun: $*"; }
warn() { printf '%s\n' "maidrun: warning: $*" >&2; }
die()  { printf '%s\n' "maidrun: error: $*" >&2; exit 1; }

usage() {
  cat <<EOF
MAIDRUN installer (Linux)

Usage: install.sh [--uninstall] [--help]

  (no option)   Install or update MAIDRUN for the current user (no sudo).
  --uninstall   Remove the AppImage, the maidrun command and the menu entry.
                Saved games and settings (~/.config/MAIDRUN) are kept.
EOF
}

need() { command -v "$1" >/dev/null 2>&1 || die "'$1' is required but not installed."; }

fetch() { # fetch URL OUTFILE
  curl -fsSL --retry 3 --retry-delay 2 -o "$2" "$1"
}

download() { # download URL OUTFILE (shows a progress bar on a terminal)
  if [ -t 2 ]; then
    curl -fL --retry 3 --retry-delay 2 --progress-bar -o "$2" "$1"
  else
    curl -fsSL --retry 3 --retry-delay 2 -o "$2" "$1"
  fi
}

refresh_desktop_db() {
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
  fi
}

uninstall() {
  local removed=0
  if [ -L "$LINK_PATH" ]; then
    case "$(readlink "$LINK_PATH")" in
      "$APP_DIR"/*) rm -f "$LINK_PATH"; removed=1 ;;
      *) warn "$LINK_PATH points somewhere else; leaving it alone." ;;
    esac
  elif [ -e "$LINK_PATH" ]; then
    warn "$LINK_PATH is not a symlink created by this installer; leaving it alone."
  fi
  if [ -f "$DESKTOP_PATH" ] && grep -q '^X-MAIDRUN-Installer=install.sh' "$DESKTOP_PATH"; then
    rm -f "$DESKTOP_PATH"; removed=1
  fi
  if [ -d "$APP_DIR" ]; then
    rm -rf "$APP_DIR"; removed=1
  fi
  refresh_desktop_db
  if [ "$removed" -eq 1 ]; then
    info "MAIDRUN has been uninstalled."
  else
    info "MAIDRUN was not installed by this script; nothing to remove."
  fi
  info "Saved games and settings, if any, are still in ${XDG_CONFIG_HOME:-$HOME/.config}/MAIDRUN."
}

install_app() {
  need curl
  local arch
  arch="$(uname -m)"
  case "$arch" in
    x86_64|amd64) ;;
    *) die "only x86_64 Linux builds are published (this machine is $arch)." ;;
  esac

  local tmp
  tmp="$(mktemp -d)"
  # shellcheck disable=SC2064
  trap "rm -rf '$tmp'" EXIT

  info "Looking up the latest release..."
  fetch "$API" "$tmp/release.json" || die "could not reach the GitHub API (offline, or rate-limited?)."

  local tag version asset_url asset_name yml_url
  tag="$(grep -m1 '"tag_name"' "$tmp/release.json" | sed -E 's/.*"tag_name": *"([^"]+)".*/\1/')"
  [ -n "$tag" ] || die "could not read the latest release tag from the GitHub API."
  version="${tag#v}"

  # Asset download URLs, one per line.
  grep -o '"browser_download_url": *"[^"]*"' "$tmp/release.json" \
    | sed -E 's/.*"(https[^"]*)"$/\1/' > "$tmp/assets.txt" || true
  asset_url="$(grep -E -- '-linux-x86_64\.AppImage$' "$tmp/assets.txt" | head -n1 || true)"
  [ -n "$asset_url" ] || die "release $tag has no Linux x86_64 AppImage."
  asset_name="${asset_url##*/}"
  yml_url="$(grep -E -- '/latest-linux\.yml$' "$tmp/assets.txt" | head -n1 || true)"

  info "Latest release: $tag"
  if [ -f "$VERSION_PATH" ] && [ -x "$APPIMAGE_PATH" ] && [ "$(cat "$VERSION_PATH")" = "$version" ]; then
    info "MAIDRUN $version is already installed; reinstalling it."
  fi

  info "Downloading $asset_name (about 130 MB)..."
  download "$asset_url" "$tmp/maidrun.AppImage" || die "download failed: $asset_url"

  # Verify the sha512 checksum published in latest-linux.yml.
  local expected="" actual=""
  if [ -n "$yml_url" ] && fetch "$yml_url" "$tmp/latest-linux.yml"; then
    expected="$(awk -v name="$asset_name" '
      $1 == "-" && $2 == "url:" { in_file = ($3 == name) }
      in_file && $1 == "sha512:" { print $2; exit }
    ' "$tmp/latest-linux.yml")"
  fi
  if command -v openssl >/dev/null 2>&1; then
    actual="$(openssl dgst -sha512 -binary "$tmp/maidrun.AppImage" | base64 | tr -d '\n')"
  elif command -v sha512sum >/dev/null 2>&1 && command -v base64 >/dev/null 2>&1 && command -v xxd >/dev/null 2>&1; then
    actual="$(sha512sum "$tmp/maidrun.AppImage" | cut -d' ' -f1 | xxd -r -p | base64 | tr -d '\n')"
  fi
  if [ -n "$expected" ] && [ -n "$actual" ]; then
    if [ "$expected" = "$actual" ]; then
      info "Checksum OK (sha512 matches latest-linux.yml)."
    else
      die "checksum mismatch for $asset_name; the download may be corrupt. Nothing was installed."
    fi
  else
    warn "could not verify the download's sha512 checksum (latest-linux.yml or a sha512 tool unavailable)."
  fi

  # Icon for the menu entry (best effort).
  if ! fetch "$RAW/desktop/icons/icon.png" "$tmp/icon.png"; then
    warn "could not download the icon; the menu entry will use a generic icon."
    rm -f "$tmp/icon.png"
  fi

  mkdir -p "$APP_DIR" "$BIN_DIR" "$(dirname "$DESKTOP_PATH")"
  chmod +x "$tmp/maidrun.AppImage"
  mv -f "$tmp/maidrun.AppImage" "$APPIMAGE_PATH"
  if [ -f "$tmp/icon.png" ]; then mv -f "$tmp/icon.png" "$ICON_PATH"; fi
  printf '%s\n' "$version" > "$VERSION_PATH"

  if [ -e "$LINK_PATH" ] && [ ! -L "$LINK_PATH" ]; then
    warn "$LINK_PATH already exists and is not a symlink; not replacing it. Run $APPIMAGE_PATH directly."
  else
    ln -sfn "$APPIMAGE_PATH" "$LINK_PATH"
  fi

  local icon="$ICON_PATH"
  [ -f "$icon" ] || icon="applications-games"
  cat > "$DESKTOP_PATH" <<EOF
[Desktop Entry]
Type=Application
Name=MAIDRUN
Comment=MAIDRUN - a side-scrolling maid platformer against computer viruses
Exec="$APPIMAGE_PATH" %U
Icon=$icon
Terminal=false
Categories=Game;
StartupWMClass=maidrun
X-MAIDRUN-Installer=install.sh
EOF
  chmod 644 "$DESKTOP_PATH"
  refresh_desktop_db

  info "Installed MAIDRUN $version:"
  info "  AppImage:   $APPIMAGE_PATH"
  info "  Command:    $LINK_PATH -> $APPIMAGE_PATH"
  info "  Menu entry: $DESKTOP_PATH"

  case ":$PATH:" in
    *":$BIN_DIR:"*) info "Start it with: maidrun   (or from your applications menu)" ;;
    *)
      warn "$BIN_DIR is not on your PATH."
      warn "Start it with $LINK_PATH, from the applications menu, or add this to ~/.profile or ~/.bashrc:"
      # shellcheck disable=SC2016
      warn '  export PATH="$HOME/.local/bin:$PATH"'
      ;;
  esac

  # AppImages need FUSE 2 (libfuse.so.2).
  local have_fuse=0
  if { command -v ldconfig >/dev/null 2>&1 && ldconfig -p 2>/dev/null | grep -q 'libfuse\.so\.2'; } \
     || ls /usr/lib/*/libfuse.so.2 /usr/lib/libfuse.so.2 /lib/*/libfuse.so.2 >/dev/null 2>&1; then
    have_fuse=1
  fi
  if [ "$have_fuse" -eq 0 ]; then
    warn "libfuse2 was not found. AppImages need it to run."
    warn "Install it with your package manager, e.g.:"
    warn "  Debian/Ubuntu:  sudo apt install libfuse2   (Ubuntu 24.04+: sudo apt install libfuse2t64)"
    warn "  Fedora:         sudo dnf install fuse-libs"
    warn "  Arch:           sudo pacman -S fuse2"
    warn "Or run without FUSE:  APPIMAGE_EXTRACT_AND_RUN=1 maidrun"
  fi
  info "MAIDRUN updates itself from GitHub Releases."
  info "Uninstall: curl -fsSL $RAW/install.sh | bash -s -- --uninstall"
}

main() {
  case "${1:-}" in
    "") install_app ;;
    --uninstall|uninstall|-u) uninstall ;;
    -h|--help) usage ;;
    *) usage >&2; die "unknown option: $1" ;;
  esac
}

main "$@"
