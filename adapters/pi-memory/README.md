# @best-memory/pi

Local Pi Coding Agent 1.12.0 extension for BestMemory. From the Best repository root with Node 24, run `pnpm install --frozen-lockfile --ignore-scripts`, then `pnpm run build:pi` and `adapters/pi/node_modules/.bin/pi -e ./adapters/pi-memory`.

Try `/best-memory remember aurora is blue` and `/best-memory search aurora`. Use `/best-memory forget ID` to withdraw a source. Notes are session-scoped and captured manually by default. Subsequent model requests can include matching notes. See the [guide](../../docs/memory/pi.md) for sharing and capture controls. Run `pnpm run test:pi` for offline integration tests.
