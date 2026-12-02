import { ApiError, apiGet, buildUrl, NetworkError } from '../client';

function response(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: '',
    json: async () => body,
  } as unknown as Response;
}

describe('buildUrl', () => {
  it('encodes params and skips empty ones', () => {
    expect(buildUrl('http://x/v1', '/schedule', { region: 'kyiv-city', queue: '3.1', provider: null, from: '' })).toBe(
      'http://x/v1/schedule?region=kyiv-city&queue=3.1',
    );
    expect(buildUrl('http://x/v1', '/regions')).toBe('http://x/v1/regions');
  });
});

describe('apiGet', () => {
  it('returns JSON on success', async () => {
    const fetchImpl = jest.fn(async () => response(200, { ok: true })) as unknown as typeof fetch;
    await expect(apiGet('/health', undefined, fetchImpl)).resolves.toEqual({ ok: true });
  });

  it('turns the contract error body into ApiError', async () => {
    const fetchImpl = (async () =>
      response(404, { error: { code: 'unknown_region', message: 'No such region' } })) as unknown as typeof fetch;
    const err = await apiGet('/schedule', { region: 'x' }, fetchImpl).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 404, code: 'unknown_region', message: 'No such region' });
  });

  it('handles a non-JSON error body', async () => {
    const fetchImpl = (async () =>
      ({ ok: false, status: 502, statusText: 'Bad Gateway', json: async () => { throw new Error('html'); } }) as unknown as Response) as unknown as typeof fetch;
    const err = await apiGet('/regions', undefined, fetchImpl).catch((e) => e);
    expect(err).toMatchObject({ status: 502, code: 'http_502' });
  });

  it('turns a failed request into NetworkError', async () => {
    const fetchImpl = (async () => {
      throw new TypeError('Network request failed');
    }) as unknown as typeof fetch;
    await expect(apiGet('/regions', undefined, fetchImpl)).rejects.toBeInstanceOf(NetworkError);
  });
});
