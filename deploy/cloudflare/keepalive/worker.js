// Keeps the free Render server awake: Render Free sleeps after 15 minutes without requests and
// needs about 50 s to wake up, while the app gives up after 10 s. A cron trigger pings the health
// endpoint every 10 minutes. Only GET /v1/health is called; nothing is sent or stored.
const HEALTH_URL = 'https://svitlo-planer.onrender.com/v1/health';

async function ping() {
  const started = Date.now();
  try {
    const res = await fetch(HEALTH_URL, { headers: { 'User-Agent': 'svitlo-planer-keepalive' } });
    return { status: res.status, ms: Date.now() - started };
  } catch (e) {
    return { status: 0, ms: Date.now() - started, error: String(e) };
  }
}

export default {
  async scheduled(_event, _env, ctx) {
    ctx.waitUntil(ping().then((r) => console.log('keepalive', JSON.stringify(r))));
  },
  // Manual check: open the worker URL to run one ping and see the result.
  async fetch() {
    return Response.json(await ping());
  },
};
