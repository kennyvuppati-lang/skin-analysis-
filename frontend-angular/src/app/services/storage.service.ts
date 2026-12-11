import { Injectable } from '@angular/core';

@Injectable({
  providedIn: 'root'
})
export class StorageService {
  
  setAnalysisData(data: any): void {
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('lesion_analysis', JSON.stringify(data));
    }
  }

  getAnalysisData(): any {
    if (typeof window !== 'undefined') {
      const stored = sessionStorage.getItem('lesion_analysis');
      return stored ? JSON.parse(stored) : null;
    }
    return null;
  }

  setUploadedImage(image: string): void {
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('uploaded_image', image);
    }
  }

  setUploadedImages(images: string[]): void {
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('uploaded_images', JSON.stringify(images));
    }
  }

  getUploadedImage(): string {
    if (typeof window !== 'undefined') {
      return sessionStorage.getItem('uploaded_image') || '';
    }
    return '';
  }

  getUploadedImages(): string[] {
    if (typeof window !== 'undefined') {
      const stored = sessionStorage.getItem('uploaded_images');
      return stored ? JSON.parse(stored) : [];
    }
    return [];
  }

  clearAll(): void {
    if (typeof window !== 'undefined') {
      sessionStorage.removeItem('lesion_analysis');
      sessionStorage.removeItem('uploaded_image');
      sessionStorage.removeItem('uploaded_images');
      sessionStorage.removeItem('questionnaire_data');
    }
  }

  setQuestionnaireData(data: any): void {
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('questionnaire_data', JSON.stringify(data));
    }
  }

  getQuestionnaireData(): any {
    if (typeof window !== 'undefined') {
      const stored = sessionStorage.getItem('questionnaire_data');
      return stored ? JSON.parse(stored) : null;
    }
    return null;
  }

  setQuestionnaireSuggestions(suggestions: any): void {
    if (typeof window !== 'undefined') {
      sessionStorage.setItem('questionnaire_suggestions', JSON.stringify(suggestions));
    }
  }

  getQuestionnaireSuggestions(): any {
    if (typeof window !== 'undefined') {
      const stored = sessionStorage.getItem('questionnaire_suggestions');
      return stored ? JSON.parse(stored) : null;
    }
    return null;
  }
}
