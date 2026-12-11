import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { trigger, transition, style, animate } from '@angular/animations';

interface Metadata {
  color: {
    description: string;
    dominant_color: string;
    uniformity: number;
    colors_present: Record<string, boolean>;
  };
  shape: {
    description: string;
    is_irregular: boolean;
    asymmetry_score: number;
  };
  texture: {
    description: string;
    has_bleeding: boolean;
    has_scaling: boolean;
  };
  border: {
    description: string;
    is_irregular: boolean;
    is_notched: boolean;
  };
  summary: {
    risk_level: string;
    concerning_features: string[];
    feature_count: number;
    narrative?: string;
    keywords?: Array<{text: string; severity: string}>;
  };
}

@Component({
  selector: 'app-lesion-analysis',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './lesion-analysis.component.html',
  styleUrls: ['./lesion-analysis.component.css'],
  animations: [
    trigger('fadeInUp', [
      transition(':enter', [
        style({ opacity: 0, transform: 'translateY(20px)' }),
        animate('500ms', style({ opacity: 1, transform: 'translateY(0)' }))
      ])
    ])
  ]
})
export class LesionAnalysisComponent {
  @Input() result: string = '';
  @Input() confidence: number = 0;
  @Input() metadata?: Metadata;

  getRiskColor(level: string): string {
    switch (level) {
      case 'high': return 'text-red-700 bg-red-100 border-red-300';
      case 'moderate': return 'text-amber-700 bg-amber-100 border-amber-300';
      case 'low': return 'text-green-700 bg-green-100 border-green-300';
      default: return 'text-gray-600 bg-gray-50 border-gray-200';
    }
  }

  getRiskLabel(level: string): string {
    switch (level) {
      case 'high': return 'High Risk';
      case 'moderate': return 'Moderate Risk';
      case 'low': return 'Low Risk';
      // No lesion was found in any photograph. This must never be shown as low risk.
      case 'undetermined': return 'Undetermined: please retake the photograph';
      default: return 'Unknown';
    }
  }

  getColorEntries(): [string, boolean][] {
    if (!this.metadata?.color.colors_present) return [];
    return Object.entries(this.metadata.color.colors_present).filter(([_, present]) => present);
  }

  formatColorName(color: string): string {
    return color.replace('_', '-');
  }

  highlightNarrative(text: string): string {
    if (!this.metadata?.summary.keywords || this.metadata.summary.keywords.length === 0) {
      return text;
    }
    
    let result = text;
    const sortedKeywords = [...this.metadata.summary.keywords].sort((a, b) => b.text.length - a.text.length);
    
    sortedKeywords.forEach(keyword => {
      const regex = new RegExp(`\\b${keyword.text}\\b`, 'gi');
      const colorClass = keyword.severity === 'high' 
        ? 'bg-orange-100 text-orange-800 font-semibold px-1 rounded'
        : 'bg-yellow-100 text-yellow-800 font-semibold px-1 rounded';
      result = result.replace(regex, `<span class="${colorClass}">$&</span>`);
    });
    
    return result;
  }
}
