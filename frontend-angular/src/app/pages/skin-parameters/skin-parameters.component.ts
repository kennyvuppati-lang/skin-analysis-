import { Component, OnDestroy } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LayoutComponent } from '../../components/layout/layout.component';
import { ApiService } from '../../services/api.service';
import { describeQualityIssues } from '../../services/photo-quality';
import {
  FrameLayout, MarkerLayer, RegionView, ScoreCard, SkinParametersResponse, buildFaceFrame, buildMarkerLayers,
  buildFrameLayout, buildNotices,
  buildOverallCard, buildRegionViews, buildScoreCards, visibleRegions,
} from './skin-parameters-view';

/** Matches the analysis service limit (ANALYSIS_MAX_IMAGES). */
const MAX_PHOTOGRAPHS = 2;
/** Matches the upload limit used elsewhere in the application. */
const MAX_FILE_BYTES = 5 * 1024 * 1024;
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

interface SelectedPhotograph {
  name: string;
  dataUri: string;
}

/** One analysed photograph with the face regions drawn over it. */
interface RegionOverlay {
  dataUri: string;
  regions: RegionView[];
  /** Red blemishes and dark spots located by the service, each drawn as rings with its own switch. */
  layers: Array<MarkerLayer & { visible: boolean }>;
  /** Key of the region the user selected, or null to show all regions. */
  selectedKey: string | null;
  /** Zoom onto the face. Null until the photograph has loaded and its size is known. */
  layout: FrameLayout | null;
}

/**
 * Cosmetic skin parameter scores from a face photograph.
 *
 * PRIVACY: a face photograph is personal data. It is held in memory only for
 * this screen, where the result shows it with the face regions drawn over it.
 * It is never written to browser storage and is released when the user leaves
 * the screen or starts again.
 */
@Component({
  selector: 'app-skin-parameters',
  standalone: true,
  imports: [RouterLink, LayoutComponent],
  templateUrl: './skin-parameters.component.html',
  styleUrls: ['./skin-parameters.component.css'],
})
export class SkinParametersComponent implements OnDestroy {
  readonly maxPhotographs = MAX_PHOTOGRAPHS;

  photographs: SelectedPhotograph[] = [];
  consentGiven = false;
  analysing = false;
  errorMessage = '';

  overallCard: ScoreCard | null = null;
  scoreCards: ScoreCard[] = [];
  notices: string[] = [];
  regionOverlays: RegionOverlay[] = [];
  disclaimer = '';
  hasResult = false;

  constructor(private apiService: ApiService) {}

  ngOnDestroy(): void {
    // Release the photographs as soon as the user leaves the screen.
    this.photographs = [];
    this.regionOverlays = [];
  }

  get canAddMore(): boolean {
    return this.photographs.length < MAX_PHOTOGRAPHS;
  }

  get canAnalyse(): boolean {
    return this.photographs.length > 0 && this.consentGiven && !this.analysing;
  }

  onFilesSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const files = Array.from(input.files ?? []);
    // Reset the control so that selecting the same file again fires a change event.
    input.value = '';
    this.errorMessage = '';

    const freeSlots = MAX_PHOTOGRAPHS - this.photographs.length;
    if (files.length > freeSlots) {
      this.errorMessage = `Please upload at most ${MAX_PHOTOGRAPHS} photographs.`;
    }

    for (const file of files.slice(0, freeSlots)) {
      if (!ACCEPTED_TYPES.includes(file.type)) {
        this.errorMessage = 'Please use a JPEG, PNG, or WebP photograph.';
        continue;
      }
      if (file.size > MAX_FILE_BYTES) {
        this.errorMessage = 'A photograph is too large. Please use an image under 5 MB.';
        continue;
      }
      const reader = new FileReader();
      reader.onload = () => {
        // Checked again because the files are read asynchronously.
        if (typeof reader.result === 'string' && this.photographs.length < MAX_PHOTOGRAPHS) {
          this.photographs.push({ name: file.name, dataUri: reader.result });
        }
      };
      reader.onerror = () => {
        this.errorMessage = 'A photograph could not be read. Please try again.';
      };
      reader.readAsDataURL(file);
    }
  }

  removePhotograph(index: number): void {
    this.photographs.splice(index, 1);
    this.errorMessage = '';
  }

  setConsent(event: Event): void {
    this.consentGiven = (event.target as HTMLInputElement).checked;
  }

  analyse(): void {
    if (!this.canAnalyse) return;

    this.analysing = true;
    this.errorMessage = '';
    const images = this.photographs.map((photograph) => photograph.dataUri);

    this.apiService.analyzeSkinParameters({ images }).subscribe({
      next: (response) => {
        this.analysing = false;
        this.showResult(response);
      },
      error: (error) => {
        this.analysing = false;
        this.errorMessage = this.apiService.describeError(error);
      },
    });
  }

  /** Clears the photographs and the result so that the user can try another photograph. */
  startAgain(): void {
    this.photographs = [];
    this.consentGiven = false;
    this.hasResult = false;
    this.overallCard = null;
    this.scoreCards = [];
    this.notices = [];
    this.regionOverlays = [];
    this.disclaimer = '';
    this.errorMessage = '';
  }

  /** Selects a region of one photograph; selecting it again, or passing null, shows all regions. */
  selectRegion(overlay: RegionOverlay, key: string | null): void {
    overlay.selectedKey = overlay.selectedKey === key ? null : key;
  }

  regionsToList(overlay: RegionOverlay): RegionView[] {
    return visibleRegions(overlay.regions, overlay.selectedKey);
  }

  /** Zooms onto the face once the browser knows the size of the photograph. */
  onPhotographLoaded(overlay: RegionOverlay, event: Event): void {
    const image = event.target as HTMLImageElement;
    overlay.layout = buildFrameLayout(buildFaceFrame(overlay.regions), image.naturalWidth, image.naturalHeight);
  }

  private showResult(response: SkinParametersResponse): void {
    this.overallCard = buildOverallCard(response);
    this.scoreCards = buildScoreCards(response);
    this.notices = [...buildNotices(response), ...describeQualityIssues(response.photo_quality, 'warning')];
    this.disclaimer = response.disclaimer ?? '';
    this.regionOverlays = this.buildRegionOverlays(response);
    this.hasResult = true;
    // The overlays hold the only copies that are still needed.
    this.photographs = [];
  }

  /** Pairs every photograph in which face regions or blemishes were found with those findings. */
  private buildRegionOverlays(response: SkinParametersResponse): RegionOverlay[] {
    const images = Array.isArray(response.images) ? response.images : [];
    const overlays: RegionOverlay[] = [];
    // The service returns one result per photograph, in the order in which they were sent.
    this.photographs.forEach((photograph, index) => {
      const regions = buildRegionViews(images[index]?.regions);
      const layers = buildMarkerLayers(images[index]).map(
        (layer) => ({ ...layer, visible: layer.markers.length > 0 }));
      // A skin close-up has no face regions, but its findings are still marked on it.
      if (regions.length > 0 || layers.some((layer) => layer.markers.length > 0)) {
        overlays.push({
          dataUri: photograph.dataUri, regions, selectedKey: null, layout: null,
          layers,
        });
      }
    });
    return overlays;
  }
}
