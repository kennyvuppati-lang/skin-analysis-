# Next.js Integration

Two API routes that let a Next.js backend (App Router) call the Skin Analysis Service.

```
Browser  --multipart upload-->  Next.js route  --JSON + X-API-Key-->  Skin Analysis Service
```

## Files

| File | Copy to | Purpose |
|---|---|---|
| [../node/skinAnalysisClient.cjs](../node/skinAnalysisClient.cjs) | `lib/` | HTTP client for the service |
| [skinAnalysisRoute.mjs](skinAnalysisRoute.mjs) | `lib/` | Route handler: authentication, upload validation, error mapping |
| [example/lib/skinAnalysisServer.js](example/lib/skinAnalysisServer.js) | `lib/` | Wiring: client, authentication, persistence hook |
| [example/app/api/skin-analysis/analyze/route.js](example/app/api/skin-analysis/analyze/route.js) | `app/api/skin-analysis/analyze/` | `POST /api/skin-analysis/analyze` |
| [example/app/api/skin-analysis/questionnaire-prefill/route.js](example/app/api/skin-analysis/questionnaire-prefill/route.js) | `app/api/skin-analysis/questionnaire-prefill/` | `POST /api/skin-analysis/questionnaire-prefill` |

The files under `example/` are templates. They are not executed by the tests in this repository.

## Steps

1. Copy the files to the locations in the table. Adjust the `@/lib/...` import if the project uses a different path alias.
2. Set two server-side environment variables: `SKIN_ANALYSIS_URL` and `SKIN_ANALYSIS_API_KEY`. Do not prefix them with `NEXT_PUBLIC_`, which would expose them to the browser.
3. Replace `authenticate` in `skinAnalysisServer.js` with the project's session check. Until then every request receives 401.
4. Implement `saveResult` to store the result and the audit entry in the backend database.

## Request and response

- **Request:** `multipart/form-data` with one or two JPEG, PNG, or WebP files in the `images` field, 10 MB each at most.
- **Success:** the service response, unchanged (see [../../openapi.yaml](../../openapi.yaml)).
- **Errors:** `{"error": {"code", "message"}, "request_id"}`. Codes added by the route: `unauthorized` (401), `invalid_form`, `missing_images`, `invalid_image` (400), `too_many_images`, `image_too_large` (413), `analysis_unavailable` (502), `internal_error` (500).
- **`risk_level: "undetermined"`** means no lesion was found. Ask the user for a new photograph; never show it as low risk.

## Points to check in the backend

- **Upload size limit.** Two 10 MB photographs make a request of about 20 MB. Any proxy or load balancer in front of Next.js must allow that, or the limits here must be lowered to match.
- **Pages Router.** These files target the App Router. A project on the Pages Router needs a different wrapper.
- **Rate limiting.** Analysis is CPU-heavy; apply the backend's per-user rate limit to both routes.

## Tests

```bash
node --test clients/nextjs
```
