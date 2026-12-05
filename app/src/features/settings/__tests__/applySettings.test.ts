import { applySettingsDraft, type ApplyDeps } from '../applySettings';
import type { AppliedSettings } from '../draft';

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

function deps(over: Partial<ApplyDeps> = {}): ApplyDeps {
  return {
    platform: 'web',
    setLocation: jest.fn(),
    setNotifyLeadMinutes: jest.fn(),
    setLanguage: jest.fn(),
    setThemeMode: jest.fn(),
    setNotificationsEnabled: jest.fn(),
    enablePush: jest.fn(async () => ({ status: 'subscribed' as const })),
    disablePush: jest.fn(async () => undefined),
    cancelAllLocalNotifications: jest.fn(async () => undefined),
    ensureLocalPermission: jest.fn(async () => 'granted'),
    ...over,
  };
}

describe('applySettingsDraft (02_ДИЗАЙН.md 6.4б)', () => {
  it('applies local settings without touching push when notifications are off', async () => {
    const d = deps();
    const res = await applySettingsDraft({ themeMode: 'dark', language: 'en' }, APPLIED, d);
    expect(res).toEqual({ ok: true, notifyStatusKey: null });
    expect(d.setThemeMode).toHaveBeenCalledWith('dark');
    expect(d.setLanguage).toHaveBeenCalledWith('en');
    expect(d.enablePush).not.toHaveBeenCalled();
  });

  it('does nothing for a draft equal to what is applied', async () => {
    const d = deps();
    await applySettingsDraft({ themeMode: 'auto' }, APPLIED, d);
    expect(d.setThemeMode).not.toHaveBeenCalled();
  });

  it('turns notifications on with the final location, language and lead time', async () => {
    const d = deps();
    const res = await applySettingsDraft(
      { notificationsEnabled: true, language: 'en', location: { region: 'lviv', queue: '1.1', provider: 'oblenergo-lviv' } },
      APPLIED,
      d,
    );
    expect(res).toEqual({ ok: true, notifyStatusKey: 'settings.notificationsStatusWebActive' });
    expect(d.enablePush).toHaveBeenCalledWith({ region: 'lviv', queue: '1.1', provider: 'oblenergo-lviv', lang: 'en', leadMinutes: 30 });
    expect(d.setNotificationsEnabled).toHaveBeenCalledWith(true);
  });

  it('re-subscribes when notifications stay on and the queue changes', async () => {
    const d = deps();
    await applySettingsDraft({ location: { region: 'kyiv-city', queue: '20.1', provider: 'dtek-kyiv' } }, { ...APPLIED, notificationsEnabled: true }, d);
    expect(d.enablePush).toHaveBeenCalledWith(expect.objectContaining({ queue: '20.1' }));
  });

  it('a refused server subscription is a save failure with the reason, local settings stay applied', async () => {
    const d = deps({ enablePush: jest.fn(async () => ({ status: 'error' as const, reason: 'HTTP 500' })) });
    const res = await applySettingsDraft({ notificationsEnabled: true, themeMode: 'dark' }, APPLIED, d);
    expect(res).toEqual({ ok: false, notifyStatusKey: null, reason: 'HTTP 500', failure: 'subscribe' });
    expect(d.setThemeMode).toHaveBeenCalledWith('dark');
    expect(d.setNotificationsEnabled).toHaveBeenCalledWith(false);
  });

  it('the retry re-sends the subscription even with an empty draft', async () => {
    const d = deps();
    const res = await applySettingsDraft({}, { ...APPLIED, notificationsEnabled: true }, d, { forcePush: true });
    expect(res.ok).toBe(true);
    expect(d.enablePush).toHaveBeenCalledTimes(1);
  });

  it('turning notifications off unsubscribes and clears local reminders', async () => {
    const d = deps();
    const res = await applySettingsDraft({ notificationsEnabled: false }, { ...APPLIED, notificationsEnabled: true }, d);
    expect(res).toEqual({ ok: true, notifyStatusKey: 'settings.notificationsStatusOff' });
    expect(d.disablePush).toHaveBeenCalled();
    expect(d.cancelAllLocalNotifications).toHaveBeenCalled();
  });

  it('a thrown error is reported, not swallowed', async () => {
    const d = deps({ enablePush: jest.fn(async () => { throw new Error('boom'); }) });
    const res = await applySettingsDraft({ notificationsEnabled: true }, APPLIED, d);
    expect(res).toEqual({ ok: false, notifyStatusKey: null, reason: 'boom', failure: 'other' });
  });

  it('no connection is named as such, whether turning on or off', async () => {
    const on = deps({ enablePush: jest.fn(async () => ({ status: 'error' as const, reason: 'Failed to fetch' })) });
    const resOn = await applySettingsDraft({ notificationsEnabled: true }, APPLIED, on);
    expect(resOn).toMatchObject({ ok: false, failure: 'network' });
    const off = deps({ disablePush: jest.fn(async () => { throw new TypeError('Network request failed'); }) });
    const resOff = await applySettingsDraft({ notificationsEnabled: false }, { ...APPLIED, notificationsEnabled: true }, off);
    expect(resOff).toMatchObject({ ok: false, failure: 'network' });
  });

  it('a failed turn-off is not reported as a refused subscription, and notifications stay on', async () => {
    const d = deps({ cancelAllLocalNotifications: jest.fn(async () => { throw new Error('scheduler busy'); }) });
    const res = await applySettingsDraft({ notificationsEnabled: false }, { ...APPLIED, notificationsEnabled: true }, d);
    expect(res).toEqual({ ok: false, notifyStatusKey: null, reason: 'scheduler busy', failure: 'unsubscribe' });
    expect(d.setNotificationsEnabled).not.toHaveBeenCalled();
  });
});
