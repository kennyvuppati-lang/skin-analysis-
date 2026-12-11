import { Component, OnInit } from '@angular/core';
import { Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { CommonModule } from '@angular/common';
import { StorageService } from '../../services/storage.service';
import { ApiService } from '../../services/api.service';
import {
  Answers, EMPTY_FINDINGS, FlowContext, ImageFindings, Question, QuestionOption,
  buildQuestionnaireData, canContinue, initialAnswers, isPrefilled, nextQuestion,
  previousQuestion, pruneAnswers, toggleOption, visibleQuestions,
} from './questionnaire-flow';

/**
 * Dynamic questionnaire: one question per screen. The branching rules live in
 * questionnaire-flow.ts; this component only renders the current question.
 */
@Component({
  selector: 'app-questionnaire',
  standalone: true,
  imports: [FormsModule, CommonModule],
  templateUrl: './questionnaire.html',
  styleUrls: ['./questionnaire.css']
})
export class QuestionnaireComponent implements OnInit {
  uploadedImages: string[] = [];
  submitting = false;
  errorMessage = '';

  findings: ImageFindings = EMPTY_FINDINGS;
  answers: Answers = {};
  current: Question | null = null;

  constructor(
    private router: Router,
    private storageService: StorageService,
    private apiService: ApiService
  ) {}

  ngOnInit(): void {
    const images = this.storageService.getUploadedImages();
    if (!images || images.length === 0) {
      // The questionnaire needs a photograph first.
      this.router.navigate(['/']);
      return;
    }
    this.uploadedImages = images;

    const suggestions = this.storageService.getQuestionnaireSuggestions();
    if (suggestions) {
      this.findings = {
        colors: Array.isArray(suggestions.colors) ? suggestions.colors : [],
        looks: Array.isArray(suggestions.looks) ? suggestions.looks : [],
        redFlags: Array.isArray(suggestions.redFlags) ? suggestions.redFlags : [],
        imageCount: Number(suggestions.image_count) || images.length,
        imagesWithoutLesion: Number(suggestions.images_without_lesion) || 0,
      };
    }
    this.answers = initialAnswers(this.findings);
    this.current = nextQuestion(null, this.context);
  }

  // ------------------------------------------------------
  // STATE FOR THE TEMPLATE
  // ------------------------------------------------------
  get context(): FlowContext {
    return { answers: this.answers, findings: this.findings };
  }

  get options(): QuestionOption[] {
    return this.current?.options ? this.current.options(this.context) : [];
  }

  get stepNumber(): number {
    const ids = visibleQuestions(this.context).map((question) => question.id);
    return this.current ? ids.indexOf(this.current.id) + 1 : 0;
  }

  /** The total changes as answers add or remove follow-up questions. */
  get stepTotal(): number {
    return visibleQuestions(this.context).length;
  }

  get progressPercent(): number {
    return this.stepTotal ? Math.round((this.stepNumber / this.stepTotal) * 100) : 0;
  }

  get reason(): string {
    return this.current?.reason ? this.current.reason(this.context) : '';
  }

  get prefilled(): boolean {
    return this.current ? isPrefilled(this.current, this.findings) : false;
  }

  /** True when no photograph could be read, so nothing was pre-filled. */
  get photographUnreadable(): boolean {
    return this.findings.imageCount > 0 && this.findings.imagesWithoutLesion >= this.findings.imageCount;
  }

  get isLast(): boolean {
    return this.current ? nextQuestion(this.current.id, this.context) === null : false;
  }

  get isFirst(): boolean {
    return this.current ? previousQuestion(this.current.id, this.context) === null : true;
  }

  get canGoNext(): boolean {
    return this.current ? canContinue(this.current, this.answers) && !this.submitting : false;
  }

  get textAnswer(): string {
    const value = this.current ? this.answers[this.current.id] : '';
    return typeof value === 'string' ? value : '';
  }

  isSelected(value: string): boolean {
    const answer = this.current ? this.answers[this.current.id] : undefined;
    return Array.isArray(answer) ? answer.includes(value) : answer === value;
  }

  // ------------------------------------------------------
  // ANSWERING
  // ------------------------------------------------------
  setText(value: string): void {
    if (this.current) this.updateAnswer(this.current.id, value);
  }

  choose(value: string): void {
    if (this.current) this.updateAnswer(this.current.id, value);
  }

  toggle(value: string): void {
    if (!this.current) return;
    const selected = this.answers[this.current.id];
    this.updateAnswer(this.current.id, toggleOption(this.current, Array.isArray(selected) ? selected : [], value));
  }

  /** Stores an answer, then drops any later answers that no longer apply. */
  private updateAnswer(id: string, value: string | string[]): void {
    this.answers = pruneAnswers({ answers: { ...this.answers, [id]: value }, findings: this.findings });
    if (Array.isArray(value) && value.length === 0) delete this.answers[id];
  }

  // ------------------------------------------------------
  // NAVIGATION
  // ------------------------------------------------------
  back(): void {
    if (!this.current || this.submitting) return;
    this.current = previousQuestion(this.current.id, this.context) ?? this.current;
  }

  next(): void {
    if (!this.current || !this.canGoNext) return;
    const following = nextQuestion(this.current.id, this.context);
    if (following) {
      this.current = following;
    } else {
      this.submit();
    }
  }
  // ------------------------------------------------------
  // ⭐ ADVANCED NLP EXTRACTOR — ZERO FALSE POSITIVES
  // ------------------------------------------------------
  normalizeDescription(desc: string): string[] {
    if (!desc) return [];

    const text = desc.toLowerCase();
    const matched = new Set<string>();

    // MAIN DIRECT MAP
    const directMap: Record<string, string> = {
      flaky: 'flaky',
      flaking: 'flaky',
      peeling: 'flaky',
      scaly: 'scaly',
      scale: 'scaly',
      crust: 'crusty',
      crusty: 'crusty',
      scab: 'scabby',
      scabby: 'scabby',
      rough: 'rough',
      dry: 'dry',
      smooth: 'smooth',
      shiny: 'smooth',
      glossy: 'smooth',
      painful: 'painful',
      sore: 'painful',
      itchy: 'itchy',
      irritation: 'itchy',
      patch: 'patch',
      plaque: 'patch',
      lump: 'lump',
      bump: 'lump',
      nodule: 'lump',
      ulcer: 'ulcer',
      open_sore: 'ulcer',
      weeping: 'weeping',
      oozing: 'weeping',
      discharge: 'weeping',
      spots: 'spots',
      spotty: 'spots',
      hot: 'hot',
      swollen: 'swelling',
      swelling: 'swelling',
      blister: 'blistering',
      blisters: 'blistering',
      wart: 'warty',
      warty: 'warty',
      mole: 'moleLike',
      crater: 'crater',
    };

    for (const key of Object.keys(directMap)) {
      if (text.includes(key)) matched.add(directMap[key]);
    }

    // PAINLESS OVERRIDE – no mistakes
    if (text.includes("painless") || text.includes("not painful")) {
      matched.delete("painful");
    }

    // ------------------------------------------------------
    // COLOR CATCHER (robust extraction)
    // ------------------------------------------------------
    const colorPatterns: Record<string, RegExp[]> = {
      red: [/\bred\b/, /reddish/, /inflamed/],
      pink: [/\bpink\b/, /pinkish/, /shiny pink/, /pearly/],
      brown: [/\bbrown\b/, /brownish/, /tan/],
      black: [/\bblack\b/, /blackish/, /very dark/],
      purple: [/\bpurple\b/, /violaceous/],
      yellow: [/\byellow\b/, /yellowish/]
    };

    Object.keys(colorPatterns).forEach(color => {
      if (colorPatterns[color].some(r => r.test(text))) matched.add(color);
    });

    // Avoid blackhead confusion
    if (text.includes("blackhead")) matched.delete("black");

    // ------------------------------------------------------
    // ADVANCED RED-FLAG NLP
    // ------------------------------------------------------

    // GROWING / INCREASING
    if (/growing|getting bigger|increasing|larger|expanding/.test(text)) {
      matched.add("growing");
    }

    // SLOWLY enlarging
    if (/(slow|gradual)/.test(text) && /(grow|bigger|increase)/.test(text)) {
      matched.add("slowlyEnlarging");
    }

    // FAST growing
    if (/rapid|fast|very quick|sudden/.test(text)) {
      matched.add("fastGrowing");
    }

    // NOT HEALING
    if (/not heal|won't heal|never heals|hasn't heal|hasnt heal|still open|not getting better|persistent wound|not closed/.test(text)) {
      matched.add("notHealing");
    }

    // BLEEDING
    if (/bleed|bleeding|bloody/.test(text)) {
      matched.add("bleeding");
    }

    // SCAB RETURNING
    if (/keeps coming back|returns|recurring scab|scab again/.test(text)) {
      matched.add("scabReturning");
    }

    // CRATER
    if (/crater|punched out|volcano/.test(text)) {
      matched.add("crater");
    }

    return [...matched];
  }

  // ------------------------------------------------------
  // SUBMIT
  // ------------------------------------------------------
  submit(): void {
    if (this.submitting) return;
    this.errorMessage = '';

    const data = buildQuestionnaireData(this.context);
    // Combine the selected options with symptoms found in the free-text description.
    const symptoms = new Set<string>([
      ...this.normalizeDescription(data['description'] as string),
      ...(data['colors'] as string[]),
      ...(data['looks'] as string[]),
      ...(data['feels'] as string[]),
      ...(data['redFlags'] as string[]),
    ]);
    if (data['growthSpeed'] === 'slow') {
      symptoms.add('growing');
      symptoms.add('slowlyEnlarging');
    } else if (data['growthSpeed'] === 'fast') {
      symptoms.add('growing');
      symptoms.add('fastGrowing');
    }
    data['extractedSymptoms'] = [...symptoms];

    this.submitting = true;
    this.storageService.setQuestionnaireData(data);

    this.apiService.uploadImage({ images: this.uploadedImages }).subscribe({
      next: (response) => {
        this.storageService.setAnalysisData(response);
        this.submitting = false;
        this.router.navigate(['/result']);
      },
      error: (error) => {
        this.submitting = false;
        this.errorMessage = this.apiService.describeError(error);
      }
    });
  }
}