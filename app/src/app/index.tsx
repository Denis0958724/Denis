import { Redirect } from 'expo-router';

import { useSettings } from '@/features/settings/store';

export default function Index() {
  const onboarded = useSettings((s) => s.onboarded);
  return <Redirect href={onboarded ? '/today' : '/onboarding'} />;
}
