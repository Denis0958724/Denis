import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, TextInput, View } from 'react-native';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import { useTheme } from '@/theme/ThemeProvider';
import { fonts, layout, radius, space } from '@/theme/tokens';

import { addressApi, type AddressItem, type HouseItem } from './addressApi';

export interface AddressSelection {
  queue: string;
  provider: string;
  address: string;
  buildingId: string;
}

export interface AddressQueuePickerProps {
  regionId: string;
  providerId: string | null;
  needsCity: boolean;
  selected: AddressSelection | null;
  onSelect: (selection: AddressSelection | null) => void;
  onSwitchToManual: () => void;
}

const DEBOUNCE_MS = 700;

export function AddressQueuePicker({
  regionId,
  providerId,
  needsCity,
  selected,
  onSelect,
  onSwitchToManual,
}: AddressQueuePickerProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();

  const [cityQuery, setCityQuery] = useState('');
  const [cities, setCities] = useState<AddressItem[]>([]);
  const [city, setCity] = useState<AddressItem | null>(null);
  const [loadingCities, setLoadingCities] = useState(false);

  const [streetQuery, setStreetQuery] = useState('');
  const [streets, setStreets] = useState<AddressItem[]>([]);
  const [street, setStreet] = useState<AddressItem | null>(null);
  const [loadingStreets, setLoadingStreets] = useState(false);

  const [houseQuery, setHouseQuery] = useState('');
  const [houses, setHouses] = useState<HouseItem[]>([]);
  const [loadingHouses, setLoadingHouses] = useState(false);

  const [loadingGroup, setLoadingGroup] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // City search (where required, e.g. Dnipropetrovsk).
  useEffect(() => {
    if (!needsCity || city) return;
    const q = cityQuery.trim();
    if (q.length < 3) return;
    let alive = true;
    const timer = setTimeout(() => {
      setLoadingCities(true);
      setErrorMsg(null);
      addressApi
        .cities({ region: regionId, provider: providerId, q })
        .then((res) => {
          if (alive) setCities(res.cities);
        })
        .catch(() => {
          if (alive) setErrorMsg(t('onboarding.addressFailed'));
        })
        .finally(() => {
          if (alive) setLoadingCities(false);
        });
    }, DEBOUNCE_MS);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [needsCity, city, cityQuery, regionId, providerId, t]);

  // Street search (min 3 characters, 700 ms debounce).
  useEffect(() => {
    if ((needsCity && !city) || street) return;
    const q = streetQuery.trim();
    if (q.length < 3) return;
    let alive = true;
    const timer = setTimeout(() => {
      setLoadingStreets(true);
      setErrorMsg(null);
      addressApi
        .streets({ region: regionId, provider: providerId, q, city_id: city?.id ?? null })
        .then((res) => {
          if (alive) setStreets(res.streets);
        })
        .catch(() => {
          if (alive) setErrorMsg(t('onboarding.addressFailed'));
        })
        .finally(() => {
          if (alive) setLoadingStreets(false);
        });
    }, DEBOUNCE_MS);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [needsCity, city, street, streetQuery, regionId, providerId, t]);

  // House search after street is chosen.
  useEffect(() => {
    if (!street) return;
    let alive = true;
    const timer = setTimeout(() => {
      setLoadingHouses(true);
      setErrorMsg(null);
      addressApi
        .houses({
          region: regionId,
          provider: providerId,
          street_id: street.id,
          q: houseQuery.trim(),
        })
        .then((res) => {
          if (alive) setHouses(res.houses);
        })
        .catch(() => {
          if (alive) setErrorMsg(t('onboarding.addressFailed'));
        })
        .finally(() => {
          if (alive) setLoadingHouses(false);
        });
    }, DEBOUNCE_MS);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [street, houseQuery, regionId, providerId, t]);

  const handleCityQueryChange = (text: string) => {
    setCityQuery(text);
    setErrorMsg(null);
    if (text.trim().length < 3) {
      setCities([]);
      setLoadingCities(false);
    }
  };

  const handleStreetQueryChange = (text: string) => {
    setStreetQuery(text);
    setErrorMsg(null);
    if (text.trim().length < 3) {
      setStreets([]);
      setLoadingStreets(false);
    }
  };

  const handleSelectHouse = async (house: HouseItem) => {
    if (!street) return;
    setLoadingGroup(true);
    setErrorMsg(null);
    try {
      const res = await addressApi.group({
        region: regionId,
        provider: providerId,
        building_id: house.building_id,
      });
      const queue = res.days[0]?.queue;
      if (!queue) {
        setErrorMsg(t('onboarding.addressFailed'));
        return;
      }
      const label = city ? `${city.name}, ${street.name}, ${house.number}` : `${street.name}, ${house.number}`;
      onSelect({
        queue,
        provider: res.provider || providerId || '',
        address: label,
        buildingId: res.building_id,
      });
    } catch {
      setErrorMsg(t('onboarding.addressFailed'));
    } finally {
      setLoadingGroup(false);
    }
  };

  const inputStyle = [
    styles.input,
    {
      backgroundColor: colors.surface2,
      borderColor: colors.border,
      color: colors.text,
      fontFamily: fonts.regular,
    },
  ];

  return (
    <View style={styles.container}>
      {errorMsg ? (
        <Banner
          tone="warning"
          title={errorMsg}
          actionLabel={t('onboarding.switchManual')}
          onAction={onSwitchToManual}
        />
      ) : null}

      {needsCity ? (
        <View style={styles.field}>
          <Text variant="caption" tone="text2">
            {t('onboarding.cityLabel')}
          </Text>
          {city ? (
            <View style={[styles.chosen, { backgroundColor: colors.surface2, borderColor: colors.border }]}>
              <Text style={styles.chosenText}>{city.name}</Text>
              <Button
                label={t('onboarding.changeField')}
                variant="text"
                onPress={() => {
                  setCity(null);
                  setStreet(null);
                  setStreets([]);
                  setHouses([]);
                  onSelect(null);
                }}
              />
            </View>
          ) : (
            <>
              <TextInput
                value={cityQuery}
                onChangeText={handleCityQueryChange}
                placeholder={t('onboarding.cityPlaceholder')}
                placeholderTextColor={colors.text3}
                accessibilityLabel={t('onboarding.cityLabel')}
                style={inputStyle}
              />
              {cityQuery.trim().length > 0 && cityQuery.trim().length < 3 ? (
                <Text variant="caption" tone="text3">
                  {t('onboarding.minCharsHint')}
                </Text>
              ) : null}
              {loadingCities ? <Skeleton height={48} /> : null}
              {!loadingCities && cities.length > 0 ? (
                <View style={styles.results}>
                  {cities.slice(0, 8).map((item) => (
                    <Pressable
                      key={item.id}
                      role="button"
                      accessibilityLabel={item.name}
                      onPress={() => setCity(item)}
                      style={({ pressed, focused }: { pressed: boolean; focused?: boolean }) => [
                        styles.option,
                        {
                          backgroundColor: pressed ? colors.surface2 : colors.surface,
                          borderColor: focused ? colors.text : colors.border,
                        },
                      ]}
                    >
                      <Text>{item.name}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
            </>
          )}
        </View>
      ) : null}

      {!needsCity || city ? (
        <View style={styles.field}>
          <Text variant="caption" tone="text2">
            {t('onboarding.streetLabel')}
          </Text>
          {street ? (
            <View style={[styles.chosen, { backgroundColor: colors.surface2, borderColor: colors.border }]}>
              <Text style={styles.chosenText}>{street.name}</Text>
              <Button
                label={t('onboarding.changeField')}
                variant="text"
                onPress={() => {
                  setStreet(null);
                  setHouseQuery('');
                  setHouses([]);
                  onSelect(null);
                }}
              />
            </View>
          ) : (
            <>
              <TextInput
                value={streetQuery}
                onChangeText={handleStreetQueryChange}
                placeholder={t('onboarding.streetPlaceholder')}
                placeholderTextColor={colors.text3}
                accessibilityLabel={t('onboarding.streetLabel')}
                style={inputStyle}
              />
              {streetQuery.trim().length > 0 && streetQuery.trim().length < 3 ? (
                <Text variant="caption" tone="text3">
                  {t('onboarding.minCharsHint')}
                </Text>
              ) : null}
              {loadingStreets ? (
                <View style={styles.results}>
                  <Skeleton height={48} />
                  <Skeleton height={48} />
                </View>
              ) : null}
              {!loadingStreets && streets.length > 0 ? (
                <View style={styles.results}>
                  {streets.slice(0, 8).map((item) => (
                    <Pressable
                      key={item.id}
                      role="button"
                      accessibilityLabel={item.name}
                      onPress={() => setStreet(item)}
                      style={({ pressed, focused }: { pressed: boolean; focused?: boolean }) => [
                        styles.option,
                        {
                          backgroundColor: pressed ? colors.surface2 : colors.surface,
                          borderColor: focused ? colors.text : colors.border,
                        },
                      ]}
                    >
                      <Text>{item.name}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
            </>
          )}
        </View>
      ) : null}

      {street ? (
        <View style={styles.field}>
          <Text variant="caption" tone="text2">
            {t('onboarding.houseLabel')}
          </Text>
          <TextInput
            value={houseQuery}
            onChangeText={setHouseQuery}
            placeholder={t('onboarding.housePlaceholder')}
            placeholderTextColor={colors.text3}
            accessibilityLabel={t('onboarding.houseLabel')}
            style={inputStyle}
          />
          {loadingHouses ? <Skeleton height={48} /> : null}
          {!loadingHouses && houses.length > 0 ? (
            <View style={styles.houseGrid}>
              {houses.slice(0, 16).map((house) => {
                const isSelected = selected?.buildingId === house.building_id;
                return (
                  <Pressable
                    key={house.building_id}
                    role="button"
                    accessibilityLabel={house.number}
                    onPress={() => handleSelectHouse(house)}
                    style={({ focused }: { pressed: boolean; focused?: boolean }) => [
                      styles.houseChip,
                      {
                        backgroundColor: isSelected ? colors.primary : colors.surface,
                        borderColor: focused ? colors.text : isSelected ? colors.primary : colors.border,
                      },
                    ]}
                  >
                    <Text variant="bodyStrong" tone={isSelected ? 'onPrimary' : 'text'} tabular>
                      {house.number}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
          ) : null}
        </View>
      ) : null}

      {loadingGroup ? <Skeleton height={56} rounded="card" /> : null}

      {selected && !loadingGroup ? (
        <Card tone="powerOnSoft">
          <Text variant="bodyStrong">{t('onboarding.foundQueue', { queue: selected.queue })}</Text>
          <Text variant="caption" tone="text2">
            {selected.address}
          </Text>
        </Card>
      ) : null}

      <Text variant="caption" tone="text2">
        {t('onboarding.addressPrivacyHint')}
      </Text>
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
  chosen: {
    minHeight: layout.minTouchTarget,
    borderWidth: 1,
    borderRadius: radius.sm,
    paddingLeft: space.md,
    paddingRight: space.xs,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: space.sm,
  },
  chosenText: { flex: 1 },
  results: { gap: space.xs },
  option: {
    minHeight: layout.minTouchTarget,
    borderWidth: 1,
    borderRadius: radius.sm,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    justifyContent: 'center',
  },
  houseGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  houseChip: {
    minHeight: layout.minTouchTarget,
    minWidth: 64,
    paddingHorizontal: space.md,
    borderWidth: 1,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
