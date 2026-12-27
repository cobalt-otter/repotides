# Contributing to RepoTides

A useful issue includes your OS, Git and Python versions, the exact command, what you expected, and a small **fictional** reproduction. Never upload a private report, raw history, real commit subjects or personal details. To describe a possible security issue, use the repository's private vulnerability reporting channel if available. Keep sensitive material out of public issues.

## Local checks

Use Python 3.10+, Git 2.36+ and, for the optional browser suite, Node.js 22+. Run these at the source root.

```sh
python3 -m unittest discover -v
npm ci --ignore-scripts
npx playwright install chromium
node tests/browser.mjs
```

The Python suite creates disposable repositories. The browser suite opens local documents with the network disabled, exercises charts and evidence, and fails on network requests and browser errors. The CLI has no runtime Python dependencies.

## Changing the report

- Edit the files in `repotides/web/`. The renderer hashes the script for the document's content security policy. Keep data in the inert JSON tag. Use DOM text nodes for user strings. No CDNs, telemetry, storage or remote resources.
- Keep scores, bulk exclusions and denominators consistent between `analysis.py` and `web/app.js`. Include a hand-calculated fixture and the exact supporting commit IDs for ranking changes.
- Build public fixtures with `python3 -m repotides demo -o docs/index.html --force`. Never run `report` against real history for docs, screenshots or CI. To update the screenshot, capture the entire freshly generated sample at 1440 CSS pixels wide and 1× scale in Chromium.
- Keep the English and Simplified Chinese READMEs in sync. Include a short explanation of the user-visible change and the checks you ran in each pull request.

## Packaging

```sh
python3 -m pip install build
python3 -m build
python3 -I scripts/build_zipapp.py
```

Alternatively run `uv build`. This produces a source archive and a pure-Python wheel under `dist/`. Install the wheel in a disposable environment and run `repotides demo` outside the source checkout to check that all assets are present. CI performs this check and compares the result with the checked-in sample. CI has read-only permissions and publishes nothing.

The standalone CLI is written to `dist/repotides.pyz`. The archive contains the Python modules, the three web assets, the MIT license, and an entry point. Run `python3 -I dist/repotides.pyz demo -o sample.html` to check it. The composite action uses the same analysis engine. Its tests use temporary Git branches and local summary files without requesting GitHub credentials.
