# Vendored front-end libraries

Served from `/static/vendor/`; the app uses no CDN at runtime. The files are unmodified copies from the npm tarballs on `registry.npmjs.org`.

| Library | Version | Files | License | Source |
|---|---|---|---|---|
| KaTeX | 0.19.1 | `katex/katex.min.js`, `katex/katex.min.css`, `katex/contrib/auto-render.min.js`, `katex/fonts/*.woff2` | MIT (`katex/LICENSE`) | <https://registry.npmjs.org/katex/-/katex-0.19.1.tgz> |
| htmx | 2.0.11 | `htmx/htmx.min.js` | 0BSD (`htmx/LICENSE`) | <https://registry.npmjs.org/htmx.org/-/htmx.org-2.0.11.tgz> |
| Pico CSS | 2.1.1 | `pico/pico.min.css` | MIT (`pico/LICENSE.md`) | <https://registry.npmjs.org/@picocss/pico/-/pico-2.1.1.tgz> |

Only the WOFF2 fonts are kept. `katex.min.css` also lists WOFF and TTF sources, but browsers load the first supported one, which is WOFF2.

## Updating

1. Download the new tarball with `curl` into an empty directory and check it against `dist.integrity` from the registry.
2. Extract it and copy the files listed above (for KaTeX, the package's `dist/` directory plus `LICENSE`).
3. Update the versions and URLs in this table.
