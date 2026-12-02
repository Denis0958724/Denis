import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Linking, Pressable, StyleSheet, TextInput, View } from 'react-native';

import { Button } from '@/components/ui/Button';
import { Text } from '@/components/ui/Text';
import { useTheme } from '@/theme/ThemeProvider';
import { fonts, layout, radius, space } from '@/theme/tokens';

import { filterQueues, normalizeManualQueue } from './helpers';

export interface ManualQueuePickerProps {
  queues: string[];
  selectedQueue: string | null;
  sourceUrl?: string | null;
  onSelectQueue: (queue: string | null) => void;
}

export function ManualQueuePicker({ queues, selectedQueue, sourceUrl, onSelectQueue }: ManualQueuePickerProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const [filterText, setFilterText] = useState('');
  const [manualInput, setManualInput] = useState(selectedQueue ?? '');
  const [inputError, setInputError] = useState<string | null>(null);

  const visibleQueues = useMemo(() => filterQueues(queues, filterText), [queues, filterText]);

  const inputStyle = [
    styles.input,
    {
      backgroundColor: colors.surface2,
      borderColor: inputError ? colors.danger : colors.border,
      color: colors.text,
      fontFamily: fonts.regular,
    },
  ];

  const handleManualChange = (text: string) => {
    setManualInput(text);
    if (!text.trim()) {
      setInputError(null);
      onSelectQueue(null);
      return;
    }
    const normalized = normalizeManualQueue(text);
    if (!normalized) {
      setInputError(t('onboarding.manualQueueInvalid'));
      onSelectQueue(null);
      return;
    }
    setInputError(null);
    onSelectQueue(normalized);
  };

  return (
    <View style={styles.container}>
      {queues.length > 0 ? (
        <>
          {queues.length > 12 ? (
            <TextInput
              value={filterText}
              onChangeText={setFilterText}
              placeholder={t('onboarding.queueFilterPlaceholder')}
              placeholderTextColor={colors.text3}
              accessibilityLabel={t('onboarding.queueFilterPlaceholder')}
              style={inputStyle}
            />
          ) : null}

          <View style={styles.grid}>
            {visibleQueues.map((q) => {
              const selected = selectedQueue === q;
              return (
                <Pressable
                  key={q}
                  role="radio"
                  aria-checked={selected}
                  accessibilityLabel={t('onboarding.queueChipA11y', { queue: q })}
                  onPress={() => onSelectQueue(q)}
                  style={({ focused }: { pressed: boolean; focused?: boolean }) => [
                    styles.chip,
                    {
                      backgroundColor: selected ? colors.primary : colors.surface,
                      borderColor: focused ? colors.text : selected ? colors.primary : colors.border,
                    },
                  ]}
                >
                  <Text variant="bodyStrong" tone={selected ? 'onPrimary' : 'text'} tabular>
                    {q}
                  </Text>
                </Pressable>
              );
            })}
          </View>

          {visibleQueues.length === 0 ? (
            <Text variant="caption" tone="text2">
              {t('onboarding.queueNoMatch')}
            </Text>
          ) : null}
        </>
      ) : (
        <View style={styles.field}>
          <Text variant="caption" tone="text2">
            {t('onboarding.manualQueueLabel')}
          </Text>
          <TextInput
            value={manualInput}
            onChangeText={handleManualChange}
            placeholder={t('onboarding.manualQueuePlaceholder')}
            placeholderTextColor={colors.text3}
            accessibilityLabel={t('onboarding.manualQueueLabel')}
            style={inputStyle}
          />
          {inputError ? (
            <Text variant="caption" tone="danger">
              {inputError}
            </Text>
          ) : null}
        </View>
      )}

      {sourceUrl ? (
        <Button
          variant="text"
          label={t('onboarding.checkOnOperatorSite')}
          onPress={() => {
            Linking.openURL(sourceUrl).catch(() => undefined);
          }}
        />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { gap: space.md },
  field: { gap: space.xs },
  input: {
    minHeight: layout.minTouchTarget,
    borderWidth: 1,
    borderRadius: radius.sm,
    paddingHorizontal: space.md,
    fontSize: 16,
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: space.xs,
  },
  chip: {
    minHeight: layout.minTouchTarget,
    minWidth: 72,
    paddingHorizontal: space.md,
    borderWidth: 1,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
