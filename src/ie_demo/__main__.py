"""`python -m ie_demo [--port N]` - start the Input Evaluation local demo on http://127.0.0.1:8010 (localhost only).

Runs the REAL Input Evaluation (CriterionEvaluator) with a PLACEHOLDER Claim Investigation. The identity is shown at
the top of every page and at GET /health. Nothing is printed or logged by this module (Integration rule INT-9);
uvicorn reports the listening address, and access logging is off so report text never reaches a request log."""
import argparse

import uvicorn

from .app import app


def main():
    parser = argparse.ArgumentParser(
        description="Input Evaluation local demo (localhost only): real CriterionEvaluator, placeholder Claim "
                    "Investigation. Identity at / and /health.")
    parser.add_argument("--port", type=int, default=8010)
    args = parser.parse_args()
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
