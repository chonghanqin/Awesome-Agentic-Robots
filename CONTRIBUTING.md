# Contributing

We welcome paper and resource suggestions that fit the scope and taxonomy of **Towards Agentic Robots: Model, Data, Environment, and Harness**.

Please open a [paper suggestion](https://github.com/chonghanqin/Awesome-Agentic-Robots/issues/new?template=paper-suggestion.yml) with:

- Paper title and paper URL.
- Proposed category or categories from the README taxonomy.
- Official code URLs, if available.
- A 1–3 sentence explanation of how the work fits the collection.

Maintainers review suggestions for relevance and category placement.

## Local maintenance

Use Python 3.9 or newer. Install the single dependency in your preferred environment:

```sh
python3 -m pip install -r requirements.txt
```

Edit [the catalog](data/papers.yaml), then validate the data and update the README.

```sh
python3 scripts/generate_readme.py
```

To check the catalog and README without writing files, run `python3 scripts/generate_readme.py --check`.

Each work appears once under `papers`. Its `added_in` field identifies the survey release in which it entered the GitHub collection. Use that field to find the v1 collection or the v2 additions. Record the title, citation key, and all applicable taxonomy categories on the same entry.

Under each work’s `publication`, record the earliest verified public release in `first_public` (year, month, or day precision), the venue and edition year, and the primary source URLs. Use `null` for an unresolved date or unverified venue year. Retain workshop and findings distinctions. The catalog’s `checked_on` is the verification cutoff. The README uses these fields to label and sort papers.

The `tables` section preserves the manuscript comparison snapshot, including row order, annotation groups, technical cells, captions, notes and category-specific links. For a catalog placement outside that snapshot, supply `paper` and `code` (or `null` for unavailable code) on the paper entry. A manuscript row supplies the links for its own category.
