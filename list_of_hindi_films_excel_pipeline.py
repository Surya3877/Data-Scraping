#!/usr/bin/env python3
"""
list_of_hindi_films_excel_pipeline.py

Convert Hindi films JSON files into Excel format.

Output filename: output_list_of_hindi_flims_in_<year>.xlsx

Columns order: Year | Section | Title | Director | Genre | Notes | Cast
"""
from pathlib import Path
import argparse
import json
import re
import pandas as pd
from typing import List, Any

# --- Cleaning helpers ---
RE_ACTION = re.compile(r'\baction=edit\b', flags=re.IGNORECASE)
RE_REDLINK = re.compile(r'redlink\s*=\s*\d+.*', flags=re.IGNORECASE)
RE_ESCAPED_QUOTE = re.compile(r'\\"')
RE_BACKSLASH = re.compile(r'\\+')
RE_TRAILING_QUOTES = re.compile(r'^[\'"\s]+|[\'"\s]+$')
RE_PARENS_CONTENT = re.compile(r'\s*\([^)]*\)\s*')
RE_MULTISPACE = re.compile(r'\s+')
RE_JUNK_TOKENS = re.compile(r'^(?:edit|action=edit|redlink=.*)$', flags=re.IGNORECASE)

def clean_text_field(s: Any) -> str:
    if s is None:
        return ""
    if not isinstance(s, str):
        s = str(s)
    s = RE_ESCAPED_QUOTE.sub('"', s)
    s = RE_BACKSLASH.sub('', s)
    s = RE_ACTION.sub('', s)
    s = RE_REDLINK.sub('', s)
    s = RE_PARENS_CONTENT.sub(' ', s)
    s = RE_MULTISPACE.sub(' ', s)
    s = RE_TRAILING_QUOTES.sub('', s)
    return s.strip()

def clean_name_token(tok: str) -> str:
    if not tok:
        return ""
    tok = tok.strip()
    tok = RE_ESCAPED_QUOTE.sub('"', tok)
    tok = RE_BACKSLASH.sub('', tok)
    if RE_JUNK_TOKENS.match(tok):
        return ""
    tok = tok.strip(' ,;"\'')
    tok = RE_PARENS_CONTENT.sub('', tok)
    tok = RE_MULTISPACE.sub(' ', tok)
    tok = RE_TRAILING_QUOTES.sub('', tok)
    return tok.strip()

def normalize_cast_field(cast_field: Any) -> List[str]:
    out, seen = [], set()
    if cast_field is None:
        return []
    if isinstance(cast_field, list):
        raw_items = cast_field
    else:
        raw_items = re.split(r',|\band\b|&', str(cast_field))

    for item in raw_items:
        name = clean_name_token(item)
        if not name:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(name)
    return out

# --- IO / pipeline ---
def read_json_file(path: Path) -> List[dict]:
    text = path.read_text(encoding='utf-8')
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError(f"Expected list in {path}")
    return data

def row_from_item(item: dict) -> dict:
    return {
        "Section": clean_text_field(item.get("Section", "")),
        "Title": clean_text_field(item.get("Title", "")),
        "Director": clean_text_field(item.get("Director", "")),
        "Genre": clean_text_field(item.get("Genre", "")),
        "Notes": clean_text_field(item.get("Notes", "")) or clean_text_field(item.get("Notes/Music", "")),
        "Cast": ", ".join(normalize_cast_field(item.get("Cast", [])))
    }

def process_year_to_excel(year: int, input_dir: Path, output_dir: Path, correct_filenames: bool=False) -> bool:
    # input / output names preserve your 'flims' typo by default unless --correct-filenames supplied
    in_name = f"output_list_of_hindi_{'films' if correct_filenames else 'flims'}_in_{year}.json"
    out_name = f"output_list_of_hindi_{'films' if correct_filenames else 'flims'}_in_{year}.xlsx"
    in_file, out_file = input_dir / in_name, output_dir / out_name

    if not in_file.exists():
        print(f"⚠️ Input JSON not found for {year}: {in_file}")
        return False

    try:
        data = read_json_file(in_file)
    except Exception as e:
        print(f"❌ Failed to parse {in_file}: {e}")
        return False

    # add Year column to every row (this is the key change)
    rows = []
    for itm in data:
        base = row_from_item(itm)
        base_with_year = {"Year": int(year), **base}
        rows.append(base_with_year)

    if not rows:
        print(f"⚠️ No rows for {year}")
        return False

    # ensure Year is first column
    df = pd.DataFrame(rows, columns=["Year", "Section", "Title", "Director", "Genre", "Notes", "Cast"])
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        df.to_excel(out_file, index=False, engine="openpyxl")
    except Exception as e:
        print(f"❌ Failed to write {out_file}: {e}")
        return False

    print(f"✅ Wrote {len(df)} rows for {year} -> {out_file}")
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
    parser = argparse.ArgumentParser(description="Convert Hindi films JSON -> Excel")
    parser.add_argument("--start", type=int, help="start year")
    parser.add_argument("--end", type=int, help="end year")
    parser.add_argument("--years", type=int, nargs="+", help="explicit years")
    parser.add_argument("--input-dir", type=str, default=".", help="input JSON directory")
    parser.add_argument("--output-dir", type=str, default=".", help="output Excel directory")
    parser.add_argument("--correct-filenames", action="store_true", help="use 'films' spelling instead of 'flims'")
    args = parser.parse_args()

    years = years_from_args(args.start, args.end, args.years or [])
    input_dir, output_dir = Path(args.input_dir), Path(args.output_dir)

    processed, skipped = 0, 0
    for y in years:
        ok = process_year_to_excel(y, input_dir, output_dir, correct_filenames=args.correct_filenames)
        processed += ok
        skipped += not ok

    print("\nSummary:")
    print(f"Processed: {processed}")
    print(f"Skipped:   {skipped}")
    print(f"Years: {years}")

if __name__ == "__main__":
    main()

