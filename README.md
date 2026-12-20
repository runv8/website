# runv8 site

The source of the [runv8](https://github.com/runv8/runv8) site at <https://runv8.dev>: the landing page at `/` and the documentation at `/docs/`.

```sh
sh build.sh    # writes the site to public/
sh check.sh    # checks public/ again: links, anchors, and leftovers
```

`build.sh` needs `python3`, `git`, `tar`, `sha256sum` and the usual shell tools, and `curl` when it has to download. It checks the site before it replaces `public/`, and it fails if the check fails.

## Fetched tools and the cache

Hugo (extended, 0.172.4) and the hugo-book theme (v0.16.0) are not kept in this repository. `build.sh` fetches them at pinned versions: the Hugo archive, checked against a pinned SHA-256, and the theme as a git repository holding one pinned commit. The fetch supports Linux on amd64 and arm64 only.

They are kept in `.cache/`: the Hugo archive and the theme repository, nothing else. Both are checked on every build. A cache entry that does not match is fetched again, so deleting `.cache/` is always safe. Once `.cache/` is filled, a build needs no network. Builds in the same checkout run one after another.

## Layout

| Path | What it holds |
|---|---|
| `landing/` | The landing page source and `build.py`, which writes `index.html` and `404.html`. |
| `docs/` | The Hugo project: `hugo.toml`, the pages in `content/`, `assets/` and `layouts/`. The layouts add the top bar and replace two theme partials (the theme's brand link and its generator tag) with empty ones. |
| `static/` | Files copied as they are: the fonts and their license, `_headers`, the third-party notices. |
| `check.py` | The check that `build.sh` and `check.sh` run. |
| `wrangler.jsonc` | Serves `public/` as static assets on Cloudflare Workers. |

The pages in `docs/content/` are copies of the documents in the runv8 repository. The content is under the Apache-2.0 license (`LICENSE`, also served as `/LICENSE.txt`). Third-party notices are in `static/third-party-notices.txt` and `static/fonts/OFL.txt`.
