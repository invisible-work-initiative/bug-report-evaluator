# Claim Investigation Gate 2 demo

This is a standalone demo for the Claim Investigation subsystem. It reads one Integration request JSON and prints one result JSON. The result model uses the four R4.1 outcomes. Update the shared Integration model and renderer together before connecting this version. The copies in `demo/contract_snapshot` let the demo run without the full Integration project.

## Run

Use Python 3.10 or later with Pydantic 2 installed. Run from this folder:

```powershell
python -m pip install "pydantic>=2,<3"
python ci_demo.py
python ci_demo.py demo/inputs/H03.json
python ci_demo.py demo/inputs/meshaal-e42.json
python ci_demo.py demo/inputs/requests-file.json
```

On Boyu's machine, substitute `D:\Anaconda\python.exe` for `python` if needed. The default input is H02. Pass a supplied request path to run another case. The CLI prints JSON only on success and writes validation errors to stderr.

| Input | Expected | Evidence |
| --- | --- | --- |
| H02 | `unsupported` | Recorded GPT-6 Luna response with three source and log citations. |
| H03 | `partially supported` | Recorded GPT-6 Luna response. It establishes ZIP creation and leaves timestamps unresolved. |
| Meshaal's E42 sample | `unable to assess` | The reported behavior has no independent evidence in this demo. |
| Requests file | `supported` | Recorded public GitHub file metadata, pinned to the commit for v2.32.3. |

The default mode for H02 and H03 is replay. To make a live Luna request on one of those two prepared cases, set `OPENAI_API_KEY` in the terminal and add `--live`. Other requests use the versioned file-check alpha where applicable. Marked repository file lookups use read-only public GitHub metadata. Claims outside the implemented checks return unable to assess and a limitation with their original request and claim IDs.

## Integration handoff

The implementation is `claim_investigation.gate2.Gate2ClaimInvestigator`. It exposes `investigate(CIRequest) -> CIResult`. In Integration, use the team's own models and inject this investigator into the existing pipeline. The CLI and contract snapshot are standalone demo support.

## Shared checkout and verification

The patch in this package targets the team PR #18 checkout at
`27b1f7f9c5c46fbedce74d4de0f42eba06cd3295`. From that checkout run
`git apply --check /path/to/team-pr18.patch`, then `git apply /path/to/team-pr18.patch`.
Run `python -m pip install -e ".[dev]"` and `python run_gate2_review.py output`.
The verification folder contains the actual four-case CLI output and the
real TensorFlow #129799 snapshot run through IE, Integration, CI and the
maintainer renderer. The latter returns unable to assess with zero citations.

The default JSON follows output template 03. To reproduce the Mac recording, run `python ci_demo.py --diagnostics demo/inputs/H02.json`; this includes model_mode. The four unmodified team files are in demo/agreement. Template null values are placeholders. Sample 04 contains explicitly hypothetical evidence and is a format example.
