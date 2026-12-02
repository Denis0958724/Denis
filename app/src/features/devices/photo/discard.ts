// Browser: a photo lives only in memory (data: URI from the camera, blob: URI from the file picker).
// Dropping the reference is enough for data:, a blob: URL is revoked so the browser frees it at once.

export function discardPhoto(uri: string | null | undefined): void {
  if (uri && uri.startsWith('blob:')) {
    try {
      URL.revokeObjectURL(uri);
    } catch {
      // Already revoked or not ours: nothing to free.
    }
  }
}
