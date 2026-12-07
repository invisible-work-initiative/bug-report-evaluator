# Bug Report Evaluator

An automated quality checker for incoming bug reports on open source projects, built by the Bugs26 team in Cornell University's Systems Engineering Program, as part of the [Invisible Work Initiative](https://invisible-work-initiative.github.io).

Start with the [statement of work](https://invisible-work-initiative.github.io/projects/ai-and-open-source-bug-reports/) for what the system must do and how the course works. This page covers how our team works day to day.

## Whole system: run it from source

Input Evaluation, Integration and Claim Investigation run together in one process. Details: [PROTOTYPE.md](PROTOTYPE.md).

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m integration --ie real --ci real             # http://127.0.0.1:8000/ ; without the flags: placeholders
python -m pytest                                      # all tests; python -m pytest tests/system for the system tests
```

The placeholders stay the default. With the real subsystems, every claim the real IE finds is currently shown as
*unable to assess*: the IE and CI claim forms do not overlap yet ([known gap](PROTOTYPE.md#choosing-the-subsystems)).
Integration's claim bridge ([decision 0008](documentation/decisions/0008-integration-claim-bridge.md)) gets a verdict
for file claims stated in CI's form. Demo: the **Demo: real file claim** and **Demo: fabricated file claim** buttons.

## Input Evaluation local demo: run it from source

A runnable Input Evaluation draft: the real evaluator, with Claim Investigation still a placeholder. It is an IE-only
draft and does not change the team milestones below. Details: [src/input_evaluation/README.md](src/input_evaluation/README.md).

1. Get the source: clone this repository and check out the delivered branch, or unpack the source archive.
2. Use Python 3.10 or newer; the reference is CPython 3.11.5 from [python.org](https://www.python.org/downloads/).
   Check with `python3 --version`.
3. In the source folder run:

   ```bash
   python3 run_ie_demo.py        # e.g. python3.11 run_ie_demo.py to pick a specific interpreter
   ```

   The first run creates `.venv-ie-demo/` from the hashed lock `requirements/ie-demo.lock.txt`. It needs internet
   access to PyPI and takes about a minute. Later runs reuse it and start in seconds. The browser opens
   http://127.0.0.1:8010/, or the next free port if 8010 is busy.
4. Click an example, then **Evaluate**. Expected outcomes
   ([full table](src/input_evaluation/README.md#examples-buttons-on-the-start-page-files-in-srcie_demosamples)):
   - **Synthetic: complete template**: completed; C1–C7 Present with quoted, linked lines; one claim marked Not
     checked.
   - **Real: tensorflow#129799 snapshot**: partial; C5 not evaluated, the other criteria Present; claim extraction
     partial; the title is shown as one unchecked claim.
   - **Synthetic: no checkable claim**: completed; no checkable claim, which is a defined outcome; C2, C3 and C6
     Missing.
5. **Stop:** press Ctrl+C in the terminal window. Closing the browser tab does not stop the demo.

Run the tests with `python3 run_ie_demo.py --test`. Other options: `--setup`, `--recreate`, `--port N`, `--no-browser`.
The script always uses the Python inside `.venv-ie-demo/`; no activation, Conda or existing `.venv` is needed.

Tested on 2026-11-30 from a clean source copy: macOS 14.6 on Apple Silicon with CPython 3.11.5 (reference), 3.10.22
and 3.13.5. Windows and Linux have not been tested yet.

Known limits:

- Claim Investigation is a placeholder: claims are listed, never checked.
- Partial and not-evaluated results are normal on real reports.
- Evaluation is bounded English rule-based logic, with no formal quality verification yet.
- `packaging/macos/` holds an optional, unsigned macOS app recipe. It is not the supported route.

## Documents

- [Input Evaluation requirements and verification](documentation/requirements/README.md#input-evaluation)
- [Claim Investigation requirements and interface agreement](documentation/requirements/README.md#claim-investigation)
- [Integration prototype, system tests and subsystem selection](PROTOTYPE.md)

Where a new document goes: [where to put documents](documentation/README.md).

- [System requirements (draft)](documentation/requirements/system.md)
- [Interface management](documentation/interfaces/management.md)
- [Branch rules for `main`](.github/rulesets/README.md)

## The team

Our team name is Bugs26. You will see it on GitHub and in Slack. The team is divided into subsystems:

| Subsystem | Responsible engineers | Slack channel |
|---|---|---|
| Software Systems | Raveena, Zhouran | `#bugs26-systems` |
| Input Evaluation | Julian, Lurui | `#bugs26-evaluators` |
| Claim Investigation | Boyu, Qinyue | `#bugs26-investigators` |
| Integration | Andy, Meshaal | `#bugs26-integrators` |
| Writing | Raveena, Andy | `#bugs26-writers` |

## Meetings

- Each subsystem meets with John for 30 minutes every week. The Writing subsystem meets every two weeks. John sends the invitations.
- Check-ins are for your questions, not for proving progress.
- Gate reviews happen twice each semester, on Zoom, and everyone attends.
- There are no other whole-team meetings. Meet your own subsystem, or another subsystem, as often as you find useful. Once a week or more within your subsystem is a good starting point. Rehearse for gate reviews on your own schedule.

## Weekly updates

Each subsystem posts a short written update in `#bugs26` every week, before its check-in. These updates are how subsystems keep each other informed between gate reviews, and each one is the agenda for that subsystem's check-in.

- Use the [weekly update template](https://invisible-work-initiative.github.io/resources/weekly-update/).
- Keep it under 150 words: Finished, Next, Blocked, Interface changes, Requests.

## Deliverables

**Gate reviews.** Four presentations across the year, which form most of your grade. See the [grading criteria](https://invisible-work-initiative.github.io/projects/ai-and-open-source-bug-reports/) and the [gate review checklist](https://invisible-work-initiative.github.io/resources/gate-review-checklist/).

| Gate | Date | What you present |
|---|---|---|
| Gate 1: Architecture | October 12 | Draft ConOps. Revised system requirements and draft subsystem requirements, with verification methods, tests, and draft interface agreements. |
| Gate 2: Alpha Prototype | December 7 | A poorly working system that takes in a report, evaluates it, investigates it, and returns something to the maintainer. Finished ConOps, draft system tests, finished interface agreements. |
| Gate 3: Beta Prototype | March 15 | A buggy but functioning system with measurable improvement on the system tests. Works on multiple inputs and returns meaningful outputs. |
| Gate 4: Operational System | May 3 | Full historical evaluation across at least three open source projects that differ in size and application domain, fully passing requirements and validated by industry experts. |

**Weekly written updates.** To each other, as described above.

**Interface agreements.** To each other. Write one with every subsystem that yours interacts with. Name one owner from each subsystem, and have both owners approve the pull request. Draft agreements are due at Gate 1 and finished agreements at Gate 2. The [interface management page](documentation/interfaces/management.md) explains the process, and the [template](https://invisible-work-initiative.github.io/resources/interface-agreement/) is on the website.

**The operational system.** Due at Gate 4. It must address the problem described in the statement of work.

## Working in this repository

- Do your work on a branch. `main` is protected.
- Open a pull request, get one teammate's approval, then merge. You cannot approve your own pull request.
- New commits clear earlier approvals, so resolve all comments before merging.
- [The branch rules](.github/rulesets/README.md) describe exactly what is enforced.
- New to GitHub or to open source? Read the [Open Resource Library](https://www.openresourcelibrary.com/), curated by colleagues at the University of Vermont.

## How we work

- Be kind to each other.
- Expect 10 to 15 hours per week for 3 credits, or 15 to 20 hours for 4 credits. Reading, meeting, and discussing count as work.
- The three-day rule: if something has blocked you for three days, ask for help.
- AI tools are expected. You are accountable for everything you submit.
- Write a [decision record](https://invisible-work-initiative.github.io/resources/decision-record/) for every decision worth remembering.
- Each subsystem writes its own [working agreement](https://invisible-work-initiative.github.io/resources/working-agreement/).
- Put interface agreements, decision records, and working agreements where [this page](documentation/README.md) says.

## Joining

1. If you are not yet in the GitHub organization, send John your GitHub username, or your Cornell NetID if you do not have an account yet.
2. Accept the invitation John sends, which adds you to the Bugs26 team.
3. Join Slack: [https://join.slack.com/t/invisiblework/shared_invite/zt-4a6adzuvq-RAxIdcb7qvcpiEohTg4rXw](https://join.slack.com/t/invisiblework/shared_invite/zt-4a6adzuvq-RAxIdcb7qvcpiEohTg4rXw)
4. Finish onboarding with a pull request to `CONTRIBUTORS.md` in the [onboarding repository](https://github.com/invisible-work-initiative/onboarding).
5. Write your subsystem's working agreement in [working agreements](documentation/working-agreements/README.md).
6. Post your first weekly update.
