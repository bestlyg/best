# Security model

Use a dedicated low-privilege account and a disposable VM for adversarial code. Local Seatbelt and Bubblewrap execution shares the host kernel. Only use trusted VM images, control planes, interpreters and extensions. This project has not undergone an independent security audit.

- No application credentials are placed in a script's environment. Shell and Python run with a new environment. The OS and language installation remain visible to the extent needed for execution. Keep personal data out of interpreter directories and runtime images.
- Choose a canonical, private host directory for each writable mount. Do not let other processes replace entries concurrently. Directory versions detect content changes but cannot protect against hostile filesystem races. Only mount files whose disclosure is authorized. Mount and command names should come from trusted configuration.
- Path restrictions filter the source view and validate staged writes before publishing. A script may create a temporary name in an otherwise writable directory. Read denial is not retroactive and never revokes data already obtained by a program.
- Treat every injected environment value as public to the script and its children. Environment values may appear in execution frames, launcher arguments and container metadata. Keep credentials on the host. Only trusted application code should set `env`. Do not forward the entire host environment or rely on a script-supplied variable for authorization.
- A command callback runs with host privileges. Validate its arguments and return only authorized data. A session service is callable by the host. A custom backend receives the authorized execution view and must enforce its own advertised guarantees. Do not log code, keys, private paths, raw provider errors or output in plugins.
- Live FUSE operations can commit during execution. Synchronized writes are published on success, one file at a time. Timeouts and failure are not rollbacks. Do not replay non-idempotent operations automatically.
- Enforce independent resource quotas in production. The output cap does not limit total disk usage, CPU, or processes across all backends. Provision a restricted Linux guest with Bubblewrap for the remote transports. Use TLS, private networking and strict SSH host verification. Only enable idle VM retention within a trusted identity boundary.

Report a problem privately via GitHub's private vulnerability reporting feature when available. Do not post real credentials or personal information.
