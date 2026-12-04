// "Вкажіть заряд" (Denis's decision, 02_ДИЗАЙН.md 6.3): what the user sees on the device when the photo gave no
// charge, an unsure one, or the user wants to correct it. One panel, one "Зберегти", no icons but the drawn LEDs.
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Chip, ChipGroup } from '@/components/ui/Chip';
import { Slider } from '@/components/ui/Slider';
import { Text } from '@/components/ui/Text';
import { TextField } from '@/components/ui/TextField';
import type { Language } from '@/features/settings/store';
import { formatPercent } from '@/i18n/format';
import type { ChargeReading } from '@/ml/types';
import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius, space } from '@/theme/tokens';

import {
  cleanDisplayText,
  initialSheet,
  LED_TOTALS,
  setTotal,
  sheetAnswer,
  tapLed,
  unknownAnswer,
  type SheetAnswer,
  type SheetMode,
} from './chargeSheetState';
import { formatCharge } from './result';

export interface ChargeSheetProps {
  /** What the charge model read, if anything: its variant is chosen and filled in. */
  reading: ChargeReading | null;
  /** The level saved before, where the slider starts. */
  previousLevel?: number;
  lang: Language;
  onSave: (answer: SheetAnswer) => void;
  /** Explicit server recognition of the photo (T-018c); absent when there is no photo to send. */
  server?: ServerAction;
}

/** The "Розпізнати на сервері" button: the photo leaves the device only when it is pressed. */
export interface ServerAction {
  onPress: () => void;
  busy: boolean;
  /** i18n key of what happened last time (no connection, unavailable, not sure), or null. */
  messageKey: string | null;
}

const MODES: SheetMode[] = ['leds', 'display', 'hidden'];

/** The server button with the line that says what happens to the photo, and the result of the last try. */
export function ServerButton({ server }: { server: ServerAction }) {
  const { t } = useTranslation();
  return (
    <View style={styles.section}>
      <Button
        label={server.busy ? t('device.photo.serverBusy') : t('device.photo.server')}
        variant="secondary"
        busy={server.busy}
        onPress={server.onPress}
      />
      <Text variant="caption" tone="text2">
        {t('device.photo.serverNote')}
      </Text>
      {server.messageKey ? (
        <Text tone="text2" role="status">
          {t(server.messageKey)}
        </Text>
      ) : null}
    </View>
  );
}

export function ChargeSheet({ reading, previousLevel, lang, onSave, server }: ChargeSheetProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const [state, setState] = useState(() => initialSheet(reading, previousLevel));
  const answer = sheetAnswer(state);
  const displayInvalid = state.mode === 'display' && state.displayText !== '' && answer === null;

  return (
    <Card>
      <Text variant="h2" role="heading">
        {t('chargeSheet.title')}
      </Text>
      <Text tone="text2">{t('chargeSheet.question')}</Text>
      <ChipGroup label={t('chargeSheet.question')}>
        {MODES.map((m) => (
          <Chip key={m} label={t(`chargeSheet.mode.${m}`)} selected={state.mode === m} onPress={() => setState((s) => ({ ...s, mode: m }))} />
        ))}
      </ChipGroup>

      {state.mode === 'leds' ? (
        <View style={styles.section}>
          <Text tone="text2">{t('chargeSheet.totalLabel')}</Text>
          <ChipGroup label={t('chargeSheet.totalLabel')}>
            {LED_TOTALS.map((n) => (
              <Chip key={n} label={String(n)} selected={state.total === n} onPress={() => setState((s) => setTotal(s, n))} />
            ))}
          </ChipGroup>
          <Text tone="text2">{t('chargeSheet.litLabel')}</Text>
          <View
            role="radiogroup"
            accessibilityLabel={t('chargeSheet.litA11y', { lit: state.lit, total: state.total })}
            style={styles.leds}
          >
            {Array.from({ length: state.total }, (_, i) => {
              const lit = i < state.lit;
              const blinking = lit && state.blinking && i === state.lit - 1;
              return (
                <Pressable
                  key={i}
                  role="radio"
                  aria-checked={i === state.lit - 1}
                  accessibilityLabel={t('chargeSheet.ledA11y', { n: i + 1, total: state.total })}
                  onPress={() => setState((s) => tapLed(s, i))}
                  style={({ focused }: { pressed: boolean; focused?: boolean }) => [
                    styles.ledHit,
                    focused ? { borderColor: colors.text } : null,
                  ]}
                >
                  <View
                    style={[
                      styles.led,
                      // An unlit light is still a target to tap: its outline uses text2 (above 3:1 on the card in
                      // both themes), the plain border colour was about 1.4:1 and nearly invisible.
                      { borderColor: lit ? colors.primary : colors.text2, backgroundColor: lit ? colors.primary : colors.surface2 },
                      blinking ? styles.blinking : null,
                    ]}
                  />
                </Pressable>
              );
            })}
          </View>
          {state.lit > 0 ? (
            <Chip
              role="checkbox"
              label={t('chargeSheet.blinking')}
              selected={state.blinking}
              onPress={() => setState((s) => ({ ...s, blinking: !s.blinking }))}
            />
          ) : null}
        </View>
      ) : null}

      {state.mode === 'display' ? (
        <View style={styles.section}>
          <TextField
            label={t('chargeSheet.displayLabel')}
            value={state.displayText}
            onChangeText={(v) => setState((s) => ({ ...s, displayText: cleanDisplayText(v) }))}
            keyboardType="number-pad"
            suffix="%"
            maxLength={3}
            error={displayInvalid ? t('chargeSheet.displayError') : null}
          />
        </View>
      ) : null}

      {state.mode === 'hidden' ? (
        <View style={styles.section}>
          <Text tone="text2">{t('chargeSheet.sliderLabel')}</Text>
          <Slider
            value={state.slider}
            onChange={(v) => setState((s) => ({ ...s, slider: v }))}
            accessibilityLabel={t('chargeSheet.sliderLabel')}
            valueText={formatPercent(state.slider, lang)}
          />
          <Text variant="bodyStrong" tabular>
            {formatPercent(state.slider, lang)}
          </Text>
          <Button label={t('chargeSheet.unknown')} variant="secondary" onPress={() => onSave(unknownAnswer())} />
          <Text variant="caption" tone="text2">
            {t('chargeSheet.unknownHint')}
          </Text>
        </View>
      ) : null}

      {answer && state.mode !== 'hidden' ? (
        <Text variant="bodyStrong" tabular>
          {/* A number read off a screen is exact; lights are only "about". */}
          {t(state.mode === 'display' ? 'chargeSheet.resultExact' : 'chargeSheet.result', {
            level: formatCharge(answer.charge, lang),
          })}
        </Text>
      ) : null}
      <Button label={t('common.save')} disabled={!answer} onPress={() => answer && onSave(answer)} />
      {server ? <ServerButton server={server} /> : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  section: { gap: space.sm },
  leds: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  ledHit: {
    minWidth: layout.minTouchTarget,
    minHeight: layout.minTouchTarget,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: 'transparent',
  },
  led: { width: 28, height: 12, borderRadius: radius.round, borderWidth: 2 },
  blinking: { opacity: 0.45 },
});
