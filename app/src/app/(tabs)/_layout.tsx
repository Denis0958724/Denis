import { Tabs } from 'expo-router/js-tabs';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { DemoControls } from '@/demo/DemoControls';
import { useNotificationSync } from '@/features/notifications/useNotificationSync';
import { useBuildingGroupRecheck } from '@/features/onboarding/useBuildingGroupRecheck';
import { useSettingsDraft } from '@/features/settings/draft';
import { Icon, type IconName } from '@/icons/Icon';
import { useTheme } from '@/theme/ThemeProvider';
import { useReducedMotion } from '@/theme/useReducedMotion';
import { fonts } from '@/theme/tokens';

function AppSyncBridge() {
  useNotificationSync();
  useBuildingGroupRecheck();
  return null;
}

const tabs: { name: string; icon: IconName; label: string }[] = [
  { name: 'today', icon: 'tab-today', label: 'tabs.today' },
  { name: 'schedule', icon: 'tab-schedule', label: 'tabs.schedule' },
  { name: 'devices', icon: 'tab-devices', label: 'tabs.devices' },
  { name: 'settings', icon: 'tab-settings', label: 'tabs.settings' },
];

/** Icon, the full label line and the paddings fit without squeezing the label (BUG-031). */
const TAB_BAR_HEIGHT = 60;

export default function TabsLayout() {
  const { colors } = useTheme();
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const reducedMotion = useReducedMotion();

  return (
    <View style={[styles.root, { backgroundColor: colors.bg }]}>
      <AppSyncBridge />
      <DemoControls />
      <Tabs
        screenOptions={{
          headerShown: false,
          tabBarActiveTintColor: colors.primary,
          tabBarInactiveTintColor: colors.text2,
          tabBarStyle: {
            backgroundColor: colors.surface,
            borderTopColor: colors.border,
            borderTopWidth: 1,
            height: TAB_BAR_HEIGHT + insets.bottom,
          },
          tabBarLabelStyle: { fontFamily: fonts.medium, fontSize: 11, lineHeight: 14 },
          tabBarItemStyle: { minHeight: 48 },
          sceneStyle: { backgroundColor: colors.bg },
          animation: reducedMotion ? 'none' : 'fade',
        }}
      >
        {tabs.map((tab) => (
          <Tabs.Screen
            key={tab.name}
            name={tab.name}
            listeners={({ navigation }) => ({
              // Unsaved settings are not applied on their own (02_ДИЗАЙН.md 6.4б): leaving Settings asks first.
              tabPress: (e) => {
                const state = navigation.getState();
                const current = state.routes[state.index]?.name;
                const draft = useSettingsDraft.getState();
                if (current === 'settings' && tab.name !== 'settings' && draft.dirty) {
                  e.preventDefault();
                  draft.setPendingLeave(tab.name);
                }
              },
            })}
            options={{
              title: t(tab.label),
              tabBarAccessibilityLabel: t(tab.label),
              tabBarIcon: ({ focused }) => (
                <View style={styles.iconWrap}>
                  <View
                    style={[
                      styles.activeBar,
                      { backgroundColor: focused ? colors.primary : 'transparent' },
                    ]}
                  />
                  <Icon name={tab.icon} color={focused ? colors.primary : colors.text2} size={22} />
                </View>
              ),
            }}
          />
        ))}
      </Tabs>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  iconWrap: { alignItems: 'center', justifyContent: 'center', gap: 3 },
  activeBar: { width: 24, height: 2 },
});
