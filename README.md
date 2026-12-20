# runv8 site

The source of the [runv8](https://github.com/runv8/runv8) site at <https://runv8.dev>: the landing page at `/` and the documentation at `/docs/`.

```sh
sh build.sh    # writes the site to public/
sh check.sh    # checks public/ again: links, anchors, and leftovers
```

`build.sh` needs `python3`, `curl`, `git`, `tar`, `sha256sum`, `flock` and the usual shell tools.

## Fetched tools

Hugo (extended, 0.172.4) and the hugo-book theme (v0.16.0) are not kept in this repository. Every build fetches them at pinned versions, so it needs network access: the Hugo archive is checked against a pinned SHA-256 before it is unpacked, and the theme is fetched at a pinned commit. The fetch supports Linux on amd64 and arm64 only.

`build.sh` builds in a temporary directory next to `public/` and keeps these promises:

- A build that exits with status 0 has put a whole site that passed `check.py` at `public/`. A later build moves that `public/` away before it builds, so `public/` is absent until the checked site is moved into place.
- The only thing it deletes is the temporary directory it created. An old `public/` is moved into that directory first, so it goes with it.
- Hugo is not unpacked before its checksum matches, and the theme is not checked out before the fetched commit is the pinned one.
- A site that fails `check.py` never becomes `public/`.
- Two builds never run in the same checkout at once: while one holds the lock, any other fails at once.

If a build stops before it reaches the `public/` step because a command is missing, an old `public/` stays where it was.

## Layout

| Path | What it holds |
|---|---|
| `landing/` | The landing page source and `build.py`, which writes `index.html` and `404.html`. |
| `docs/` | The Hugo project: `hugo.toml`, the pages in `content/`, `assets/` and `layouts/`. The layouts add the top bar and replace two theme partials (the theme's brand link and its generator tag) with empty ones. |
| `static/` | Files copied as they are: the fonts and their license, `_headers`, the third-party notices. |
| `check.py` | The check that `build.sh` and `check.sh` run. |
| `wrangler.jsonc` | Serves `public/` as static assets on Cloudflare Workers. |

The pages in `docs/content/` are copies of the documents in the runv8 repository. The content is under the Apache-2.0 license (`LICENSE`, also served as `/LICENSE.txt`). Third-party notices are in `static/third-party-notices.txt` and `static/fonts/OFL.txt`.
