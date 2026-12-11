// POST /api/skin-analysis/analyze
// Body: multipart form data with one or two files in the "images" field.

import { analyzeHandler } from '@/lib/skinAnalysisServer';

// The handler uses Buffer, so it must run on the Node.js runtime, not the Edge runtime.
export const runtime = 'nodejs';
// Results are specific to each upload and must never be cached.
export const dynamic = 'force-dynamic';

export const POST = analyzeHandler;
