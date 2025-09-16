#!/usr/bin/env python3
"""
highest_grossing_films_json_pipeline.py

Batch-parse markdown files named like `output_<year>.md` and write
- output_highest_grossing_flims_in_<year>.json
- output_highest_grossing_flims_in_<year>.xlsx

Dependencies: pip install pandas openpyxl

Usage examples:
  # process files found in input dir (default) - no args
  python highest_grossing_films_json_pipeline.py

  # process a range
  python highest_grossing_films_json_pipeline.py --start 1950 --end 1955

  # process explicit years
  python highest_grossing_films_json_pipeline.py --years 1951 1952 1953

  # specify input / output directories
  python highest_grossing_films_json_pipeline.py --input-dir ./md_files --output-dir ./outputs
"""

import re
import json
import argparse
from pathlib import Path
from typing import List, Optional
import pandas as pd

# --- regex helpers ---
row_re = re.compile(r'^\s*(\d+)\.\s*\|\s*(.*?)\s*\|\s*(.*?)\s*$', re.MULTILINE)
FILE_YEAR_RE = re.compile(r'output_(\d{4})\.md$', flags=re.IGNORECASE)


def extract_first_bracket_text(md: str) -> str:
    """Return first [text] from md, or plain md stripped if none."""
    if not isinstance(md, str):
        return ""
    m = re.search(r'\[([^\]]+)\]', md)
    return m.group(1).strip() if m else md.strip()


def extract_all_bracket_texts(md: str) -> List[str]:
    """Return list of all [text] occurrences. If none, try comma-split plain text."""
    if not isinstance(md, str):
        return []
    names = re.findall(r'\[([^\]]+)\]', md)
    if names:
        return [n.strip() for n in names if n.strip()]
    # fallback: split by comma and 'and'
    parts = [p.strip() for p in re.split(r',|\band\b', md) if p.strip()]
    return parts


def parse_markdown(text: str) -> List[dict]:
    """Parse markdown text and return list of movie dicts with rank, title, cast."""
    movies = []
    for m in row_re.finditer(text):
        rank_str, raw_title, raw_cast = m.group(1), m.group(2), m.group(3)
        try:
            rank = int(rank_str)
        except ValueError:
            continue
        title = extract_first_bracket_text(raw_title)
        cast = extract_all_bracket_texts(raw_cast)
        movies.append({
            "rank": rank,
            "title": title,
            "cast": cast,
        })
    movies = sorted(movies, key=lambda x: x["rank"])  # sort by rank defensively
    return movies


# --- file processing ---

def year_from_filename(path: Path) -> Optional[int]:
    m = FILE_YEAR_RE.search(path.name)
    if not m:
        return None
    try:
        return int(m.group(1))
    except Exception:
        return None


def write_outputs_for_year(year: int, movies: List[dict], output_dir: Path) -> bool:
    json_file = output_dir / f"output_highest_grossing_flims_in_{year}.json"
    excel_file = output_dir / f"output_highest_grossing_flims_in_{year}.xlsx"
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        # Add year to each dict for JSON
        movies_with_year = []
        for m in movies:
            item = {
                "year": year,
                "rank": m.get("rank"),
                "title": m.get("title"),
                # keep cast as list in JSON
                "cast": m.get("cast", []),
            }
            movies_with_year.append(item)
        json_file.write_text(json.dumps(movies_with_year, indent=2, ensure_ascii=False), encoding="utf-8")
        # Prepare DataFrame for Excel: flatten cast lists to comma-separated strings
        df = pd.DataFrame(movies_with_year)
        if df.empty:
            df = pd.DataFrame(columns=["year", "rank", "title", "cast"])
        else:
            df["cast"] = df["cast"].apply(lambda x: ", ".join(x) if isinstance(x, (list, tuple)) else (str(x) if pd.notna(x) else ""))
            # ensure column order
            df = df[["year", "rank", "title", "cast"]]
        df.to_excel(excel_file, index=False)
        print(f"✅ Parsed {len(movies)} rows for {year} -> {json_file.name}, {excel_file.name}")
        return True
    except Exception as e:
        print(f"❌ Failed to write outputs for {year}: {e}")
        return False


def process_file(path: Path, output_dir: Path) -> bool:
    year = year_from_filename(path)
    if year is None:
        print(f"⚠️ Skipping file (can't identify year): {path}")
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"❌ Failed to read {path}: {e}")
        return False
    movies = parse_markdown(text)
    return write_outputs_for_year(year, movies, output_dir)


# --- CLI / main ---

def discover_files(input_dir: Path) -> List[Path]:
    return sorted(input_dir.glob("output_*.md"))


def years_from_args(start: Optional[int], end: Optional[int], years_list: Optional[List[int]], input_dir: Path) -> List[int]:
    if years_list:
        return sorted(set(years_list))
    if start is None and end is None:
        # no explicit years: discover files
        files = discover_files(input_dir)
        years = []
        for f in files:
            y = year_from_filename(f)
            if y:
                years.append(y)
        return sorted(set(years))
    if start is None:
        start = end
    if end is None:
        end = start
    return list(range(start, end + 1))


def main():
    parser = argparse.ArgumentParser(description="Batch parse output_<year>.md -> JSON + Excel (named output_highest_grossing_flims_in_<year>.*)")
    parser.add_argument("--start", type=int, help="start year (inclusive)")
    parser.add_argument("--end", type=int, help="end year (inclusive)")
    parser.add_argument("--years", type=int, nargs="+", help="explicit list of years")
    parser.add_argument("--input-dir", type=str, default=".", help="directory containing output_<year>.md files")
    parser.add_argument("--output-dir", type=str, default=".", help="directory to write outputs")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)

    try:
        years = years_from_args(args.start, args.end, args.years or [], input_dir)
    except ValueError as e:
        parser.error(str(e))

    if not years:
        # If no years discovered and no args, try scanning files to process directly
        files = discover_files(input_dir)
        if not files:
            print("No files found (pattern output_YYYY.md). Use --start/--end or --years, or place files into input-dir.")
            return
        processed = 0
        skipped = 0
        for f in files:
            ok = process_file(f, output_dir)
            if ok:
                processed += 1
            else:
                skipped += 1
        print("\nSummary:")
        print(f" Processed: {processed}")
        print(f" Skipped: {skipped}")
        print(f" Files tried: {len(files)}")
        return

    processed = 0
    skipped = 0
    for y in years:
        # try to find the matching input file; prefer input_dir/output_<year>.md
        in_file = input_dir / f"output_{y}.md"
        if in_file.exists():
            ok = process_file(in_file, output_dir)
        else:
            print(f"⚠️ Input file not found for {y}: {in_file}")
            ok = False
        if ok:
            processed += 1
        else:
            skipped += 1

    print("\nSummary:")
    print(f" Processed: {processed}")
    print(f" Skipped: {skipped}")
    print(f" Years tried: {years}")


if __name__ == "__main__":
    main()
