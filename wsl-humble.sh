#!/usr/bin/env bash
# Enter the Jammy environment from another Ubuntu WSL release.
# First use: ./wsl-humble.sh --setup
# Thereafter: ./wsl-humble.sh bash   or   ./wsl-humble.sh <command> [args...]
set -euo pipefail

workspace=$(cd -- "$(dirname -- "$0")" && pwd -P)
if (( EUID != 0 )); then
    exec sudo -- "$workspace/wsl-humble.sh" "$@"
fi
root=/opt/robotics-jammy
owner=$(stat -c %u "$workspace")
account=$(getent passwd "$owner" | cut -d: -f1)
group=$(id -g "$account")
user_home=$(getent passwd "$owner" | cut -d: -f6)
if [[ $owner == 0 || $workspace != "$user_home/"* ]]; then
    echo "Place the checkout under the WSL user's home and run this script there." >&2
    exit 1
fi

if [[ ${1:-} == --setup && ! -x "$root/bin/bash" ]]; then
    cache=$(mktemp -d)
    trap 'rm -f -- "$cache"/{SHA256SUMS,ubuntu-base-22.04.5-base-amd64.tar.gz}; rmdir "$cache"' EXIT
    (
        cd "$cache"
        release=https://cdimage.ubuntu.com/ubuntu-base/releases/22.04/release
        image=ubuntu-base-22.04.5-base-amd64.tar.gz
        curl -fLSs --retry 3 "$release/$image" -o "$image"
        curl -fLSs --retry 3 "$release/SHA256SUMS" -o SHA256SUMS
        grep -F "$image" SHA256SUMS | sha256sum -c
        mkdir -p "$root"
        tar xpf "$image" -C "$root"
    )
fi
if [[ ! -x "$root/bin/bash" ]]; then
    echo "Run $0 --setup first." >&2
    exit 1
fi

for path in /dev /proc /sys "$user_home" /mnt/wslg /tmp/.X11-unix /usr/lib/wsl/lib /usr/lib/wsl/drivers; do
    [[ -d $path ]] || continue
    mkdir -p "$root$path"
    if ! mountpoint -q "$root$path"; then
        if [[ $path == /dev ]]; then mount --rbind "$path" "$root$path"; else mount --bind "$path" "$root$path"; fi
        mount --make-rslave "$root$path"
    fi
done
mkdir -p "$root/run/user/$owner"
chown "$owner:$group" "$root/run/user/$owner"
chmod 700 "$root/run/user/$owner"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
if [[ ! -s "$root/etc/machine-id" ]]; then
    chroot "$root" sh -c 'cat /proc/sys/kernel/random/uuid | tr -d - > /etc/machine-id'
fi

if [[ ${1:-} == --setup ]]; then
    ubuntu_mirror=${UBUNTU_MIRROR:-https://archive.ubuntu.com/ubuntu}
    ros_mirror=${ROS_MIRROR:-http://packages.ros.org/ros2/ubuntu}
    mkdir -p "$root/etc/ssl/certs"
    if [[ ! -s $root/etc/ssl/certs/ca-certificates.crt ]]; then
        cp /etc/ssl/certs/ca-certificates.crt "$root/etc/ssl/certs/"
    fi
    printf 'deb %s %s main universe restricted multiverse\n' "$ubuntu_mirror" jammy "$ubuntu_mirror" jammy-updates "$ubuntu_mirror" jammy-security >"$root/etc/apt/sources.list"
    curl -fsSL --retry 3 https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o "$root/usr/share/keyrings/ros-archive-keyring.gpg"
    curl -fsSL --retry 3 https://packages.osrfoundation.org/gazebo.gpg -o "$root/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg"
    echo "deb [signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] $ros_mirror jammy main" >"$root/etc/apt/sources.list.d/ros2.list"
    echo 'deb [signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable jammy main' >"$root/etc/apt/sources.list.d/gazebo-stable.list"
    printf '#!/bin/sh\nexit 101\n' >"$root/usr/sbin/policy-rc.d"
    chmod 755 "$root/usr/sbin/policy-rc.d"
    chroot "$root" getent group "$group" >/dev/null || chroot "$root" groupadd -g "$group" "$account"
    chroot "$root" getent passwd "$owner" >/dev/null || chroot "$root" useradd -u "$owner" -g "$group" -d "$user_home" -s /bin/bash "$account"
    chroot "$root" apt-get update
    DEBIAN_FRONTEND=noninteractive chroot "$root" apt-get install -y --no-install-recommends \
        ros-humble-ros-base ros-humble-rviz2 ros-humble-robot-state-publisher ros-humble-xacro \
        ros-humble-ros-gzharmonic-bridge ros-humble-ros-gzharmonic-sim ros-humble-example-interfaces \
        ros-humble-ament-lint-auto ros-humble-ament-lint-common ros-humble-control-msgs ros-humble-tf2-tools \
        ros-humble-joint-state-publisher-gui python3-colcon-common-extensions python3-venv curl gz-sim8-cli gz-transport13-cli libgz-sim8-dev \
        libgz-sim8-plugins libgz-rendering8-ogre2 libgz-physics7-dartsim rapidjson-dev build-essential \
        pkg-config cmake git mesa-utils x11-utils libgl1-mesa-dri ca-certificates fonts-dejavu-core locales xterm tmux
    exit
fi
if (( $# == 0 )); then set -- bash; fi
exec env -i HOME="$user_home" USER="$account" LANG=C.UTF-8 LC_ALL=C.UTF-8 TERM="${TERM:-xterm}" \
    DISPLAY="${DISPLAY:-:0}" XDG_RUNTIME_DIR="/run/user/$owner" PULSE_SERVER=unix:/mnt/wslg/PulseServer \
    QT_QPA_PLATFORM=xcb LD_LIBRARY_PATH=/usr/lib/wsl/lib PATH=/usr/local/sbin:/usr/sbin:/usr/local/bin:/usr/bin:/sbin:/bin \
    chroot --userspec="$owner:$group" "$root" /bin/bash -c \
    'cd "$1"; shift; source /opt/ros/humble/setup.bash && exec "$@"' wsl-humble "$workspace" "$@"
