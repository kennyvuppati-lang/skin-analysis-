// Run with:  node --test src/app/pages/questionnaire/questionnaire-flow.test.ts
// Requires Node.js 22.18 or later, which runs TypeScript files directly.
// The Angular build ignores this file because nothing imports it.

import test from 'node:test';
import assert from 'node:assert/strict';
import {
  EMPTY_FINDINGS, QUESTIONS, buildQuestionnaireData, canContinue, hasConcerningAnswer, initialAnswers,
  isPrefilled, nextQuestion, previousQuestion, pruneAnswers, toggleOption, visibleQuestions,
} from './questionnaire-flow.ts';
import type { Answers, ImageFindings } from './questionnaire-flow.ts';

function findings(overrides: Partial<ImageFindings> = {}): ImageFindings {
  return { ...EMPTY_FINDINGS, imageCount: 1, ...overrides };
}

function visibleIds(answers: Answers, imageFindings: ImageFindings = findings()): string[] {
  return visibleQuestions({ answers, findings: imageFindings }).map((question) => question.id);
}

function question(id: string) {
  const found = QUESTIONS.find((candidate) => candidate.id === id);
  assert.ok(found, `question ${id} exists`);
  return found;
}

/** Walks the flow from the start, answering from `script`, and returns the ids visited. */
function walk(script: Answers, imageFindings: ImageFindings = findings()): string[] {
  const answers: Answers = { ...initialAnswers(imageFindings) };
  const visited: string[] = [];
  let current = nextQuestion(null, { answers, findings: imageFindings });
  while (current) {
    visited.push(current.id);
    if (script[current.id] !== undefined) answers[current.id] = script[current.id];
    current = nextQuestion(current.id, { answers, findings: imageFindings });
  }
  return visited;
}

test('question ids are unique', () => {
  const ids = QUESTIONS.map((candidate) => candidate.id);
  assert.equal(new Set(ids).size, ids.length);
});

test('with no answers only the unconditional questions are visible', () => {
  assert.deepEqual(visibleIds({}), [
    'description', 'duration', 'size', 'colors', 'looks', 'feels', 'growthSpeed',
    'otherChanges', 'familyHistory', 'medicalHistory',
  ]);
});

test('colour-change follow-up appears for a dark colour or for three or more colours', () => {
  assert.ok(!visibleIds({ colors: ['brown'] }).includes('colorChange'));
  assert.ok(!visibleIds({ colors: ['brown', 'pink'] }).includes('colorChange'));
  assert.ok(visibleIds({ colors: ['black'] }).includes('colorChange'));
  assert.ok(visibleIds({ colors: ['brown', 'pink', 'red'] }).includes('colorChange'));
});

test('healing and bleeding follow-ups appear for a broken surface', () => {
  const ids = visibleIds({ looks: ['ulcer'] });

  assert.ok(ids.includes('healing'));
  assert.ok(ids.includes('bleeding'));
  assert.ok(!visibleIds({ looks: ['smooth', 'round'] }).includes('healing'));
});

test('bleeding follow-up appears when the photograph suggests bleeding', () => {
  const imageFindings = findings({ redFlags: ['bleeding'] });

  assert.ok(visibleIds({}, imageFindings).includes('bleeding'));
  assert.match(question('bleeding').reason!({ answers: {}, findings: imageFindings }), /photograph/);
  assert.ok(!visibleIds({}).includes('bleeding'));
});

test('bleeding follow-up appears when the lesion is weeping', () => {
  assert.ok(visibleIds({ feels: ['weeping'] }).includes('bleeding'));
});

test('shape-change follow-up appears only when the lesion is growing', () => {
  assert.ok(!visibleIds({ growthSpeed: 'none' }).includes('shapeChange'));
  assert.ok(visibleIds({ growthSpeed: 'slow' }).includes('shapeChange'));
  assert.ok(visibleIds({ growthSpeed: 'fast' }).includes('shapeChange'));
});

test('the general red-flag question offers only flags that no follow-up covered', () => {
  const optionValues = (answers: Answers) =>
    question('otherChanges').options!({ answers, findings: findings() }).map((option) => option.value);

  assert.deepEqual(optionValues({}), ['bleeding', 'notHealing', 'scabReturning', 'colorChange']);
  assert.deepEqual(optionValues({ looks: ['ulcer'] }), ['colorChange']);
  assert.ok(!visibleIds({ looks: ['ulcer'], colors: ['black'] }).includes('otherChanges'));
});

test('sun-exposure question appears only after a concerning answer', () => {
  assert.ok(!visibleIds({ growthSpeed: 'slow' }).includes('sunExposure'));
  assert.ok(visibleIds({ growthSpeed: 'fast' }).includes('sunExposure'));
  assert.ok(visibleIds({ looks: ['ulcer'], healing: 'notHealed' }).includes('sunExposure'));
  assert.ok(visibleIds({ otherChanges: ['bleeding'] }).includes('sunExposure'));
  assert.equal(hasConcerningAnswer({ answers: { looks: ['ulcer'], bleeding: 'no' }, findings: findings() }), false);
});

test('history detail questions appear only after a yes', () => {
  assert.ok(visibleIds({ familyHistory: 'yes' }).includes('familyHistoryDetail'));
  assert.ok(!visibleIds({ familyHistory: 'no' }).includes('familyHistoryDetail'));
  assert.ok(visibleIds({ medicalHistory: 'yes' }).includes('medicalHistoryDetail'));
});

test('two users with different answers are asked different questions', () => {
  const unremarkable = walk({ colors: ['brown'], looks: ['smooth'], growthSpeed: 'none', familyHistory: 'no', medicalHistory: 'no' });
  const concerning = walk({
    colors: ['black', 'brown', 'red'], colorChange: 'yes', looks: ['ulcer'], healing: 'notHealed',
    bleeding: 'spontaneous', growthSpeed: 'fast', familyHistory: 'yes', medicalHistory: 'yes',
  });

  assert.equal(unremarkable.length, 10);
  for (const id of ['colorChange', 'healing', 'bleeding', 'shapeChange', 'sunExposure', 'familyHistoryDetail', 'medicalHistoryDetail']) {
    assert.ok(!unremarkable.includes(id), `${id} is skipped for the unremarkable case`);
    assert.ok(concerning.includes(id), `${id} is asked for the concerning case`);
  }
});

test('previousQuestion skips hidden questions', () => {
  const context = { answers: { colors: ['brown'] }, findings: findings() };

  assert.equal(previousQuestion('looks', context)!.id, 'colors');
  assert.equal(previousQuestion('description', context), null);
});

test('required questions block progress until answered and optional ones do not', () => {
  assert.equal(canContinue(question('duration'), {}), false);
  assert.equal(canContinue(question('duration'), { duration: 'Not sure' }), true);
  assert.equal(canContinue(question('colors'), { colors: [] }), false);
  assert.equal(canContinue(question('description'), {}), true);
  assert.equal(canContinue(question('feels'), {}), true);
});

test('toggleOption adds, removes, and honours exclusive pairs', () => {
  const feels = question('feels');

  assert.deepEqual(toggleOption(feels, [], 'itchy'), ['itchy']);
  assert.deepEqual(toggleOption(feels, ['itchy'], 'itchy'), []);
  assert.deepEqual(toggleOption(feels, ['painless', 'itchy'], 'painful'), ['itchy', 'painful']);
});

test('initial answers are pre-filled from the photograph and ignore unknown values', () => {
  const imageFindings = findings({ colors: ['brown', 'blue_gray'], looks: ['flat', 'round'] });

  assert.deepEqual(initialAnswers(imageFindings), { colors: ['brown'], looks: ['flat', 'round'] });
  assert.equal(isPrefilled(question('colors'), imageFindings), true);
  assert.equal(isPrefilled(question('feels'), imageFindings), false);
  assert.deepEqual(initialAnswers(EMPTY_FINDINGS), {});
});

test('pruneAnswers drops answers to questions that became hidden', () => {
  const pruned = pruneAnswers({
    answers: { looks: ['smooth'], healing: 'notHealed', bleeding: 'spontaneous', sunExposure: 'high', growthSpeed: 'none' },
    findings: findings(),
  });

  // "smooth" hides healing and bleeding; without them nothing is concerning, so sun exposure goes too.
  assert.deepEqual(pruned, { looks: ['smooth'], growthSpeed: 'none' });
});

test('pruneAnswers drops red-flag options that a follow-up now covers', () => {
  const pruned = pruneAnswers({
    answers: { looks: ['ulcer'], otherChanges: ['bleeding', 'colorChange'] },
    findings: findings(),
  });

  assert.deepEqual(pruned['otherChanges'], ['colorChange']);
});

test('buildQuestionnaireData maps follow-up answers onto red flags', () => {
  const data = buildQuestionnaireData({
    answers: {
      description: '  rough patch  ', duration: '2 to 8 weeks', size: 'medium',
      colors: ['black'], colorChange: 'yes', looks: ['ulcer'], healing: 'healsAndReturns',
      feels: ['itchy'], bleeding: 'whenKnocked', growthSpeed: 'fast', shapeChange: 'yes', sunExposure: 'high',
      familyHistory: 'yes', familyHistoryDetail: 'parent, melanoma', medicalHistory: 'no',
    },
    findings: findings(),
  });

  assert.equal(data['description'], 'rough patch');
  assert.equal(data['duration'], '2 to 8 weeks');
  assert.deepEqual([...(data['redFlags'] as string[])].sort(), ['bleeding', 'colorChange', 'scabReturning']);
  assert.equal(data['growthSpeed'], 'fast');
  assert.equal(data['familyHistory'], 'parent, melanoma');
  assert.equal(data['medicalProblems'], '');
  assert.equal(data['sunExposure'], 'high');
  assert.equal('bleeding' in data, false);
});

test('buildQuestionnaireData records explicit negatives and plain yes answers', () => {
  const data = buildQuestionnaireData({
    answers: { looks: ['crusty'], healing: 'neither', bleeding: 'no', familyHistory: 'yes', medicalHistory: 'yes', medicalHistoryDetail: '  ' },
    findings: findings(),
  });

  assert.deepEqual(data['redFlags'], []);
  assert.equal(data['bleeding'], 'no');
  assert.equal(data['notHealing'], 'no');
  assert.equal(data['familyHistory'], 'Yes');
  assert.equal(data['medicalProblems'], 'Yes');
});

test('buildQuestionnaireData ignores stale answers to hidden questions', () => {
  const data = buildQuestionnaireData({
    answers: { looks: ['smooth'], bleeding: 'spontaneous', healing: 'notHealed' },
    findings: findings(),
  });

  assert.deepEqual(data['redFlags'], []);
});
