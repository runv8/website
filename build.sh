#!/bin/sh
# Build the site into public/ from the sources in this repository.
#
#   sh build.sh
#
# Steps:
#   1. landing/build.py writes the landing page (index.html) and 404.html.
#   2. Hugo builds the documentation (docs/) into public/docs/.
#   3. static/ (fonts, _headers, third-party notices) and LICENSE.txt are copied in.
#
# Hugo and its theme are not kept in this repository. They are fetched at the
# pinned versions below, checked, and kept in a cache directory, so a second
# build needs no network.
#
# Environment:
#   SITE_CACHE  where Hugo and the theme are kept (default: .cache/ here)
#   SITE_OUT    where the site is written        (default: public/ here)
set -eu

HUGO_VERSION=0.172.4
HUGO_SHA256_AMD64=e7a5c3373338eea0dad89f13a612ea2885cf60b25d72f33ce772f4a6f9a82a14
HUGO_SHA256_ARM64=71d0878bd8bc87d4e7ea287286cba5d2d12bb54a81f58a630323fe425eb8c0a6
THEME_REPO=https://github.com/alex-shpak/hugo-book
THEME_COMMIT=c3319fd7fa8fa18f8f2c3dcaa4f7193652f88b15   # tag v0.16.0

ROOT=$(cd "$(dirname "$0")" && pwd)
CACHE=${SITE_CACHE:-$ROOT/.cache}
OUT=${SITE_OUT:-$ROOT/public}

fail() { echo "build.sh: $*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "missing command: $1"; }

for c in python3 cat cp mv rm rmdir mkdir sed find cut; do need "$c"; done

# --- Hugo (extended) ---------------------------------------------------------
HUGO_DIR=$CACHE/hugo-$HUGO_VERSION
HUGO=$HUGO_DIR/hugo
have=
[ -x "$HUGO" ] && have=$("$HUGO" version 2>/dev/null || true)
case $have in
  "hugo v$HUGO_VERSION-"*) ;;
  *)
  need curl; need tar; need sha256sum; need uname
  case $(uname -s)-$(uname -m) in
    Linux-x86_64)          arch=amd64; want=$HUGO_SHA256_AMD64 ;;
    Linux-aarch64|Linux-arm64) arch=arm64; want=$HUGO_SHA256_ARM64 ;;
    *) fail "no pinned Hugo for $(uname -s) $(uname -m)" ;;
  esac
  name=hugo_extended_${HUGO_VERSION}_linux-$arch.tar.gz
  rm -rf "$HUGO_DIR"; mkdir -p "$HUGO_DIR"
  echo "build.sh: fetching Hugo $HUGO_VERSION"
  curl -fsSL --retry 3 -o "$HUGO_DIR/$name" \
    "https://github.com/gohugoio/hugo/releases/download/v$HUGO_VERSION/$name" || fail "cannot download $name"
  got=$(sha256sum "$HUGO_DIR/$name" | cut -d' ' -f1)
  [ "$got" = "$want" ] || { rm -rf "$HUGO_DIR"; fail "checksum mismatch for $name"; }
  tar -xzf "$HUGO_DIR/$name" -C "$HUGO_DIR" hugo
  rm -f "$HUGO_DIR/$name"
  ;;
esac

# --- Theme (hugo-book, used unmodified) --------------------------------------
THEMES=$CACHE/themes
if [ ! -d "$THEMES/hugo-book" ] || [ "$(cat "$THEMES/hugo-book.commit" 2>/dev/null)" != "$THEME_COMMIT" ]; then
  need git
  echo "build.sh: fetching hugo-book (tag v0.16.0)"
  rm -rf "$THEMES"; mkdir -p "$THEMES/hugo-book"
  (
    cd "$THEMES/hugo-book"
    git init -q
    git fetch -q --depth 1 "$THEME_REPO" "$THEME_COMMIT"
    git checkout -q FETCH_HEAD
    [ "$(git rev-parse HEAD)" = "$THEME_COMMIT" ]
  ) || { rm -rf "$THEMES"; fail "cannot fetch the theme at $THEME_COMMIT"; }
  rm -rf "$THEMES/hugo-book/.git"
  echo "$THEME_COMMIT" > "$THEMES/hugo-book.commit"
fi

# --- Build -------------------------------------------------------------------
# Hugo runs on a copy of docs/, so it leaves nothing behind in the source tree.
WORK=$CACHE/work
STAGE=$WORK/public
rm -rf "$WORK"; mkdir -p "$STAGE" "$WORK/hugo-cache"
cp -R "$ROOT/docs" "$WORK/docs"

python3 -I "$ROOT/landing/build.py" "$STAGE"

(cd "$WORK/docs" && HUGO_CACHEDIR=$WORK/hugo-cache "$HUGO" --minify --gc --quiet \
  --themesDir "$THEMES" --destination "$STAGE/docs")

# Drop the source map reference from the search library (the map is not shipped).
sed 's|//# sourceMappingURL=[^[:space:]]*||' "$STAGE/docs/minisearch.min.js" > "$WORK/minisearch.js"
mv "$WORK/minisearch.js" "$STAGE/docs/minisearch.min.js"

# Hugo leaves empty directories where the theme files were left out.
find "$STAGE" -depth -type d -empty -exec rmdir {} \;

cp -R "$ROOT/static/." "$STAGE/"
cp "$ROOT/LICENSE" "$STAGE/LICENSE.txt"

rm -rf "$OUT"; mkdir -p "$(dirname "$OUT")"
cp -R "$STAGE" "$OUT"
rm -rf "$WORK"
echo "build.sh: wrote $OUT"
