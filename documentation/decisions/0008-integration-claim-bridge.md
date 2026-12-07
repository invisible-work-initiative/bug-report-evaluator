# 0008: Integration routes CI's checkable claim form when IE does not identify it

**Date:** 2026-12-06
**Status:** proposed
**Deciders:** Integration subsystem (Meshaal Aldawood); accepted when the pull request is approved. Input Evaluation and Claim Investigation are informed.
**Refines:** [0003](0003-routing-follows-ie-claims.md), [0005](0005-claim-extraction-belongs-to-ie.md)

## Context

With the real subsystems connected (PR #19), no claim gets a verdict. IE identifies "Version X supports ..." and "The file at P [for version V] says ...". CI decides "The file `P` exists." or "... does not exist." at exactly one named version. No form is shared, so every claim IE finds comes back "unable to assess". Changing either subsystem is outside Integration's scope. CI also checks that a claim's quotation occurs in the report at its stated lines, so Integration cannot reword IE's claims into CI's form, and doing so would change their meaning.

## Decision

Integration adds a narrow bridge (`src/integration/bridge.py`):

- It finds sentences that occur word for word in the report body in CI's checkable form, ``The file `P` exists.`` or ``The file `P` does not exist.``, and that IE did not already identify.
- It takes the version only from the report's own labelled lines (`Version:`, `Commit:`, `Tag:`, `Release:`). Exactly one gives that version. None or several are passed on as found, and CI states why it cannot choose. Integration never guesses.
- It sends them to CI like IE's claims. IE's result is never changed: these claims are returned separately as `MaintainerOutput.integration_claims`, and the maintainer page marks them "Found by Integration".
- It is off when IE failed or rejected the input.

## Alternatives we considered

- Translating IE's claims into CI's form. Not honest: "the file says X" is not "the file exists". It is also refused by CI's quotation check.
- Changing IE or CI. Not Integration's scope; proposed to those teams instead.
- Waiting for IE and CI to agree on a shared form. Right in the long run, but it leaves the Gate 2 demo without any verdict.

## Consequences

- A report that states a file claim in CI's form gets a verdict with evidence at the exact commit (demo: `samples/requests-version-file.md`).
- Integration now identifies one claim form, a narrow exception to 0005. It should be removed once IE identifies CI's form; `tests/system/test_known_gaps.py` tracks that.
- CI treats a file GitHub cannot find as "unable to assess", not "unsupported", so a fabricated file name is never supported but is not yet contradicted (`samples/requests-version-file-fabricated.md`). That is CI's decision.
- The form is copied from `claim_investigation.alpha.FILE_ASSERTION` and must be kept in step with it.
