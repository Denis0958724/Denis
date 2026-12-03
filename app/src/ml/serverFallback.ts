// Resolved by TypeScript and jest; Metro picks serverFallback.web.ts or
// serverFallback.native.ts at build time. Both export the same two functions.
export { inferDeviceOnServer, inferChargeOnServer } from './serverFallback.native';
export { ServerInferError } from './serverFallbackShared';
