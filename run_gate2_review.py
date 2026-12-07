"""Run the real IE and CI components on the bundled TensorFlow issue snapshot."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from claim_investigation.gate2 import Gate2ClaimInvestigator
from input_evaluation.evaluator import CriterionEvaluator
from integration.pipeline import run
from integration.web import templates


def main():
    samples = ROOT / "src/ie_demo/samples"
    name = "real-tensorflow-129799.md"
    sample = next(s for s in json.loads((samples / "samples.json").read_text()) if s["name"] == name)
    issue = "https://github.com/tensorflow/tensorflow/issues/129799"
    output = run((samples / name).read_text(), "paste", "https://github.com/tensorflow/tensorflow",
                 title=sample["title"], issue_url=issue, evaluator=CriterionEvaluator(),
                 investigator=Gate2ClaimInvestigator())
    directory = Path(sys.argv[1])
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "maintainer.json").write_text(output.model_dump_json(indent=2), encoding="utf-8")
    html = templates.env.get_template("result.html").render(output=output, issue_link=issue)
    (directory / "maintainer.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
