#!/usr/bin/env node
// Check that the measuring tools can run here: Node 18+, Playwright, and a browser. Prints exactly what to install if not.
// Usage: node setup.mjs
import { loadPlaywright, launch, CACHE } from "./lib.mjs";

const major = +process.versions.node.split(".")[0];
if (major < 18) { console.log(`✗ Node ${process.versions.node}: need Node 18 or newer (https://nodejs.org).`); process.exit(2); }
console.log(`✓ Node ${process.versions.node}`);
try { const { from } = await loadPlaywright(); console.log(`✓ Playwright: ${from}`); }
catch (e) { console.log(`✗ ${e.message}`); process.exit(2); }
try { const b = await launch(); console.log(`✓ Browser: ${b.__channel} ${b.version()}`); await b.close(); }
catch (e) { console.log(`✗ ${e.message}`); process.exit(2); }
console.log(`Ready. (Shared install folder: ${CACHE})`);
