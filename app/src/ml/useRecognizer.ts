// React hook for the camera and gallery screens. It never throws: a failed or unsure recognition
// resolves to null and the screen offers manual input.
import { useCallback, useEffect, useRef, useState } from 'react';

import { loadImage } from './image';
import { readCharge, recognitionAvailable, recognizeDevice } from './recognize';
import type { ChargeReading, DeviceGuess, Rect } from './types';

export interface Recognizer {
  /** null while checking, then whether on-device recognition works in this build. */
  available: boolean | null;
  busy: boolean;
  /** Device type from a photo of the whole device. */
  device(uri: string): Promise<DeviceGuess | null>;
  /** Charge from the part of the photo inside the guide frame (source pixels). */
  charge(uri: string, frame?: Rect, knownTotal?: number): Promise<ChargeReading | null>;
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

  const charge = useCallback(
    (uri: string, frame?: Rect, knownTotal?: number) =>
      guard(async () => readCharge(await loadImage(uri, 480, frame), knownTotal)),
    [guard],
  );

  return { available, busy, device, charge };
}
