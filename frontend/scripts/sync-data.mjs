// Copies the static city-pack files the browser needs into public/data.
import { copyFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = dirname(dirname(fileURLToPath(import.meta.url)))
const src = join(root, '..', 'data', 'citypack', 'mumbai-pilot')
const dest = join(root, 'public', 'data')
mkdirSync(dest, { recursive: true })
for (const f of ['zones.geojson', 'roads.geojson', 'waterways.geojson', 'shelters.json']) {
  copyFileSync(join(src, f), join(dest, f))
}
console.log('city-pack data synced to public/data')
