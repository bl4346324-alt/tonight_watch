import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.tonightwatch.app',
  appName: '今晚看点啥',
  webDir: 'dist',
  server: {
    androidScheme: 'http',
  },
};

export default config;
