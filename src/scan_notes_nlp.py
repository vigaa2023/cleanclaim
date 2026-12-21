# scan_notes_nlp.py
# Runs the full-note reader (clinical_nlp.py) on every MTSamples note and reports
# what it found: how many conditions, and how many of them were negated, possible,
# history or family. Run it from the main cleanclaim folder:  python src/scan_notes_nlp.py

import time
from collections import Counter

from clinical_nlp import find_mentions
from load_notes import load_notes

notes = load_notes()
start = time.time()

status_counts = Counter()
condition_counts = Counter()
negated_counts = Counter()
notes_with_negation = 0

for note in notes["transcription"]:
    mentions = find_mentions(note)
    status_counts.update(m["status"] for m in mentions)
    condition_counts.update(m["condition"] for m in mentions if m["status"] == "present")
    negated_counts.update(m["condition"] for m in mentions if m["status"] == "negated")
    if any(m["status"] == "negated" for m in mentions):
        notes_with_negation += 1

seconds = time.time() - start
total = sum(status_counts.values())

print(f"Notes read: {len(notes):,} in {seconds:.1f} s ({1000 * seconds / len(notes):.1f} ms per note)")
print(f"Condition mentions found: {total:,}\n")
print("Status of the mentions:")
for status, count in status_counts.most_common():
    print(f"  {status:9} {count:7,}  ({100 * count / total:.1f}%)")

not_present = total - status_counts["present"]
print(f"\n{not_present:,} mentions ({100 * not_present / total:.1f}%) are NOT current conditions;"
      f"\na reader without negation would have treated them all as present.")
print(f"Notes with at least one negated condition: {notes_with_negation:,} "
      f"({100 * notes_with_negation / len(notes):.1f}%)")

print("\nMost common PRESENT conditions:")
for name, count in condition_counts.most_common(10):
    print(f"  {name:30} {count:6,}")
print("\nMost often NEGATED conditions:")
for name, count in negated_counts.most_common(10):
    print(f"  {name:30} {count:6,}")
