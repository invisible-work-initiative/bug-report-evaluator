# Gate 2 Claim Investigation Demo

[Open the standalone demo source](Bugs26_CI_Standalone/) or [download the verified handoff ZIP](Bugs26_Gate2_CI_Verified_Handoff.zip).

Run from `demo/Bugs26_CI_Standalone` with Python 3.10+ and Pydantic 2.

```sh
python -m pip install "pydantic>=2,<3"
python ci_demo.py demo/inputs/H02.json
```

H02 replays a recorded GPT-6 Luna response by default. The [demo guide](Bugs26_CI_Standalone/CI_GATE2_DEMO.md) covers the other cases and the Integration handoff.
