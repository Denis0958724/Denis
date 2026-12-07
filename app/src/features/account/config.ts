// Firebase client configuration read from build-time EXPO_PUBLIC_* variables.
// Note: Firebase Web config fields are public client identifiers (not secrets);
// data protection is enforced by firestore.rules and Firebase Auth authorized domains.

export interface FirebaseWebConfig {
  apiKey: string;
  authDomain: string;
  projectId: string;
  appId: string;
  storageBucket?: string;
  messagingSenderId?: string;
}

export interface FirebaseEnvSource {
  apiKey?: string;
  authDomain?: string;
  projectId?: string;
  appId?: string;
  storageBucket?: string;
  messagingSenderId?: string;
}

function clean(v: string | undefined): string {
  return typeof v === 'string' ? v.trim() : '';
}

function readDefaultEnv(): FirebaseEnvSource {
  // Static dot-access is required so Expo/Metro inlines EXPO_PUBLIC_* at build time.
  return {
    apiKey: process.env.EXPO_PUBLIC_FIREBASE_API_KEY,
    authDomain: process.env.EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN,
    projectId: process.env.EXPO_PUBLIC_FIREBASE_PROJECT_ID,
    appId: process.env.EXPO_PUBLIC_FIREBASE_APP_ID,
    storageBucket: process.env.EXPO_PUBLIC_FIREBASE_STORAGE_BUCKET,
    messagingSenderId: process.env.EXPO_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
  };
}

export function getFirebaseConfig(source?: FirebaseEnvSource): FirebaseWebConfig | null {
  const env = source ?? readDefaultEnv();
  const apiKey = clean(env.apiKey);
  const authDomain = clean(env.authDomain);
  const projectId = clean(env.projectId);
  const appId = clean(env.appId);
  if (!apiKey || !authDomain || !projectId || !appId) {
    return null;
  }
  const config: FirebaseWebConfig = { apiKey, authDomain, projectId, appId };
  const storageBucket = clean(env.storageBucket);
  const messagingSenderId = clean(env.messagingSenderId);
  if (storageBucket) config.storageBucket = storageBucket;
  if (messagingSenderId) config.messagingSenderId = messagingSenderId;
  return config;
}

export function isFirebaseConfigured(source?: FirebaseEnvSource): boolean {
  return getFirebaseConfig(source) !== null;
}
