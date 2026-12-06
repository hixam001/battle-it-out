#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
umask 077

if (( $# < 1 || $# > 2 )); then
    printf 'Usage: %s OUTPUT_DIRECTORY [UBUNTU_BASE_IMAGE]\n' "$0" >&2
    exit 2
fi

recipe_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(git -C "$recipe_dir" rev-parse --show-toplevel)
source_commit=$(git -C "$repo" rev-parse HEAD)
base_name=ubuntu-26.04-server-cloudimg-amd64.img
base_url="https://cloud-images.ubuntu.com/releases/resolute/release-20261129/$base_name"
base_sha256=28e6cfe70a195c262710462f8047639f7948b48adcb4a3f1417fe1a53850ab6d

base_input=""
if (( $# == 2 )); then
    base_input=$(realpath -e -- "$2")
fi
mkdir -- "$1"
output=$(realpath -e -- "$1")
scratch=$(mktemp -d "$output/.build.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
cd -- "$scratch"
if [[ -n "$base_input" ]]; then
    cp --reflink=auto -- "$base_input" base.qcow2
else
    curl --proto '=https' -fsSL --retry 2 --connect-timeout 15 --max-time 600 "$base_url" -o base.qcow2
fi
printf '%s  base.qcow2\n' "$base_sha256" | sha256sum -c

mkdir seed
git -C "$repo" archive "$source_commit" LICENSE THIRD_PARTY_NOTICES.md backend | gzip -n > seed/source.tar.gz
cp -- "$recipe_dir/provision.sh" seed/provision.sh
printf '%s\n' 'instance-id: bio-worker-image-build' 'local-hostname: bio-worker-image-build' > seed/meta-data
cat > seed/user-data <<'CLOUD'
#cloud-config
users: []
ssh_pwauth: false
runcmd:
  - [mkdir, -p, /mnt/bio-seed]
  - [mount, -o, ro, /dev/disk/by-label/cidata, /mnt/bio-seed]
  - [systemd-run, --no-block, --unit=bio-worker-image-build, --property=After=cloud-final.service, --property=StandardOutput=journal+console, --property=StandardError=journal+console, /bin/bash, /mnt/bio-seed/provision.sh, /mnt/bio-seed/source.tar.gz]
CLOUD
xorriso -as mkisofs -quiet -V cidata -J -r -o seed.iso seed
qemu-img create -q -f qcow2 -F qcow2 -b base.qcow2 build.qcow2 8G
printf 'Building %s in QEMU. Console output is in %s/build.log.\n' "$source_commit" "$output"
if ! timeout 900 qemu-system-x86_64 -machine q35,accel=kvm -cpu host -smp 2 -m 3072 \
    -display none -serial stdio -monitor none -no-reboot \
    -drive file=build.qcow2,if=virtio,format=qcow2 \
    -drive file=seed.iso,media=cdrom,readonly=on,format=raw \
    -nic user,model=virtio-net-pci > "$output/build.log" 2>&1 \
    || ! grep -Eq '(^|[[:space:]])BIO_WORKER_IMAGE_READY[[:space:]]*$' "$output/build.log"; then
    printf 'Worker provisioning failed. See %s/build.log.\n' "$output" >&2
    exit 1
fi

qemu-img convert -O qcow2 build.qcow2 worker.qcow2
qemu-img check -q -f qcow2 worker.qcow2
sha256sum worker.qcow2 > worker.qcow2.sha256
printf '%s\n' "$source_commit" > source-commit.txt
mv -- worker.qcow2 worker.qcow2.sha256 source-commit.txt "$output/"
cat -- "$output/worker.qcow2.sha256"
