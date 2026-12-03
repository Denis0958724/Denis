import { Redirect } from 'expo-router';

import { hasDemoQueryParam, useDemoStore } from '@/demo/store';
import { useSettings } from '@/features/settings/store';

export default function Index() {
  const onboarded = useSettings((s) => s.onboarded);
  const demoActive = useDemoStore((s) => s.active);
  const enterApp = onboarded || demoActive || hasDemoQueryParam();
  return <Redirect href={enterApp ? '/today' : '/onboarding'} />;
}
