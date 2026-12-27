**Find the test, migration or documentation file that usually changes alongside your edit.**

[Try the interactive Git history demo](https://cobalt-otter.github.io/repotides/) · [简体中文](https://github.com/cobalt-otter/repotides/blob/v0.1.0/README.zh-CN.md)

Download `repotides.pyz` and run the following commands with Python 3.10+ and Git 2.36+ on Linux or macOS.

```sh
python3 -I repotides.pyz review /path/to/repo --staged
python3 -I repotides.pyz report /path/to/repo -o history.html
```

- Inspect the exact commits behind each suggestion. Merge-base comparisons keep the proposed changes out of the evidence.
- Explore activity over time, contributor history and frequently changed files in a self-contained HTML report.
- Use the read-only GitHub Action for a pull request summary, or export JSON for other tools.

The attached `repotides-demo.html` contains only fictional history and works offline. The wheel and source distribution are alternatives to the portable CLI. Verify the downloads against `SHA256SUMS.txt`.

**Keep real reports private.** Even anonymized reports retain paths and commit IDs. Co-change is historical evidence, not proof of a dependency.
