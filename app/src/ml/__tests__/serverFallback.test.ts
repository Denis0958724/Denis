// The shared part of the server fallback (serverFallbackShared.ts): the request goes to
// /v1/infer/<kind>, {"result": ...} is unwrapped, null stays null, error bodies become
// ServerInferError with the server's code. The platform files only build the FormData.
import { postInfer, ServerInferError } from '../serverFallbackShared';

const deviceGuess = {
  kind: 'powerbank' as const,
  confidence: 0.91,
  top3: [{ kind: 'powerbank' as const, confidence: 0.91 }],
  accepted: true,
};

function ok(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as unknown as Response;
}

function fail(status: number, code: string): Response {
  return {
    ok: false,
    status,
    statusText: 'Service Unavailable',
    json: async () => ({ error: { code, message: 'inference dependencies are not installed' } }),
  } as unknown as Response;
}

describe('postInfer', () => {
  test('sends the form to /v1/infer/<kind> and unwraps the result', async () => {
    const calls: { url: string; init: RequestInit }[] = [];
    const fetchImpl = (async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      return ok({ result: deviceGuess, updated_at: '2026-12-03T22:10:00+02:00' });
    }) as unknown as typeof fetch;

    const form = new FormData();
    form.append('file', 'photo-bytes');
    const guess = await postInfer('device', form, fetchImpl);

    expect(guess).toEqual(deviceGuess);
    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe('http://localhost:8000/v1/infer/device');
    expect(calls[0].init.method).toBe('POST');
    expect(calls[0].init.body).toBe(form);
  });

  test('charge endpoint URL and an unsure answer give null', async () => {
    const fetchImpl = (async () => ok({ result: null, updated_at: '2026-12-03T22:10:00+02:00' })) as unknown as typeof fetch;
    const reading = await postInfer('charge', new FormData(), fetchImpl);
    expect(reading).toBeNull();
  });

  test.each([
    [503, 'infer_not_configured'],
    [503, 'model_missing'],
    [503, 'infer_failed'],
    [400, 'image_decode'],
  ])('%i %s becomes ServerInferError with the server code', async (status, code) => {
    const fetchImpl = (async () => fail(status, code)) as unknown as typeof fetch;
    await expect(postInfer('device', new FormData(), fetchImpl)).rejects.toMatchObject({
      name: 'ServerInferError',
      status,
      code,
    });
  });

  test('a network failure becomes ServerInferError with code network_error', async () => {
    const fetchImpl = (async () => {
      throw new TypeError('Network request failed');
    }) as unknown as typeof fetch;
    await expect(postInfer('charge', new FormData(), fetchImpl)).rejects.toMatchObject({
      name: 'ServerInferError',
      status: 0,
      code: 'network_error',
    });
  });

  test('a non-JSON error body still produces a ServerInferError', async () => {
    const fetchImpl = (async () =>
      ({ ok: false, status: 502, statusText: 'Bad Gateway', json: async () => {
        throw new Error('not json');
      } }) as unknown as Response) as unknown as typeof fetch;
    const error = await postInfer('device', new FormData(), fetchImpl).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ServerInferError);
    expect((error as ServerInferError).code).toBe('http_502');
  });
});
