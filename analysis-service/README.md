# Skin Analysis Service

An internal Python service that analyzes photographs of skin lesions. The Node.js backend calls it over HTTP; nothing else should.

```
Browser / app  -->  Node.js backend  -->  Skin Analysis Service (this folder)
                    auth, patients,       image in, JSON out
                    database, audit       stateless, private network only
```

The service keeps no data. It does not know who the patient is, stores no images, and writes no results. The backend owns identity, persistence, history, and audit logging.

**The output is not a diagnosis.** The service measures visual features (colour, shape, border, texture) with classical image processing and derives a coarse risk level from fixed rules. The thresholds are not clinically validated. See [Known limitations](#known-limitations).

## Endpoints

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/health` | Liveness probe for the load balancer | None |
| `POST` | `/v1/analyze` | Feature analysis and risk report | `X-API-Key` |
| `POST` | `/v1/questionnaire-prefill` | Suggested questionnaire answers | `X-API-Key` |
| `POST` | `/v1/skin-parameters` | Cosmetic scores: texture, acne, pigmentation, oil balance, pores, under-eye | `X-API-Key` |
| `GET` | `/demo` | Demonstration page; only when `ANALYSIS_DEMO_UI=true` | None |

The full contract is in [openapi.yaml](openapi.yaml).

Both `POST` endpoints take the same body:

```json
{ "images": ["data:image/jpeg;base64,/9j/4AAQ...", "..."] }
```

Images are JPEG, PNG, or WebP, as raw base64 or data URIs. Default limits: 2 images per request, 10 MB and 40 megapixels each, at least 64 pixels per side.

### Three things the backend must handle

1. **`risk_level` can be `undetermined`.** This means no lesion was found in any image. Treat it as "ask for a new photograph". Never display or store it as low risk. Each entry in `uploadedImageMetadata` also carries `lesion_detected`.
2. **Errors have one shape.** `{"error": {"code": "...", "message": "..."}, "request_id": "..."}`. Branch on `code`, not on `message`. A 4xx means the request is wrong and a retry will not help.
3. **Unusable photographs are refused with HTTP 422, code `photo_quality_rejected`.** Show the user the advice and ask for a new photograph. See the next section.

## Photograph quality check

Every uploaded photograph is checked before analysis, on all three `POST` endpoints.

| Check | Refused (`reject`) | Reported (`warning`) |
|---|---|---|
| Focus | `image_blurry` | `image_soft` |
| Light | `image_too_dark`, `image_too_bright` | `image_dim`, `image_bright`, `image_glare` |
| Size | `resolution_too_low` | `resolution_low` |

- **Success responses** carry `photo_quality`: one entry per image with `acceptable`, `issues`, and `metrics`. Show the warnings to the user.
- **A refused request** returns `error.details.images` with the same report for every image, so the user interface can say which photograph to retake and why.
- **`ANALYSIS_QUALITY_ENFORCED=false`** stops the refusal; the issues are still reported. Keep it enabled in production.
- **The thresholds are engineering defaults.** They have not been tuned on real user photographs. The brightness limits are deliberately lenient so that a close-up of dark skin is not refused. Review them when client data is available; the `metrics` values exist for that purpose.
- **Focus is judged only on photographs with clear contrast.** A sharp photograph of even skin and a blurred photograph look alike, so a low-contrast photograph is never refused for focus, and a blurred one can pass. The measure ignores JPEG compression artefacts.
- **Framing is not fully checked.** An off-centre or very small lesion is reported as `lesion_detected: false`, and a small face as the warning `face_too_small`.

## Skin parameters

`POST /v1/skin-parameters` takes a front-facing face photograph and returns six scores from 0 to 100. A higher score means a better appearance.

| Parameter | What is measured |
|---|---|
| `texture` | Fine unevenness of the skin surface |
| `acne` | Red blemishes: the worse of the share of skin they cover and their number |
| `pigmentation` | Share of skin covered by patches darker than their surroundings |
| `oil_balance` | Share of skin covered by shine |
| `pores` | Density of small dark dots |
| `under_eye` | How much darker the under-eye area is than the cheeks |

Each parameter carries `score`, `level` (`good`, `fair`, `needs_attention`), `assessed`, and `summary`. When `assessed` is `false` the score is `null`; show "not assessed", never zero.

### Scores by face region

When a face is found, each entry of `images` also holds `regions`: the same scores for eight parts of the face (`forehead`, `right_under_eye`, `left_under_eye`, `nose`, `right_cheek`, `left_cheek`, `mouth_area`, `chin`). Right and left are the person's own.

- **`outline`** is a list of `[x, y]` points, each a fraction (0 to 1) of the image width and height. Draw it over the photograph at any display size. The service returns no image.
- **`parameters`** holds `score`, `level`, and `assessed` per parameter. The under-eye regions hold `under_eye` only; the others hold the five surface parameters.
- **`assessed`** is `false` when too little skin is visible in the region, for example under hair, a beard, or glasses.
- **A landmark model places the regions.** The service uses the MediaPipe Face Mesh model (Apache 2.0 licence; see [app/models/README.md](app/models/README.md)). The landmarks are used for the current request only and are never returned, stored, or logged. Only the coarse outlines leave the service.
- **With landmarks, eyes, eyebrows, and lips are left out of the scored skin**, and shading at the edge of the face is not counted as pigmentation. Both changes also affect the face scores.
- **Region scores are noisier than face scores.** They use the same unvalidated heuristics on a smaller area. The region boundaries are engineering choices and have not been reviewed by a clinician.

### Red blemishes

Each entry of `images` also holds `blemishes`: the position of every red blemish that was found (at most 150, largest first), as the centre `x`, `y` and the `width`, `height` of its box, in the same fractions of the image as the region outlines.

- **What counts as a blemish:** a compact, roughly round area that is redder than the skin around it. The threshold follows the colour noise of the photograph.
- **The analysis is relative to the face.** When a face is found, the face is cut out of the full-resolution photograph and enlarged before it is analysed, so a face that is small in the photograph is scored like one that fills it.
- **The `acne` score uses the number of blemishes as well as their area**, because many small blemishes cover little skin.
- **It is a colour heuristic, not an acne detector.** It can miss blemishes that are not red (blackheads, whiteheads, and blemishes on dark skin, which often look brown and not red), and it can mark other red marks (a scratch, a mole, an insect bite). It was tuned on simulated blemishes and one public-domain portrait, not on photographs of acne. Wording such as "can indicate acne" is deliberate.

### Dark spots and coverage

- **`dark_spots`** uses the same format as `blemishes` (at most 60). A dark spot must be compact, lie on the skin, keep a skin-like lightness, and not be red; this keeps lips, eyebrows, hair strands, creases, and broad shading from being marked. Shine is measured for `oil_balance` but is not returned as marks.
- **Measured on synthetic marks only.** `python -m benchmarks.synthetic_markers` paints marks at known positions and reports the detection rate and precision. Those figures show that the code does what it was designed to do; they are not the accuracy on photographs of real users.
- **`coverage`** gives plain measurements: `blemish_count`, and `blemish_percent`, `dark_spot_percent`, `shine_percent` as shares of the analysed skin area.
- **A detection must be confirmed.** When the landmark model does not confirm the face that the detector reported (an ear or a cheek close-up can fool the detector), the photograph is scored as a skin close-up: `face_detected` is `false` and `under_eye` is not assessed.

### Showing the result to users

The API scores appearance with 100 as the best value. In testing, a user read "Acne 0" as "no acne". The Angular screen therefore shows a **concern level = 100 - score** as a percentage, where higher means more of the concern, with the labels Low, Moderate, and High. The concern level is a severity index of this analysis. It is not the share of skin affected (that is `coverage`) and not a probability; any client must say so next to the value.

Read these limits before showing the scores to anyone:

- **The scores are unvalidated.** They are heuristic estimates and have not been compared with dermatologist ratings.
- **They are not percentages of accuracy or of disease.** They are index scores. Present them as "score out of 100".
- **Lighting, make-up, and camera processing change them.** Phone "beauty" filters will raise every score.
- **A face-detection model locates the face.** The service uses the OpenCV YuNet model (MIT licence; see [app/models/README.md](app/models/README.md)). When a face is found, only the skin inside the face area is scored, and each image reports `face_detected`. The model locates a face; it does not identify a person.
- **`under_eye` needs a front-facing face.** The regions under the eyes are placed from the detected eye positions. Without a detected face, or when the face is turned to the side, `under_eye` is not assessed. The placement uses typical facial proportions and is not clinically validated.
- **The model files are integrity-checked.** The service verifies the SHA-256 digest of both models at start-up and refuses to start when a file is missing or changed.
- **A face photograph is personal data, and biometric data in some jurisdictions.** The service stores nothing, but the backend must obtain consent and handle the photograph accordingly.

## Demonstration page

For a local demonstration on Windows:

```powershell
.\run-demo.ps1
```

Then open `http://127.0.0.1:8000/demo`. The script disables authentication and binds to `127.0.0.1` only, so the page is not reachable from other computers. Never set `ANALYSIS_DEMO_UI` or `ANALYSIS_AUTH_DISABLED` in a deployed environment. Use test photographs only.

## Calling it from Node.js

[clients/node/skinAnalysisClient.cjs](clients/node/skinAnalysisClient.cjs) is a dependency-free client (Node.js 18 or later). Copy it into the backend.

```js
const { SkinAnalysisClient, SkinAnalysisError } = require('./skinAnalysisClient.cjs');

const skinAnalysis = new SkinAnalysisClient({
  baseUrl: process.env.SKIN_ANALYSIS_URL,     // e.g. http://skin-analysis.internal:8000
  apiKey: process.env.SKIN_ANALYSIS_API_KEY,  // from AWS Secrets Manager
});

// Inside an authenticated route handler:
try {
  const images = files.map((file) => SkinAnalysisClient.toDataUri(file.buffer, file.mimetype));
  const result = await skinAnalysis.analyze(images, { requestId: req.id });
  // Persist `result` together with result.service_version, then return it to the front end.
} catch (error) {
  if (error instanceof SkinAnalysisError && error.isClientError) {
    // The upload was unusable: error.code is e.g. "invalid_image" or "image_too_large".
  } else {
    // The service is down or slow. The client has already retried twice.
  }
}
```

The client retries timeouts, network failures, and 502/503/504 responses. Analysis has no side effects, so retries are safe.

The API key must stay on the server. The browser calls the backend, and the backend calls this service.

## Running locally

Python 3.12 is required.

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows;  source .venv/bin/activate on Linux and macOS
pip install -r requirements-dev.txt

# Tests (synthetic images only, no patient data)
python -m pytest
node --test clients/node

# Development server
export ANALYSIS_API_KEYS=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
flask --app wsgi run --port 8000
```

The Flask development server is for local use only. Production uses Gunicorn, which runs on Linux and inside the container, not on Windows.

## Configuration

All settings are environment variables. [.env.example](.env.example) lists every one.

| Variable | Default | Meaning |
|---|---|---|
| `ANALYSIS_API_KEYS` | none, required | Comma-separated accepted keys, 32 characters or more each |
| `ANALYSIS_AUTH_DISABLED` | `false` | Local development only |
| `ANALYSIS_DEMO_UI` | `false` | Serves the demonstration page at `/demo`; local demonstrations only |
| `ANALYSIS_QUALITY_ENFORCED` | `true` | Refuses unusable photographs with HTTP 422 |
| `ANALYSIS_MAX_IMAGES` | `2` | Images per request |
| `ANALYSIS_MAX_IMAGE_BYTES` | `10485760` | Size limit per image |
| `ANALYSIS_MAX_SIDE` | `1024` | Images are downscaled to this before analysis |
| `WEB_CONCURRENCY` | `2` | Gunicorn worker processes; set to the vCPU count |
| `PORT` | `8000` | Listening port |

The service refuses to start if no key is configured.

**Key rotation:** add the new key alongside the old one, deploy, switch the backend to the new key, then remove the old key and deploy again.

## Deploying on AWS

```bash
docker build -t skin-analysis-service .
docker run -p 8000:8000 -e ANALYSIS_API_KEYS=<key> skin-analysis-service
```

Recommended setup:

- **Compute:** ECS on Fargate, 2 vCPU and 4 GB per task, at least two tasks across two availability zones.
- **Network:** private subnets. The security group accepts port 8000 only from the backend's security group. No public load balancer and no public IP.
- **Routing:** an internal Application Load Balancer or ECS Service Connect, with `/health` as the health check.
- **Secrets:** `ANALYSIS_API_KEYS` injected from Secrets Manager into the task definition.
- **Images:** stored in ECR with scan-on-push enabled.
- **Logs:** stdout and stderr to CloudWatch Logs. Each request writes one line with method, path, status, duration, image count, and request id. Image content and results are never logged.
- **Scaling:** target-tracking on CPU. Analysis is CPU-bound: roughly 0.5 seconds per image on one core.

Lambda is not recommended: its 6 MB synchronous payload limit is smaller than one request of several photographs.

## Known limitations

These are properties of the current analysis method. They are not fixed by this service and need the model work described in the project roadmap.

- **No disease classification.** The service does not name or predict conditions.
- **Unvalidated thresholds.** Every cut-off (asymmetry, border irregularity, scaling, the colour count that raises risk) is a heuristic that has not been measured against labelled clinical images. Accuracy is unknown.
- **"Bleeding" is a colour rule.** Any lesion that is more than 10% blood-red is flagged, and the flag forces the risk level to high. It cannot tell bleeding from a red lesion.
- **Colour names are absolute.** They are not adjusted for the surrounding skin tone, so results will differ between skin tones. This has not been tested on real photographs.
- **Segmentation assumes a centred lesion.** The lesion must lie in the central 60% of the photograph. Hair, shadows, rulers, and off-centre lesions degrade the result.
- **Tested on synthetic shapes only.** The single exception is the face detector and the landmark model, which are tested on one public-domain portrait that ships with scikit-image. No test uses a user or patient photograph.
- **The face models are unmeasured on the company's users.** The detection rate and the landmark accuracy across skin tones, ages, glasses, and head coverings must be measured on consented client data.
- **Regions are located, concerns are not.** The service says where on the face a score applies. It does not detect, outline, or name individual concerns such as comedones or scars; that requires a model trained on labelled photographs.

## Layout

```
app/
  __init__.py            Application factory, request ids, request logging
  config.py              Environment-based settings
  security.py            API key check
  image_io.py            Decoding and validation of uploaded images
  routes.py              The three endpoints
  errors.py              Uniform JSON errors
  analysis/
    lesion_analyzer.py   Segmentation and feature extraction
    report.py            Per-image text and the combined report
    questionnaire.py     Questionnaire suggestions
    skin_parameters.py   Cosmetic skin parameter scores
    face_detector.py     Face and landmark detection (YuNet), with model integrity check
    face_landmarks.py    468 face landmarks (MediaPipe Face Mesh), with model integrity check
    face_regions.py      Face regions (forehead, cheeks, ...) and their outlines
    photo_quality.py     Photograph quality checks
  models/                The two face models, their licences, and their audit record
  demo_ui/               Demonstration page (served only when enabled)
tests/                   pytest suite
clients/node/            Node.js client and its tests
openapi.yaml             API contract
Dockerfile, gunicorn.conf.py
```
