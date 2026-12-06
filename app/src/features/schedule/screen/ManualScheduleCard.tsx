// Calm 24-hour tap-to-edit manual schedule editor for manual/photo/offline regions (T-069).
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { FadeIn } from '@/components/ui/FadeIn';
import { Text } from '@/components/ui/Text';
import type { ScheduleDay, SlotState } from '@/domain/types';
import {
  buildManualDay,
  cycleHourState,
  defaultHourStates,
  hasSubHourSlots,
  slotsToHourStates,
} from '@/features/schedule/manual/manualSchedule';
import type { LocationKey } from '@/features/schedule/sync/cache';
import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius, space } from '@/theme/tokens';

export interface ManualScheduleCardProps {
  location: LocationKey;
  targetDate: string;
  dayTitle: string;
  currentDay: ScheduleDay | null;
  hasManualOverride: boolean;
  onSave: (day: ScheduleDay) => void;
  onRemove?: () => void;
}

export function ManualScheduleCard({
  location,
  targetDate,
  dayTitle,
  currentDay,
  hasManualOverride,
  onSave,
  onRemove,
}: ManualScheduleCardProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const [open, setOpen] = useState(false);
  const [hours, setHours] = useState<SlotState[]>(() => slotsToHourStates(currentDay?.slots));

  const openEditor = () => {
    setHours(slotsToHourStates(currentDay?.slots));
    setOpen(true);
  };

  const toggleHour = (h: number) => {
    setHours((prev) => prev.map((s, idx) => (idx === h ? cycleHourState(s) : s)));
  };

  const handleSave = () => {
    onSave(buildManualDay(location, targetDate, hours, new Date().toISOString()));
    setOpen(false);
  };

  const handleRemove = () => {
    onRemove?.();
    setOpen(false);
  };

  if (!open) {
    return (
      <View style={styles.collapsed}>
        <Button
          variant="secondary"
          label={hasManualOverride ? t('schedule.manualEditButton') : t('schedule.manualButton')}
          onPress={openEditor}
        />
      </View>
    );
  }

  return (
    <FadeIn>
      <Card tone="surface">
      <Text variant="h3" role="heading">
        {t('schedule.manualTitle', { day: dayTitle })}
      </Text>
      <Text variant="caption" tone="text2">
        {t('schedule.manualHint')}
      </Text>
      {hasSubHourSlots(currentDay?.slots) ? (
        <Text variant="caption" tone="text2">
          {t('schedule.manualHourStepNote')}
        </Text>
      ) : null}

      <View style={styles.grid}>
        {hours.map((state, h) => {
          const hourStr = String(h).padStart(2, '0');
          const nextHourStr = String(h + 1).padStart(2, '0');
          const bg =
            state === 'off'
              ? colors.powerOffSoft
              : state === 'maybe'
                ? colors.warningSoft
                : colors.surface2;
          const borderColor =
            state === 'off' ? colors.powerOff : state === 'maybe' ? colors.warning : colors.border;
          const fg = colors.text;
          const stateLabel =
            state === 'off'
              ? t('schedule.manualShortOff')
              : state === 'maybe'
                ? t('schedule.manualShortMaybe')
                : t('schedule.manualShortOn');
          const stateFull =
            state === 'off'
              ? t('schedule.stateOff')
              : state === 'maybe'
                ? t('schedule.stateMaybe')
                : t('schedule.stateOn');

          return (
            <Pressable
              key={h}
              role="button"
              accessibilityLabel={t('schedule.manualCellA11y', {
                start: `${hourStr}:00`,
                end: `${nextHourStr}:00`,
                state: stateFull,
              })}
              onPress={() => toggleHour(h)}
              style={({ focused }: { pressed: boolean; focused?: boolean }) => [
                styles.cell,
                {
                  backgroundColor: bg,
                  borderColor: focused ? colors.text : borderColor,
                },
              ]}
            >
              <Text variant="bodyStrong" tabular style={{ color: fg }}>
                {hourStr}
              </Text>
              <Text variant="micro" style={{ color: fg }} numberOfLines={1}>
                {stateLabel}
              </Text>
            </Pressable>
          );
        })}
      </View>

      <View style={styles.actions}>
        <Button label={t('common.save')} onPress={handleSave} />
        <Button variant="secondary" label={t('schedule.manualReset')} onPress={() => setHours(defaultHourStates())} />
        <Button variant="text" label={t('common.cancel')} onPress={() => setOpen(false)} />
        {hasManualOverride && onRemove ? (
          <Button variant="text" label={t('schedule.manualRemove')} onPress={handleRemove} />
        ) : null}
      </View>
      </Card>
    </FadeIn>
  );
}

const styles = StyleSheet.create({
  collapsed: {
    alignSelf: 'stretch',
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: space.xs,
  },
  cell: {
    minWidth: 68,
    flexBasis: '22%',
    flexGrow: 1,
    minHeight: layout.minTouchTarget,
    paddingVertical: space.xs,
    paddingHorizontal: space.xs,
    borderRadius: radius.sm,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  actions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: space.sm,
    alignItems: 'center',
  },
});
