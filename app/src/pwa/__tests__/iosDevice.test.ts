import { isIosDevice } from '../index.web';

// iOS has no install prompt, so the Settings screen shows an "Add to Home Screen" hint there (T-125).
describe('isIosDevice (T-125)', () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, 'navigator');

  function setNavigator(nav: Partial<Navigator>) {
    Object.defineProperty(globalThis, 'navigator', { value: nav, configurable: true });
  }

  afterEach(() => {
    if (original) Object.defineProperty(globalThis, 'navigator', original);
  });

  it('recognises iPhone and iPad Safari', () => {
    setNavigator({
      userAgent:
        'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1',
      platform: 'iPhone',
      maxTouchPoints: 5,
    });
    expect(isIosDevice()).toBe(true);
  });

  it('recognises iPadOS, which reports itself as a Mac with touch', () => {
    setNavigator({
      userAgent:
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15',
      platform: 'MacIntel',
      maxTouchPoints: 5,
    });
    expect(isIosDevice()).toBe(true);
  });

  it('does not treat a Mac, Android or Windows browser as iOS', () => {
    setNavigator({ userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', platform: 'MacIntel', maxTouchPoints: 0 });
    expect(isIosDevice()).toBe(false);
    setNavigator({ userAgent: 'Mozilla/5.0 (Linux; Android 15; Pixel 9)', platform: 'Linux armv8l', maxTouchPoints: 5 });
    expect(isIosDevice()).toBe(false);
    setNavigator({ userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', platform: 'Win32', maxTouchPoints: 0 });
    expect(isIosDevice()).toBe(false);
  });
});
