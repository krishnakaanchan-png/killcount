import { copyFile, mkdir } from 'node:fs/promises';
import { join } from 'node:path';

const icons = ['shield_checkmark_24_regular', 'arrow_sync_24_regular', 'add_24_regular', 'arrow_download_24_regular',
  'play_24_regular', 'lock_closed_24_regular', 'dismiss_24_regular', 'checkmark_24_regular', 'code_24_regular',
  'document_24_regular', 'warning_24_regular'];
const destination = join('testguard', 'web', 'icons');
await mkdir(destination, { recursive: true });
for (const icon of icons) {
  await copyFile(join('node_modules', '@fluentui', 'svg-icons', 'icons', `${icon}.svg`), join(destination, `${icon}.svg`));
}
console.log(`Copied ${icons.length} Microsoft Fluent icons.`);