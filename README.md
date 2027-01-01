<div align="center">

# Xendex

Turns pages crawled by Spyder into a BM25-ranked index for Syarch.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#requirements)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f.svg)](LICENSE)

</div>

> **Status:** work in progress. Xendex is the indexing component of the Syarch search project.

---

## Pipeline

```text
Spyder (crawler) ──▶ pages ──▶ Xendex (indexer) ──▶ postings ──▶ Syarch (search.php)
```

Xendex reads the `pages` table, tokenizes the title and body of each page, computes BM25 scores, and rebuilds the `postings` table in a single transaction.

## Setup

**Requirements:** Python 3.10+ and a SQLite database containing the `pages` table created by Spyder.

```bash
pip install -r requirements.txt
cp .env.example .env
```

Set `DB_PATH` in `.env` to the crawler database.

## Configuration

| Variable      | Default   | Description                                                   |
| ------------- | --------- | ------------------------------------------------------------- |
| `DB_PATH`     | `data.db` | SQLite database containing `pages`                            |
| `BATCH_SIZE`  | `5000`    | Postings inserted per batch                                   |
| `BM25_K1`     | `1.5`     | BM25 term-frequency saturation parameter                      |
| `BM25_B`      | `0.75`    | BM25 document-length normalization parameter                  |
| `SEARCH_TERM` | `ai`      | Default word to preview after indexing                        |

## Usage

```bash
python main.py
```

Preview a specific word after the index is rebuilt:

```bash
python main.py wikipedia
```

At the end it prints the top 10 results for that word.

## How it works

1. Tokenizes `title + body` with `re.findall(r"\w+", text.casefold())`.
2. First pass collects term frequencies per document and document frequencies across the corpus.
3. Second pass computes a BM25 score for every `(word, url)` pair.
4. Replaces the contents of `postings` inside a single transaction.

## Schema

Input — `pages` (created by Spyder):

| Column     | Type    |
| ---------- | ------- |
| `id`       | INTEGER |
| `url`      | TEXT    |
| `title`    | TEXT    |
| `body`     | TEXT    |
| `language` | TEXT    |

Output — `postings` (created by Xendex):

| Column  | Type | Description                          |
| ------- | ---- | ------------------------------------ |
| `word`  | TEXT | Tokenized word                       |
| `url`   | TEXT | Page URL, matches `pages.url`        |
| `count` | REAL | BM25 score for this word in this page |

## Related

- Spyder — crawler that fills `pages`
- Syarch — PHP search frontend that queries `postings`

## License

MIT. See [LICENSE](LICENSE).
