# show_note.py
# Shows a note's diagnosis section and full text, to help you label the test set.

import textwrap

from load_notes import load_notes
from sections import find_diagnosis, HEADING_PATTERN

notes = load_notes()

while True:
    answer = input("Note ID (or q to quit): ")
    if answer == "q":
        break

    note_id = int(answer)
    note = notes.loc[note_id, "transcription"]

    print()
    print("DIAGNOSIS SECTION:")
    print(find_diagnosis(note))
    print()

    print("FULL NOTE:")
    # Put each heading on a new line so the note is easier to read
    readable = HEADING_PATTERN.sub(r"\n\n\1:", note)
    for paragraph in readable.split("\n"):
        print(textwrap.fill(paragraph, width=100))
    print("-" * 100)