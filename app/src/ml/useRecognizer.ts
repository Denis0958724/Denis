// React hook for the camera and gallery screens. It never throws: a failed or unsure recognition
// resolves to null and the screen offers manual input.
import { useCallback, useEffect, useRef, useState } from 'react';

import { loadImage } from './image';
import { readCharge, recognitionAvailable, recognizeDevice, recognizeDeviceFrames } from './recognize';
// Explicit server recognition only: the photo leaves the device solely when the user presses
// the server recognition button in the manual input dialog (chat OBJECT claude-j2f6, 20:34).
import { inferChargeOnServer, inferDeviceOnServer } from './serverFallback';
import type { ChargeReading, DeviceGuess, Rect } from './types';

export interface Recognizer {
  /** null while checking, then whether on-device recognition works in this build. */
  available: boolean | null;
  busy: boolean;
  /** Device type from a photo of the whole device. */
  device(uri: string): Promise<DeviceGuess | null>;
  /** Device type from several photos of the same device: blurred ones dropped, the rest averaged (T-147). */
  deviceFrames(uris: string[]): Promise<(DeviceGuess & { framesUsed: number }) | null>;
  /** Charge from the part of the photo inside the guide frame (source pixels). */
  charge(uri: string, frame?: Rect, knownTotal?: number): Promise<ChargeReading | null>;
  /** Device type via POST /v1/infer/device. Rethrows ServerInferError: the dialog shows the reason. */
  deviceOnServer(uri: string): Promise<DeviceGuess | null>;
  /** Charge via POST /v1/infer/charge. Rethrows ServerInferError: the dialog shows the reason. */
  chargeOnServer(uri: string, frame?: Rect, knownTotal?: number): Promise<ChargeReading | null>;
}

export function useRecognizer(): Recognizer {
  const [available, setAvailable] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    recognitionAvailable()
      .then((v) => alive.current && setAvailable(v))
      .catch(() => alive.current && setAvailable(false));
    return () => {
      alive.current = false;
    };
  }, []);

  const guard = useCallback(async <T,>(fn: () => Promise<T | null>): Promise<T | null> => {
    setBusy(true);
    try {
      return await fn();
    } catch {
      return null;
    } finally {
      if (alive.current) setBusy(false);
    }
  }, []);

  const device = useCallback(
    (uri: string) => guard(async () => recognizeDevice(await loadImage(uri, 640))),
    [guard],
  );

  const deviceFrames = useCallback(
    (uris: string[]) =>
      guard(async () => recognizeDeviceFrames(await Promise.all(uris.map((u) => loadImage(u, 640))))),
    [guard],
  );

  const charge = useCallback(
    (uri: string, frame?: Rect, knownTotal?: number) =>
      guard(async () => readCharge(await loadImage(uri, 480, frame), knownTotal)),
    [guard],
  );

  // Server fallback: called only from the explicit button in the manual input dialog.
  // Unlike the local recognition, errors are rethrown: the dialog shows why the server
  // refused (offline, not configured, unsure) instead of a plain manual-input state.
  const guardThrow = useCallback(async <T,>(fn: () => Promise<T>): Promise<T> => {
    setBusy(true);
    try {
      return await fn();
    } finally {
      if (alive.current) setBusy(false);
    }
  }, []);

  const deviceOnServer = useCallback((uri: string) => guardThrow(() => inferDeviceOnServer(uri)), [guardThrow]);

  const chargeOnServer = useCallback(
    (uri: string, frame?: Rect, knownTotal?: number) =>
      guardThrow(() => inferChargeOnServer(uri, frame, knownTotal)),
    [guardThrow],
  );

  return { available, busy, device, deviceFrames, charge, deviceOnServer, chargeOnServer };
}
