import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { space } from '@/theme/tokens';

/** Placeholder card for T-034 (schedule image recognition) until the model is integrated. */
export function PhotoScheduleCard() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  return (
    <View style={styles.wrap}>
      <Button
        variant="secondary"
        label={t('schedule.photoButton')}
        onPress={() => setOpen((prev) => !prev)}
      />
      {open ? (
        <Banner
          tone="neutral"
          title={t('schedule.photoSoonTitle')}
          body={t('schedule.photoSoonBody')}
          actionLabel={t('common.close')}
          onAction={() => setOpen(false)}
        />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
});
