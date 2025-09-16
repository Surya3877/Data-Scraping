#!/usr/bin/env python3
"""
list_of_hindi_films_json_pipeline.py

Batch pipeline to parse Markdown files named `output_<year>.md` and
write JSON outputs named `output_list_of_hindi_flims_in_<year>.json`.

Examples:
    python list_of_hindi_films_json_pipeline.py --start 1951 --end 1953
    python list_of_hindi_films_json_pipeline.py --years 1951 1954 1957
    python list_of_hindi_films_json_pipeline.py --input-dir ./md_files --output-dir ./json_outputs
    python list_of_hindi_films_json_pipeline.py  # will auto-detect output_YYYY.md in input-dir
"""
from pathlib import Path
import argparse
import json
import re
from typing import List, Optional

# -----------------------
# Parser helpers (kept inline so file is self-contained)
# -----------------------
MD_LINK_RE = re.compile(r'\[([^\]]+)\]\((.+?)\)', flags=re.DOTALL)
WRAPPER_RE = re.compile(r'^[_*]+|[_*]+$')
PAREN_RE = re.compile(r'\s*\([^)]*\)')
MULTISPACE_RE = re.compile(r'\s+')
RE_SEP = re.compile(r'\s*\|\s*')

def split_row_tolerant(line: str, expected_cols=5):
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    parts = [p.strip() for p in RE_SEP.split(s)]
    if len(parts) < expected_cols:
        parts += [''] * (expected_cols - len(parts))
    elif len(parts) > expected_cols:
        parts = parts[:expected_cols-1] + [' | '.join(parts[expected_cols-1:])]
    return parts

def extract_first_link_text(cell: str) -> str:
    if not cell:
        return ""
    m = MD_LINK_RE.search(cell)
    if m:
        return m.group(1).strip()
    return WRAPPER_RE.sub('', cell).strip()

def extract_cast_list(cell: str) -> list:
    if not cell:
        return []
    text = cell.strip()
    links = [m.group(1).strip() for m in MD_LINK_RE.finditer(text)]
    normalized = MD_LINK_RE.sub(lambda m: m.group(1), text)
    parts = []
    for part in [p.strip() for p in normalized.split(",") if p.strip()]:
        parts.extend([s.strip() for s in re.split(r'\s+and\s+|\s*&\s*', part) if s.strip()])
    seen = set()
    out = []
    for name in (links + parts):
        name = PAREN_RE.sub('', name)
        name = MULTISPACE_RE.sub(' ', name).strip()
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out

def clean_notes(cell: str) -> str:
    if not cell:
        return ""
    cell = MD_LINK_RE.sub(lambda m: m.group(1), cell)
    cell = MULTISPACE_RE.sub(' ', cell).strip()
    return cell

def is_table_header_line(line: str) -> bool:
    L = line.strip()
    return L.startswith("Title |") or ("Title" in L and "Director" in L and "Cast" in L and "Genre" in L)

def is_separator_line(line: str) -> bool:
    return bool(re.match(r'^\s*\|?\s*[:\-]+\s*(\|\s*[:\-]+\s*)+\|?\s*$', line))

def is_edit_marker(line: str) -> bool:
    return bool(re.match(r'^\s*\[\[?edit\]?\(.*\)\]?\s*$', line, re.IGNORECASE))

def parse_all_sections(path: Path):
    text = path.read_text(encoding='utf-8')
    lines = text.splitlines()

    movies = []
    current_section = None
    in_table = False
    last_item_index = None
    n = len(lines)
    i = 0

    while i < n:
        raw = lines[i]
        line = raw.rstrip("\n")

        # explicit markdown header: "## Section"
        sec = re.match(r'^\s*##\s*(.+)$', line)
        if sec:
            current_section = sec.group(1).strip()
            in_table = False
            last_item_index = None
            i += 1
            continue

        # skip edit markers
        if is_edit_marker(line):
            i += 1
            continue

        # If this line is a plain non-empty line and the *next* non-empty line is a table header
        if line.strip() and '|' not in line:
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            next_line = lines[j] if j < n else ""
            if next_line and (is_table_header_line(next_line) or is_separator_line(next_line)):
                current_section = line.strip()
                in_table = False
                last_item_index = None
                i += 1
                continue

        # detect table header start
        if is_table_header_line(line):
            in_table = True
            last_item_index = None
            i += 1
            continue

        # skip separator lines (---|---)
        if is_separator_line(line):
            i += 1
            continue

        # if not in table skip
        if not in_table:
            i += 1
            continue

        # If line doesn't contain a pipe it might be a continuation of Notes
        if '|' not in line:
            if last_item_index is not None:
                cont = MULTISPACE_RE.sub(' ', line).strip()
                if cont:
                    movies[last_item_index]["Notes"] = (movies[last_item_index].get("Notes", "") + " " + cont).strip()
            i += 1
            continue

        # process a table row
        cols = split_row_tolerant(line, expected_cols=5)
        if len(cols) < 5:
            i += 1
            continue

        title_raw, director_raw, cast_raw, genre_raw, notes_raw = cols

        item = {}
        if current_section:
            item["Section"] = current_section

        item.update({
            "Title": extract_first_link_text(title_raw),
            "Director": extract_first_link_text(director_raw),
            "Cast": extract_cast_list(cast_raw),
            "Genre": MULTISPACE_RE.sub(' ', PAREN_RE.sub('', genre_raw or "")).strip(),
            "Notes": clean_notes(notes_raw)
        })

        movies.append(item)
        last_item_index = len(movies) - 1
        i += 1

    return movies

# -----------------------
# Pipeline wrapper
# -----------------------
def process_year(year: int, input_dir: Path, output_dir: Path) -> bool:
    in_file = input_dir / f"output_{year}.md"
    out_filename = f"output_list_of_hindi_flims_in_{year}.json"
    out_file = output_dir / out_filename

    if not in_file.exists():
        print(f"⚠️  Input file not found for {year}: {in_file}")
        return False

    try:
        parsed = parse_all_sections(in_file)
    except Exception as e:
        print(f"❌ Failed to parse {in_file}: {e}")
        return False

    # add Year to each item and make Year first key when writing JSON
    normalized = []
    for item in parsed:
        new_item = {"Year": int(year)}
        for k, v in item.items():
            new_item[k] = v
        normalized.append(new_item)

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception as e:
        print(f"❌ Failed to write {out_file}: {e}")
        return False

    print(f"✅ Parsed {len(normalized)} movies for {year} -> {out_file}")
    return True

def years_from_args(start: Optional[int], end: Optional[int], years_list: List[int], input_dir: Path) -> List[int]:
    # If explicit years provided, use them
    if years_list:
        return sorted(set(years_list))
    # If start/end provided, use range
    if start is not None or end is not None:
        if start is None:
            start = end
        if end is None:
            end = start
        return list(range(start, end + 1))
    # If no args, auto-detect files named output_YYYY.md in input_dir
    found = []
    for p in input_dir.glob("output_*.md"):
        m = re.match(r'output_(\d{4})\.md$', p.name)
        if m:
            found.append(int(m.group(1)))
    if not found:
        raise ValueError("No years supplied and no output_YYYY.md files found in input directory.")
    return sorted(set(found))

def main():
    parser = argparse.ArgumentParser(description="Batch parse output_<year>.md -> output_list_of_hindi_flims_in_<year>.json")
    parser.add_argument("--start", type=int, help="start year (inclusive)")
    parser.add_argument("--end", type=int, help="end year (inclusive)")
    parser.add_argument("--years", type=int, nargs="+", help="explicit list of years")
    parser.add_argument("--input-dir", type=str, default=".", help="directory containing output_<year>.md files")
    parser.add_argument("--output-dir", type=str, default=".", help="directory to write json outputs")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)

    try:
        years = years_from_args(args.start, args.end, args.years or [], input_dir)
    except ValueError as e:
        parser.error(str(e))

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
