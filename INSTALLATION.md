# Bhogyaan — GitHub Engineering Profile

A configuration-driven, SVG-first GitHub profile README designed as a creative engineering command center. It contains **no profile photo, avatar, human illustration or avatar placeholder**.

## Requirements
- Python 3.12 recommended
- pip
- Optional GitHub Personal Access Token for authenticated API access and contribution-calendar data

## Quick start
```bash
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# macOS / Linux:
source .venv/bin/activate
pip install -r requirements.txt
python profile/render.py
```
The renderer creates all 14 SVG cards and rebuilds `README.md`.

## Static preview
```powershell
$env:STATIC="1"
python profile/render.py
```
macOS/Linux: `STATIC=1 python profile/render.py`. Static mode avoids network calls and displays unavailable metrics instead of guessed values.

## GitHub token
1. Create a fine-grained token in GitHub Settings → Developer settings → Personal access tokens.
2. Select the profile repository. Grant Contents read/write only if the workflow should commit generated output.
3. Add it as repository Actions secret `PROFILE_GITHUB_TOKEN`.
4. Locally, set `GITHUB_TOKEN` in your shell before running the renderer.

PowerShell: `$env:GITHUB_TOKEN="YOUR_TOKEN"`  
macOS/Linux: `export GITHUB_TOKEN="YOUR_TOKEN"`

The workflow falls back to `github.token`; GraphQL contribution access may require the configured secret and suitable account permissions.

## Configuration
Edit `config.json` to update profile data, experience, education, projects, achievements, technologies and URLs. Empty social/project URL values intentionally render as “not set”. Do not add unverified URLs. `icons.json` centralizes compact technology labels.

## GitHub Actions
`.github/workflows/profile-cards.yml` supports daily scheduled runs, manual dispatch and push updates to config/renderer/workflow files. It uses Python 3.12, installs dependencies, fetches GitHub API data, generates cards and commits only changed README/SVG files. Scheduled workflows can be delayed by GitHub under load.

## Data accuracy
- GitHub REST API provides public repository count, followers, stars and repository languages.
- GitHub GraphQL provides the contribution calendar when token permissions allow it.
- Commit, PR and issue totals are not fabricated or shown as invented figures.
- Project repository/demo links and non-GitHub social URLs remain unset until configured.
- The professional claims and project capabilities are populated from the supplied brief; verify them against the authoritative resume before publishing.
- The Hostinger illustration is an original conceptual diagram, not a copied interface or claim of official affiliation.
- The browser video section reflects the supplied project brief; verify browser support and export details before making external product claims.

## Troubleshooting
**Rate limits:** set `GITHUB_TOKEN` locally and `PROFILE_GITHUB_TOKEN` in Actions.  
**Contribution data missing:** check GraphQL access for the configured token. `STATIC=1` intentionally disables API calls.  
**Workflow cannot push:** check repository Actions permissions and the `contents: write` permission.  
**Links are absent:** populate verified URLs in `config.json`.  
**SVG animation is static:** GitHub/client sanitization or reduced-motion settings may limit animation; static artwork remains readable.

## QA
The renderer parses generated SVGs as XML. Run:
```bash
python profile/render.py
python -m compileall profile/render.py
```
Local XML validation does not certify rendering in every GitHub client or execute a hosted GitHub Actions workflow.
