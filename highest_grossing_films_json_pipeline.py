#!/usr/bin/env python3
"""
highest_grossing_films_pipeline.py

Usage examples:
  # process a range of years
  python highest_grossing_films_pipeline.py --start 1950 --end 1955

  # process explicit years
  python highest_grossing_films_pipeline.py --years 1951 1952 1953

  # specify input / output directories
  python highest_grossing_films_pipeline.py --start 1950 --end 1952 --input-dir ./md_files --output-dir ./json_outputs
"""
import re
import json
from pathlib import Path
import argparse
from typing import List

# --- parsing helpers (kept from your code) ---
row_re = re.compile(r'^\s*(\d+)\.\s*\|\s*(.*?)\s*\|\s*(.*?)\s*$', re.MULTILINE)

def extract_first_bracket_text(md: str) -> str:
    """Return first [text] from md, or plain md stripped if none."""
    m = re.search(r'\[([^\]]+)\]', md)
    return m.group(1).strip() if m else md.strip()

def extract_all_bracket_texts(md: str) -> List[str]:
    """Return list of all [text] occurrences. If none, try comma-split plain text."""
    names = re.findall(r'\[([^\]]+)\]', md)
    if names:
        return [n.strip() for n in names if n.strip()]
    # fallback: split by comma and 'and' then strip
    parts = [p.strip() for p in re.split(r',|\band\b', md) if p.strip()]
    return parts

def parse_markdown(text: str, year: int = None) -> List[dict]:
    """
    Parse markdown text and return list of movie dicts with year, rank, title, cast.
    If year is provided it will be inserted into each movie dict as the first key.
    """
    movies = []
    for m in row_re.finditer(text):
        rank_str, raw_title, raw_cast = m.group(1), m.group(2), m.group(3)

        # Clean rank
        try:
            rank = int(rank_str)
        except ValueError:
            continue

        # Title: sometimes title is italicized or a link; get bracket text or plain text
        title = extract_first_bracket_text(raw_title)

        # Cast: extract all bracketed names, or fallback to plain comma-splitting
        cast = extract_all_bracket_texts(raw_cast)

        # Build dict with year placed first (insertion order preserved in Python 3.7+)
        movie = {}
        if year is not None:
            movie["year"] = year
        movie["rank"] = rank
        movie["title"] = title
        movie["cast"] = cast

        movies.append(movie)

    # sort by rank (defensive) — keep stable ordering
    movies = sorted(movies, key=lambda x: x.get("rank", 0))
    return movies

# --- pipeline logic ---
def process_year(year: int, input_dir: Path, output_dir: Path) -> bool:
    """
    Process one year file. Returns True if processed and file written, False if skipped.
    """
    in_file = input_dir / f"output_{year}.md"
    out_file = output_dir / f"output_highest_grossing_flims_in_{year}.json"  # preserving original filename pattern
    if not in_file.exists():
        print(f"⚠️  Input file not found for {year}: {in_file}")
        return False

    try:
        text = in_file.read_text(encoding="utf-8")
    except Exception as e:
        print(f"❌ Failed to read {in_file}: {e}")
        return False

    movies = parse_markdown(text, year=year)

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(movies, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print(f"❌ Failed to write {out_file}: {e}")
        return False

    print(f"✅ Parsed {len(movies)} rows for {year} -> {out_file}")
    return True

def years_from_args(start: int, end: int, years_list: List[int]) -> List[int]:
    if years_list:
        return sorted(set(years_list))
    if start is None and end is None:
        raise ValueError("provide --start/--end or --years")
    if start is None:
        start = end
    if end is None:
        end = start
    return list(range(start, end + 1))

def main():
    parser = argparse.ArgumentParser(description="Batch parse output_<year>.md -> output_highest_grossing_flims_in_<year>.json")
    parser.add_argument("--start", type=int, help="start year (inclusive)")
    parser.add_argument("--end", type=int, help="end year (inclusive)")
    parser.add_argument("--years", type=int, nargs="+", help="explicit list of years")
    parser.add_argument("--input-dir", type=str, default=".", help="directory containing output_<year>.md files")
    parser.add_argument("--output-dir", type=str, default=".", help="directory to write json outputs")
    args = parser.parse_args()

    try:
        years = years_from_args(args.start, args.end, args.years or [])
    except ValueError as e:
        parser.error(str(e))

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)

    processed = 0
    skipped = 0
    for y in years:
        ok = process_year(y, input_dir, output_dir)
        if ok:
            processed += 1
        else:
            skipped += 1

    print("\nSummary:")
    print(f"  Processed: {processed}")
    print(f"  Skipped:   {skipped}")
    print(f"  Years tried: {years}")

if __name__ == "__main__":
    main()
