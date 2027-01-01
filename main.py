import argparse
import math
import os
import re
import sqlite3
from collections import Counter, defaultdict
from itertools import islice

from dotenv import load_dotenv
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "data.db")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "5000"))
BM25_K1 = float(os.getenv("BM25_K1", "1.5"))
BM25_B = float(os.getenv("BM25_B", "0.75"))
DEFAULT_SEARCH_TERM = os.getenv("SEARCH_TERM", "ai")

console = Console()


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def lookup(con: sqlite3.Connection, word: str, limit: int = 10) -> list[tuple[str, float]]:
    return con.execute(
        "SELECT url, count FROM postings WHERE word = ? "
        "ORDER BY count DESC LIMIT ?",
        (word.casefold(), limit),
    ).fetchall()


def build_index(con: sqlite3.Connection, progress: Progress, k1: float = BM25_K1, b: float = BM25_B):
    index: dict[str, list[tuple[str, float]]] = defaultdict(list)
    total = con.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
    task = progress.add_task("Indexing pages", total=total)

    # Pass 1: collect term counts and document lengths
    docs = []
    doc_freq: Counter[str] = Counter()
    total_tokens = 0

    for url, title, body in con.execute("SELECT url, title, body FROM pages"):
        tokens = tokenize((title or "") + " " + (body or ""))
        counts = Counter(tokens)
        dl = len(tokens)

        docs.append((url, dl, counts))
        total_tokens += dl
        for word in counts:
            doc_freq[word] += 1

        progress.advance(task)

    avgdl = total_tokens / total if total else 0

    # Pass 2: compute BM25 weights
    for url, dl, counts in docs:
        norm = k1 * (1.0 - b + b * (dl / avgdl))
        for word, count in counts.items():
            n_t = doc_freq[word]
            idf = math.log((total - n_t + 0.5) / (n_t + 0.5) + 1.0)
            score = idf * ((count * (k1 + 1.0)) / (count + norm))
            index[word].append((url, score))

    return index


def save_index(con: sqlite3.Connection, index, progress: Progress) -> int:
    total = sum(len(entries) for entries in index.values())
    task = progress.add_task("Saving postings", total=total)
    rows = (
        (word, url, score)
        for word, entries in index.items()
        for url, score in entries
    )

    con.execute("""
        CREATE TABLE IF NOT EXISTS postings (
            word  TEXT NOT NULL,
            url   TEXT NOT NULL,
            count REAL NOT NULL,
            PRIMARY KEY (word, url)
        )
    """)

    with con:
        con.execute("DELETE FROM postings")
        while batch := list(islice(rows, BATCH_SIZE)):
            con.executemany(
                "INSERT INTO postings (word, url, count) VALUES (?, ?, ?)",
                batch,
            )
            progress.advance(task, len(batch))

    return total


def show_results(word: str, results) -> None:
    table = Table(title=f"Results for '{word}'")
    table.add_column("#", justify="right", style="dim")
    table.add_column("URL", style="cyan", overflow="fold")
    table.add_column("Score", justify="right", style="green")

    for rank, (url, score) in enumerate(results, 1):
        table.add_row(str(rank), url, f"{score:.4f}")

    console.print(table)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the BM25 search index for Syarch.")
    parser.add_argument(
        "word",
        nargs="?",
        default=DEFAULT_SEARCH_TERM,
        help="Word to preview after indexing (default: SEARCH_TERM or 'ai')",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not os.path.exists(DB_PATH):
        raise SystemExit(f"Database not found: {DB_PATH}")

    con = sqlite3.connect(DB_PATH)
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(bar_width=40),
            TaskProgressColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            index = build_index(con, progress)
            total = save_index(con, index, progress)

        console.print(
            f"[bold green]Done![/] {len(index):,} unique words, {total:,} postings"
        )
        show_results(args.word, lookup(con, args.word))
    finally:
        con.close()


if __name__ == "__main__":
    main()
