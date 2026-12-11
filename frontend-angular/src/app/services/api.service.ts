import { Injectable } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Observable } from 'rxjs';
import { describeQualityIssues } from './photo-quality';
import { SkinParametersResponse } from '../pages/skin-parameters/skin-parameters-view';

export interface UploadData {
  images: string[];
}

export interface AnalysisResponse {
  image_count: number;
  metadata: any;
  uploadedImageMetadata?: any[];
  disclaimer?: string;
}

export interface QuestionnaireSuggestions {
  colors: string[];
  looks: string[];
  feels: string[];
  redFlags: string[];
  image_count?: number;
  images_without_lesion?: number;
}

/**
 * Calls the company backend, which forwards to the internal analysis service.
 *
 * The path is relative on purpose: the browser must never hold the service API
 * key or call the analysis service directly. In local development the Angular
 * dev server proxies this path to the Python service (see proxy.conf.json).
 */
const API_BASE_PATH = '/api/skin-analysis';

const ERROR_MESSAGES: Record<string, string> = {
  invalid_image: 'A photograph could not be read. Please use a JPEG, PNG, or WebP image.',
  invalid_base64: 'A photograph could not be read. Please upload it again.',
  image_too_large: 'A photograph is too large. Please use an image under 10 MB.',
  image_too_small: 'A photograph is too small. Please take a closer, higher-resolution photograph.',
  too_many_images: 'Too many photographs. Please upload at most two.',
  payload_too_large: 'The photographs are too large. Please use smaller images.',
  unauthorized: 'You are not signed in, or the service is not configured.',
};

/** Errors caused by the photographs themselves; a new photograph is needed. */
const PHOTOGRAPH_ERROR_CODES = new Set([
  'photo_quality_rejected', 'invalid_image', 'invalid_base64', 'image_too_large', 'image_too_small',
]);

@Injectable({
  providedIn: 'root'
})
export class ApiService {
  constructor(private http: HttpClient) {}

  /** Suggested questionnaire answers derived from the photographs. */
  analyzeForQuestionnaire(data: UploadData): Observable<QuestionnaireSuggestions> {
    return this.http.post<QuestionnaireSuggestions>(`${API_BASE_PATH}/questionnaire-prefill`, data);
  }

  /** Visual feature analysis and risk report for the photographs. */
  uploadImage(data: UploadData): Observable<AnalysisResponse> {
    return this.http.post<AnalysisResponse>(`${API_BASE_PATH}/analyze`, data);
  }

  /** Cosmetic skin parameter scores for one or two face photographs. */
  analyzeSkinParameters(data: UploadData): Observable<SkinParametersResponse> {
    return this.http.post<SkinParametersResponse>(`${API_BASE_PATH}/skin-parameters`, data);
  }

  /** True when the service refused the photographs themselves, so the user must change them. */
  isPhotographRejected(error: unknown): boolean {
    if (!(error instanceof HttpErrorResponse)) return false;
    const code: string | undefined = error.error?.error?.code;
    return code !== undefined && PHOTOGRAPH_ERROR_CODES.has(code);
  }

  /** Turns a failed request into a message that is safe to show to the user. */
  describeError(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      const code: string | undefined = error.error?.error?.code;
      if (code === 'photo_quality_rejected') {
        const advice = describeQualityIssues(error.error?.error?.details?.images, 'reject');
        return advice.length > 0 ? advice.join(' ') : 'A photograph cannot be used. Please retake it.';
      }
      if (code && ERROR_MESSAGES[code]) return ERROR_MESSAGES[code];
      if (error.status === 0 || error.status >= 500) {
        return 'The analysis service is unavailable. Please try again in a moment.';
      }
    }
    return 'The analysis could not be completed. Please try again.';
  }
}
