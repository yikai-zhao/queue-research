# Release validation — 2026-12-21

Local Linux, Python 3.12, g++ 12-compatible C++17.

`PYTHONPATH=src:. python -m unittest discover -s tests -q`

**87 tests passed.**

All 23 BBO source/evidence/archive manifest entries matched SHA-256. The full suite includes native BBO replay and historical provenance tests.

No paid infrastructure or remote CI was started. Test results are local, not an independent third-party certification.
