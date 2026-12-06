import { averageProbs, ctcGreedy, deviceGuessFromLogits, deviceGuessFromProbs, ledPercent, parsePercent, softmax } from '../decode';

const CHARSET = '0123456789%.:-';

function logprobsFor(path: number[], k = CHARSET.length + 1, p = 0.9): Float32Array {
  const out = new Float32Array(path.length * k).fill(Math.log((1 - p) / (k - 1)));
  path.forEach((c, t) => {
    out[t * k + c] = Math.log(p);
  });
  return out;
}

describe('ctcGreedy', () => {
  test('collapses repeats and drops blanks', () => {
    // "8","8",blank,"8","5","%" -> "885%"
    const path = [9, 9, 0, 9, 6, 11];
    const r = ctcGreedy(logprobsFor(path), path.length, CHARSET.length + 1, CHARSET);
    expect(r.text).toBe('885%');
    expect(r.confidence).toBeCloseTo(0.9, 5);
  });

  test('empty output has zero confidence', () => {
    const r = ctcGreedy(logprobsFor([0, 0, 0]), 3, CHARSET.length + 1, CHARSET);
    expect(r).toEqual({ text: '', confidence: 0 });
  });
});

describe('parsePercent', () => {
  test.each([
    ['85%', 85],
    ['100', 100],
    ['7%', 7],
    ['0%', 0],
    ['101%', null],
    ['08%', null],
    ['12:30', null],
    ['', null],
  ])('%s -> %s', (t, v) => {
    expect(parsePercent(t)).toBe(v);
  });
});

describe('ledPercent', () => {
  test('3 of 4 is 50..75', () => {
    expect(ledPercent(3, 4)).toEqual({ value: 65, min: 50, max: 75 });
  });
  test('all lit reaches 100', () => {
    expect(ledPercent(4, 4)).toEqual({ value: 90, min: 75, max: 100 });
  });
  test('none lit is empty', () => {
    expect(ledPercent(0, 4)).toEqual({ value: 0, min: 0, max: 5 });
  });
  test('values are clamped', () => {
    expect(ledPercent(9, 3).max).toBe(100);
  });
});

describe('deviceGuessFromLogits', () => {
  test('top3 is ordered and threshold applies', () => {
    const logits = [0, 5, 0, 0, 0, 0, 0, 0, 0, 3];
    const g = deviceGuessFromLogits(logits, 0.8);
    expect(g.kind).toBe('power_station');
    expect(g.top3.map((x) => x.kind)).toEqual(['power_station', 'other', 'powerbank']);
    expect(g.accepted).toBe(g.confidence >= 0.8);
    expect(softmax(logits).reduce((a, b) => a + b, 0)).toBeCloseTo(1, 6);
  });
});

describe('averageProbs & deviceGuessFromProbs (T-147)', () => {
  test('empty list returns empty array', () => {
    expect(averageProbs([])).toEqual([]);
  });

  test('averages probabilities across frames element-wise', () => {
    const avg = averageProbs([
      [0.6, 0.3, 0.1],
      [0.8, 0.1, 0.1],
      [0.4, 0.5, 0.1],
    ]);
    expect(avg[0]).toBeCloseTo(0.6, 6);
    expect(avg[1]).toBeCloseTo(0.3, 6);
    expect(avg[2]).toBeCloseTo(0.1, 6);
  });

  test('deviceGuessFromProbs uses the averaged probabilities and threshold', () => {
    const p = [0.72, 0.15, 0.05, 0.02, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01];
    const g = deviceGuessFromProbs(p, 0.65);
    expect(g.kind).toBe('powerbank');
    expect(g.confidence).toBeCloseTo(0.72, 6);
    expect(g.accepted).toBe(true);
    expect(g.top3.map((x) => x.kind)).toEqual(['powerbank', 'power_station', 'laptop']);
  });
});
