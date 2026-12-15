// Export the frontend's capability data as JSON test data for the backend.
// Run from the repo root: npx vite-node scripts/export-capabilities.mjs
import { mkdirSync, writeFileSync } from 'node:fs'
import { referenceCapabilities } from '../src/data/library.js'
import { capabilities as acme } from '../src/data/tenants/acme.js'
import { capabilities as meridian } from '../src/data/tenants/meridian.js'
import { capabilities as solvara } from '../src/data/tenants/solvara.js'

const data = { acme, meridian, solvara, library: referenceCapabilities }
const folder = 'backend/services/repository/tests/fixtures'
mkdirSync(folder, { recursive: true })
writeFileSync(`${folder}/frontend_capabilities.json`, JSON.stringify(data, null, 2) + '\n')
console.log(`Wrote ${Object.values(data).flat().length} capabilities to ${folder}/frontend_capabilities.json`)
