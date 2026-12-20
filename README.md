# runv8 site

The source of the [runv8](https://github.com/runv8/runv8) site at <https://runv8.dev>: the landing page at `/` and the documentation at `/docs/`.

```sh
sh build.sh    # writes the site to public/
sh check.sh    # checks public/: links, anchors, and leftovers
```

`build.sh` needs `python3`, `curl`, `tar`, `sha256sum` and `git`. It fetches Hugo (extended, 0.172.4) and the hugo-book theme (v0.16.0) at pinned versions, checks them, and keeps them in `.cache/`, so later builds need no network. `SITE_CACHE` and `SITE_OUT` change where the cache and the output go.

| Path | What it holds |
|---|---|
| `landing/` | The landing page source and `build.py`, which writes `index.html` and `404.html`. |
| `docs/` | The Hugo project: `hugo.toml`, the pages in `content/`, `assets/` and `layouts/`. The layouts add the top bar and replace two theme partials (the theme's brand link and its generator tag) with empty ones. |
| `static/` | Files copied as they are: the fonts and their license, `_headers`, the third-party notices. |
| `wrangler.jsonc` | Serves `public/` as static assets on Cloudflare Workers. |

The pages in `docs/content/` are copies of the documents in the runv8 repository. The content is under the Apache-2.0 license (`LICENSE`, also served as `/LICENSE.txt`). Third-party notices are in `static/third-party-notices.txt` and `static/fonts/OFL.txt`.
