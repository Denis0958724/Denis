// Lazy modular Firebase Auth (Google) + Cloud Firestore adapter (T-151).
// Never initializes Firebase when EXPO_PUBLIC_FIREBASE_* env vars are absent.

import { Platform } from 'react-native';

import { AccountError, type AccountBackend, type AccountErrorCode, type AccountUser } from './backend';
import { getFirebaseConfig, isFirebaseConfigured, type FirebaseWebConfig } from './config';
import { validateCloudPayload } from './syncPayload';

interface FirebaseHandles {
  app: import('firebase/app').FirebaseApp;
  auth: import('firebase/auth').Auth;
  db: import('firebase/firestore').Firestore;
}

let handlesPromise: Promise<FirebaseHandles> | null = null;

function mapFirebaseError(err: unknown): AccountErrorCode {
  if (err instanceof AccountError) return err.code;
  const code = typeof err === 'object' && err !== null && 'code' in err ? String((err as { code: unknown }).code) : '';
  if (code === 'auth/popup-closed-by-user' || code === 'auth/cancelled-popup-request') return 'popup_closed';
  if (code === 'auth/popup-blocked') return 'popup_blocked';
  if (code === 'auth/unauthorized-domain') return 'unauthorized_domain';
  if (code === 'auth/network-request-failed' || code === 'unavailable' || code === 'failed-precondition') {
    return 'offline';
  }
  if (code === 'permission-denied') return 'permission_denied';
  if (code === 'auth/requires-recent-login') return 'requires_recent_login';
  return 'unknown';
}

async function ensureHandles(config: FirebaseWebConfig): Promise<FirebaseHandles> {
  if (!handlesPromise) {
    handlesPromise = (async () => {
      const [appMod, authMod, fsMod] = await Promise.all([
        import('firebase/app'),
        import('firebase/auth'),
        import('firebase/firestore'),
      ]);
      const existing = appMod.getApps();
      const app = existing.length > 0 ? existing[0] : appMod.initializeApp(config);
      const auth = authMod.getAuth(app);
      const db = fsMod.getFirestore(app);
      return { app, auth, db };
    })().catch((err) => {
      handlesPromise = null;
      throw err;
    });
  }
  return handlesPromise;
}

function toAccountUser(u: import('firebase/auth').User | null): AccountUser | null {
  if (!u) return null;
  return {
    uid: u.uid,
    email: u.email ?? null,
    displayName: u.displayName ?? null,
  };
}

export function createFirebaseBackend(): AccountBackend {
  return {
    isConfigured() {
      return isFirebaseConfigured();
    },

    subscribeAuth(onUser) {
      const config = getFirebaseConfig();
      if (!config) {
        onUser(null);
        return () => undefined;
      }
      let unsub: (() => void) | null = null;
      let disposed = false;
      ensureHandles(config)
        .then(async ({ auth }) => {
          if (disposed) return;
          const authMod = await import('firebase/auth');
          if (disposed) return;
          unsub = authMod.onAuthStateChanged(auth, (u) => onUser(toAccountUser(u)));
        })
        .catch(() => {
          if (!disposed) onUser(null);
        });
      return () => {
        disposed = true;
        if (unsub) unsub();
      };
    },

    async signInWithGoogle() {
      const config = getFirebaseConfig();
      if (!config) throw new AccountError('unconfigured');
      if (Platform.OS !== 'web') {
        throw new AccountError('unsupported_platform');
      }
      try {
        const { auth } = await ensureHandles(config);
        const authMod = await import('firebase/auth');
        const provider = new authMod.GoogleAuthProvider();
        provider.setCustomParameters({ prompt: 'select_account' });
        const result = await authMod.signInWithPopup(auth, provider);
        const user = toAccountUser(result.user);
        if (!user) throw new AccountError('unknown');
        return user;
      } catch (err) {
        throw new AccountError(mapFirebaseError(err));
      }
    },

    async signOut() {
      const config = getFirebaseConfig();
      if (!config) return;
      try {
        const { auth } = await ensureHandles(config);
        const authMod = await import('firebase/auth');
        await authMod.signOut(auth);
      } catch (err) {
        throw new AccountError(mapFirebaseError(err));
      }
    },

    async readCloudDoc(uid) {
      const config = getFirebaseConfig();
      if (!config) return null;
      try {
        const { db } = await ensureHandles(config);
        const fsMod = await import('firebase/firestore');
        const snap = await fsMod.getDoc(fsMod.doc(db, 'users', uid));
        if (!snap.exists()) return null;
        return validateCloudPayload(snap.data());
      } catch (err) {
        throw new AccountError(mapFirebaseError(err));
      }
    },

    async writeCloudDoc(uid, payload) {
      const config = getFirebaseConfig();
      if (!config) return;
      try {
        const { db } = await ensureHandles(config);
        const fsMod = await import('firebase/firestore');
        await fsMod.setDoc(fsMod.doc(db, 'users', uid), payload);
      } catch (err) {
        throw new AccountError(mapFirebaseError(err));
      }
    },

    async deleteCloudDoc(uid) {
      const config = getFirebaseConfig();
      if (!config) return;
      try {
        const { db } = await ensureHandles(config);
        const fsMod = await import('firebase/firestore');
        await fsMod.deleteDoc(fsMod.doc(db, 'users', uid));
      } catch (err) {
        throw new AccountError(mapFirebaseError(err));
      }
    },

    async deleteAuthUser() {
      const config = getFirebaseConfig();
      if (!config) return;
      try {
        const { auth } = await ensureHandles(config);
        const authMod = await import('firebase/auth');
        if (auth.currentUser) {
          await authMod.deleteUser(auth.currentUser);
        }
      } catch (err) {
        throw new AccountError(mapFirebaseError(err));
      }
    },
  };
}
