// Resolved by TypeScript and jest; Metro picks serverPhoto.web.ts or serverPhoto.native.ts at build
// time. Both export the same inferSchedulePhoto function.
export { inferSchedulePhoto } from './serverPhoto.native';
export { SCHEDULE_PHOTO_TIMEOUT_MS, type SchedulePhotoAnswer } from './serverPhotoShared';
