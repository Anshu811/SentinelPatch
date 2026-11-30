# Architecture

```mermaid
flowchart TD
 A[Authored fixture or eligible GitHub CI failure] --> B[Input screening and bounds]
 B --> C[Source and test snapshot]
 C --> D[Baseline test reproduction]
 D --> E[Candidate provider: authored fixture by default]
 E --> F[Approved source scope and syntax validation]
 F --> G[Fresh staged candidate verification]
 G --> H[Safety Passport and audit chain]
 H --> I[Dashboard: evidence and human review]
 I --> J[Optional explicitly approved draft PR for demo repository]
 K[Stop flag and attempt / budget guard] --> D
 K --> E
 K --> G
```

| Component | Role |
|---|---|
| app.py / web | Loopback HTTP dashboard, token and origin checks, review UI |
| sentinel/jobs.py | Single active dashboard job, history, incident summaries |
| sentinel/agent.py | Staged baseline and candidate workflow |
| sentinel/sandbox.py | Local authored fixture runner or restricted Docker runner |
| sentinel/patch_policy.py | Approved existing Python source files, snapshot and diff |
| sentinel/ai_backend.py | Authored fixtures; optional unverified model integrations |
| sentinel/tracer.py / verify_passport.py | Hash chain and consistency checks |
| ci_trigger_demo.py | Read-only polling of an eligible calculator CI failure |
| sentinel/publication.py | Fresh verification and human-approved draft-only publication |

The original source and test snapshot is not patched in place. Candidate publication uses a separate clone and branch. The demo does not merge a PR. Watch CI polls for at most five minutes; it is not an always-on webhook service.
