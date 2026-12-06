import { router, useLocalSearchParams } from 'expo-router';
import { useMemo, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Chip, ChipGroup } from '@/components/ui/Chip';
import { Screen } from '@/components/ui/Screen';
import { Slider } from '@/components/ui/Slider';
import { Text } from '@/components/ui/Text';
import { TextField } from '@/components/ui/TextField';
import { DEVICE_KINDS, type DeviceKind, type LevelSource, type Priority } from '@/domain/types';
import {
  applyCatalog,
  formForKind,
  formFromDevice,
  parseNumber,
  switchKind,
  switchUnit,
  toDevice,
  validate,
  type DeviceForm,
} from '@/features/devices/form';
import {
  estimateChargeFromHistory,
  matchCatalog,
  parseDeviceLabel,
  QUICK_CHARGE_LEVELS,
  sizePresetsForKind,
  type QuickChargeFreshness,
  type SizePreset,
} from '@/features/devices/inferSpecs';
import { canPowerOthers, catalogFor, catalogName, consumes, type CatalogItem } from '@/features/devices/presets';
import { sampleFromLevelChange, useReadings } from '@/features/devices/readings';
import { newDeviceId, useDevices } from '@/features/devices/store';
import { useSchedule } from '@/features/schedule/sync/useSchedule';
import { useSettings } from '@/features/settings/store';
import { useMinuteNow } from '@/features/today/useNow';
import { formatPercent } from '@/i18n/format';
import { deviceIcon, Icon } from '@/icons/Icon';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

const PRIORITIES: Priority[] = [1, 2, 3, 4];

/** Where the level in the route came from: the photo, the "Вкажіть заряд" sheet, or "Не знаю" there. */
function sourceParam(source?: string): LevelSource {
  return source === 'photo' || source === 'estimate' ? source : 'manual';
}

function initialForm(params: { kind?: string; level?: string; source?: string }): DeviceForm {
  const kind = DEVICE_KINDS.includes(params.kind as DeviceKind) ? (params.kind as DeviceKind) : 'powerbank';
  const level = params.level !== undefined ? Math.min(1, Math.max(0, parseFloat(params.level))) : undefined;
  return formForKind(kind, { level: Number.isFinite(level) ? level : undefined, levelSource: sourceParam(params.source) });
}

export default function DeviceEditScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const lang = useSettings((s) => s.language);
  const params = useLocalSearchParams<{ id?: string; kind?: string; level?: string; source?: string }>();
  const devices = useDevices((s) => s.devices);
  const add = useDevices((s) => s.add);
  const update = useDevices((s) => s.update);
  const remove = useDevices((s) => s.remove);
  const addReading = useReadings((s) => s.add);
  const removeReadings = useReadings((s) => s.removeDevice);
  const { days } = useSchedule();
  const now = useMinuteNow();
  const existing = params.id ? devices.find((d) => d.id === params.id) : undefined;

  const [form, setForm] = useState<DeviceForm>(() => {
    if (existing) {
      const f = formFromDevice(existing);
      if (params.source !== undefined && params.level !== undefined) {
        return { ...f, level: Math.min(1, Math.max(0, parseFloat(params.level))), levelSource: sourceParam(params.source) };
      }
      return f;
    }
    return initialForm(params);
  });
  const [submitted, setSubmitted] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [pickedSize, setPickedSize] = useState<SizePreset['tier'] | null>(null);
  const errors = validate(form);
  const shownErrors = submitted ? errors : {};
  const set = (patch: Partial<DeviceForm>) => setForm((f) => ({ ...f, ...patch }));

  const sources = useMemo(
    () => devices.filter((d) => d.id !== existing?.id && canPowerOthers(d)),
    [devices, existing?.id],
  );
  const suggestions = catalogFor(form.kind);
  const sizePresets = sizePresetsForKind(form.kind);
  const catalogMatches = useMemo(
    () => matchCatalog(form.name, form.kind).filter((item) => item.id !== form.catalogId),
    [form.name, form.kind, form.catalogId],
  );
  const parsedLabel = useMemo(() => parseDeviceLabel(form.name, form.kind), [form.name, form.kind]);
  const historyEstimate = useMemo(
    () => (existing ? estimateChargeFromHistory(existing, devices, days, now) : null),
    [existing, devices, days, now],
  );

  const labelSummary = useMemo(() => {
    const parts: string[] = [];
    if (parsedLabel.capacityMah !== undefined) {
      parts.push(`${parsedLabel.capacityMah.toLocaleString(lang === 'uk' ? 'uk-UA' : 'en-US')} ${t('device.unitMah')}`);
    } else if (parsedLabel.capacityWh !== undefined) {
      const whText = lang === 'uk' ? String(parsedLabel.capacityWh).replace('.', ',') : String(parsedLabel.capacityWh);
      parts.push(`${whText} ${t('device.unitWh')}`);
    }
    if (parsedLabel.powerW !== undefined) {
      const wText = lang === 'uk' ? String(parsedLabel.powerW).replace('.', ',') : String(parsedLabel.powerW);
      parts.push(`${wText} ${t('device.unitW')}`);
    }
    return parts.join(' · ');
  }, [parsedLabel, lang, t]);

  const parsedDiffersFromForm = useMemo(() => {
    if (!labelSummary) return false;
    const curCap = parseNumber(form.capacity);
    const curInW = parseNumber(form.chargeInputW);
    const wantCap =
      parsedLabel.unit === 'mah' && parsedLabel.capacityMah !== undefined
        ? parsedLabel.capacityMah
        : parsedLabel.capacityWh;
    const capDiff =
      wantCap !== undefined && (form.unit !== (parsedLabel.unit ?? 'wh') || curCap === null || Math.abs(curCap - wantCap) > 0.5);
    const powerDiff = parsedLabel.powerW !== undefined && (curInW === null || Math.abs(curInW - parsedLabel.powerW) > 0.5);
    return capDiff || powerDiff;
  }, [labelSummary, form.capacity, form.chargeInputW, form.unit, parsedLabel]);

  const kindName = (k: DeviceKind) => t(`device.kind.${k}`);
  const back = () => (router.canGoBack() ? router.back() : router.replace('/devices'));

  const applyCatalogChoice = (item: CatalogItem) => {
    setPickedSize(null);
    setForm((f) => {
      const base = item.type !== f.kind ? switchKind(f, item.type) : f;
      return applyCatalog(base, item);
    });
  };

  const applyParsedLabel = () => {
    setPickedSize(null);
    setForm((f) => {
      const base = parsedLabel.inferredKind && parsedLabel.inferredKind !== f.kind ? switchKind(f, parsedLabel.inferredKind) : f;
      const next: DeviceForm = { ...base, catalogId: undefined };
      if (parsedLabel.unit === 'mah' && parsedLabel.capacityMah !== undefined) {
        next.hasBattery = true;
        next.unit = 'mah';
        next.capacity = String(parsedLabel.capacityMah);
      } else if (parsedLabel.capacityWh !== undefined) {
        next.hasBattery = true;
        next.unit = 'wh';
        next.capacity = String(parsedLabel.capacityWh);
      }
      if (parsedLabel.powerW !== undefined) {
        next.chargeInputW = String(parsedLabel.powerW);
        if (next.kind === 'powerbank' || next.kind === 'power_station' || next.kind === 'ups') {
          next.outputW = String(parsedLabel.powerW);
        }
      }
      return next;
    });
  };

  const applySizePreset = (preset: SizePreset) => {
    setPickedSize(preset.tier);
    setForm((f) => ({
      ...f,
      hasBattery: true,
      catalogId: undefined,
      unit: preset.displayMah ? 'mah' : 'wh',
      capacity: String(preset.displayMah ?? preset.capacityWh),
      chargeInputW: String(preset.chargeInputW),
      outputW: preset.outputW !== undefined ? String(preset.outputW) : f.outputW,
      drawW: preset.drawW !== undefined ? String(preset.drawW) : f.drawW,
    }));
  };

  const applyQuickFreshness = (freshness: QuickChargeFreshness) => {
    set({ level: QUICK_CHARGE_LEVELS[freshness], levelSource: 'estimate' });
  };

  const save = () => {
    setSubmitted(true);
    if (Object.keys(errors).length > 0) return;
    const id = existing?.id ?? newDeviceId();
    const device = toDevice(form, id, kindName(form.kind), new Date().toISOString(), existing);
    if (existing) {
      // A new level inside a planned outage is a measurement of how fast this device runs down (T-019).
      const after = devices.map((d) => (d.id === id ? device : d));
      const sample = sampleFromLevelChange(existing, device, after, days);
      if (sample) addReading(sample);
      update(id, device);
    } else {
      add(device);
    }
    router.replace('/devices');
  };

  const changeKind = (kind: DeviceKind) => {
    if (kind === form.kind) return;
    setPickedSize(null);
    setForm((f) => switchKind(f, kind));
  };

  const formatSizeValue = (preset: SizePreset) => {
    if (preset.displayMah) {
      return `${preset.displayMah.toLocaleString(lang === 'uk' ? 'uk-UA' : 'en-US')} ${t('device.unitMah')}`;
    }
    return `${preset.capacityWh} ${t('device.unitWh')}`;
  };

  return (
    <Screen>
      <View style={styles.header}>
        <Button label={t('common.back')} variant="text" onPress={back} />
      </View>
      <Text variant="h1" role="heading">
        {existing ? t('device.editTitle') : t('device.newTitle')}
      </Text>

      <Card>
        <Text variant="h3">{t('device.type')}</Text>
        <ChipGroup label={t('device.type')}>
          {DEVICE_KINDS.map((k) => (
            <Chip
              key={k}
              label={kindName(k)}
              selected={form.kind === k}
              onPress={() => changeKind(k)}
              icon={<Icon name={deviceIcon[k]} size={20} color={form.kind === k ? colors.onPrimary : colors.text2} />}
            />
          ))}
        </ChipGroup>
        <TextField
          label={t('device.name')}
          value={form.name}
          onChangeText={(name) => set({ name })}
          placeholder={kindName(form.kind)}
          hint={t('device.nameHint')}
          maxLength={60}
        />
        {catalogMatches.length > 0 ? (
          <View style={styles.block}>
            <Text variant="caption" tone="text2">
              {t('device.catalogFound')}
            </Text>
            <View style={styles.wrap}>
              {catalogMatches.map((c) => (
                <Chip
                  key={c.id}
                  role="button"
                  lines={2}
                  label={
                    c.capacityWh === null
                      ? t('device.catalogItemNoWh', { name: catalogName(c) })
                      : t('device.catalogItem', {
                          name: catalogName(c),
                          wh: lang === 'uk' ? String(c.capacityWh).replace('.', ',') : String(c.capacityWh),
                        })
                  }
                  onPress={() => applyCatalogChoice(c)}
                />
              ))}
            </View>
          </View>
        ) : null}
        {parsedDiffersFromForm ? (
          <Button
            variant="secondary"
            label={t('device.applyFromText', { summary: labelSummary })}
            onPress={applyParsedLabel}
            style={styles.start}
          />
        ) : null}
      </Card>

      {form.hasBattery ? (
        <Card>
          <Text variant="h3">{t('device.battery')}</Text>
          {sizePresets.length > 0 ? (
            <View style={styles.block}>
              <Text variant="caption" tone="text2">
                {t('device.sizeTitle')}
              </Text>
              <View style={styles.wrap}>
                {sizePresets.map((preset) => {
                  const key =
                    preset.tier === 'small'
                      ? 'device.sizeSmall'
                      : preset.tier === 'medium'
                        ? 'device.sizeMedium'
                        : 'device.sizeLarge';
                  return (
                    <Chip
                      key={preset.tier}
                      role="button"
                      selected={pickedSize === preset.tier && !form.catalogId}
                      label={t(key, { value: formatSizeValue(preset) })}
                      onPress={() => applySizePreset(preset)}
                    />
                  );
                })}
              </View>
              {pickedSize !== null ? (
                <Text variant="caption" tone="text2">
                  {t('device.sizeApproxNote')}
                </Text>
              ) : null}
            </View>
          ) : null}
          {suggestions.length > 0 ? (
            <View style={styles.block}>
              <Text variant="caption" tone="text2">
                {t('device.popular')}
              </Text>
              <View style={styles.wrap}>
                {suggestions.map((c) => (
                  <Chip
                    key={c.id}
                    role="button"
                    selected={form.catalogId === c.id}
                    lines={2}
                    label={
                      c.capacityWh === null
                        ? t('device.catalogItemNoWh', { name: catalogName(c) })
                        : t('device.catalogItem', {
                            name: catalogName(c),
                            // Ukrainian writes the decimal with a comma: 115,2 Вт·год.
                            wh: lang === 'uk' ? String(c.capacityWh).replace('.', ',') : String(c.capacityWh),
                          })
                    }
                    onPress={() => applyCatalogChoice(c)}
                  />
                ))}
              </View>
            </View>
          ) : null}
          <ChipGroup label={t('device.unit')}>
            <Chip label={t('device.unitWh')} selected={form.unit === 'wh'} onPress={() => setForm((f) => switchUnit(f, 'wh'))} />
            <Chip label={t('device.unitMah')} selected={form.unit === 'mah'} onPress={() => setForm((f) => switchUnit(f, 'mah'))} />
          </ChipGroup>
          <TextField
            label={t('device.capacity')}
            value={form.capacity}
            onChangeText={(capacity) => {
              setPickedSize(null);
              set({ capacity, catalogId: undefined });
            }}
            keyboardType="decimal-pad"
            suffix={form.unit === 'wh' ? t('device.unitWh') : t('device.unitMah')}
            hint={form.unit === 'mah' ? t('device.mahHint') : t('device.typicalHint')}
            error={shownErrors.capacity ? t(shownErrors.capacity) : null}
          />
          <View style={styles.block}>
            <View style={styles.levelRow}>
              <Text variant="caption" tone="text2">
                {t('device.level')}
              </Text>
              <Text variant="h2" tabular>
                {form.levelSource === 'estimate'
                  ? t('device.levelApprox', { level: formatPercent(form.level, lang) })
                  : formatPercent(form.level, lang)}
              </Text>
            </View>
            <Slider
              value={form.level}
              onChange={(level) => set({ level, levelSource: 'manual' })}
              accessibilityLabel={t('device.level')}
              valueText={formatPercent(form.level, lang)}
            />
            <Text variant="caption" tone="text2">
              {t('device.dontKnowCharge')}
            </Text>
            <View style={styles.wrap}>
              {historyEstimate !== null ? (
                <Chip
                  role="button"
                  selected={form.levelSource === 'estimate' && Math.abs(form.level - historyEstimate.level) < 0.001}
                  label={t('device.estimateFromHistory', { level: formatPercent(historyEstimate.level, lang) })}
                  onPress={() => set({ level: historyEstimate.level, levelSource: 'estimate' })}
                />
              ) : null}
              <Chip
                role="button"
                selected={form.levelSource === 'estimate' && Math.abs(form.level - QUICK_CHARGE_LEVELS.recent) < 0.001}
                label={t('device.quickRecent')}
                onPress={() => applyQuickFreshness('recent')}
              />
              <Chip
                role="button"
                selected={form.levelSource === 'estimate' && Math.abs(form.level - QUICK_CHARGE_LEVELS.half) < 0.001}
                label={t('device.quickHalf')}
                onPress={() => applyQuickFreshness('half')}
              />
              <Chip
                role="button"
                selected={form.levelSource === 'estimate' && Math.abs(form.level - QUICK_CHARGE_LEVELS.longAgo) < 0.001}
                label={t('device.quickLongAgo')}
                onPress={() => applyQuickFreshness('longAgo')}
              />
            </View>
            {historyEstimate !== null && form.levelSource === 'estimate' && Math.abs(form.level - historyEstimate.level) < 0.001 ? (
              <Text variant="caption" tone="text2" tabular>
                {t('device.estimateFromHistoryHint', {
                  hours: lang === 'uk' ? String(historyEstimate.offHours).replace('.', ',') : String(historyEstimate.offHours),
                })}
              </Text>
            ) : null}
            {existing ? (
              <Button
                label={t('device.photo.updateCharge')}
                variant="text"
                onPress={() => router.push({ pathname: '/device/photo', params: { id: existing.id } })}
                style={styles.start}
              />
            ) : null}
          </View>
          <TextField
            label={t('device.chargeInput')}
            value={form.chargeInputW}
            onChangeText={(chargeInputW) => set({ chargeInputW })}
            keyboardType="decimal-pad"
            suffix={t('device.unitW')}
            error={shownErrors.chargeInputW ? t(shownErrors.chargeInputW) : null}
          />
        </Card>
      ) : null}

      {consumes(form.kind) ? (
        <Card>
          <Text variant="h3">{t('device.usage')}</Text>
          <TextField
            label={t('device.draw')}
            value={form.drawW}
            onChangeText={(drawW) => set({ drawW })}
            keyboardType="decimal-pad"
            suffix={t('device.unitW')}
            hint={t('device.typicalHint')}
            error={shownErrors.drawW ? t(shownErrors.drawW) : null}
          />
          <Text variant="caption" tone="text2">
            {t('device.poweredByLabel')}
          </Text>
          <ChipGroup label={t('device.poweredByLabel')}>
            <Chip label={t('device.poweredByNone')} selected={form.poweredBy === null} onPress={() => set({ poweredBy: null })} />
            {sources.map((s) => (
              <Chip key={s.id} label={s.name} selected={form.poweredBy === s.id} onPress={() => set({ poweredBy: s.id })} />
            ))}
          </ChipGroup>
          {sources.length === 0 ? (
            <Text variant="caption" tone="text2">
              {t('device.noSources')}
            </Text>
          ) : null}
        </Card>
      ) : null}

      <Card>
        <Text variant="h3">{t('device.priority')}</Text>
        <Text variant="caption" tone="text2">
          {t('device.priorityHint')}
        </Text>
        <ChipGroup label={t('device.priority')}>
          {PRIORITIES.map((p) => (
            <Chip key={p} label={t(`device.priorities.${p}`)} selected={form.priority === p} onPress={() => set({ priority: p })} />
          ))}
        </ChipGroup>
      </Card>

      <Button label={t('common.save')} onPress={save} stretch />
      {existing && confirmDelete ? (
        <Banner
          tone="danger"
          title={t('device.deleteConfirmTitle', { name: existing.name })}
          body={t('device.deleteConfirmBody')}
        >
          <View style={styles.confirmRow}>
            <Button variant="secondary" label={t('common.cancel')} onPress={() => setConfirmDelete(false)} style={styles.grow} />
            <Button
              label={t('device.deleteConfirmAction')}
              onPress={() => {
                remove(existing.id);
                removeReadings(existing.id);
                router.replace('/devices');
              }}
              style={styles.grow}
            />
          </View>
        </Banner>
      ) : existing ? (
        <Button label={t('device.delete')} variant="text" onPress={() => setConfirmDelete(true)} />
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', marginLeft: -space.sm },
  block: { gap: space.xs },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  levelRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' },
  start: { alignSelf: 'flex-start' },
  confirmRow: { flexDirection: 'row', gap: space.sm, marginTop: space.xs },
  grow: { flex: 1 },
});
