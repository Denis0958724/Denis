// Component gallery for design review. Only available in development builds.
import { Redirect } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Banner, OfflineBanner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { ChargeBar } from '@/components/ui/ChargeBar';
import { DayStrip } from '@/components/ui/DayStrip';
import { ListRow } from '@/components/ui/ListRow';
import { Screen } from '@/components/ui/Screen';
import { SegmentedControl } from '@/components/ui/SegmentedControl';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import type { ScheduleSlot } from '@/domain/types';
import { useSettings } from '@/features/settings/store';
import { formatPercent } from '@/i18n/format';
import { Icon } from '@/icons/Icon';
import { useTheme } from '@/theme/ThemeProvider';
import { space, type TypeVariant } from '@/theme/tokens';

const sample: ScheduleSlot[] = [
  { start: '00:00', end: '04:00', state: 'on' },
  { start: '04:00', end: '08:00', state: 'off' },
  { start: '08:00', end: '12:00', state: 'on' },
  { start: '12:00', end: '14:00', state: 'maybe' },
  { start: '14:00', end: '18:00', state: 'off' },
  { start: '18:00', end: '24:00', state: 'on' },
];

const variants: TypeVariant[] = ['display', 'h1', 'h2', 'h3', 'body', 'bodyStrong', 'caption', 'micro'];

export default function DevUi() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const lang = useSettings((s) => s.language);
  const [segment, setSegment] = useState<'today' | 'tomorrow' | 'week'>('today');

  if (!__DEV__) return <Redirect href="/" />;

  return (
    <Screen>
      <OfflineBanner text={t('network.offline', { time: '14:05' })} />
      {variants.map((v) => (
        <Text key={v} variant={v} tabular={v === 'display'}>
          {v === 'display' ? '2:14' : `${v} · ${t('power.off')} 16:00`}
        </Text>
      ))}
      <SegmentedControl
        accessibilityLabel={t('tabs.schedule')}
        value={segment}
        onChange={setSegment}
        segments={[
          { value: 'today', label: t('tabs.today') },
          { value: 'tomorrow', label: t('common.next') },
          { value: 'week', label: t('tabs.schedule') },
        ]}
      />
      <Card size="block" tone="powerOnSoft">
        <Text variant="h2">{t('power.on')}</Text>
        <DayStrip slots={sample} nowMinutes={13 * 60 + 5} onPress={() => undefined} />
      </Card>
      <Card size="block" tone="powerOffSoft">
        <Text variant="h2">{t('power.off')}</Text>
        <DayStrip slots={sample} nowMinutes={15 * 60} />
      </Card>
      <Card accentLeft="warning">
        <Text variant="h3">{t('tabs.schedule')}</Text>
        <DayStrip slots={sample} showLabels={false} height={20} />
      </Card>
      <Banner tone="danger" showAlertIcon title={t('power.off')} body={t('dayStrip.offWindow', { start: '16:00', end: '20:00' })} />
      <Banner tone="warning" title={t('tabs.schedule')} body={t('dayStrip.maybeWindow', { start: '12:00', end: '14:00' })} actionLabel={t('common.refresh')} onAction={() => undefined} />
      <View style={styles.row}>
        <Button label={t('common.save')} onPress={() => undefined} />
        <Button label={t('common.cancel')} variant="secondary" onPress={() => undefined} />
        <Button label={t('common.back')} variant="text" onPress={() => undefined} />
      </View>
      <Button
        label={t('tabs.devices')}
        icon={<Icon name="camera" color={colors.onPrimary} size={20} />}
        onPress={() => undefined}
        stretch
      />
      <Card>
        {[0.05, 0.2, 0.62, 1].map((level) => (
          <View key={level} style={styles.charge}>
            <Text tabular>{formatPercent(level, lang)}</Text>
            <ChargeBar level={level} accessibilityLabel={formatPercent(level, lang)} />
          </View>
        ))}
        <ChargeBar level={0.6} range={{ min: 0.5, max: 0.75 }} accessibilityLabel="50-75" />
      </Card>
      <Card>
        <ListRow label={t('settings.language')} value={t('settings.languageUk')} onPress={() => undefined} />
        <ListRow label={t('settings.theme')} value={t('settings.themeAuto')} onPress={() => undefined} last />
      </Card>
      <Skeleton height={20} width="60%" />
      <Skeleton height={56} rounded="card" />
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: space.xs, flexWrap: 'wrap' },
  charge: { gap: space.xxs },
});
