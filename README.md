# runv8 site trial

Temporary repository for trying out hosting of the [runv8](https://github.com/runv8/runv8) site at <https://runv8.dev>. The site will move into the runv8 repository, and this repository will be deleted.

- `public/` is the built site: the landing page at `/`, the documentation at `/docs/`.
- `wrangler.jsonc` tells Cloudflare Workers to serve `public/` as static assets at `runv8.dev`.

The content comes from the runv8 repository and is under the Apache-2.0 license (`LICENSE`, also served as `/LICENSE.txt`). Third-party notices are in `public/third-party-notices.txt` and `public/fonts/OFL.txt`.
