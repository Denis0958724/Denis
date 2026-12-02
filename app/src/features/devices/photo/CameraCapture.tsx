// Camera with a guide frame for the charge indicator, plus picking a photo from the gallery (T-018).
// Web: the browser camera when there is one, otherwise the file picker right away.
import { CameraView, useCameraPermissions } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import { useEffect, useRef, useState } from 'react';
import { Linking, Platform, StyleSheet, View, type LayoutChangeEvent } from 'react-native';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { Text } from '@/components/ui/Text';
import { Icon } from '@/icons/Icon';
import type { Rect } from '@/ml/types';
import { useTheme } from '@/theme/ThemeProvider';
import { darkColors, lightColors, radius, space } from '@/theme/tokens';

import { frameToPhoto, guideFrame } from './result';

export interface CapturedPhoto {
  uri: string;
  /** The guide frame in photo pixels; absent for gallery photos, which have no frame. */
  frame?: Rect;
}

export interface CameraCaptureProps {
  onPhoto: (photo: CapturedPhoto) => void;
}

/** Opens the system gallery. Resolves to null when the user cancels. */
export async function pickFromGallery(): Promise<CapturedPhoto | null> {
  const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.9, exif: false, allowsEditing: false });
  if (result.canceled || result.assets.length === 0) return null;
  return { uri: result.assets[0].uri };
}

export function CameraCapture({ onPhoto }: CameraCaptureProps) {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const [permission, requestPermission] = useCameraPermissions();
  const [cameraFailed, setCameraFailed] = useState(false);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<{ width: number; height: number } | null>(null);
  const camera = useRef<CameraView>(null);

  // Web without any camera: go straight to the file picker, as the task asks.
  const [webHasCamera, setWebHasCamera] = useState<boolean | null>(Platform.OS === 'web' ? null : true);
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    CameraView.isAvailableAsync()
      .then(setWebHasCamera)
      .catch(() => setWebHasCamera(false));
  }, []);

  const gallery = async () => {
    const photo = await pickFromGallery();
    if (photo) onPhoto(photo);
  };

  const shoot = async () => {
    if (!camera.current || !view || busy) return;
    setBusy(true);
    try {
      const pic = await camera.current.takePictureAsync({ quality: 0.85, exif: false, shutterSound: false });
      if (pic) onPhoto({ uri: pic.uri, frame: frameToPhoto(view, guideFrame(view), pic) });
    } catch {
      setCameraFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const onLayout = (e: LayoutChangeEvent) => {
    const { width, height } = e.nativeEvent.layout;
    if (width > 0 && height > 0) setView({ width, height });
  };

  const galleryButton = <Button label={t('device.photo.gallery')} variant="secondary" onPress={gallery} />;

  if (permission === null || webHasCamera === null) {
    return <Skeleton height={320} rounded="card" />;
  }

  if (cameraFailed || webHasCamera === false) {
    return (
      <Card>
        <Text variant="h3">{t('device.photo.noCameraTitle')}</Text>
        <Text tone="text2">{t('device.photo.noCameraBody')}</Text>
        <Button label={t('device.photo.gallery')} onPress={gallery} style={styles.start} />
      </Card>
    );
  }

  if (!permission.granted) {
    const blocked = !permission.canAskAgain;
    return (
      <Card>
        <Text variant="h3">{t('device.photo.permissionTitle')}</Text>
        <Text tone="text2">{t(blocked ? 'device.photo.permissionBlocked' : 'device.photo.permissionBody')}</Text>
        <View style={styles.actions}>
          {blocked ? (
            Platform.OS !== 'web' ? (
              <Button label={t('device.photo.openSettings')} onPress={() => Linking.openSettings()} />
            ) : null
          ) : (
            <Button label={t('device.photo.allow')} onPress={() => requestPermission()} />
          )}
          {galleryButton}
        </View>
      </Card>
    );
  }

  const frame = view ? guideFrame(view) : null;
  return (
    <View style={styles.wrap}>
      <View
        style={[styles.preview, { backgroundColor: darkColors.bg, borderColor: colors.border }]}
        onLayout={onLayout}
        accessibilityLabel={t('device.photo.previewLabel')}
      >
        <CameraView
          ref={camera}
          style={StyleSheet.absoluteFill}
          facing="back"
          active
          onCameraReady={() => setReady(true)}
          onMountError={() => setCameraFailed(true)}
        />
        {frame ? (
          <View
            pointerEvents="none"
            style={[styles.frame, { left: frame.x, top: frame.y, width: frame.w, height: frame.h, borderColor: lightColors.surface }]}
          >
            <View style={[styles.frameInner, { borderColor: darkColors.bg }]} />
          </View>
        ) : null}
      </View>
      <Text tone="text2" align="center">
        {t('device.photo.aimHint')}
      </Text>
      <View style={styles.actions}>
        <Button
          label={t('device.photo.shoot')}
          onPress={shoot}
          disabled={!ready || !view}
          busy={busy}
          icon={<Icon name="camera" size={20} color={colors.onPrimary} />}
          style={styles.grow}
        />
        {galleryButton}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.sm },
  preview: { width: '100%', aspectRatio: 3 / 4, maxHeight: 520, borderRadius: radius.card, overflow: 'hidden', borderWidth: 1 },
  frame: { position: 'absolute', borderWidth: 2, borderRadius: radius.sm },
  frameInner: { flex: 1, borderWidth: 1, borderRadius: radius.sm },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  grow: { flexGrow: 1 },
  start: { alignSelf: 'flex-start' },
});
