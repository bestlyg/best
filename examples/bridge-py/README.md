# Bridge a file-based job service

Run `BEST_SANDBOX_SKIP_RUNNER=1 uv run --locked python main.py` from this directory.
The callback simulates one allowed copy operation and prints `orders,42`.
It never invokes a shell. Replace the callback with a trusted isolated service that
enforces permissions, deadlines and cleanup before accepting arbitrary scripts.
