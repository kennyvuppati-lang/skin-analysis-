/**
 * Photograph quality reports from the analysis service, turned into advice for the user.
 *
 * Pure TypeScript with no Angular imports, so the tests run directly in Node.js.
 * The advice texts are fixed here; text from a server response is never shown as is.
 */

export type QualitySeverity = 'reject' | 'warning';

export interface PhotoQualityIssue {
  code: string;
  severity: QualitySeverity;
  message?: string;
}

export interface PhotoQualityReport {
  /** Position of the photograph in the request. Absent in success responses, where the array order applies. */
  index?: number;
  acceptable: boolean;
  issues: PhotoQualityIssue[];
}

export const QUALITY_ADVICE: Record<string, string> = {
  image_blurry: 'it is out of focus. Hold the camera steady and retake it.',
  image_soft: 'it is slightly out of focus. A sharper photograph gives a more reliable result.',
  image_too_dark: 'it is too dark. Retake it in good, even light.',
  image_dim: 'it is dim. Brighter, even light gives a more reliable result.',
  image_too_bright: 'it is washed out. Retake it without flash or direct sunlight.',
  image_bright: 'it is very bright. Softer light gives a more reliable result.',
  image_glare: 'part of it is burnt out by glare. Avoid flash and direct light.',
  resolution_too_low: 'it is too small. Retake it closer, at a higher resolution.',
  resolution_low: 'it has a low resolution. A larger photograph gives a more reliable result.',
};

const UNKNOWN_REJECT_ADVICE = 'it cannot be used. Please retake it.';
const UNKNOWN_WARNING_ADVICE = 'its quality may make the result less reliable.';

/**
 * One sentence per issue of the given severity, for example
 * "Photograph 2: it is out of focus. Hold the camera steady and retake it."
 * Malformed input gives an empty list, never an exception.
 */
export function describeQualityIssues(reports: unknown, severity: QualitySeverity): string[] {
  if (!Array.isArray(reports)) return [];

  const sentences: string[] = [];
  reports.forEach((report: PhotoQualityReport | null, position: number) => {
    if (!report || !Array.isArray(report.issues)) return;
    const photographNumber = (typeof report.index === 'number' ? report.index : position) + 1;
    for (const issue of report.issues) {
      if (!issue || issue.severity !== severity) continue;
      const fallback = severity === 'reject' ? UNKNOWN_REJECT_ADVICE : UNKNOWN_WARNING_ADVICE;
      const advice = Object.hasOwn(QUALITY_ADVICE, issue.code) ? QUALITY_ADVICE[issue.code] : fallback;
      sentences.push(`Photograph ${photographNumber}: ${advice}`);
    }
  });
  return sentences;
}
