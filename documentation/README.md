# Where to put documents

Put each document in the folder for its type, with the subsystem name in the filename when one subsystem owns it. Open a pull request. A document is official once it is on `main` and the required owners have approved it. Until then, write `Draft` at the top.

| Document | Folder |
|---|---|
| Interface agreements and management | [interfaces](interfaces/README.md) |
| Team working agreements | [working-agreements](working-agreements/README.md) |
| System and subsystem requirements, verification, ConOps | [requirements](requirements/README.md) |
| Decisions worth remembering | [decisions](decisions/README.md) |

Each folder's README gives the naming pattern and template guidance. A weekly update goes in Slack `#bugs26`.

## Input Evaluation documents

IE requirements, frozen criteria, test-design records and verification are indexed in
[requirements](requirements/README.md#input-evaluation). Its working agreement is indexed in
[working agreements](working-agreements/README.md). The existing
[IE–Integration interface draft](interfaces/input-evaluation-integration.md) remains subject to both owners' approval.
The implementation PR publishes a runnable Alpha; it does not accept an interface commitment.
