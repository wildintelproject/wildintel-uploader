#!/bin/sh
# The .deb and .rpm of Linux (#369), made with fpm from the folder PyInstaller builds (WU_ONEDIR=1), for the release
# workflow and `wucli package build -f deb|rpm`. Build that folder on an old system (Ubuntu 22.04): its glibc is the
# oldest the packages run on.
#
#   sh packaging/linux/build-packages.sh <built folder> <version> <output folder> <deb|rpm>...
#
# It needs fpm (gem install fpm) and, for the .rpm, rpmbuild.
set -eu

[ $# -ge 4 ] || { echo "usage: $0 <built folder> <version> <output folder> <deb|rpm>..." >&2; exit 2; }
built=$(cd "$1" && pwd); version=$2; mkdir -p "$3"; out=$(cd "$3" && pwd); shift 3
root=$(cd "$(dirname "$0")/../.." && pwd)

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf '[Desktop Entry]\nType=Application\nName=Camtrap Flow\nExec=wildintel-uploader\nIcon=wildintel-uploader\nTerminal=true\nCategories=Science;\n' \
  > "$tmp/wildintel-uploader.desktop"
ln -s /opt/wildintel-uploader/wildintel-uploader "$tmp/wildintel-uploader"
cp "$root/docs/img/wildintel-uploader-icon.png" "$tmp/wildintel-uploader.png"
chmod 644 "$tmp/wildintel-uploader.desktop" "$tmp/wildintel-uploader.png"

# "~" sorts before the release it is a build of: 0.0.0~dev is older than 0.0.0
package_version=$(printf '%s' "$version" | tr '-' '~')

# The glibc of Ubuntu 22.04, where they are built: with an older one the app would install and not start.
glibc=2.35

for format in "$@"; do
  case $format in
    deb) set_format="--deb-no-default-config-files"; libc="libc6 >= $glibc" ;;
    # No build-id links: the libraries PyInstaller copies are those of the system, and two packages can't own one link.
    rpm) set_format="--rpm-rpmbuild-define=_build_id_links none"; libc="glibc >= $glibc" ;;
    *) echo "unknown format: $format" >&2; exit 2 ;;
  esac
  # perl: the ExifTool inside is a Perl program.
  fpm -s dir -t "$format" -f \
    --name camtrap-flow --version "$package_version" --iteration 1 --architecture x86_64 \
    --description "Camtrap Flow: import camera-trap deployments into Trapper" \
    --license GPL-3.0-or-later --url https://github.com/wildintelproject/wildintel-uploader \
    --maintainer "WildINTEL project" --vendor "WildINTEL project" --category science \
    --depends "$libc" --depends perl --directories /opt/wildintel-uploader "$set_format" \
    --package "$out/camtrap-flow-$version-linux-x86_64.$format" \
    "$built/=/opt/wildintel-uploader" \
    "$tmp/wildintel-uploader=/usr/bin/wildintel-uploader" \
    "$tmp/wildintel-uploader.desktop=/usr/share/applications/wildintel-uploader.desktop" \
    "$tmp/wildintel-uploader.png=/usr/share/icons/hicolor/512x512/apps/wildintel-uploader.png"
done
