#!/bin/sh
# Build the site into public/ from the sources in this repository.
#
#   sh build.sh
#
# Steps:
#   1. landing/build.py writes the landing page (index.html) and 404.html.
#   2. Hugo builds the documentation (docs/) into docs/.
#   3. static/ (fonts, _headers, third-party notices) and LICENSE.txt are copied in.
#   4. check.py checks the result. Only a site that passes replaces public/.
#
# Hugo and its theme are not kept in this repository. They are fetched at the
# pinned versions below and kept in .cache/, and are checked again on every
# build, so a damaged cache is never used. The fetch needs Linux on amd64 or
# arm64. Once .cache/ is filled, building needs no network.
#
# All work happens in a new directory under .cache/ that is removed at the
# end. The only other paths this script removes are public/ and .cache/lock.
# Builds in the same checkout run one after another.
set -eu
umask 022

HUGO_VERSION=0.172.4
HUGO_SHA256_AMD64=e7a5c3373338eea0dad89f13a612ea2885cf60b25d72f33ce772f4a6f9a82a14
HUGO_SHA256_ARM64=71d0878bd8bc87d4e7ea287286cba5d2d12bb54a81f58a630323fe425eb8c0a6
THEME_REPO=https://github.com/alex-shpak/hugo-book
THEME_COMMIT=c3319fd7fa8fa18f8f2c3dcaa4f7193652f88b15   # tag v0.16.0

fail() { echo "build.sh: $*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "missing command: $1"; }

for c in dirname env mkdir mktemp rm rmdir cp mv sed find sleep tar git sha256sum uname python3; do need "$c"; done

ROOT=$(cd "$(dirname "$0")" && pwd) || fail "cannot find the directory of build.sh"
[ -n "$ROOT" ] && [ "$ROOT" != / ] || fail "build.sh must not sit in the root directory"
CACHE=$ROOT/.cache
PUBLIC=$ROOT/public

WORK=
LOCKED=
cleanup() {
  [ -z "$WORK" ] || rm -rf "$WORK"
  # A failed cleanup must not change the exit status of the build.
  [ -z "$LOCKED" ] || rmdir "$CACHE/lock" 2>/dev/null || :
}
trap cleanup EXIT
trap 'exit 1' INT TERM HUP

mkdir -p "$CACHE/dl"
n=0
until mkdir "$CACHE/lock" 2>/dev/null; do
  n=$((n + 1))
  [ "$n" -le 300 ] || fail "another build holds $CACHE/lock (remove it if none is running)"
  sleep 1
done
LOCKED=1
# A build that fails leaves no public/ behind, so an old site is never served by mistake.
rm -rf "$PUBLIC"
WORK=$(mktemp -d "$CACHE/work.XXXXXX")
mkdir "$WORK/bin" "$WORK/themes" "$WORK/home" "$WORK/tmp" "$WORK/hugo-cache" "$WORK/stage"

# sha_ok <file> <sha256>
sha_ok() { s=$(sha256sum "$1") || return 1; [ "${s%% *}" = "$2" ]; }

# --- Hugo (extended) ---------------------------------------------------------
# The archive is copied to the work directory and checked there, so what is
# checked is what is unpacked. A cached archive that does not match is dropped
# and fetched again.
case $(uname -s)-$(uname -m) in
  Linux-x86_64)              arch=amd64; want=$HUGO_SHA256_AMD64 ;;
  Linux-aarch64|Linux-arm64) arch=arm64; want=$HUGO_SHA256_ARM64 ;;
  *) fail "no pinned Hugo for $(uname -s) $(uname -m)" ;;
esac
name=hugo_extended_${HUGO_VERSION}_linux-$arch.tar.gz
tgz=$WORK/$name
if [ -f "$CACHE/dl/$name" ] && cp "$CACHE/dl/$name" "$tgz" && sha_ok "$tgz" "$want"; then
  :
else
  rm -f "$CACHE/dl/$name" "$tgz"
  need curl
  echo "build.sh: fetching Hugo $HUGO_VERSION"
  curl -fsSL --retry 3 -o "$tgz" \
    "https://github.com/gohugoio/hugo/releases/download/v$HUGO_VERSION/$name" || fail "cannot download $name"
  sha_ok "$tgz" "$want" || fail "checksum mismatch for $name"
  cp "$tgz" "$CACHE/dl/$name.part" && mv "$CACHE/dl/$name.part" "$CACHE/dl/$name"
fi
tar -xzf "$tgz" -C "$WORK/bin" hugo
HUGO=$WORK/bin/hugo

# --- Theme (hugo-book, used unmodified) --------------------------------------
# The cache is a bare git repository holding the pinned commit. It is checked
# with git fsck on every build; the theme files come out of it with git archive,
# so they are exactly the files of that commit.
THEME_GIT=$CACHE/hugo-book.git
git_in() { d=$1; shift; env GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git -c core.autocrlf=false -c core.eol=lf --git-dir="$d" "$@"; }
theme_ok() { git_in "$1" fsck --strict --no-dangling >/dev/null 2>&1 && git_in "$1" cat-file -e "$THEME_COMMIT^{commit}" 2>/dev/null; }
if ! { [ -d "$THEME_GIT" ] && theme_ok "$THEME_GIT"; }; then
  rm -rf "$THEME_GIT"
  echo "build.sh: fetching hugo-book (tag v0.16.0)"
  new=$CACHE/hugo-book.git.part
  rm -rf "$new"
  git_in "$new" init -q --bare \
    && git_in "$new" fetch -q --depth 1 "$THEME_REPO" "$THEME_COMMIT" \
    && theme_ok "$new" || { rm -rf "$new"; fail "cannot fetch the theme at $THEME_COMMIT"; }
  mv "$new" "$THEME_GIT"
fi
mkdir "$WORK/themes/hugo-book"
git_in "$THEME_GIT" archive -o "$WORK/theme.tar" "$THEME_COMMIT"
tar -xf "$WORK/theme.tar" -C "$WORK/themes/hugo-book"

# --- Build -------------------------------------------------------------------
# Hugo runs on a copy of docs/ and with a fixed environment, so nothing is left
# in the source tree and no HUGO_* variable of the caller changes the output.
STAGE=$WORK/stage
cp -R "$ROOT/docs" "$WORK/docs"

python3 -I "$ROOT/landing/build.py" "$STAGE"

env -i PATH="$PATH" HOME="$WORK/home" TMPDIR="$WORK/tmp" TZ=UTC LC_ALL=C HUGO_CACHEDIR="$WORK/hugo-cache" \
  "$HUGO" --minify --gc --quiet --source "$WORK/docs" --themesDir "$WORK/themes" --destination "$STAGE/docs"

# Drop the source map reference from the search library (the map is not shipped).
sed 's|//# sourceMappingURL=[^[:space:]]*||' "$STAGE/docs/minisearch.min.js" > "$WORK/minisearch.js"
mv "$WORK/minisearch.js" "$STAGE/docs/minisearch.min.js"

# Hugo leaves empty directories where the theme files were left out.
find "$STAGE" -depth -type d -empty -exec rmdir {} +

cp -R "$ROOT/static/." "$STAGE/"
cp "$ROOT/LICENSE" "$STAGE/LICENSE.txt"

python3 -I "$ROOT/check.py" "$STAGE" || fail "the built site did not pass check.py"

mv "$STAGE" "$PUBLIC"
echo "build.sh: wrote $PUBLIC"
