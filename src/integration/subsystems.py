"""Which Input Evaluation and Claim Investigation the pipeline uses when none is passed in.

The placeholders stay the default. Choose the real subsystems per subsystem with environment variables
(BUGS26_IE=real, BUGS26_CI=real) or with `python -m integration --ie real --ci real`.
The choice is read on every call, so tests can change it with monkeypatch.setenv.

Real Claim Investigation runs in replay mode: it never calls a model API here. For a claim that a repository
file exists at a named version, it may read public GitHub metadata (supported repositories only).
"""
import os

CHOICES = ("placeholder", "real")
IE_VAR, CI_VAR = "BUGS26_IE", "BUGS26_CI"


def choice(var: str) -> str:
    value = os.environ.get(var, "").strip().lower() or "placeholder"
    if value not in CHOICES:
        raise ValueError(f"{var} must be one of {', '.join(CHOICES)}, not {value!r}.")
    return value


def default_evaluator():
    if choice(IE_VAR) == "real":
        from input_evaluation.evaluator import CriterionEvaluator
        return CriterionEvaluator()
    from input_evaluation.placeholder import PlaceholderInputEvaluator
    return PlaceholderInputEvaluator()


def default_investigator():
    if choice(CI_VAR) == "real":
        from claim_investigation.gate2 import Gate2ClaimInvestigator
        return Gate2ClaimInvestigator()
    from claim_investigation.placeholder import PlaceholderClaimInvestigator
    return PlaceholderClaimInvestigator()


def describe() -> dict:
    """What a call without explicit subsystems would use, for logs and the start message."""
    return {"input_evaluation": choice(IE_VAR), "claim_investigation": choice(CI_VAR)}
