#!/bin/sh
# Build the site into public/ from the sources in this repository.
#
#   sh build.sh
#
# Steps:
#   1. Fetch Hugo and the hugo-book theme at the pinned versions below. Hugo is
#      checked against a pinned SHA-256 before it is unpacked, and the theme is
#      checked against a pinned commit. Nothing is kept between builds, so the
#      build needs network access. The fetch supports Linux on amd64 and arm64.
#   2. landing/build.py writes the landing page (index.html) and 404.html.
#   3. Hugo builds the documentation (docs/) into docs/.
#   4. static/ (fonts, _headers, third-party notices) and LICENSE.txt are copied in.
#   5. check.py checks the result. Only a site that passes becomes public/.
#
# Invariants:
#   - A build that exits with status 0 has put a whole tree that passed
#     check.py at public/. A later build moves it away before it builds.
#   - The only thing this script deletes is the work directory (.work.XXXXXX in
#     this directory) that it created itself. An old public/ is moved into the
#     work directory first, and goes when the work directory goes.
#   - Hugo is not unpacked before its checksum matches, and the theme is not
#     checked out before the fetched commit is the pinned one.
#   - A tree that fails check.py never becomes public/.
# While one build holds the lock, any other build in the same checkout fails at once.
set -eu
umask 022

HUGO_VERSION=0.172.4
HUGO_SHA256_AMD64=e7a5c3373338eea0dad89f13a612ea2885cf60b25d72f33ce772f4a6f9a82a14
HUGO_SHA256_ARM64=71d0878bd8bc87d4e7ea287286cba5d2d12bb54a81f58a630323fe425eb8c0a6
THEME_REPO=https://github.com/alex-shpak/hugo-book
THEME_COMMIT=c3319fd7fa8fa18f8f2c3dcaa4f7193652f88b15   # tag v0.16.0

fail() { echo "build.sh: $*" >&2; exit 1; }

for c in python3 curl tar sha256sum git uname env flock mkdir mktemp rm rmdir cp mv sed find; do
  command -v "$c" >/dev/null 2>&1 || fail "missing command: $c"
done
case $(uname -s)-$(uname -m) in
  Linux-x86_64)              arch=amd64; want=$HUGO_SHA256_AMD64 ;;
  Linux-aarch64|Linux-arm64) arch=arm64; want=$HUGO_SHA256_ARM64 ;;
  *) fail "no pinned Hugo for $(uname -s) $(uname -m)" ;;
esac

# The directory of this script, without command substitution (it would drop a trailing newline).
unset CDPATH
d=${0%/*}; [ "$d" != "$0" ] || d=.; [ -n "$d" ] || d=/
cd -- "$d" || fail "cannot enter the directory of build.sh"
ROOT=$PWD
[ "$ROOT" != / ] || fail "build.sh must not sit in the root directory"
[ -f "$ROOT/build.sh" ] || fail "run this script as: sh build.sh"

# One build at a time in a checkout: the kernel lock on this file is held until
# the shell exits (after the clean-up below), and goes with the process if it dies.
exec 9< "$ROOT/build.sh"
flock -n 9 || fail "another build is running in this checkout"

WORK=$(mktemp -d "$ROOT/.work.XXXXXX") || fail "cannot create a work directory in $ROOT"
cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT
trap 'exit 1' INT TERM HUP

if [ -e "$ROOT/public" ]; then mv -T "$ROOT/public" "$WORK/old-public" || fail "cannot move public/ aside"; fi
mkdir "$WORK/bin" "$WORK/hugo-book" "$WORK/stage"

echo "build.sh: fetching Hugo $HUGO_VERSION"
name=hugo_extended_${HUGO_VERSION}_linux-$arch.tar.gz
curl -fsSL --retry 3 -o "$WORK/$name" "https://github.com/gohugoio/hugo/releases/download/v$HUGO_VERSION/$name" \
  || fail "cannot download $name"
sum=$(sha256sum < "$WORK/$name") || fail "cannot checksum $name"
[ "${sum%% *}" = "$want" ] || fail "checksum mismatch for $name"
tar -xzf "$WORK/$name" -C "$WORK/bin" hugo

# The theme is fetched into a new repository, so no git settings of the user,
# the machine or an earlier build can change which files come out.
echo "build.sh: fetching hugo-book (tag v0.16.0)"
theme() { env GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_ATTR_NOSYSTEM=1 \
  git -C "$WORK/hugo-book" "$@"; }
theme init -q --template= \
  && theme fetch -q --depth 1 "$THEME_REPO" "$THEME_COMMIT" \
  && fetched=$(theme rev-parse FETCH_HEAD) \
  && [ "$fetched" = "$THEME_COMMIT" ] \
  && theme checkout -q "$THEME_COMMIT" \
  || fail "cannot fetch the theme at $THEME_COMMIT"

# Hugo runs on a copy of docs/ and with a fixed environment, so nothing is left
# in the source tree and no HUGO_* variable of the caller changes the output.
cp -R "$ROOT/docs" "$WORK/docs"
python3 -I "$ROOT/landing/build.py" "$WORK/stage"
env -i PATH="$PATH" HOME="$WORK" TMPDIR="$WORK" TZ=UTC LC_ALL=C HUGO_CACHEDIR="$WORK/hugo-cache" \
  "$WORK/bin/hugo" --minify --gc --quiet --source "$WORK/docs" --themesDir "$WORK" --destination "$WORK/stage/docs"

# Drop the source map reference from the search library (the map is not shipped).
sed 's|//# sourceMappingURL=[^[:space:]]*||' "$WORK/stage/docs/minisearch.min.js" > "$WORK/minisearch.js"
mv "$WORK/minisearch.js" "$WORK/stage/docs/minisearch.min.js"

# Hugo leaves empty directories where the theme files were left out.
find "$WORK/stage" -depth -type d -empty -exec rmdir {} +

cp -R "$ROOT/static/." "$WORK/stage/"
cp "$ROOT/LICENSE" "$WORK/stage/LICENSE.txt"

python3 -I "$ROOT/check.py" "$WORK/stage" || fail "the built site did not pass check.py"
mv -T "$WORK/stage" "$ROOT/public" || fail "cannot create public/ (is another build running here?)"
echo "build.sh: wrote $ROOT/public"
