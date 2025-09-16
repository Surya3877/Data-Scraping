import re
import json
from pathlib import Path

INPUT = Path("output_1953.md")
OUTPUT = Path("output_list_of_hindi_flims_in_1953.json")

# Regex helpers
MD_LINK_RE = re.compile(r'\[([^\]]+)\]\((.+?)\)', flags=re.DOTALL)  # non-greedy URL capture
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

def parse_all_sections(path: Path):
    text = path.read_text(encoding='utf-8')
    lines = text.splitlines()

    movies = []
    current_section = None
    in_table = False
    last_item_index = None

    for raw in lines:
        line = raw.rstrip("\n")
        sec = re.match(r'^\s*##\s*(.+)$', line)
        if sec:
            current_section = sec.group(1).strip()
            in_table = False
            last_item_index = None
            continue

        if re.match(r'^\s*\[\[?edit\]?\(.*\)\]?\s*$', line, re.IGNORECASE):
            continue

        if is_table_header_line(line):
            in_table = True
            last_item_index = None
            continue

        if is_separator_line(line):
            continue

        if not in_table:
            continue

        if '|' not in line:
            if last_item_index is not None:
                cont = MULTISPACE_RE.sub(' ', line).strip()
                if cont:
                    movies[last_item_index]["Notes"] = (movies[last_item_index].get("Notes", "") + " " + cont).strip()
            continue

        cols = split_row_tolerant(line, expected_cols=5)
        if len(cols) < 5:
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
            "Notes": clean_notes(notes_raw)   # ✅ changed here
        })

        movies.append(item)
        last_item_index = len(movies) - 1

    return movies

def main():
    if not INPUT.exists():
        print(f"Input file {INPUT} not found.")
        return

    parsed = parse_all_sections(INPUT)
    OUTPUT.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"✅ Parsed {len(parsed)} movies. Saved to {OUTPUT}")

if __name__ == "__main__":
    main()
