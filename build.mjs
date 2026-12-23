// src/ + data/ -> index.html, one file that also works offline
import { buildSync } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';

const js = buildSync({ entryPoints: ['src/main.js'], bundle: true, minify: true, format: 'esm', target: 'es2022', charset: 'ascii', write: false })
  .outputFiles[0].text.replaceAll('</script', '<\\/script');
const html = readFileSync('src/page.html', 'utf8')
  .replace('__HDR__', () => readFileSync('data/model.json', 'utf8'))
  .replace('__BIN__', () => readFileSync('data/model.bin.gz').toString('base64'))
  .replace('__JS__', () => js);
writeFileSync('index.html', html);
console.log(`index.html ${(html.length / 1e6).toFixed(1)} MB`);