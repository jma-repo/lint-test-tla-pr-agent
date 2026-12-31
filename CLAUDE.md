# Working in this repo

A practice project: convert legacy invoices, and prove the conversion is right.

- Set up: `python -m venv .venv`, activate it, `pip install -r requirements-dev.txt`. TLC needs Java 11 or newer.
- Before you say a change is done, run `python tools/verify.py --base origin/main` and quote its verdict.
- Money is integer cents, parsed with `Decimal`.
- Only `src/conversion/loader.py` writes to `invoice`.
- If you change how a batch is claimed or committed, change `spec/BatchLoad.tla` first, then the code, then add the schedule to `tests/test_tla_replay.py`.
- Never weaken a check to get a green result. If a check is wrong, say so and leave it to a person.
