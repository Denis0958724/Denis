import { deviceDisplayName, isTypeName } from '../displayName';

const t = (key: string) => ({ 'device.kind.router': 'Router', 'device.kind.ups': 'UPS' })[key] ?? key;

describe('device display name (BUG-014)', () => {
  test('a type name saved in Ukrainian is shown in the current language', () => {
    expect(deviceDisplayName({ kind: 'router', name: 'Роутер' }, t)).toBe('Router');
  });

  test('a type name saved in English is recognized too', () => {
    expect(isTypeName({ kind: 'ups', name: 'UPS' })).toBe(true);
  });

  test('a name the user typed is kept, even if it contains the type', () => {
    expect(deviceDisplayName({ kind: 'router', name: 'Роутер на кухні' }, t)).toBe('Роутер на кухні');
    expect(deviceDisplayName({ kind: 'power_station', name: 'EcoFlow RIVER 2 (EFR600)' }, t)).toBe('EcoFlow RIVER 2 (EFR600)');
  });

  test('the label of another type is kept as the user chose it', () => {
    expect(deviceDisplayName({ kind: 'ups', name: 'Роутер' }, t)).toBe('Роутер');
  });

  test('an empty name falls back to the type', () => {
    expect(deviceDisplayName({ kind: 'router', name: '  ' }, t)).toBe('Router');
  });
});
