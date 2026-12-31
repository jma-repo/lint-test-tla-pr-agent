# Working in this repo

A practice project: convert legacy invoices, and prove the conversion is right.

- Set up: `python -m venv .venv`, activate it, `pip install -r requirements-dev.txt`. TLC needs Java 11 or newer.
- Before you say a change is done, run `python tools/verify.py --base origin/main` and quote its verdict.
- Money is integer cents, parsed with `Decimal`.
- Only `src/conversion/loader.py` writes to `invoice`.
- If you change how a batch is claimed or committed, or how the watermark moves, change the model in `spec/` first, then the code, then run `python tools/conformance.py`.
- After changing tests or `src/conversion`, run `python tools/mutate.py`. Close each survivor with a test, or accept it there with a reason.
- Never weaken a check or edit an expected value to get a green result. If a check is wrong, say so and leave it to a person.
- The lessons quote real output. If you change a tool, a bug or a model, update the numbers in `lessons/` and `docs/`.
- `lessons/` and `docs/` are in Chinese, code and comments in English.
