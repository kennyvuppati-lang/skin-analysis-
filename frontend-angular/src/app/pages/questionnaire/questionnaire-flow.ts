/**
 * Dynamic questionnaire flow.
 *
 * The questionnaire is a list of questions, each with an optional `showIf` rule.
 * A rule reads the answers given so far and the findings from the photograph, so
 * the next question depends on both. This file has no Angular dependency, which
 * keeps the rules testable on their own.
 *
 * DRAFT FOR CLINICAL REVIEW: the question wording and the branching rules were
 * written by engineering for demonstration. A clinician must review and approve
 * them before patients use this questionnaire.
 */

export type QuestionKind = 'text' | 'single' | 'multi';
export type Answers = Record<string, string | string[]>;

export interface QuestionOption {
  value: string;
  label: string;
  hint?: string;
}

/** Suggestions derived from the uploaded photographs by the analysis service. */
export interface ImageFindings {
  colors: string[];
  looks: string[];
  redFlags: string[];
  imageCount: number;
  imagesWithoutLesion: number;
}

export interface FlowContext {
  answers: Answers;
  findings: ImageFindings;
}

export interface Question {
  id: string;
  kind: QuestionKind;
  title: string;
  help?: string;
  placeholder?: string;
  /** Optional questions can be skipped. Every other question needs an answer. */
  optional?: boolean;
  options?: (context: FlowContext) => QuestionOption[];
  /** Pairs of options that cannot be selected together in a multi-choice question. */
  exclusiveGroups?: string[][];
  /** The question is asked only when this returns true. Absent means always. */
  showIf?: (context: FlowContext) => boolean;
  /** Explains to the user why a follow-up question appeared. */
  reason?: (context: FlowContext) => string;
}

export const EMPTY_FINDINGS: ImageFindings = {
  colors: [], looks: [], redFlags: [], imageCount: 0, imagesWithoutLesion: 0,
};

const COLOR_VALUES = ['red', 'pink', 'brown', 'black', 'purple', 'yellow', 'white', 'skin'];
const LOOK_VALUES = [
  'scabby', 'crusty', 'scaly', 'flaky', 'rough', 'smooth', 'shiny', 'patch', 'spots',
  'blistering', 'lump', 'ulcer', 'raised', 'flat', 'round', 'irregular', 'warty', 'crater',
];
const FEEL_OPTIONS: QuestionOption[] = [
  { value: 'painless', label: 'Painless' },
  { value: 'painful', label: 'Painful' },
  { value: 'itchy', label: 'Itchy' },
  { value: 'hot', label: 'Hot' },
  { value: 'weeping', label: 'Weeping' },
  { value: 'swelling', label: 'Swelling' },
  { value: 'comesAndGoes', label: 'Comes and goes' },
];
const YES_NO_NOT_SURE: QuestionOption[] = [
  { value: 'yes', label: 'Yes' },
  { value: 'no', label: 'No' },
  { value: 'notSure', label: 'Not sure' },
];

/** Looks that suggest a broken skin surface, which makes healing and bleeding relevant. */
const BROKEN_SURFACE_LOOKS = ['ulcer', 'crater', 'scabby', 'crusty', 'blistering'];
const DARK_COLORS = ['black', 'purple'];

function capitalize(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function toOptions(values: string[]): QuestionOption[] {
  return values.map((value) => ({ value, label: capitalize(value) }));
}

function selected(answers: Answers, id: string): string[] {
  const value = answers[id];
  return Array.isArray(value) ? value : [];
}

function chosen(answers: Answers, id: string): string {
  const value = answers[id];
  return typeof value === 'string' ? value : '';
}

function includesAny(values: string[], candidates: string[]): boolean {
  return candidates.some((candidate) => values.includes(candidate));
}

function photographSuggestsBleeding(context: FlowContext): boolean {
  return context.findings.redFlags.includes('bleeding');
}

function asksAboutColorChange(context: FlowContext): boolean {
  const colors = selected(context.answers, 'colors');
  return colors.length >= 3 || includesAny(colors, DARK_COLORS);
}

function asksAboutHealing(context: FlowContext): boolean {
  return includesAny(selected(context.answers, 'looks'), BROKEN_SURFACE_LOOKS);
}

function asksAboutBleeding(context: FlowContext): boolean {
  return photographSuggestsBleeding(context)
    || asksAboutHealing(context)
    || selected(context.answers, 'feels').includes('weeping');
}

/** Red flags that no targeted follow-up question has covered for this user. */
function uncoveredRedFlagOptions(context: FlowContext): QuestionOption[] {
  const options: QuestionOption[] = [];
  if (!asksAboutBleeding(context)) options.push({ value: 'bleeding', label: 'Bleeding' });
  if (!asksAboutHealing(context)) {
    options.push({ value: 'notHealing', label: 'Not healing' });
    options.push({ value: 'scabReturning', label: 'Scab keeps returning' });
  }
  if (!asksAboutColorChange(context)) options.push({ value: 'colorChange', label: 'Colour changing' });
  return options;
}

/** True when an answer describes a change that a clinician will want to assess. */
export function hasConcerningAnswer(context: FlowContext): boolean {
  const { answers } = context;
  const bleeding = chosen(answers, 'bleeding');
  return chosen(answers, 'growthSpeed') === 'fast'
    || chosen(answers, 'colorChange') === 'yes'
    || chosen(answers, 'healing') === 'notHealed'
    || bleeding === 'whenKnocked' || bleeding === 'spontaneous'
    || selected(answers, 'otherChanges').length > 0;
}

export const QUESTIONS: Question[] = [
  {
    id: 'description', kind: 'text', optional: true,
    title: 'Can you describe your skin concern?',
    placeholder: 'For example: a rough patch on my forearm that has become itchy',
  },
  {
    id: 'duration', kind: 'single',
    title: 'How long have you had it?',
    options: () => [
      { value: 'Less than 2 weeks', label: 'Less than 2 weeks' },
      { value: '2 to 8 weeks', label: '2 to 8 weeks' },
      { value: '2 to 12 months', label: '2 to 12 months' },
      { value: 'More than 1 year', label: 'More than 1 year' },
      { value: 'Not sure', label: 'Not sure' },
    ],
  },
  {
    id: 'size', kind: 'single',
    title: 'What size is it?',
    options: () => [
      { value: 'small', label: 'Small', hint: 'Peppercorn or smaller, under 5 mm' },
      { value: 'medium', label: 'Medium', hint: 'Pencil eraser, 5 to 15 mm' },
      { value: 'large', label: 'Large', hint: 'Grape or larger, over 15 mm' },
    ],
  },
  {
    id: 'colors', kind: 'multi',
    title: 'Which colours match it?',
    help: 'Select every colour you can see.',
    options: () => toOptions(COLOR_VALUES),
  },
  {
    id: 'colorChange', kind: 'single',
    title: 'Has the colour changed, or have new colours appeared?',
    options: () => YES_NO_NOT_SURE,
    showIf: asksAboutColorChange,
    reason: () => 'Asked because you selected several colours or a very dark colour.',
  },
  {
    id: 'looks', kind: 'multi',
    title: 'What does it look like?',
    help: 'Select everything that applies.',
    options: () => toOptions(LOOK_VALUES),
  },
  {
    id: 'healing', kind: 'single',
    title: 'Does it heal?',
    options: () => [
      { value: 'healsAndReturns', label: 'It heals, then comes back' },
      { value: 'notHealed', label: 'It has not healed for 4 weeks or longer' },
      { value: 'neither', label: 'Neither of these' },
    ],
    showIf: asksAboutHealing,
    reason: () => 'Asked because you described a broken, scabbed, or blistered surface.',
  },
  {
    id: 'feels', kind: 'multi', optional: true,
    title: 'What does it feel like?',
    help: 'Select everything that applies, or skip if you feel nothing.',
    options: () => FEEL_OPTIONS,
    exclusiveGroups: [['painful', 'painless']],
  },
  {
    id: 'bleeding', kind: 'single',
    title: 'Does it bleed?',
    options: () => [
      { value: 'no', label: 'No' },
      { value: 'whenKnocked', label: 'Only when scratched or knocked' },
      { value: 'spontaneous', label: 'Yes, without being touched' },
    ],
    showIf: asksAboutBleeding,
    reason: (context) => (photographSuggestsBleeding(context)
      ? 'Asked because the photograph shows a colour that can indicate bleeding.'
      : 'Asked because of how you described the surface.'),
  },
  {
    id: 'growthSpeed', kind: 'single',
    title: 'How fast is it changing in size?',
    options: () => [
      { value: 'none', label: 'Not growing' },
      { value: 'slow', label: 'Slowly', hint: 'Over weeks or months' },
      { value: 'fast', label: 'Fast', hint: 'Over days or weeks' },
    ],
  },
  {
    id: 'shapeChange', kind: 'single',
    title: 'Has its shape or outline changed as it has grown?',
    options: () => YES_NO_NOT_SURE,
    showIf: (context) => ['slow', 'fast'].includes(chosen(context.answers, 'growthSpeed')),
    reason: () => 'Asked because you said it is growing.',
  },
  {
    id: 'otherChanges', kind: 'multi', optional: true,
    title: 'Have you noticed any of these?',
    help: 'Select everything that applies, or skip if none apply.',
    options: uncoveredRedFlagOptions,
    showIf: (context) => uncoveredRedFlagOptions(context).length > 0,
  },
  {
    id: 'sunExposure', kind: 'single',
    title: 'How much sun has this area of skin had over the years?',
    options: () => [
      { value: 'low', label: 'Little', hint: 'Usually covered' },
      { value: 'moderate', label: 'Moderate' },
      { value: 'high', label: 'A lot', hint: 'Outdoor work, sunbathing, or sunbeds' },
    ],
    showIf: hasConcerningAnswer,
    reason: () => 'Asked because one of your answers describes a change that a clinician will want to assess.',
  },
  {
    id: 'familyHistory', kind: 'single',
    title: 'Has anyone in your family had skin cancer or another skin condition?',
    options: () => YES_NO_NOT_SURE,
  },
  {
    id: 'familyHistoryDetail', kind: 'text', optional: true,
    title: 'Which condition, and which relative?',
    placeholder: 'For example: my mother had a melanoma removed',
    showIf: (context) => chosen(context.answers, 'familyHistory') === 'yes',
    reason: () => 'Asked because you answered yes to family history.',
  },
  {
    id: 'medicalHistory', kind: 'single',
    title: 'Do you have any past or current medical problems?',
    options: () => [{ value: 'yes', label: 'Yes' }, { value: 'no', label: 'No' }],
  },
  {
    id: 'medicalHistoryDetail', kind: 'text', optional: true,
    title: 'Please list them.',
    placeholder: 'For example: type 2 diabetes',
    showIf: (context) => chosen(context.answers, 'medicalHistory') === 'yes',
    reason: () => 'Asked because you answered yes to medical problems.',
  },
];

/** The questions that apply to this user right now, in order. */
export function visibleQuestions(context: FlowContext): Question[] {
  return QUESTIONS.filter((question) => !question.showIf || question.showIf(context));
}

export function nextQuestion(currentId: string | null, context: FlowContext): Question | null {
  const visible = visibleQuestions(context);
  if (currentId === null) return visible[0] ?? null;
  // Search the full list so the flow continues correctly even if the current
  // question has just become hidden by a changed answer.
  const position = QUESTIONS.findIndex((question) => question.id === currentId);
  const later = new Set(QUESTIONS.slice(position + 1).map((question) => question.id));
  return visible.find((question) => later.has(question.id)) ?? null;
}

export function previousQuestion(currentId: string, context: FlowContext): Question | null {
  const position = QUESTIONS.findIndex((question) => question.id === currentId);
  const earlier = new Set(QUESTIONS.slice(0, position).map((question) => question.id));
  const candidates = visibleQuestions(context).filter((question) => earlier.has(question.id));
  return candidates[candidates.length - 1] ?? null;
}

export function isAnswered(question: Question, answers: Answers): boolean {
  const value = answers[question.id];
  if (Array.isArray(value)) return value.length > 0;
  return typeof value === 'string' && value.trim().length > 0;
}

export function canContinue(question: Question, answers: Answers): boolean {
  return question.optional === true || isAnswered(question, answers);
}

/**
 * Removes answers that no longer apply: answers to questions that are now hidden,
 * and selected options that a question no longer offers. Repeats until stable,
 * because removing one answer can hide another question.
 */
export function pruneAnswers(context: FlowContext): Answers {
  let answers: Answers = { ...context.answers };
  for (let pass = 0; pass < QUESTIONS.length; pass += 1) {
    const current: FlowContext = { answers, findings: context.findings };
    const visible = new Map(visibleQuestions(current).map((question) => [question.id, question]));
    const pruned: Answers = {};
    let changed = false;

    for (const [id, value] of Object.entries(answers)) {
      const question = visible.get(id);
      if (!question) { changed = true; continue; }
      if (Array.isArray(value) && question.options) {
        const allowed = new Set(question.options(current).map((option) => option.value));
        const kept = value.filter((item) => allowed.has(item));
        if (kept.length !== value.length) changed = true;
        if (kept.length > 0) pruned[id] = kept;
      } else {
        pruned[id] = value;
      }
    }
    answers = pruned;
    if (!changed) break;
  }
  return answers;
}

/** Toggles one option of a multi-choice question, honouring its exclusive groups. */
export function toggleOption(question: Question, current: string[], value: string): string[] {
  if (current.includes(value)) return current.filter((item) => item !== value);
  const rivals = (question.exclusiveGroups ?? [])
    .filter((group) => group.includes(value))
    .flat()
    .filter((item) => item !== value);
  return [...current.filter((item) => !rivals.includes(item)), value];
}

/** Starting answers: the colours and looks found in the photograph, for the user to correct. */
export function initialAnswers(findings: ImageFindings): Answers {
  const answers: Answers = {};
  const colors = findings.colors.filter((color) => COLOR_VALUES.includes(color));
  const looks = findings.looks.filter((look) => LOOK_VALUES.includes(look));
  if (colors.length > 0) answers['colors'] = colors;
  if (looks.length > 0) answers['looks'] = looks;
  return answers;
}

/** True when the question was pre-filled from the photograph. */
export function isPrefilled(question: Question, findings: ImageFindings): boolean {
  return (question.id === 'colors' && findings.colors.length > 0)
    || (question.id === 'looks' && findings.looks.length > 0);
}

/** Converts free-text detail into the value stored for a yes/no history question. */
function historyValue(answers: Answers, id: string, detailId: string): string {
  const answer = chosen(answers, id);
  if (answer === 'yes') return chosen(answers, detailId).trim() || 'Yes';
  if (answer === 'notSure') return 'Not sure';
  return '';
}

/**
 * Builds the record that the result screen and the report expect. The field names
 * match the earlier single-page questionnaire, so downstream code is unchanged.
 */
export function buildQuestionnaireData(context: FlowContext): Record<string, unknown> {
  const answers = pruneAnswers(context);
  const redFlags = new Set<string>(selected(answers, 'otherChanges'));

  const bleeding = chosen(answers, 'bleeding');
  if (bleeding === 'whenKnocked' || bleeding === 'spontaneous') redFlags.add('bleeding');
  const healing = chosen(answers, 'healing');
  if (healing === 'notHealed') redFlags.add('notHealing');
  if (healing === 'healsAndReturns') redFlags.add('scabReturning');
  if (chosen(answers, 'colorChange') === 'yes') redFlags.add('colorChange');

  const data: Record<string, unknown> = {
    description: chosen(answers, 'description').trim(),
    duration: chosen(answers, 'duration'),
    size: chosen(answers, 'size'),
    colors: selected(answers, 'colors'),
    looks: selected(answers, 'looks'),
    feels: selected(answers, 'feels'),
    growthSpeed: chosen(answers, 'growthSpeed'),
    redFlags: [...redFlags],
    familyHistory: historyValue(answers, 'familyHistory', 'familyHistoryDetail'),
    medicalProblems: historyValue(answers, 'medicalHistory', 'medicalHistoryDetail'),
    shapeChange: chosen(answers, 'shapeChange'),
    sunExposure: chosen(answers, 'sunExposure'),
    extractedSymptoms: [] as string[],
  };
  // Explicit "no" answers let the report rule out conditions that require the symptom.
  if (bleeding === 'no') data['bleeding'] = 'no';
  if (healing === 'neither') data['notHealing'] = 'no';
  return data;
}
