// Copies each region's static city-pack files the browser needs into public/data/<region>/.
import { copyFileSync, existsSync, mkdirSync, readdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = dirname(dirname(fileURLToPath(import.meta.url)))
const packs = join(root, '..', 'data', 'citypack')
const regions = readdirSync(packs).filter((r) => existsSync(join(packs, r, 'config.json')))
for (const region of regions) {
  const dest = join(root, 'public', 'data', region)
  mkdirSync(dest, { recursive: true })
  for (const f of ['zones.geojson', 'roads.geojson', 'waterways.geojson', 'shelters.json']) {
    copyFileSync(join(packs, region, f), join(dest, f))
  }
}
console.log(`city-pack data synced for ${regions.length} region(s): ${regions.join(', ')}`)
