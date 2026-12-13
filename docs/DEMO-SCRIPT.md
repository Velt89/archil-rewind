# Demo video script (~90 seconds)

Record a terminal, large font, `python demo.py` (real Archil mode).
No face cam needed; voiceover or captions. Unlisted YouTube is fine.

| Time | On screen | Say / caption |
|---|---|---|
| 0:00 | Title card: "Rewind — an undo button for agents" | "Agents delete the wrong folder. Rewind gives them an undo button." |
| 0:08 | Run `python demo.py`; messy project tree appears | "The agent works in an Archil sandbox on a messy billing project." |
| 0:20 | Cleanup step: 5 → 3 invoices, report written, tests pass | "It dedupes invoices and writes the report. Real work, real files." |
| 0:35 | Checkpoint line | "Before the risky cleanup step, Rewind forks the sandbox. That stopped fork is the restore point — copy-on-write, so it costs the same at any workspace size." |
| 0:50 | Mistake: `src/` gone, TESTS BROKEN | "The cleanup glob is over-broad. Source tree deleted, config truncated. This is the moment every agent user dreads." |
| 1:05 | Rewind line + tree restored + tests pass | "One command. Rewind forks the checkpoint, throws the wreck away, and verifies every file by sha256." |
| 1:20 | Proof: matching manifest hashes | "Byte-for-byte back. Checkpoint before anything destructive, and the worst case is rewind and retry." |
| 1:30 | Repo URL end card | "Rewind, built on Archil sandbox forks for the Holiday Hackathon. Code linked below." |

Notes:
- Record after the API key is in; do one `--local` rehearsal first
  to check pacing, but the submitted video must show the real
  Archil run (backend line says so on screen).
- Keep the whole run uncut if possible — the restore is the proof.
- Description: one line + repo link + "#ArchilHolidayHack".
