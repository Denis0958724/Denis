import { fadeInPlan } from '../fadeInPlan';

describe('fadeInPlan', () => {
  it('fades from transparent over the given duration', () => {
    expect(fadeInPlan(200)).toEqual({ from: 0, duration: 200, delay: 0 });
  });

  it('keeps a stagger delay', () => {
    expect(fadeInPlan(200, 60)).toEqual({ from: 0, duration: 200, delay: 60 });
  });

  it('reduced motion (zero duration) is instant and visible', () => {
    expect(fadeInPlan(0, 60)).toEqual({ from: 1, duration: 0, delay: 0 });
    expect(fadeInPlan(-5)).toEqual({ from: 1, duration: 0, delay: 0 });
  });

  it('clamps a negative delay to zero', () => {
    expect(fadeInPlan(150, -20)).toEqual({ from: 0, duration: 150, delay: 0 });
  });
});
