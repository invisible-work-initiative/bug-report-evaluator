"""SYS-SEL: the placeholders stay the default; the real subsystems are plugged in by configuration alone."""
import pytest
from fastapi.testclient import TestClient

from claim_investigation.gate2 import Gate2ClaimInvestigator
from claim_investigation.placeholder import PlaceholderClaimInvestigator
from input_evaluation.evaluator import CriterionEvaluator
from input_evaluation.placeholder import PlaceholderInputEvaluator
from integration import __main__ as runner
from integration import pipeline, subsystems
from integration.interfaces import ClaimInvestigator, InputEvaluator
from integration.web import app

from .conftest import TEAM_SAMPLES

REPORT = (TEAM_SAMPLES / "good-report.md").read_text(encoding="utf-8")


def test_real_subsystems_implement_the_integration_interfaces():
    """Plug and play: the real classes have exactly the methods Integration calls."""
    for obj, protocol, method in ((CriterionEvaluator(), InputEvaluator, "evaluate"),
                                  (Gate2ClaimInvestigator(), ClaimInvestigator, "investigate")):
        assert method in vars(protocol) and callable(getattr(obj, method))
    assert not getattr(CriterionEvaluator(), "PLACEHOLDER", False)
    assert not getattr(Gate2ClaimInvestigator(), "PLACEHOLDER", False)


def test_default_is_both_placeholders(monkeypatch):
    monkeypatch.delenv(subsystems.IE_VAR, raising=False)
    monkeypatch.delenv(subsystems.CI_VAR, raising=False)
    assert isinstance(subsystems.default_evaluator(), PlaceholderInputEvaluator)
    assert isinstance(subsystems.default_investigator(), PlaceholderClaimInvestigator)
    out = pipeline.run(REPORT, "paste")
    assert out.placeholders == ["Input Evaluation", "Claim Investigation"]


@pytest.mark.parametrize("ie, ci, placeholders", [
    ("real", "placeholder", ["Claim Investigation"]),
    ("placeholder", "real", ["Input Evaluation"]),
    ("real", "real", []),
])
def test_each_subsystem_is_chosen_on_its_own(monkeypatch, ie, ci, placeholders):
    monkeypatch.setenv(subsystems.IE_VAR, ie)
    monkeypatch.setenv(subsystems.CI_VAR, ci)
    out = pipeline.run(REPORT, "paste")
    assert out.placeholders == placeholders
    assert out.ie.provenance.evaluator_version != "placeholder" or ie == "placeholder"


def test_choice_is_case_and_space_insensitive(monkeypatch):
    monkeypatch.setenv(subsystems.IE_VAR, "  REAL ")
    assert isinstance(subsystems.default_evaluator(), CriterionEvaluator)


def test_unknown_choice_is_refused(monkeypatch):
    monkeypatch.setenv(subsystems.CI_VAR, "openai")
    with pytest.raises(ValueError, match="BUGS26_CI must be one of placeholder, real"):
        subsystems.default_investigator()


def test_explicit_injection_wins_over_configuration(monkeypatch):
    monkeypatch.setenv(subsystems.IE_VAR, "placeholder")
    monkeypatch.setenv(subsystems.CI_VAR, "placeholder")
    out = pipeline.run(REPORT, "paste", evaluator=CriterionEvaluator(), investigator=Gate2ClaimInvestigator())
    assert out.placeholders == []


def test_command_line_sets_the_choice(monkeypatch):
    # setenv first so monkeypatch restores both variables after main() overwrites them
    monkeypatch.setenv(subsystems.IE_VAR, "placeholder")
    monkeypatch.setenv(subsystems.CI_VAR, "placeholder")
    seen = {}
    monkeypatch.setattr(runner.uvicorn, "run", lambda *a, **kw: seen.update(kw))
    runner.main(["--ie", "real", "--ci", "real", "--port", "8123"])
    assert subsystems.describe() == {"input_evaluation": "real", "claim_investigation": "real"}
    assert seen["port"] == 8123 and seen["access_log"] is False


def test_command_line_refuses_a_bad_environment_before_starting(monkeypatch):
    monkeypatch.setenv(subsystems.IE_VAR, "nonsense")
    monkeypatch.setattr(runner.uvicorn, "run", lambda *a, **kw: pytest.fail("server started"))
    with pytest.raises(ValueError):
        runner.main([])


def test_web_page_shows_no_placeholder_note_with_real_subsystems(real):
    page = TestClient(app).post("/evaluate", data={"text": REPORT})
    assert page.status_code == 200
    assert "is a placeholder" not in page.text and "are placeholders" not in page.text


def test_web_page_still_warns_with_placeholders(monkeypatch):
    monkeypatch.delenv(subsystems.IE_VAR, raising=False)
    monkeypatch.delenv(subsystems.CI_VAR, raising=False)
    page = TestClient(app).post("/evaluate", data={"text": REPORT})
    assert "are placeholders" in page.text
