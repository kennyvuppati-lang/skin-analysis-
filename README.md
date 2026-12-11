# Skin Analysis Project

Company project for analyzing photographs of skin lesions. The output describes visual features and is **not a diagnosis**.

```
Browser / app  -->  Node.js backend  -->  analysis-service (Python)
                    auth, patients,       image in, JSON out
                    database, audit       stateless, private network only
```

## Contents

| Folder | Purpose | Status |
|---|---|---|
| [analysis-service/](analysis-service/) | Internal Python service: visual feature analysis and questionnaire prefill, with a Node.js client | Tested; Docker image not yet built or deployed |
| [frontend-angular/](frontend-angular/) | Angular application | Still points at the retired prototype server; must be re-pointed at the Node.js backend |
| [training/](training/) | Model training scripts | Experimental; no production model exists |
| [docs/](docs/) | Roadmap, dataset notes, and training guide | Planning documents |
| [docs/archive/](docs/archive/) | Documents about the retired Flask prototype | Historical only; figures in them are unverified |

Start with [analysis-service/README.md](analysis-service/README.md).

## Important limits

- **No disease classification.** The service measures colour, shape, border, and texture, and derives a coarse risk level from fixed rules.
- **No clinical validation.** No accuracy figure has been measured on real clinical photographs. Do not quote one.
- **Regulatory status is unreviewed.** Obtain regulatory advice before any patient sees the output.

## Data handling

- Never commit patient photographs, health records, or any personal data. Tests use synthetic images only.
- Never commit secrets. API keys belong in AWS Secrets Manager.
- Model weights are excluded from git (see [.gitignore](.gitignore)) and must be stored separately.

## Running the tests

```bash
cd analysis-service
python -m venv .venv
.venv/Scripts/activate            # Windows;  source .venv/bin/activate on Linux and macOS
pip install -r requirements-dev.txt
python -m pytest
node --test clients/node
```
