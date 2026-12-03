// Add a device by photo, or update the charge of an existing one (T-018, 02_ДИЗАЙН.md 6.3).
// /device/photo          new device: type and charge from the photo, then the device form
// /device/photo?id=<id>  existing device: only the charge, then the same form
// The photo stays on the device and is deleted right after recognition.
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { Image, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Chip, ChipGroup } from '@/components/ui/Chip';
import { Screen } from '@/components/ui/Screen';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import type { DeviceKind, LevelSource } from '@/domain/types';
import { CameraCapture, type CapturedPhoto } from '@/features/devices/photo/CameraCapture';
import { ChargeSheet } from '@/features/devices/photo/ChargeSheet';
import type { SheetAnswer } from '@/features/devices/photo/chargeSheetState';
import { discardPhoto } from '@/features/devices/photo/discard';
import {
  formatCharge,
  formParams,
  kindInSentence,
  photoOutcome,
  type ChargeView,
  type PhotoOutcome,
} from '@/features/devices/photo/result';
import { catalog } from '@/features/devices/presets';
import { sampleFromLevelChange, useReadings } from '@/features/devices/readings';
import { useDevices } from '@/features/devices/store';
import { useSchedule } from '@/features/schedule/sync/useSchedule';
import { useSettings } from '@/features/settings/store';
import type { ChargeReading, DeviceGuess } from '@/ml/types';
import { useRecognizer } from '@/ml/useRecognizer';
import { radius, space } from '@/theme/tokens';

type Phase =
  | { name: 'capture' }
  | { name: 'working'; uri: string }
  | { name: 'result'; outcome: PhotoOutcome; reading: ChargeReading | null };

/** The charge as the user confirmed or corrected it in the "Вкажіть заряд" sheet. */
interface ConfirmedCharge {
  charge: ChargeView;
  levelSource: LevelSource;
}

/** The sheet opens by itself when the photo gave no usable charge (Denis's decision, 02_ДИЗАЙН.md 6.3). */
function needsSheet(outcome: PhotoOutcome): boolean {
  return outcome.status === 'failed' || (outcome.status !== 'charge' && outcome.charge === null);
}

/**
 * Dev builds only: /device/photo?devState=recognized|range|unsure|charge|failed shows that state without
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
  unsure: {
    guess: { kind: 'ups', confidence: 0.41, accepted: false, top3: [{ kind: 'ups', confidence: 0.41 }, { kind: 'router', confidence: 0.33 }, { kind: 'power_station', confidence: 0.2 }] },
    reading: null,
  },
  charge: { guess: null, reading: { mode: 'display', percent: { value: 30, min: 30, max: 30 }, confidence: 0.95 }, chargeOnly: true },
  failed: { guess: null, reading: null },
};

function devPhase(devState: string | undefined): Phase | null {
  const input = devState ? DEV_INPUTS[devState] : undefined;
  if (!input) return null;
  return { name: 'result', outcome: photoOutcome(input.guess, input.reading, input.chargeOnly), reading: input.reading };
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
  const { days } = useSchedule();
  const existing = deviceId ? devices.find((d) => d.id === deviceId) : undefined;
  const recognizer = useRecognizer();
  const [phase, setPhase] = useState<Phase>(devStart ?? { name: 'capture' });
  const [kind, setKind] = useState<DeviceKind | null>(
    devStart?.name === 'result' && devStart.outcome.status === 'recognized' ? devStart.outcome.kind : null,
  );
  const [sheetOpen, setSheetOpen] = useState(devStart?.name === 'result' ? needsSheet(devStart.outcome) : false);
  const [confirmed, setConfirmed] = useState<ConfirmedCharge | null>(null);
  const available = devState ? true : recognizer.available;
  const pending = useRef<string | null>(null);

  // Leaving the screen in the middle of recognition must not leave the photo behind.
  useEffect(
    () => () => {
      discardPhoto(pending.current);
      pending.current = null;
    },
    [],
  );

  const back = () => (router.canGoBack() ? router.back() : router.replace('/devices'));
  const kindName = (k: DeviceKind) => t(`device.kind.${k}`);
  const manual = () => router.replace(existing ? { pathname: '/device/edit', params: { id: existing.id } } : '/device/edit');

  const recognize = async ({ uri, frame }: CapturedPhoto) => {
    pending.current = uri;
    setPhase({ name: 'working', uri });
    const leds = existing?.catalogId ? (catalog.find((c) => c.id === existing.catalogId)?.leds ?? undefined) : undefined;
    const guess = existing ? null : await recognizer.device(uri);
    const reading = await recognizer.charge(uri, frame, leds);
    discardPhoto(uri);
    pending.current = null;
    const outcome = photoOutcome(guess, reading, Boolean(existing));
    setKind(outcome.status === 'recognized' ? outcome.kind : null);
    setConfirmed(null);
    setSheetOpen(needsSheet(outcome));
    setPhase({ name: 'result', outcome, reading });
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
      const updated = {
        ...existing,
        level: answer.charge.level,
        levelAt: new Date().toISOString(),
        levelSource: answer.levelSource,
      };
      const sample = sampleFromLevelChange(existing, updated, devices.map((d) => (d.id === existing.id ? updated : d)), days);
      if (sample) addReading(sample);
      updateDevice(existing.id, { level: updated.level, levelAt: updated.levelAt, levelSource: updated.levelSource });
      router.replace('/devices');
      return;
    }
    setConfirmed(answer);
    if (phase.name === 'result' && phase.outcome.status === 'failed') toForm(answer.charge, answer.levelSource);
  };

  const retry = () => {
    setKind(null);
    setConfirmed(null);
    setSheetOpen(false);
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
      ) : available === false && existing ? (
        // No recognition on this device yet: the user can still say what the indicator shows.
        <ChargeSheet reading={null} previousLevel={existing.level} lang={lang} onSave={saveCharge} />
      ) : available === false ? (
        <Card>
          <Text variant="h3">{t('device.photo.unavailableTitle')}</Text>
          <Text tone="text2">{t('device.photo.unavailableBody')}</Text>
          <Button label={t('device.addManual')} onPress={manual} style={styles.start} />
        </Card>
      ) : phase.name === 'capture' ? (
        <CameraCapture onPhoto={recognize} />
      ) : phase.name === 'working' ? (
        <Card accessibilityLabel={t('device.photo.working')}>
          <Image source={{ uri: phase.uri }} style={styles.thumb} resizeMode="cover" accessibilityIgnoresInvertColors />
          <Text tone="text2">{t('device.photo.working')}</Text>
          <Skeleton height={24} width="70%" />
          <Skeleton height={18} width="45%" />
        </Card>
      ) : sheetOpen ? (
        <ChargeSheet reading={phase.reading} previousLevel={existing?.level} lang={lang} onSave={saveCharge} />
      ) : (
        <Result
          outcome={
            confirmed && phase.outcome.status !== 'failed' ? { ...phase.outcome, charge: confirmed.charge } : phase.outcome
          }
          kind={kind}
          onKind={setKind}
          kindName={kindName}
          lang={lang}
          onNext={() => next(phase.outcome)}
          onManual={manual}
          onRetry={retry}
          onFix={() => setSheetOpen(true)}
        />
      )}
    </Screen>
  );
}

interface ResultProps {
  outcome: PhotoOutcome;
  kind: DeviceKind | null;
  onKind: (kind: DeviceKind) => void;
  kindName: (kind: DeviceKind) => string;
  lang: 'uk' | 'en';
  onNext: () => void;
  onManual: () => void;
  onRetry: () => void;
  /** Opens the "Вкажіть заряд" sheet to correct the charge in one tap. */
  onFix: () => void;
}

function Result({ outcome, kind, onKind, kindName, lang, onNext, onManual, onRetry, onFix }: ResultProps) {
  const { t } = useTranslation();
  const retryButton = <Button label={t('device.photo.retry')} variant="text" onPress={onRetry} />;
  const fixButton = <Button label={t('device.photo.fix')} variant="secondary" onPress={onFix} />;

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
  const chargeText = charge ? formatCharge(charge, lang) : null;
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
  const heading =
    outcome.status === 'recognized' && kind
      ? chargeText
        ? t('device.photo.recognized', { kind: kindInSentence(kindName(kind), lang), level: chargeText })
        : t('device.photo.recognizedKind', { kind: kindInSentence(kindName(kind), lang) })
      : t('device.photo.unsure');

  return (
    <Card>
      <Text variant="h2" role="heading">
        {heading}
      </Text>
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
    </Card>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', marginLeft: -space.sm },
  start: { alignSelf: 'flex-start' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs, alignItems: 'center' },
  thumb: { width: '100%', aspectRatio: 4 / 3, borderRadius: radius.sm },
});
