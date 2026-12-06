import { router, useLocalSearchParams } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, TextInput, View } from 'react-native';

import { Banner, OfflineBanner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { FadeIn } from '@/components/ui/FadeIn';
import { Screen } from '@/components/ui/Screen';
import { SegmentedControl } from '@/components/ui/SegmentedControl';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import { useIsOffline } from '@/features/network/useNetwork';
import { AddressQueuePicker, type AddressSelection } from '@/features/onboarding/AddressQueuePicker';
import { filterRegions, needsCityLookup, supportsAddressLookup } from '@/features/onboarding/helpers';
import { ManualQueuePicker } from '@/features/onboarding/ManualQueuePicker';
import { findProvider, regionName, useRegions } from '@/features/schedule/sync/useRegions';
import { useSettings, type Language } from '@/features/settings/store';
import { useSettingsDraft } from '@/features/settings/draft';
import { useTheme } from '@/theme/ThemeProvider';
import { fonts, layout, radius, space } from '@/theme/tokens';

type Step = 1 | 2 | 3;
type QueueMode = 'address' | 'manual';

export default function OnboardingScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const params = useLocalSearchParams<{ mode?: string }>();
  const isChangeMode = params.mode === 'change';

  const language = useSettings((s) => s.language);
  const storedRegion = useSettings((s) => s.region);
  const storedProvider = useSettings((s) => s.provider);
  const storedQueue = useSettings((s) => s.queue);
  const setLanguage = useSettings((s) => s.setLanguage);
  const setLocation = useSettings((s) => s.setLocation);
  const completeOnboarding = useSettings((s) => s.completeOnboarding);

  const isOffline = useIsOffline();
  const { regions, fromFallback, loading } = useRegions();

  const [step, setStep] = useState<Step>(isChangeMode ? 2 : 1);
  const [regionQuery, setRegionQuery] = useState('');
  const [selectedRegionId, setSelectedRegionId] = useState<string | null>(storedRegion ?? 'kyiv-city');
  const [selectedProviderId, setSelectedProviderId] = useState<string | null>(storedProvider);
  const [queueModeChoice, setQueueModeChoice] = useState<QueueMode | null>(null);
  const [manualQueue, setManualQueue] = useState<string | null>(storedQueue);
  const [addressSelection, setAddressSelection] = useState<AddressSelection | null>(null);

  const filteredRegions = useMemo(() => filterRegions(regions, regionQuery), [regions, regionQuery]);
  const { region: selectedRegion, provider: selectedProvider } = useMemo(
    () => findProvider(regions, selectedRegionId, selectedProviderId),
    [regions, selectedRegionId, selectedProviderId],
  );

  const hasAddressLookup = useMemo(
    () => supportsAddressLookup(selectedRegion, selectedProvider),
    [selectedRegion, selectedProvider],
  );
  const requireCity = useMemo(() => needsCityLookup(selectedProvider), [selectedProvider]);
  const queueMode: QueueMode = hasAddressLookup && !isOffline ? (queueModeChoice ?? 'address') : 'manual';

  const handleSelectRegion = (regionId: string) => {
    setSelectedRegionId(regionId);
    const nextRegion = regions.find((r) => r.id === regionId) ?? null;
    setSelectedProviderId(nextRegion?.providers[0]?.id ?? null);
    setQueueModeChoice(null);
    setManualQueue(null);
    setAddressSelection(null);
  };

  const handleAddressSelect = useCallback((sel: AddressSelection | null) => {
    setAddressSelection(sel);
  }, []);

  const resolvedQueue = queueMode === 'address' && hasAddressLookup ? addressSelection?.queue ?? null : manualQueue;
  const canFinish = Boolean(selectedRegion && resolvedQueue);

  const handleFinish = () => {
    if (!selectedRegion || !resolvedQueue) return;
    const useAddr = queueMode === 'address' && hasAddressLookup && addressSelection !== null;
    const location = {
      region: selectedRegion.id,
      provider: (useAddr ? addressSelection.provider : selectedProvider?.id) ?? null,
      queue: resolvedQueue,
      address: useAddr ? addressSelection.address : null,
      buildingId: useAddr ? addressSelection.buildingId : null,
    };
    if (isChangeMode) {
      // From Settings the new region and queue wait for the Save button there (02_ДИЗАЙН.md 6.4б).
      useSettingsDraft.getState().patch({ location });
      router.replace('/settings');
      return;
    }
    setLocation(location);
    completeOnboarding();
    router.replace('/today');
  };

  const coverageText = (coverage: 'auto' | 'manual' | 'photo'): string => {
    if (coverage === 'auto') return t('onboarding.coverageAuto');
    if (coverage === 'photo') return t('onboarding.coveragePhoto');
    return t('onboarding.coverageManual');
  };

  return (
    <Screen>
      {(isOffline || fromFallback) && step > 1 ? (
        <OfflineBanner text={t('onboarding.offlineRegionsNotice')} />
      ) : null}

      <View style={styles.header}>
        <Text variant="caption" tone="text2" tabular>
          {t('onboarding.stepProgress', { current: step, total: 3 })}
        </Text>
        <Text variant="h1" accessibilityRole="header">
          {step === 1
            ? t('onboarding.stepLanguageTitle')
            : step === 2
              ? t('onboarding.stepRegionTitle')
              : t('onboarding.stepQueueTitle')}
        </Text>
      </View>

      {step === 1 ? (
        <FadeIn key="step-1" style={styles.body}>
          <Card>
            <Text variant="h3">{t('app.name')}</Text>
            <Text tone="text2">{t('onboarding.intro')}</Text>
          </Card>

          <Card>
            <Text variant="bodyStrong">{t('settings.language')}</Text>
            <SegmentedControl<Language>
              accessibilityLabel={t('settings.language')}
              value={language}
              onChange={(lang) => setLanguage(lang)}
              segments={[
                { value: 'uk', label: t('settings.languageUk') },
                { value: 'en', label: t('settings.languageEn') },
              ]}
            />
          </Card>

          <Button label={t('common.next')} onPress={() => setStep(2)} stretch />
        </FadeIn>
      ) : null}

      {step === 2 ? (
        <FadeIn key="step-2" style={styles.body}>
          <TextInput
            value={regionQuery}
            onChangeText={setRegionQuery}
            placeholder={t('onboarding.regionSearchPlaceholder')}
            placeholderTextColor={colors.text3}
            accessibilityLabel={t('onboarding.regionSearchPlaceholder')}
            style={[
              styles.input,
              {
                backgroundColor: colors.surface2,
                borderColor: colors.border,
                color: colors.text,
                fontFamily: fonts.regular,
              },
            ]}
          />

          {loading && regions.length === 0 ? (
            <View style={styles.list}>
              <Skeleton height={56} rounded="card" />
              <Skeleton height={56} rounded="card" />
              <Skeleton height={56} rounded="card" />
            </View>
          ) : (
            <View style={styles.list} accessibilityRole="radiogroup" accessibilityLabel={t('onboarding.stepRegionTitle')}>
              {filteredRegions.map((item) => {
                const selected = item.id === selectedRegion?.id;
                return (
                  <Pressable
                    key={item.id}
                    role="radio"
                    aria-checked={selected}
                    accessibilityLabel={regionName(item, language)}
                    onPress={() => handleSelectRegion(item.id)}
                    style={({ focused }: { pressed: boolean; focused?: boolean }) => [
                      styles.regionItem,
                      {
                        backgroundColor: selected ? colors.surface2 : colors.surface,
                        borderColor: focused ? colors.text : selected ? colors.primary : colors.border,
                      },
                    ]}
                  >
                    <View style={styles.regionRow}>
                      <Text variant={selected ? 'bodyStrong' : 'body'} style={styles.regionName}>
                        {regionName(item, language)}
                      </Text>
                      <Text variant="caption" tone={item.coverage === 'auto' ? 'success' : 'text2'}>
                        {coverageText(item.coverage)}
                      </Text>
                    </View>
                  </Pressable>
                );
              })}
              {filteredRegions.length === 0 ? (
                <Banner tone="neutral" title={t('onboarding.regionNoMatch')} />
              ) : null}
            </View>
          )}

          {selectedRegion && selectedRegion.providers.length > 1 ? (
            <FadeIn>
              <Card>
                <Text variant="bodyStrong">{t('onboarding.providerLabel')}</Text>
                <View style={styles.list}>
                  {selectedRegion.providers.map((prov) => {
                    const chosen = prov.id === selectedProvider?.id;
                    const label = language === 'uk' ? prov.name_uk : prov.name_en;
                    return (
                      <Pressable
                        key={prov.id}
                        role="radio"
                        aria-checked={chosen}
                        accessibilityLabel={label}
                        onPress={() => {
                          setSelectedProviderId(prov.id);
                          setQueueModeChoice(null);
                          setManualQueue(null);
                          setAddressSelection(null);
                        }}
                        style={({ focused }: { pressed: boolean; focused?: boolean }) => [
                          styles.regionItem,
                          {
                            backgroundColor: chosen ? colors.surface2 : colors.surface,
                            borderColor: focused ? colors.text : chosen ? colors.primary : colors.border,
                          },
                        ]}
                      >
                        <Text variant={chosen ? 'bodyStrong' : 'body'}>{label}</Text>
                      </Pressable>
                    );
                  })}
                </View>
              </Card>
            </FadeIn>
          ) : null}

          <View style={styles.actionsRow}>
            <Button
              variant="secondary"
              label={t('common.back')}
              onPress={() => {
                if (isChangeMode) router.replace('/settings');
                else setStep(1);
              }}
              style={styles.halfBtn}
            />
            <Button
              label={t('common.next')}
              onPress={() => setStep(3)}
              disabled={!selectedRegion}
              style={styles.halfBtn}
            />
          </View>
        </FadeIn>
      ) : null}

      {step === 3 && selectedRegion ? (
        <FadeIn key="step-3" style={styles.body}>
          <Card tone="surface2">
            <Text variant="bodyStrong">{regionName(selectedRegion, language)}</Text>
            {selectedProvider ? (
              <Text variant="caption" tone="text2">
                {language === 'uk' ? selectedProvider.name_uk : selectedProvider.name_en}
              </Text>
            ) : null}
          </Card>

          {selectedRegion.coverage !== 'auto' ? (
            <Banner
              tone="neutral"
              title={t('onboarding.manualCoverageTitle')}
              body={t('onboarding.manualCoverageBody')}
            />
          ) : null}

          {hasAddressLookup ? (
            <SegmentedControl<QueueMode>
              accessibilityLabel={t('onboarding.queueMethodLabel')}
              value={queueMode}
              onChange={(mode) => setQueueModeChoice(mode)}
              segments={[
                { value: 'address', label: t('onboarding.byAddress') },
                { value: 'manual', label: t('onboarding.byQueueNumber') },
              ]}
            />
          ) : null}

          {queueMode === 'address' && hasAddressLookup ? (
            <FadeIn key="queue-address">
              <AddressQueuePicker
                key={`${selectedRegion.id}:${selectedProvider?.id ?? ''}`}
                regionId={selectedRegion.id}
                providerId={selectedProvider?.id ?? null}
                needsCity={requireCity}
                selected={addressSelection}
                onSelect={handleAddressSelect}
                onSwitchToManual={() => setQueueModeChoice('manual')}
              />
            </FadeIn>
          ) : (
            <FadeIn key="queue-manual">
              <ManualQueuePicker
                queues={selectedProvider?.queues ?? selectedRegion.queues}
                selectedQueue={manualQueue}
                sourceUrl={selectedProvider?.source_url}
                onSelectQueue={setManualQueue}
              />
            </FadeIn>
          )}

          <View style={styles.actionsRow}>
            <Button
              variant="secondary"
              label={t('common.back')}
              onPress={() => setStep(2)}
              style={styles.halfBtn}
            />
            <Button
              label={t('common.done')}
              onPress={handleFinish}
              disabled={!canFinish}
              style={styles.halfBtn}
            />
          </View>
        </FadeIn>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { gap: space.xs },
  body: { gap: space.md },
  list: { gap: space.xs },
  input: {
    minHeight: layout.minTouchTarget,
    borderWidth: 1,
    borderRadius: radius.sm,
    paddingHorizontal: space.md,
    fontSize: 16,
  },
  regionItem: {
    minHeight: layout.minTouchTarget,
    borderWidth: 1,
    borderRadius: radius.sm,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    justifyContent: 'center',
  },
  regionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.sm,
  },
  regionName: { flex: 1 },
  actionsRow: { flexDirection: 'row', gap: space.sm, marginTop: space.xs },
  halfBtn: { flex: 1 },
});
