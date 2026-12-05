import { isDirty, normalizeDraft, useSettingsDraft, viewOf, type AppliedSettings } from '../draft';

const APPLIED: AppliedSettings = {
  themeMode: 'auto',
  language: 'uk',
  notifyLeadMinutes: 30,
  notificationsEnabled: false,
  region: 'kyiv-city',
  queue: '19.1',
  provider: 'dtek-kyiv',
  address: null,
  buildingId: null,
};

describe('settings draft (02_ДИЗАЙН.md 6.4б)', () => {
  it('an empty draft is not dirty', () => {
    expect(isDirty({}, APPLIED)).toBe(false);
  });

  it('a changed theme or language makes the draft dirty', () => {
    expect(isDirty({ themeMode: 'dark' }, APPLIED)).toBe(true);
    expect(isDirty({ language: 'en' }, APPLIED)).toBe(true);
    expect(isDirty({ notificationsEnabled: true }, APPLIED)).toBe(true);
    expect(isDirty({ notifyLeadMinutes: 60 }, APPLIED)).toBe(true);
  });

  it('changing a value and changing it back is not unsaved', () => {
    expect(isDirty({ themeMode: 'auto', language: 'uk', notifyLeadMinutes: 30 }, APPLIED)).toBe(false);
    expect(normalizeDraft({ themeMode: 'auto', language: 'en' }, APPLIED)).toEqual({ language: 'en' });
  });

  it('compares the whole location, missing optional fields count as null', () => {
    expect(isDirty({ location: { region: 'kyiv-city', queue: '19.1', provider: 'dtek-kyiv' } }, APPLIED)).toBe(false);
    expect(isDirty({ location: { region: 'kyiv-city', queue: '20.1', provider: 'dtek-kyiv' } }, APPLIED)).toBe(true);
    expect(isDirty({ location: { region: 'lviv', queue: '1.1' } }, APPLIED)).toBe(true);
  });

  it('the screen shows the draft over the applied values', () => {
    const view = viewOf({ themeMode: 'dark', location: { region: 'lviv', queue: '1.1' } }, APPLIED);
    expect(view.themeMode).toBe('dark');
    expect(view.language).toBe('uk');
    expect(view.region).toBe('lviv');
    expect(view.queue).toBe('1.1');
    expect(view.provider).toBeNull();
  });

  it('the store patches, replaces and clears', () => {
    const s = useSettingsDraft.getState();
    s.patch({ themeMode: 'dark' });
    s.patch({ language: 'en' });
    expect(useSettingsDraft.getState().draft).toEqual({ themeMode: 'dark', language: 'en' });
    s.setDirty(true);
    s.setPendingLeave('today');
    s.clear();
    expect(useSettingsDraft.getState()).toMatchObject({ draft: {}, dirty: false, pendingLeave: null });
  });
});
