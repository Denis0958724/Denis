// Calm community signal strip on Today: lets a person report a sudden outage or restoration
// anonymously (POST /v1/outage/report) and immediately adapts their local charging plan.
import { StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import type { OutageReportState } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Text } from '@/components/ui/Text';
import { fmtHm } from '@/planner';
import { space } from '@/theme/tokens';

import type { ReportFeedback } from './useOutageStatus';

export interface OutageReportCardProps {
  offline: boolean;
  feedback: ReportFeedback;
  localReport: OutageReportState | null;
  localReportAt: number | null;
  onReport: (state: OutageReportState) => void;
  onClear?: () => void;
}

export function OutageReportCard({
  offline,
  feedback,
  localReport,
  localReportAt,
  onReport,
  onClear,
}: OutageReportCardProps) {
  const { t } = useTranslation();
  const sending = feedback === 'sending';

  const hintText =
    feedback === 'sent_off'
      ? t('today.reportSentOff')
      : feedback === 'sent_on'
        ? t('today.reportSentOn')
        : feedback === 'rate_limited'
          ? t('today.reportRateLimited')
          : feedback === 'error'
            ? t('today.reportError')
            : localReportAt !== null
              ? t('today.reportActiveAt', { time: fmtHm(localReportAt) })
              : t('today.reportHint');

  return (
    <Card tone="surface">
      <Text variant="bodyStrong">{t('today.reportTitle')}</Text>
      <View style={styles.buttons}>
        <Button
          label={t('today.reportOff')}
          variant={localReport === 'off' ? 'primary' : 'secondary'}
          disabled={sending}
          onPress={() => onReport('off')}
          style={styles.btn}
        />
        <Button
          label={t('today.reportOn')}
          variant={localReport === 'on' ? 'primary' : 'secondary'}
          disabled={sending}
          onPress={() => onReport('on')}
          style={styles.btn}
        />
      </View>
      <View style={styles.footer}>
        <Text variant="caption" tone="text2" role="status" style={styles.hint}>
          {offline && feedback === 'idle' && localReportAt === null ? t('today.reportOfflineHint') : hintText}
        </Text>
        {localReport !== null && onClear ? (
          <Button variant="text" label={t('today.reportClear')} onPress={onClear} />
        ) : null}
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  buttons: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: space.sm,
  },
  btn: {
    flexGrow: 1,
  },
  footer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.xs,
  },
  // A basis instead of flex: 1, so on a narrow phone the reset button wraps under the text
  // instead of squeezing it into a column of one or two words (BUG-025).
  hint: {
    flexGrow: 1,
    flexShrink: 1,
    flexBasis: 200,
  },
});
