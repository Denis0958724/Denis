// Android and iOS runtime. onnxruntime-react-native needs a development build (EAS) and a config
// plugin for the current SDK; until that build exists the runtime reports itself unavailable and
// the caller falls back to server inference (/v1/infer/*) or manual input.
import { RuntimeUnavailableError, type Runtime } from './runtimeTypes';

export const runtime: Runtime = {
  async available() {
    return false;
  },
  async load() {
    throw new RuntimeUnavailableError('on-device runtime is not part of this build');
  },
};
