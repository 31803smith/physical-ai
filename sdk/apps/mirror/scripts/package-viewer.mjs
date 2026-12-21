// Package the ESM bundle, worker and declarations without the standalone page or any simulator data.
import { writeFileSync } from 'node:fs';

writeFileSync('viewer/package.json', JSON.stringify({
  name: '@physical-ai/mirror',
  version: '0.1.0',
  private: true,
  type: 'module',
  main: './index.js',
  types: './types/mirror/src/viewer/index.d.ts',
  peerDependencies: { react: '^19', three: '0.187.0', meshoptimizer: '1.1.1', 'mp4-muxer': '5.2.2' },
}, null, 2) + '\n');
