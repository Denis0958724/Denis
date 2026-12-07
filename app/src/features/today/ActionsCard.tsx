import { Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Text } from '@/components/ui/Text';
import type { Device, Plan, PlanAction } from '@/domain/types';
import { deviceDisplayName } from '@/features/devices/displayName';
import type { Language } from '@/features/settings/store';
import { formatDuration, formatPercent } from '@/i18n/format';
import { Icon } from '@/icons/Icon';
import { fmtHm } from '@/planner';
import { useTheme } from '@/theme/ThemeProvider';
import { layout, space } from '@/theme/tokens';

import { isDone, useDoneMarks } from './doneStore';

const MAX_ACTIONS = 3;
const SOON_MS = 5 * 60_000;

export interface ActionsCardProps {
  plan: Plan | null;
  devices: Device[];
  now: number;
  lang: Language;
  onAddDevice: () => void;
}

/** Sharp architectural square state indicator (solid inner block when done; no generic checkmarks). */
function DoneStamp({ checked }: { checked: boolean }) {
  const { colors } = useTheme();
  return (
    <View
      style={[
        styles.box,
        {
          borderColor: checked ? colors.success : colors.text2,
          backgroundColor: checked ? colors.surface2 : 'transparent',
        },
      ]}
    >
      {checked ? <View style={[styles.stampCore, { backgroundColor: colors.success }]} /> : null}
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
        const stepCode = String(i + 1).padStart(2, '0');
        return (
          <View
            key={a.id}
            style={[styles.action, i < actions.length - 1 ? { borderBottomWidth: 1, borderBottomColor: colors.border } : null]}
          >
            <View
              style={[
                styles.stepBadge,
                {
                  borderColor: done ? colors.border : colors.text2,
                  backgroundColor: done ? 'transparent' : colors.surface2,
                },
              ]}
              aria-hidden
            >
              <Text variant="micro" tone={done ? 'text3' : 'text'} tabular>
                {stepCode}
              </Text>
            </View>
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
              <DoneStamp checked={done} />
            </Pressable>
          </View>
        );
      })}
      {warning ? (
        <View style={[styles.warning, { backgroundColor: colors.warningSoft, borderColor: colors.warning }]}>
          <Text variant="caption">{t(warning.key, warning.params)}</Text>
        </View>
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  cta: { alignSelf: 'flex-start' },
  action: { flexDirection: 'row', alignItems: 'flex-start', gap: space.sm, paddingVertical: space.sm },
  stepBadge: {
    width: 28,
    height: 24,
    marginTop: 2,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  actionText: { flex: 1, gap: space.xxs },
  doneText: { textDecorationLine: 'line-through' },
  checkHit: {
    width: layout.minTouchTarget,
    height: layout.minTouchTarget,
    marginTop: -space.xs,
    marginRight: -space.xs,
    alignItems: 'center',
    justifyContent: 'center',
  },
  warning: { borderWidth: 1, paddingVertical: space.xs, paddingHorizontal: space.sm },
  box: { width: 22, height: 22, borderWidth: 2, alignItems: 'center', justifyContent: 'center' },
  stampCore: { width: 10, height: 10 },
});
