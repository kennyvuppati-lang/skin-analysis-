import { Injectable } from '@angular/core';
import { DISEASE_DATABASE, DiseaseRecord } from '../data/diseases';

export interface QuestionnaireReport {
  caseId: string;
  riskAssessment: {
    overallRiskPercentage: number;
    riskLevel: string;
  };
  differentialDiagnosis: Array<{
    rank: number;
    condition: string;
    modelMatchPercentage: number;
    severity: string;
  }>;
  description: {
    description: string;
    duration: string;
    colour: string;
    size: string;
    look: string;
    feel: string;
    warnings: string;
    sizeChanging: string;
  };
  medicalHistory: {
    pastMedicalConditions: string | boolean;
    familySkinConditions: string | boolean;
  };
}

@Injectable({
  providedIn: 'root'
})
export class QuestionnaireAnalysisService {

  analyzeQuestionnaire(data: any): QuestionnaireReport {
    const top3 = this.calculateDiseaseMatches(data);
    const riskPercent = this.calculateRiskPercentage(top3);
    const riskLevel = this.getRiskLevel(riskPercent);

    return this.generateReport(data, top3, riskPercent, riskLevel);
  }

  private calculateDiseaseMatches(data: any) {
    const positives = this.combineUserPositives(data);
    const negatives = this.combineExplicitNegatives(data);
    
    const RED_FLAGS = new Set([
      'bleeding', 'ulcer', 'crater', 'notHealing',
      'slowlyEnlarging', 'fastGrowing', 'scabReturning', 'colorChange'
    ]);

    const getCore = (d: DiseaseRecord) => (d.coreSymptoms || []);

    // Filter out diseases contradicted by explicit negatives
    const candidates: DiseaseRecord[] = DISEASE_DATABASE.filter(d => {
      const core = getCore(d);
      for (const neg of negatives) {
        if (core.includes(neg)) return false;
      }
      return true;
    });

    // Compute raw scores
    const diseaseScores = new Map<DiseaseRecord, { raw: number; matchedCount: number }>();
    
    for (const d of candidates) {
      let raw = 0;
      let matchedCount = 0;
      const core = new Set(getCore(d));
      
      for (const s of d.symptoms) {
        const isCore = core.has(s);
        const points = isCore ? 2 : 1;
        
        if (positives.has(s)) {
          raw += points;
          matchedCount++;
        } else if (negatives.has(s)) {
          raw -= 1;
        }
      }
      
      diseaseScores.set(d, { raw, matchedCount });
    }

    // Pick top 3 diseases
    const sorted = Array.from(diseaseScores.entries()).sort((a, b) => b[1].raw - a[1].raw);
    const topEntries = sorted.slice(0, 3);
    
    while (topEntries.length < 3) {
      topEntries.push([{
        name: 'No clear match',
        symptoms: [],
        coreSymptoms: [],
        risk: 'low'
      } as DiseaseRecord, { raw: 0, matchedCount: 0 }]);
    }

    // Normalize scores to confidence percentages
    const rawScores = topEntries.map(([d, s]) => s.raw);
    const maxRaw = Math.max(...rawScores);
    const minRaw = Math.min(...rawScores);
    
    const top3: Array<{
      disease: DiseaseRecord;
      score: number;
      prob: number;
      riskValue: number;
    }> = [];
    
    for (let i = 0; i < topEntries.length; i++) {
      const [d, scores] = topEntries[i];
      const rv = d.risk === 'high' ? 90 : (d.risk === 'medium' ? 50 : 20);
      
      let confidence = 0;
      
      if (maxRaw === minRaw) {
        confidence = 50;
      } else {
        const range = maxRaw - minRaw;
        const position = (scores.raw - minRaw) / range;
        confidence = 20 + (position * 60);
      }
      
      // Apply penalties and boosts
      if (scores.matchedCount < 2) {
        confidence = confidence * 0.5;
      } else if (scores.matchedCount < 3) {
        confidence = confidence * 0.7;
      }
      
      if (d.risk === 'high') {
        const userRedFlags = [...positives].filter(s => RED_FLAGS.has(s));
        const diseaseRedFlags = d.symptoms.filter(s => RED_FLAGS.has(s));
        const matchedRedFlags = userRedFlags.filter(f => diseaseRedFlags.includes(f));
        
        if (matchedRedFlags.length > 0) {
          confidence = Math.min(80, confidence + (matchedRedFlags.length * 3));
        }
      }
      
      confidence = Math.min(80, Math.max(5, Math.round(confidence)));
      
      top3.push({
        disease: d,
        score: scores.raw,
        prob: confidence,
        riskValue: rv
      });
    }

    return top3;
  }

  private calculateRiskPercentage(top3: any[]): number {
    const topMatch = top3[0];
    const baseRisk = topMatch.riskValue;
    const confidenceWeight = topMatch.prob / 100;
    const rawRisk = baseRisk * confidenceWeight;
    return Math.min(95, Math.round(rawRisk));
  }

  private getRiskLevel(riskPercent: number): string {
    if (riskPercent >= 71) return 'HIGH';
    if (riskPercent >= 41) return 'MEDIUM';
    return 'LOW';
  }

  private combineUserPositives(data: any): Set<string> {
    const s = new Set<string>();
    
    data.colors?.forEach((c: string) => s.add(c));
    data.looks?.forEach((l: string) => s.add(l));
    data.feels?.forEach((f: string) => s.add(f));
    data.extractedSymptoms?.forEach((e: string) => s.add(e));
    data.redFlags?.forEach((r: string) => s.add(r));
    
    if (data.growthSpeed === 'slow') {
      s.add('growing');
      s.add('slowlyEnlarging');
    } else if (data.growthSpeed === 'fast') {
      s.add('growing');
      s.add('fastGrowing');
    }
    
    return s;
  }

  private combineExplicitNegatives(data: any): Set<string> {
    const neg = new Set<string>();
    
    if (data.growing === 'no') neg.add('growing');
    if (data.bleeding === 'no') neg.add('bleeding');
    if (data.notHealing === 'no') neg.add('notHealing');
    
    return neg;
  }

  private formatSymptomName(text: string): string {
    if (!text) return text;
    return text
      .replace(/([A-Z])/g, ' $1')
      .trim()
      .split(' ')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
      .join(' ');
  }

  private capitalizeArray(arr: string[]): string {
    if (!arr || arr.length === 0) return '';
    return arr
      .map(item => this.formatSymptomName(item))
      .join(', ');
  }

  private generateReport(data: any, top3: any[], riskPercent: number, riskLevel: string): QuestionnaireReport {
    let sizeChanging = 'No';
    if (data.growthSpeed === 'slow') {
      sizeChanging = 'Slowly Changing';
    } else if (data.growthSpeed === 'fast') {
      sizeChanging = 'Rapidly Changing';
    }

    const warningsArray: string[] = [];
    if (data.redFlags && data.redFlags.length > 0) {
      data.redFlags.forEach((flag: string) => {
        warningsArray.push(this.formatSymptomName(flag));
      });
    }

    const sizeValue = data.size 
      ? data.size.charAt(0).toUpperCase() + data.size.slice(1).toLowerCase()
      : '';

    return {
      caseId: '',
      riskAssessment: {
        overallRiskPercentage: riskPercent,
        riskLevel: riskLevel
      },
      differentialDiagnosis: top3.map((t, index) => ({
        rank: index + 1,
        condition: t.disease.name,
        modelMatchPercentage: t.prob,
        severity: (t.disease.risk || 'low').toUpperCase()
      })),
      description: {
        description: data.description || '',
        duration: data.duration || '',
        colour: this.capitalizeArray(data.colors || []),
        size: sizeValue,
        look: this.capitalizeArray(data.looks || []),
        feel: this.capitalizeArray(data.feels || []),
        warnings: warningsArray.join(', '),
        sizeChanging: sizeChanging
      },
      medicalHistory: {
        pastMedicalConditions: data.medicalProblems || false,
        familySkinConditions: data.familyHistory || false
      }
    };
  }
}
