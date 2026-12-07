// Add a device by photo, or update the charge of an existing one (T-018, 02_ДИЗАЙН.md 6.3).
// /device/photo          new device: type and charge from the photo, then the device form
// /device/photo?id=<id>  existing device: only the charge, then the same form
// The photo stays on the device and is deleted right after recognition.
import { router, useLocalSearchParams } from 'expo-router';
import type { TFunction } from 'i18next';
import { useEffect, useRef, useState } from 'react';
import { Image, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Chip, ChipGroup } from '@/components/ui/Chip';
import { Screen } from '@/components/ui/Screen';
import { Skeleton } from '@/components/ui/Skeleton';
import { Spinner } from '@/components/ui/Spinner';
import { Text } from '@/components/ui/Text';
import type { Device, DeviceKind, LevelSource } from '@/domain/types';
import { CameraCapture, type CapturedPhoto } from '@/features/devices/photo/CameraCapture';
import { ChargeSheet, ServerButton, type ServerAction } from '@/features/devices/photo/ChargeSheet';
import type { SheetAnswer } from '@/features/devices/photo/chargeSheetState';
import { discardPhoto } from '@/features/devices/photo/discard';
import {
  formatCharge,
  formParams,
  initialKind,
  isSureCharge,
  kindInSentence,
  photoOutcome,
  serverErrorKey,
  type ChargeView,
  type PhotoOutcome,
} from '@/features/devices/photo/result';
import { pickBestChargeFrame } from '@/features/devices/photo/seriesState';
import { catalog } from '@/features/devices/presets';
import { sampleFromLevelChange, useReadings } from '@/features/devices/readings';
import { useDevices } from '@/features/devices/store';
import { useSchedule } from '@/features/schedule/sync/useSchedule';
import { useSettings } from '@/features/settings/store';
import type { ChargeReading, DeviceGuess, Rect } from '@/ml/types';
import { useRecognizer } from '@/ml/useRecognizer';
import { radius, space } from '@/theme/tokens';

type Phase =
  | { name: 'capture' }
  | { name: 'working'; uri: string; count: number }
  | {
      name: 'result';
      outcome: PhotoOutcome;
      reading: ChargeReading | null;
      guess: DeviceGuess | null;
      /** How many sharp frames were averaged for the device type (T-147), when > 1. */
      framesUsed?: number;
      /** The photo, kept only while this screen is open so the user can send it to the server (T-018c). */
      uri: string | null;
      frame?: Rect;
    };

/** The charge as the user confirmed or corrected it in the "Вкажіть заряд" sheet. */
interface ConfirmedCharge {
  charge: ChargeView;
  levelSource: LevelSource;
}

/**
 * The sheet opens by itself when the photo gave no charge or one the reader is not sure of (Denis's decision,
 * 02_ДИЗАЙН.md 6.3); a sure one is shown, or saved at once for an existing device, with a quiet "Виправити".
 */
function needsSheet(outcome: PhotoOutcome, reading: ChargeReading | null): boolean {
  if (outcome.status === 'failed' || outcome.charge === null) return true;
  return !isSureCharge(reading);
}

/**
 * Dev builds only: /device/photo?devState=recognized|range|likely|unsure|charge|failed shows that state without
 * trained models, for UI review against 02_ДИЗАЙН.md section 11. __DEV__ is false in release builds.
 */
const DEV_INPUTS: Record<string, { guess: DeviceGuess | null; reading: ChargeReading | null; chargeOnly?: boolean }> = {
  recognized: {
    guess: { kind: 'powerbank', confidence: 0.93, accepted: true, top3: [{ kind: 'powerbank', confidence: 0.93 }, { kind: 'power_station', confidence: 0.04 }, { kind: 'ups', confidence: 0.02 }] },
    reading: { mode: 'display', percent: { value: 75, min: 75, max: 75 }, confidence: 0.97 },
  },
  range: {
    guess: { kind: 'power_station', confidence: 0.88, accepted: true, top3: [{ kind: 'power_station', confidence: 0.88 }, { kind: 'ups', confidence: 0.07 }, { kind: 'powerbank', confidence: 0.03 }] },
    reading: { mode: 'led', percent: { value: 65, min: 50, max: 75 }, segments: { total: 4, lit: 3 }, confidence: 0.8 },
  },
  likely: {
    guess: { kind: 'powerbank', confidence: 0.38, accepted: false, top3: [{ kind: 'powerbank', confidence: 0.38 }, { kind: 'other', confidence: 0.21 }, { kind: 'smartphone', confidence: 0.12 }] },
    reading: null,
  },
  unsure: {
    guess: { kind: 'ups', confidence: 0.24, accepted: false, top3: [{ kind: 'ups', confidence: 0.24 }, { kind: 'router', confidence: 0.22 }, { kind: 'power_station', confidence: 0.2 }] },
    reading: null,
  },
  charge: { guess: null, reading: { mode: 'led', percent: { value: 65, min: 50, max: 75 }, segments: { total: 4, lit: 3 }, confidence: 0.9 }, chargeOnly: true },
  failed: { guess: null, reading: null },
};

/** Dev only: a tiny stand-in photo, so the "Розпізнати на сервері" path can be reviewed without a camera. */
const DEV_PHOTO =
  'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

function devPhase(devState: string | undefined): Phase | null {
  const input = devState ? DEV_INPUTS[devState] : undefined;
  if (!input) return null;
  return {
    name: 'result',
    outcome: photoOutcome(input.guess, input.reading, input.chargeOnly),
    reading: input.reading,
    guess: input.guess,
    uri: DEV_PHOTO,
  };
}

export default function DevicePhotoScreen() {
  const params = useLocalSearchParams<{ id?: string; devState?: string }>();
  const devState = __DEV__ ? params.devState : undefined;
  // A new key starts the flow from scratch when the device or the dev state changes on the same route.
  return <PhotoFlow key={`${params.id ?? ''}|${devState ?? ''}`} deviceId={params.id} devState={devState} />;
}

function PhotoFlow({ deviceId, devState }: { deviceId?: string; devState?: string }) {
  const { t } = useTranslation();
  const lang = useSettings((s) => s.language);
  const devStart = devPhase(devState);
  const devices = useDevices((s) => s.devices);
  const updateDevice = useDevices((s) => s.update);
  const addReading = useReadings((s) => s.add);
  const removeReading = useReadings((s) => s.removeSample);
  const { days } = useSchedule();
  const existing = deviceId ? devices.find((d) => d.id === deviceId) : undefined;
  const recognizer = useRecognizer();
  const [phase, setPhase] = useState<Phase>(devStart ?? { name: 'capture' });
  const [kind, setKind] = useState<DeviceKind | null>(devStart?.name === 'result' ? initialKind(devStart.outcome) : null);
  const [sheetOpen, setSheetOpen] = useState(devStart?.name === 'result' ? needsSheet(devStart.outcome, devStart.reading) : false);
  const [confirmed, setConfirmed] = useState<ConfirmedCharge | null>(null);
  // A confident charge of an existing device is saved at once (Denis, 6.3); shown with a quiet "Виправити".
  const [autoSaved, setAutoSaved] = useState<ChargeView | null>(() =>
    // Dev review of the saved card: ?id=<device>&devState=charge shows it without saving anything.
    devStart?.name === 'result' && devStart.outcome.status === 'charge' && isSureCharge(devStart.reading) && existing
      ? devStart.outcome.charge
      : null,
  );
  const available = devState ? true : recognizer.available;
  const pending = useRef<string[]>([]);
  const discardPending = () => {
    for (const u of pending.current) discardPhoto(u);
    pending.current = [];
  };
  // The device as it was when the screen opened, and the reading this screen last saved. Every save here
  // measures from the original state and replaces the previous one, so a retake or a correction leaves exactly
  // one reading for the personal estimates (T-019), with the level the user ended up with.
  const [original] = useState<Device | undefined>(() => existing);
  const savedAt = useRef<string | null>(null);

  const [serverBusy, setServerBusy] = useState(false);
  const [serverMessage, setServerMessage] = useState<string | null>(null);
  // Remounts the sheet so it starts from a new reading (after the server answered).
  const [sheetKey, setSheetKey] = useState(0);

  // The photos are kept only while this screen is open (for "Розпізнати на сервері") and deleted when the user
  // leaves it, retakes them, or recognition finishes on an existing device and nothing is left to ask.
  useEffect(() => () => discardPending(), []);

  const back = () => (router.canGoBack() ? router.back() : router.replace('/devices'));
  const kindName = (k: DeviceKind) => t(`device.kind.${k}`);
  const manual = () => router.replace(existing ? { pathname: '/device/edit', params: { id: existing.id } } : '/device/edit');

  /** Number of LEDs from the catalog model of the device, if known: helps the charge reader. */
  const knownLeds = existing?.catalogId ? (catalog.find((c) => c.id === existing.catalogId)?.leds ?? undefined) : undefined;

  /** Shows a recognition result and applies the rules of 02_ДИЗАЙН.md 6.3 (sheet, auto-save, type choice). */
  const showResult = (
    guess: DeviceGuess | null,
    reading: ChargeReading | null,
    uri: string | null,
    frame?: Rect,
    framesUsed?: number,
  ) => {
    const outcome = photoOutcome(guess, reading, Boolean(existing));
    setKind(initialKind(outcome));
    setConfirmed(null);
    setSheetOpen(needsSheet(outcome, reading));
    setSheetKey((k) => k + 1);
    if (existing && outcome.status === 'charge' && isSureCharge(reading)) {
      // Nothing to confirm: the charge was seen clearly, so it is saved now; "Виправити" can still change it.
      applyCharge(outcome.charge, 'photo');
      setAutoSaved(outcome.charge);
    } else {
      setAutoSaved(null);
    }
    setPhase({ name: 'result', outcome, reading, guess, framesUsed, uri, frame });
  };

  const recognizeSeries = async (photos: CapturedPhoto[]) => {
    if (photos.length === 0) return;
    discardPending();
    pending.current = photos.map((p) => p.uri);
    setServerMessage(null);
    setPhase({ name: 'working', uri: photos[0].uri, count: photos.length });
    // Without on-device models (the native build, or none shipped yet) the photo goes straight to the sheet,
    // where the user can still send it to the server on purpose.
    let guess: DeviceGuess | null = null;
    let framesUsed: number | undefined;
    if (!existing && available) {
      if (photos.length > 1) {
        const multi = await recognizer.deviceFrames(photos.map((p) => p.uri));
        if (multi) {
          guess = multi;
          framesUsed = multi.framesUsed;
        }
      } else {
        guess = await recognizer.device(photos[0].uri);
      }
    }
    const readings: (ChargeReading | null)[] = [];
    if (available) {
      for (const photo of photos) {
        const r = await recognizer.charge(photo.uri, photo.frame, knownLeds);
        readings.push(r);
        if (isSureCharge(r)) break;
      }
    }
    const best = pickBestChargeFrame(photos, readings);
    showResult(guess, best.reading, best.frame.uri, best.frame.frame, framesUsed);
  };

  const recognize = (photo: CapturedPhoto) => recognizeSeries([photo]);

  // "Розпізнати на сервері": the only place the photo leaves the device (OBJECT j2f6, docs/PRIVACY.md).
  const recognizeOnServer = async () => {
    if (phase.name !== 'result' || !phase.uri) return;
    setServerBusy(true);
    setServerMessage(null);
    try {
      const typeSure = Boolean(existing) || phase.guess?.accepted === true;
      const guess = typeSure ? phase.guess : await recognizer.deviceOnServer(phase.uri);
      const reading = await recognizer.chargeOnServer(phase.uri, phase.frame, knownLeds);
      if (!reading && !(guess?.accepted && !typeSure)) {
        setServerMessage('device.photo.serverUnsure');
        return;
      }
      showResult(guess ?? phase.guess, reading ?? phase.reading, phase.uri, phase.frame);
    } catch (err) {
      setServerMessage(serverErrorKey(err));
    } finally {
      setServerBusy(false);
    }
  };

  const server: ServerAction | undefined =
    phase.name === 'result' && phase.uri
      ? { onPress: () => void recognizeOnServer(), busy: serverBusy, messageKey: serverMessage }
      : undefined;

  /** Saves a new level for the existing device and its reading for the personal estimates (see `original`). */
  const applyCharge = (charge: ChargeView, levelSource: LevelSource) => {
    const base = original ?? existing;
    if (!base) return;
    if (savedAt.current) removeReading(base.id, savedAt.current);
    const updated = { ...base, level: charge.level, levelAt: new Date().toISOString(), levelSource };
    const sample = sampleFromLevelChange(base, updated, devices.map((d) => (d.id === base.id ? updated : d)), days);
    if (sample) addReading(sample);
    savedAt.current = updated.levelAt;
    updateDevice(base.id, { level: updated.level, levelAt: updated.levelAt, levelSource: updated.levelSource });
  };

  const toForm = (charge: ChargeView | null, levelSource: LevelSource) => {
    const params = { ...formParams(kind, charge, existing?.id), source: levelSource };
    router.replace({ pathname: '/device/edit', params });
  };

  const next = (outcome: PhotoOutcome) => {
    if (confirmed) return toForm(confirmed.charge, confirmed.levelSource);
    toForm(outcome.status === 'failed' ? null : outcome.charge, 'photo');
  };

  // The charge the user gave in the sheet. An existing device is saved right away (and the change becomes a
  // reading for its personal estimates, T-019); a new one goes on to its type and the form.
  const saveCharge = (answer: SheetAnswer) => {
    setSheetOpen(false);
    if (existing) {
      // A correction replaces the automatic save: only the corrected level goes into the personal estimates.
      applyCharge(answer.charge, answer.levelSource);
      router.replace('/devices');
      return;
    }
    setConfirmed(answer);
    if (phase.name === 'result' && phase.outcome.status === 'failed') toForm(answer.charge, answer.levelSource);
  };

  const retry = () => {
    discardPending();
    setKind(null);
    setConfirmed(null);
    setAutoSaved(null);
    setSheetOpen(false);
    setServerMessage(null);
    setPhase({ name: 'capture' });
  };

  const title = existing ? t('device.photo.updateTitle', { name: existing.name }) : t('device.photo.title');

  return (
    <Screen>
      <View style={styles.header}>
        <Button label={t('common.back')} variant="text" onPress={back} />
      </View>
      <Text variant="h1" role="heading">
        {title}
      </Text>

      {available === null ? (
        <Skeleton height={320} rounded="card" />
      ) : phase.name === 'capture' ? (
        // Also without on-device models: the photo then goes to the "Вкажіть заряд" sheet, where the user can
        // send it to the server on purpose or just say what the indicator shows (Denis, 6.3; T-018c).
        <CameraCapture onPhoto={recognize} onSeries={recognizeSeries} series={!existing} />
      ) : phase.name === 'working' ? (
        <Card accessibilityLabel={t('device.photo.working')}>
          <Image source={{ uri: phase.uri }} style={styles.thumb} resizeMode="cover" accessibilityIgnoresInvertColors />
          <View style={styles.workingRow}>
            <Spinner size={18} />
            <Text tone="text2">
              {phase.count > 1 ? t('device.photo.workingSeries', { count: phase.count }) : t('device.photo.working')}
            </Text>
          </View>
          <Skeleton height={24} width="70%" />
          <Skeleton height={18} width="45%" />
        </Card>
      ) : sheetOpen ? (
        <ChargeSheet
          key={sheetKey}
          reading={phase.reading}
          previousLevel={original?.level}
          lang={lang}
          onSave={saveCharge}
          server={server}
        />
      ) : autoSaved && existing ? (
        <Card>
          <Text variant="h2" role="heading">
            {t('device.photo.savedTitle', { name: existing.name, charge: chargeLabel(t, autoSaved, lang) })}
          </Text>
          <Text tone="text2">{t('device.photo.savedNote')}</Text>
          <View style={styles.actions}>
            <Button label={t('common.done')} onPress={() => router.replace('/devices')} />
            <Button label={t('device.photo.fix')} variant="text" onPress={() => setSheetOpen(true)} />
          </View>
        </Card>
      ) : (
        <Result
          outcome={
            confirmed && phase.outcome.status !== 'failed' ? { ...phase.outcome, charge: confirmed.charge } : phase.outcome
          }
          framesUsed={phase.framesUsed}
          kind={kind}
          onKind={setKind}
          kindName={kindName}
          lang={lang}
          onNext={() => next(phase.outcome)}
          onManual={manual}
          onRetry={retry}
          onFix={() => setSheetOpen(true)}
          server={server}
        />
      )}
    </Screen>
  );
}

/** "3 з 4 вогників ≈ 75 %" when the lights were counted, otherwise "75 %" (or a range). */
function chargeLabel(t: TFunction, charge: ChargeView, lang: 'uk' | 'en'): string {
  const level = formatCharge(charge, lang);
  return charge.leds ? t('device.photo.ledsCharge', { lit: charge.leds.lit, total: charge.leds.total, level }) : level;
}

interface ResultProps {
  outcome: PhotoOutcome;
  framesUsed?: number;
  kind: DeviceKind | null;
  onKind: (kind: DeviceKind) => void;
  kindName: (kind: DeviceKind) => string;
  lang: 'uk' | 'en';
  onNext: () => void;
  onManual: () => void;
  onRetry: () => void;
  /** Opens the "Вкажіть заряд" sheet to correct the charge in one tap. */
  onFix: () => void;
  /** "Розпізнати на сервері" for an unsure type, only while the photo is still here (T-018c). */
  server?: ServerAction;
}

function Result({ outcome, framesUsed, kind, onKind, kindName, lang, onNext, onManual, onRetry, onFix, server }: ResultProps) {
  const { t } = useTranslation();
  const retryButton = <Button label={t('device.photo.retry')} variant="text" onPress={onRetry} />;
  // A quiet link, not a button that asks for attention: the result is usually right (Denis, 6.3).
  const fixButton = <Button label={t('device.photo.fix')} variant="text" onPress={onFix} />;

  if (outcome.status === 'failed') {
    return (
      <Card>
        <Text variant="h3" role="heading">
          {t('device.photo.failed')}
        </Text>
        <View style={styles.actions}>
          <Button label={t('device.addManual')} onPress={onManual} />
          {retryButton}
        </View>
      </Card>
    );
  }

  const charge = outcome.charge;
  const chargeText = charge ? chargeLabel(t, charge, lang) : null;
  const rangeHint = charge?.isRange ? (
    <Text variant="caption" tone="text2">
      {t('device.photo.rangeHint')}
    </Text>
  ) : null;

  if (outcome.status === 'charge') {
    return (
      <Card>
        <Text variant="h2" role="heading">
          {t('device.photo.recognizedCharge', { level: chargeText })}
        </Text>
        {rangeHint}
        <View style={styles.actions}>
          <Button label={t('common.next')} onPress={onNext} />
          {fixButton}
          {retryButton}
        </View>
      </Card>
    );
  }

  const choices = outcome.status === 'recognized' ? [outcome.kind, ...outcome.alternatives] : outcome.options;
  const likely = outcome.status === 'unsure' ? outcome.likely : null;
  const heading =
    outcome.status === 'recognized' && kind
      ? chargeText
        ? t('device.photo.recognized', { kind: kindInSentence(kindName(kind), lang), level: chargeText })
        : t('device.photo.recognizedKind', { kind: kindInSentence(kindName(kind), lang) })
      : likely
        ? t('device.photo.likely', { kind: kindInSentence(kindName(likely), lang) })
        : t('device.photo.unsure');

  return (
    <Card>
      <Text variant="h2" role="heading">
        {heading}
      </Text>
      {framesUsed && framesUsed > 1 ? (
        <Text variant="caption" tone="text2">
          {t('device.photo.framesUsed', { count: framesUsed })}
        </Text>
      ) : null}
      {likely ? <Text tone="text2">{t('device.photo.likelyHint')}</Text> : null}
      {outcome.status === 'unsure' && chargeText ? <Text tone="text2">{t('device.photo.chargeLine', { level: chargeText })}</Text> : null}
      {rangeHint}
      {outcome.status === 'recognized' && !charge ? (
        <Text tone="text2">{t('device.photo.noCharge')}</Text>
      ) : null}
      {outcome.status === 'recognized' ? (
        <Text variant="caption" tone="text2">
          {t('device.photo.otherType')}
        </Text>
      ) : null}
      <ChipGroup label={outcome.status === 'recognized' ? t('device.photo.otherType') : t('device.type')}>
        {choices.map((k) => (
          <Chip key={k} label={kindName(k)} selected={kind === k} onPress={() => onKind(k)} />
        ))}
      </ChipGroup>
      <View style={styles.actions}>
        <Button label={t('common.next')} onPress={onNext} disabled={kind === null} />
        {charge ? fixButton : null}
        {retryButton}
      </View>
      {outcome.status === 'unsure' && server ? <ServerButton server={server} /> : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', marginLeft: -space.sm },
  start: { alignSelf: 'flex-start' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs, alignItems: 'center' },
  workingRow: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  thumb: { width: '100%', aspectRatio: 4 / 3, borderRadius: radius.card },
});
