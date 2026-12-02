// Default Expo Metro config plus .onnx as an asset type (trained models bundled for Android and iOS).
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);
config.resolver.assetExts.push('onnx');

module.exports = config;
