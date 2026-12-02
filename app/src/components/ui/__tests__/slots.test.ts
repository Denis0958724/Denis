import { describeSpans, stateAt, toSpans } from '../slots';

const t = (key: string, p?: Record<string, string | number>) => `${key}(${p ? `${p.start}-${p.end}` : ''})`;

describe('toSpans', () => {
  it('merges neighbours with the same state and sorts', () => {
    const spans = toSpans([
      { start: '08:00', end: '12:00', state: 'off' },
      { start: '00:00', end: '04:00', state: 'on' },
      { start: '04:00', end: '08:00', state: 'on' },
      { start: '12:00', end: '24:00', state: 'maybe' },
    ]);
    expect(spans).toEqual([
      { start: 0, end: 480, state: 'on' },
      { start: 480, end: 720, state: 'off' },
      { start: 720, end: 1440, state: 'maybe' },
    ]);
  });

  it('drops empty and inverted slots', () => {
    expect(toSpans([{ start: '10:00', end: '10:00', state: 'off' }])).toEqual([]);
  });

  it('stateAt', () => {
    const spans = toSpans([
      { start: '00:00', end: '16:00', state: 'on' },
      { start: '16:00', end: '20:00', state: 'off' },
      { start: '20:00', end: '24:00', state: 'on' },
    ]);
    expect(stateAt(spans, 959)).toBe('on');
    expect(stateAt(spans, 960)).toBe('off');
    expect(stateAt(spans, 1440)).toBeNull();
  });
});

describe('describeSpans', () => {
  it('lists off and maybe windows', () => {
    const spans = toSpans([
      { start: '00:00', end: '16:00', state: 'on' },
      { start: '16:00', end: '20:00', state: 'off' },
      { start: '20:00', end: '24:00', state: 'maybe' },
    ]);
    expect(describeSpans(spans, t)).toBe('dayStrip.offWindow(16:00-20:00). dayStrip.maybeWindow(20:00-24:00)');
  });

  it('says all on when there are no outages', () => {
    expect(describeSpans(toSpans([{ start: '00:00', end: '24:00', state: 'on' }]), t)).toBe('dayStrip.allOn()');
  });
});
