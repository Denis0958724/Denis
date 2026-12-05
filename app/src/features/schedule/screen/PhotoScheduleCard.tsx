// Photo of a schedule table -> server-side parser (model 3) -> preview -> explicit save as a local
// "photo" day (T-089a). The photo leaves the device only after the user confirms; the server
// parses it, returns the days and does not store the photo.
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';
import type { TFunction } from 'i18next';

import { ApiError, NetworkError } from '@/api/client';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import type { ScheduleDay, ScheduleSlot } from '@/domain/types';
import { formatPercent } from '@/i18n/format';
import type { LocationKey } from '@/features/schedule/sync/cache';
import { useSettings } from '@/features/settings/store';
import { formatShortDate } from './helpers';
import { radius, space } from '@/theme/tokens';

import { buildPhotoDays, previewDays, summarizeSlots, type PhotoParseResult } from '../photo/photoSchedule';
import { pickSchedulePhoto } from '../photo/picker';
import { inferSchedulePhoto } from '../photo/serverPhoto';

type Step = 'idle' | 'consent' | 'busy' | 'preview' | 'saved' | 'error';
type ErrorKind = 'network' | 'model' | 'server' | 'empty' | 'offline' | 'queue';

export interface PhotoScheduleCardProps {
  location: LocationKey;
  offline: boolean;
  onSaveDays: (days: ScheduleDay[]) => void;
}

function windowsLine(slots: readonly ScheduleSlot[]): string {
  return slots.map((slot) => `${slot.start}\u2013${slot.end}`).join(', ');
}

/** Known parser notes become short human lines; unknown ones stay as they are (data, not commands). */
function noteLines(notes: readonly string[], t: TFunction): string[] {
  return notes.slice(0, 4).map((note) => {
    if (note.startsWith('date_from_text=')) return t('schedulePhoto.noteDateFromText', { value: note.slice('date_from_text='.length) });
    if (note === 'date_from_fetch') return t('schedulePhoto.noteDateFromFetch');
    if (note === 'table_not_found') return t('schedulePhoto.noteTableNotFound');
    const cards = /^cards=(\d+)$/.exec(note);
    if (cards) return t('schedulePhoto.noteCards', { n: cards[1] });
    const clusters = /^clusters=(\d+)$/.exec(note);
    if (clusters) return t('schedulePhoto.noteClusters', { n: clusters[1] });
    return note;
  });
}

export function PhotoScheduleCard({ location, offline, onSaveDays }: PhotoScheduleCardProps) {
  const { t } = useTranslation();
  const lang = useSettings((s) => s.language);
  const [step, setStep] = useState<Step>('idle');
  const [result, setResult] = useState<PhotoParseResult | null>(null);
  const [errorKind, setErrorKind] = useState<ErrorKind>('server');

  const close = () => {
    setStep('idle');
    setResult(null);
  };

  const fail = (kind: ErrorKind) => {
    setErrorKind(kind);
    setStep('error');
  };

  const upload = async () => {
    setStep('busy');
    try {
      const uri = await pickSchedulePhoto();
      if (!uri) {
        setStep('consent');
        return;
      }
      const answer = await inferSchedulePhoto(uri);
      if (answer.result.days.length === 0) {
        fail('empty');
        return;
      }
      if (previewDays(answer.result, location.queue).length === 0) {
        fail('queue');
        return;
      }
      setResult(answer.result);
      setStep('preview');
    } catch (e) {
      if (e instanceof NetworkError) {
        fail('network');
      } else if (e instanceof ApiError) {
        const modelMissing = e.status === 503 && (e.code === 'model_missing' || e.code === 'infer_not_configured');
        fail(modelMissing ? 'model' : 'server');
      } else {
        fail('empty');
      }
    }
  };

  const start = () => {
    if (offline) {
      fail('offline');
      return;
    }
    setStep('consent');
  };

  const save = () => {
    if (!result) return;
    onSaveDays(buildPhotoDays(result, location, new Date().toISOString()));
    setStep('saved');
  };

  if (step === 'idle') {
    return <Button variant="secondary" label={t('schedule.photoButton')} onPress={start} />;
  }

  if (step === 'consent') {
    return (
      <Banner
        tone="neutral"
        title={t('schedulePhoto.consentTitle')}
        body={t('schedulePhoto.consentBody')}
        actionLabel={t('schedulePhoto.choose')}
        onAction={upload}
        onDismiss={close}
      />
    );
  }

  if (step === 'busy') {
    return (
      <Card>
        <Text variant="bodyStrong">{t('schedulePhoto.busyTitle')}</Text>
        <Text tone="text2">{t('schedulePhoto.busyBody')}</Text>
        <Skeleton height={80} rounded="card" />
      </Card>
    );
  }

  if (step === 'error') {
    const title = t(`schedulePhoto.error.${errorKind}.title`);
    const body = t(`schedulePhoto.error.${errorKind}.body`, { queue: location.queue });
    return (
      <Banner
        tone={errorKind === 'offline' ? 'neutral' : 'warning'}
        title={title}
        body={body}
        actionLabel={errorKind === 'offline' ? undefined : t('schedulePhoto.retry')}
        onAction={errorKind === 'offline' ? undefined : upload}
        onDismiss={close}
      />
    );
  }

  if (step === 'saved') {
    return (
      <Banner
        tone="neutral"
        title={t('schedulePhoto.savedTitle')}
        body={t('schedulePhoto.savedBody')}
        onDismiss={close}
      />
    );
  }

  if (!result) {
    return null;
  }

  const userDays = previewDays(result, location.queue);
  const lowConfidence = result.cellConfidenceMin !== null && result.cellConfidenceMin < 0.5;
  return (
    <Card>
      <Text variant="h3" role="heading">
        {t('schedulePhoto.previewTitle')}
      </Text>
      <Text tone="text2">{t('schedulePhoto.previewBody')}</Text>
      <Text variant="caption" tone="text2" tabular>
        {t('schedulePhoto.previewQueue', { queue: location.queue })}
      </Text>
      {result.cellConfidenceMin !== null ? (
        <Text variant="caption" tone={lowConfidence ? 'text' : 'text2'} tabular>
          {lowConfidence
            ? t('schedulePhoto.confidenceLow', { value: formatPercent(result.cellConfidenceMin, lang) })
            : t('schedulePhoto.confidence', { value: formatPercent(result.cellConfidenceMin, lang) })}
        </Text>
      ) : null}
      <View style={styles.days}>
        {userDays.slice(0, 5).map((day) => {
          const summary = summarizeSlots(day.slots);
          return (
            <View key={day.date} style={styles.day}>
              <Text variant="bodyStrong" tabular>
                {formatShortDate(day.date, lang)}
              </Text>
              {summary.on.length > 0 ? (
                <Text variant="caption" tabular>
                  {`${t('schedulePhoto.windowsOn')}: ${windowsLine(summary.on)}`}
                </Text>
              ) : null}
              {summary.off.length > 0 ? (
                <Text variant="caption" tabular>
                  {`${t('schedulePhoto.windowsOff')}: ${windowsLine(summary.off)}`}
                </Text>
              ) : null}
              {summary.maybe.length > 0 ? (
                <Text variant="caption" tone="text2" tabular>
                  {`${t('schedulePhoto.windowsMaybe')}: ${windowsLine(summary.maybe)}`}
                </Text>
              ) : null}
            </View>
          );
        })}
        {userDays.length > 5 ? (
          <Text variant="caption" tone="text3">
            {t('schedulePhoto.moreDays', { n: userDays.length - 5 })}
          </Text>
        ) : null}
      </View>
      {result.notes.length > 0 ? (
        <View style={styles.notes}>
          <Text variant="caption" tone="text3">
            {t('schedulePhoto.notesTitle')}
          </Text>
          {noteLines(result.notes, t).map((line) => (
            <Text key={line} variant="caption" tone="text3">
              {line}
            </Text>
          ))}
        </View>
      ) : null}
      <View style={styles.actions}>
        <Button label={t('schedulePhoto.save')} onPress={save} />
        <Button label={t('schedulePhoto.again')} variant="secondary" onPress={upload} />
        <Button label={t('common.cancel')} variant="text" onPress={close} />
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  days: { gap: space.sm },
  day: { gap: space.xxs, borderWidth: 1, borderColor: 'transparent', borderRadius: radius.sm },
  notes: { gap: space.xxs },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs, alignItems: 'center' },
});
