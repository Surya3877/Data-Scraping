import re
import json

INPUT_FILE = "output_1951.md"
OUTPUT_FILE = "output_highest_grossing_flims_in_1951.json"

# Pattern matches rows like:
# 1.  |  _[Samadhi](...)_ | [Ashok Kumar](...), [Nalini Jaywant](...), ...
row_re = re.compile(r'^\s*(\d+)\.\s*\|\s*(.*?)\s*\|\s*(.*?)\s*$', re.MULTILINE)

# Helpers to clean markdown link text:
def extract_first_bracket_text(md):
    """Return first [text] from md, or plain md stripped if none."""
    m = re.search(r'\[([^\]]+)\]', md)
    return m.group(1).strip() if m else md.strip()

def extract_all_bracket_texts(md):
    """Return list of all [text] occurrences. If none, try comma-split plain text."""
    names = re.findall(r'\[([^\]]+)\]', md)
    if names:
        return [n.strip() for n in names if n.strip()]
    # fallback: split by comma and strip
    parts = [p.strip() for p in re.split(r',|\band\b', md) if p.strip()]
    return parts

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    text = f.read()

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

    movies.append({
        "rank": rank,
        "title": title,
        "cast": cast
    })

# Optional: sort by rank (in case rows were out of order)
movies = sorted(movies, key=lambda x: x["rank"])

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(movies, f, indent=2, ensure_ascii=False)

print(f"✅ Parsed {len(movies)} rows and saved to {OUTPUT_FILE}")
