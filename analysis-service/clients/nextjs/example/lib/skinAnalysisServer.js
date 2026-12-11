// Server-only wiring for the Skin Analysis Service. Never import this file from a
// client component: it reads the service API key.
//
// Suggested location in the Next.js project: lib/skinAnalysisServer.js
// Copy skinAnalysisClient.cjs and skinAnalysisRoute.mjs into the same lib/ folder.

import { SkinAnalysisClient } from './skinAnalysisClient.cjs';
import { createSkinAnalysisHandler } from './skinAnalysisRoute.mjs';

// One client per server process. Both values come from the environment
// (AWS Secrets Manager in production); the constructor throws when either is missing.
const skinAnalysisClient = new SkinAnalysisClient({
  baseUrl: process.env.SKIN_ANALYSIS_URL,
  apiKey: process.env.SKIN_ANALYSIS_API_KEY,
});

/**
 * Resolves the signed-in user for a request, or null when there is none.
 *
 * REPLACE THIS with the backend's real session check (for example the project's
 * existing auth helper). It deliberately returns null, so every request is
 * refused with 401 until the real check is in place.
 */
async function authenticate(_request) {
  return null;
}

/**
 * Called after a successful analysis. Persist the result against the user's
 * record here, together with result.service_version, and write the audit entry.
 * Store results in the backend's own database; this service keeps nothing.
 */
async function saveResult({ user: _user, result: _result, requestId: _requestId }) {
  // Intentionally empty in the example.
}

export const analyzeHandler = createSkinAnalysisHandler({
  client: skinAnalysisClient,
  operation: 'analyze',
  authenticate,
  onResult: saveResult,
});

export const questionnairePrefillHandler = createSkinAnalysisHandler({
  client: skinAnalysisClient,
  operation: 'questionnairePrefill',
  authenticate,
});

// Skin parameter scores are derived from a face photograph. Obtain the user's consent
// before the upload, and add an onResult handler only if the scores must be stored.
export const skinParametersHandler = createSkinAnalysisHandler({
  client: skinAnalysisClient,
  operation: 'skinParameters',
  authenticate,
});
