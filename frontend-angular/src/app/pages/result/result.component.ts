import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { trigger, transition, style, animate, stagger, query } from '@angular/animations';
import { LayoutComponent } from '../../components/layout/layout.component';
import { LesionAnalysisComponent } from '../../components/lesion-analysis/lesion-analysis.component';
import { StorageService } from '../../services/storage.service';
import { QuestionnaireAnalysisService, QuestionnaireReport } from '../../services/questionnaire-analysis.service';

@Component({
  selector: 'app-result',
  standalone: true,
  imports: [CommonModule, RouterLink, LayoutComponent, LesionAnalysisComponent],
  templateUrl: './result.component.html',
  styleUrls: ['./result.component.css'],
  animations: [
    trigger('staggerFadeIn', [
      transition(':enter', [
        query('.animate-item', [
          style({ opacity: 0, transform: 'translateY(-10px)' }),
          stagger(150, [
            animate('500ms ease-out', style({ opacity: 1, transform: 'translateY(0)' }))
          ])
        ], { optional: true })
      ])
    ])
  ]
})
export class ResultComponent implements OnInit {
  analysisResult: any = null;
  uploadedImages: string[] = [];
  imageCount: number = 0;
  questionnaireData: any = null;
  questionnaireReport: QuestionnaireReport | null = null;
  questionnaireReportJSON: string = '';
  imageAnalysisJSON: string = '';

  constructor(
    private storageService: StorageService,
    private questionnaireAnalysisService: QuestionnaireAnalysisService
  ) {}

  ngOnInit(): void {
    const data = this.storageService.getAnalysisData();
    
    // Handle the combined result
    if (data) {
      this.analysisResult = data;
      this.imageCount = data.image_count || 1;
      
      // Generate image analysis JSON in the specified format
      const imageAnalysisReport = {
        emailId: data.emailId || '',
        caseId: data.caseId || '',
        uploadedImageMetadata: data.uploadedImageMetadata || []
      };
      this.imageAnalysisJSON = JSON.stringify(imageAnalysisReport, null, 2);
    }
    
    const images = this.storageService.getUploadedImages();
    this.uploadedImages = images.length > 0 ? images : [this.storageService.getUploadedImage()];
    
    // Get questionnaire data and generate report
    this.questionnaireData = this.storageService.getQuestionnaireData();
    if (this.questionnaireData) {
      this.questionnaireReport = this.questionnaireAnalysisService.analyzeQuestionnaire(this.questionnaireData);
      this.questionnaireReportJSON = JSON.stringify(this.questionnaireReport, null, 2);
    }
  }

  copyJSON(): void {
    if (this.questionnaireReportJSON) {
      navigator.clipboard.writeText(this.questionnaireReportJSON).then(() => {
        alert('Questionnaire JSON copied to clipboard!');
      });
    }
  }

  copyImageAnalysisJSON(): void {
    if (this.imageAnalysisJSON) {
      navigator.clipboard.writeText(this.imageAnalysisJSON).then(() => {
        alert('Image Analysis JSON copied to clipboard!');
      });
    }
  }
}
