import { Tabs } from 'expo-router/js-tabs';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { DemoControls } from '@/demo/DemoControls';
import { useNotificationSync } from '@/features/notifications/useNotificationSync';
import { useBuildingGroupRecheck } from '@/features/onboarding/useBuildingGroupRecheck';
import { useSettingsDraft } from '@/features/settings/draft';
import { Icon, type IconName } from '@/icons/Icon';
import { useTheme } from '@/theme/ThemeProvider';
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

export default function TabsLayout() {
  const { colors } = useTheme();
  const { t } = useTranslation();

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
          elevation: 0,
          shadowOpacity: 0,
        },
        tabBarLabelStyle: { fontFamily: fonts.medium, fontSize: 11, lineHeight: 14 },
        tabBarItemStyle: { minHeight: 48 },
        sceneStyle: { backgroundColor: colors.bg },
        animation: 'none',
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
              <Icon name={tab.icon} color={focused ? colors.primary : colors.text2} size={24} />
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
});
