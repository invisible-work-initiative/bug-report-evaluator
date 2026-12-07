"""`python -m integration` - start the server. Access log is off so request lines are never recorded (INT-9).

  --ie placeholder|real   Input Evaluation (default: BUGS26_IE, else placeholder)
  --ci placeholder|real   Claim Investigation (default: BUGS26_CI, else placeholder)
"""
import argparse
import os

import uvicorn

from . import subsystems
from .web import app


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m integration")
    parser.add_argument("--ie", choices=subsystems.CHOICES, help="Input Evaluation to use")
    parser.add_argument("--ci", choices=subsystems.CHOICES, help="Claim Investigation to use")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    for var, value in ((subsystems.IE_VAR, args.ie), (subsystems.CI_VAR, args.ci)):
        if value:
            os.environ[var] = value
    subsystems.describe()  # rejects a bad BUGS26_IE/BUGS26_CI before the server starts (no print: INT-9)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
