# wiki-references-extractor

The `wiki-references-extractor` is a component in the third-generation Wikipedia Citations Database. It is built to support the `wiki-references-db` (which builds a database of these extracted references) and the Internet Archive Reference Explorer (which provides similar data as an API).

In this context, a Wikipedia article "reference" includes:

- In-line citations
-- Anything between `<ref>` and `</ref>` tags, inclusive of the tags themselves.
-- A call of the `{{Sfn}}` template.
- Endnotes
-- A list item (ordered or unordered) in certain sections like "Bibliography", "Further reading", or "External links" sections with any content.
- Other references
-- A list item (ordered or unordered) in any section with a link on it
- Any standalone external link that is not a part of any other reference.

References can contain any arbitrary wikitext.

## Setup

Requires Python 3.10 or newer.

1. `git clone https://github.com/internetarchive/wiki-references-extractor`

2. `cd wiki-references-extractor`

3. `python3 -m venv venv && source venv/bin/activate`
   (on Windows: `py -m venv venv` then `venv\Scripts\activate`)

4. `python -m pip install --upgrade pip` (an editable install of a
   `pyproject.toml`-only package needs pip 21.3 or newer), then
   `pip install -e .`. This also installs the
   [normalizer](https://github.com/internetarchive/wiki-references-normalizer)
   from GitHub, at the commit pinned in `pyproject.toml` (its name is not on PyPI, so
   it is never fetched from there). Inside the WCD monorepo, where this repository is
   the `packages/extractor` submodule, `uv sync` at the workspace root installs both
   from the submodules instead.

5. Copy `example.env` to `.env` and configure your contact email. Optionally, add a secondary product token to the User-Agent:

```
CONTACT_EMAIL=your-email@example.com
# Example optional secondary token appended to User-Agent:
# SECONDARY_USER_AGENT=YourApp/2.3
```

Per-wiki configuration (reference-section titles, citation template names)
lives in `src/refs_extractor/wikis.yaml` and is read through
`refs_extractor.wiki_config`. Syntactic normalization of the extracted strings
is provided by the separate
[`wiki-citation-normalizer`](https://github.com/internetarchive/wiki-references-normalizer)
package (`citation_normalizer`), which this package depends on.

## Command-line usage

First, make sure you have the virtual environment activated:

`source venv/bin/activate` (on Windows: `venv\Scripts\activate`)

To get a list of wikitext reference strings for an article, run the extractor with the name of the title. Use quote marks if there are spaces, or use underscores in place of spaces.

`refs-extractor "Easter Island"`

By default, each reference is printed as raw wikitext, separated by two newlines. This is to help visually distinguish between individual references when there are multi-line reference strings.

To print the full JSON output (including page/revision metadata and per-reference extracted fields), add `--full`:

`refs-extractor --full "Easter Island"`

To request references for an article as of a certain point in time, specify a timestamp in the `YYYY-MM-DDTHH:mm:ssZ` format:

`refs-extractor "Easter Island" 2004-01-01T00:00:00Z`

## Usage in code

First, make sure the package is installed (see Setup).

### From page title

```python
from refs_extractor.article import extract_references_from_page

page_title = "Easter Island"

page_id, revision_id, revision_timestamp, references = extract_references_from_page(page_title)

print(f"Page {page_id}, revision {revision_id} ({revision_timestamp})")
for ref in references:
    print(ref["raw_reference"])
```

By default, pages are retrieved from English Wikipedia. To specify a different MediaWiki site, use the `domain` parameter.

```python
page_id, revision_id, revision_timestamp, references = extract_references_from_page(
    page_title, domain="fr.wikipedia.org"
)
```

You can also look up data for an article at a given point in time using a timestamp in standard `YYYY-MM-DDTHH:mm:ssZ` format:

```python
page_id, revision_id, revision_timestamp, references = extract_references_from_page(
    page_title, as_of="2008-06-01T00:00:00Z"
)
```

### From wikitext

You can also extract directly from wikitext:

```python
from refs_extractor.article import extract_references

wikitext = """
Example wiki article.<ref>https://example.com</ref>

==References==
<references />

==External links==
* [https://archive.org Internet Archive]
"""

references = extract_references(wikitext)

for ref in references:
    print(ref["raw_reference"])
```

Each reference is a dictionary with the following keys:

- `raw_reference`: the exact raw reference text as found in the wikitext
- `offset_start`: starting character offset (inclusive)
- `length`: length of the raw reference in characters
- `reference_type`: int enum describing the type (`0`=other, `1`=inline, `2`=endnote)
- `candidate_kind`: which scanner found it: `ref`, `shorthand`, `list_item` or `external_link`
- `citation_type`: `ref_tag`, `template`, `bare_url`, `endnote`, `shorthand` or `external_link`
  (`template` and `shorthand` are decided by the domain's `citation_templates` /
  `shorthand_templates` in `wikis.yaml`)
- `reference_name`: the name attribute of the `<ref>` tag, if any
- `templates`: list of parsed template calls found within the reference
- `urls`: sorted list of URLs found within the reference

Self-closing `<ref name="X" />` tags are **not** references: they reuse a
citation defined elsewhere on the page. `extract_all(wikitext, domain=…)`
returns both lists:

```python
from refs_extractor.article import extract_all

out = extract_all(wikitext)
out["references"]   # as above
out["reuses"]       # one {"ref_name", "offset_start", "length"} per self-closing tag
```
