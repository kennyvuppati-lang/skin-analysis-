import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { ModalComponent } from '../modal/modal.component';
import { ApiService } from '../../services/api.service';
import { StorageService } from '../../services/storage.service';

@Component({
  selector: 'app-upload-modal',
  standalone: true,
  imports: [CommonModule, ModalComponent],
  templateUrl: './upload-modal.component.html',
  styleUrls: ['./upload-modal.component.css']
})
export class UploadModalComponent {
  @Input() show = false;
  @Output() showChange = new EventEmitter<boolean>();

  images: Array<{ data: string; file: File }> = [];
  fileSizeTooBig = false;
  dragActive = false;
  saving = false;
  // Shown when the service refuses the photographs (for example a blurred photograph).
  uploadError = '';
  // Matches the analysis service limit (ANALYSIS_MAX_IMAGES).
  maxImages = 2;

  constructor(
    private apiService: ApiService,
    private storageService: StorageService,
    private router: Router
  ) {}

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (input.files) {
      this.processFiles(Array.from(input.files));
    }
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    event.stopPropagation();
    this.dragActive = true;
  }

  onDragLeave(event: DragEvent): void {
    event.preventDefault();
    event.stopPropagation();
    this.dragActive = false;
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    event.stopPropagation();
    this.dragActive = false;
    
    if (event.dataTransfer?.files) {
      this.processFiles(Array.from(event.dataTransfer.files));
    }
  }

  private processFiles(files: File[]): void {
    this.fileSizeTooBig = false;
    
    // Check if adding these files would exceed the limit
    const remainingSlots = this.maxImages - this.images.length;
    const filesToProcess = files.slice(0, remainingSlots);
    
    if (files.length > remainingSlots) {
      alert(`You can only upload ${this.maxImages} images. Only the first ${remainingSlots} will be added.`);
    }
    
    filesToProcess.forEach(file => {
      if (file.size / 1024 / 1024 > 5) {
        this.fileSizeTooBig = true;
        return;
      }

      const reader = new FileReader();
      reader.onload = (e) => {
        const imageData = e.target?.result as string;
        this.images.push({ data: imageData, file });
      };
      reader.readAsDataURL(file);
    });
  }

  removeImage(index: number): void {
    this.images.splice(index, 1);
    this.fileSizeTooBig = false;
    this.uploadError = '';
  }

  onSubmit(): void {
    if (this.images.length === 0 || this.saving) {
      return;
    }

    this.saving = true;
    this.uploadError = '';
    
    // Send all images in a single request
    const imageDataArray = this.images.map(img => img.data);
    
    // Store images first
    this.storageService.setUploadedImages(imageDataArray);
    
    // Analyze images for questionnaire suggestions
    this.apiService.analyzeForQuestionnaire({ images: imageDataArray }).subscribe({
      next: (suggestions) => {
        // Store suggestions for questionnaire to use
        this.storageService.setQuestionnaireSuggestions(suggestions);
        this.saving = false;
        this.closeModal();
        this.router.navigate(['/questionnaire']);
      },
      error: (error) => {
        this.saving = false;
        if (this.apiService.isPhotographRejected(error)) {
          // The photographs themselves are unusable: stay here so the user can replace them.
          this.uploadError = this.apiService.describeError(error);
          return;
        }
        // The service is unavailable: continue, and the questionnaire works without suggestions.
        this.closeModal();
        this.router.navigate(['/questionnaire']);
      }
    });
  }

  closeModal(): void {
    this.show = false;
    this.showChange.emit(false);
  }

  get saveDisabled(): boolean {
    return this.images.length === 0 || this.saving;
  }

  get canAddMore(): boolean {
    return this.images.length < this.maxImages;
  }
}
