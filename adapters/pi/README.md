# @best-sandbox/pi

Local Pi Coding Agent 1.12.0 extension for a private, versioned BestSandbox workspace. From the Best repository root with Node 24, run `pnpm install --frozen-lockfile --ignore-scripts`, then `pnpm run build:pi` and `adapters/pi/node_modules/.bin/pi -e ./adapters/pi`.

Check `/best-workspace status` before running tools. The workspace starts empty. Use `/best-workspace save draft`, `diff draft` and `restore draft` with the same command prefix. The extension covers Pi file tools and Bash, leaving other extensions and host context under Pi's control. See the [guide](../../docs/agents/pi.md) and run `pnpm run test:pi` for offline integration tests.
