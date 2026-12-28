# Cilla test NOT run — API key not configured

The environment variable `CILLA_API_KEY` is empty here, so no API call was made.

Configure the rotated key in exactly one of these places (never in source code or git):

1. **GitHub Actions (this pipeline):** repo *SENFIB/Game-Mod* -> Settings -> Secrets and variables -> Actions -> New repository secret -> name `CILLA_API_KEY`, value = your rotated `cilla_...` key. Then re-push any change to `scripts/voice_api/generate_cilla_dialogue_test.py` or the workflow (push-trigger), or dispatch the workflow after it lands on the default branch.
2. **Your own machine:** `export CILLA_API_KEY=...` (PowerShell: `$env:CILLA_API_KEY="..."`), then run `python scripts/voice_api/generate_cilla_dialogue_test.py`.

Key creation/rotation: https://app.oncillaai.com/keys
