"""Run the Claim Investigation Gate 2 demo on one Integration JSON request."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "demo" / "contract_snapshot")]

from claim_investigation.gate2 import Gate2ClaimInvestigator
from integration.models import CIRequest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, nargs="?", default=ROOT / "demo" / "inputs" / "H02.json")
    parser.add_argument("--live", action="store_true", help="Call GPT-6 Luna on the prepared cases")
    parser.add_argument("--diagnostics", action="store_true", help="Include local replay and provenance metadata")
    args = parser.parse_args()
    try:
        request = CIRequest.model_validate_json(args.request.read_text(encoding="utf-8-sig"))
        investigator = Gate2ClaimInvestigator(live=args.live)
        result = (investigator.investigate_with_diagnostics(request) if args.diagnostics
                  else investigator.investigate(request))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Claim Investigation demo: {error}\n")
    print(json.dumps(result.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
