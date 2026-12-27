# FerroTLS website

Static site (no build step needed to view it): open `index.html`.

`index.html`, `safe.html`, `fast.html`, `flexible.html`, `docs.html`, `status.html` are generated:

    python3 tools/build.py        # reads tools/results.csv, writes the pages

`tools/index.orig.html` is the supplied home page; `tools/results.csv` comes from the `ferrotls-bench` project.

Before publishing, check: the footer text and GitHub URL in the pages come from the supplied index
and differ from `Cargo.toml` (repository, owner name). Make them agree.
The performance page shows FerroTLS behind rustls and OpenSSL; update it when you re-measure.
