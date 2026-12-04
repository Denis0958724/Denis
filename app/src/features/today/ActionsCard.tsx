import { Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';
import Svg, { Path } from 'react-native-svg';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Text } from '@/components/ui/Text';
import type { Device, Plan, PlanAction } from '@/domain/types';
import type { Language } from '@/features/settings/store';
import { formatDuration, formatPercent } from '@/i18n/format';
import { Icon } from '@/icons/Icon';
import { fmtHm } from '@/planner';
import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius, space } from '@/theme/tokens';

import { isDone, useDoneMarks } from './doneStore';
import { deviceDisplayName } from '@/features/devices/displayName';

const MAX_ACTIONS = 3;
const SOON_MS = 5 * 60_000;

export interface ActionsCardProps {
  plan: Plan | null;
  devices: Device[];
  now: number;
  lang: Language;
  onAddDevice: () => void;
}

function Check({ checked }: { checked: boolean }) {
  const { colors } = useTheme();
  return (
    <View
      style={[
        styles.box,
        { borderColor: checked ? colors.success : colors.text2, backgroundColor: checked ? colors.success : 'transparent' },
      ]}
    >
      {checked ? (
        <Svg width={16} height={16} viewBox="0 0 24 24" aria-hidden>
          <Path d="M5 12.5l4.5 4.5L19 7.5" stroke={colors.surface} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" fill="none" />
        </Svg>
      ) : null}
    </View>
  );
}

export function ActionsCard({ plan, devices, now, lang, onAddDevice }: ActionsCardProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const marks = useDoneMarks((s) => s.marks);
  const toggle = useDoneMarks((s) => s.toggle);

  if (devices.length === 0) {
    return (
      <Card>
        <Text variant="h2" role="heading">
          {t('today.actionsTitle')}
        </Text>
        <Text tone="text2">{t('today.noDevices')}</Text>
        <Button
          label={t('today.addDevice')}
          onPress={onAddDevice}
          icon={<Icon name="camera" size={20} color={colors.onPrimary} />}
          style={styles.cta}
        />
      </Card>
    );
  }

  const name = (id: string) => {
    const d = devices.find((x) => x.id === id);
    return d ? deviceDisplayName(d, t) : '';
  };
  const actions = (plan?.actions ?? []).slice(0, MAX_ACTIONS);
  const warning = plan?.warnings[0];

  const describe = (a: PlanAction) => {
    const title = t(`plan.action.${a.kind}`, { device: name(a.deviceId) });
    const details: string[] = [];
    if (a.at && Date.parse(a.at) - now > SOON_MS) details.push(t('today.atTime', { time: fmtHm(Date.parse(a.at)) }));
    if (a.kind === 'charge' && a.targetLevel !== undefined)
      details.push(t('plan.detail.chargeTo', { level: formatPercent(a.targetLevel, lang) }));
    if (a.kind === 'charge' && a.durationMin) details.push(t('plan.detail.takes', { duration: formatDuration(a.durationMin, lang) }));
    // Planner params already carry device names and an optional i18next context ("tomorrow").
    const reason = t(a.reasonKey, a.reasonParams);
    return { title, meta: details.join(', '), reason };
  };

  return (
    <Card>
      <Text variant="h2" role="heading">
        {t('today.actionsTitle')}
      </Text>
      {actions.length === 0 ? <Text tone="text2">{t('today.nothingToDo')}</Text> : null}
      {actions.map((a, i) => {
        const d = describe(a);
        const done = isDone(marks, a, now);
        return (
          <View
            key={a.id}
            style={[styles.action, i < actions.length - 1 ? { borderBottomWidth: 1, borderBottomColor: colors.border } : null]}
          >
            <View style={styles.actionText}>
              <Text variant="bodyStrong" tone={done ? 'text2' : 'text'} style={done ? styles.doneText : null}>
                {d.title}
              </Text>
              {d.meta ? (
                <Text variant="caption" tone="text2" tabular>
                  {d.meta}
                </Text>
              ) : null}
              <Text variant="caption" tone="text2">
                {d.reason}
              </Text>
            </View>
            <Pressable
              role="checkbox"
              aria-checked={done}
              accessibilityLabel={`${t('today.markDone')}: ${d.title}`}
              onPress={() => toggle(a, now)}
              style={styles.checkHit}
            >
              <Check checked={done} />
            </Pressable>
          </View>
        );
      })}
      {warning ? (
        <View style={[styles.warning, { backgroundColor: colors.warningSoft }]}>
          <Text variant="caption">{t(warning.key, warning.params)}</Text>
        </View>
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  cta: { alignSelf: 'flex-start' },
  action: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingVertical: space.sm },
  actionText: { flex: 1, gap: space.xxs },
  doneText: { textDecorationLine: 'line-through' },
  checkHit: {
    width: layout.minTouchTarget,
    height: layout.minTouchTarget,
    alignItems: 'center',
    justifyContent: 'center',
  },
  warning: { borderRadius: radius.card, paddingVertical: space.xs, paddingHorizontal: space.sm },
  box: { width: 24, height: 24, borderRadius: radius.sm, borderWidth: 1.5, alignItems: 'center', justifyContent: 'center' },
});
