import { spawn, type ChildProcess } from "node:child_process";
import { constants } from "node:fs";
import { access, open, stat } from "node:fs/promises";
import type { ServerHttp2Stream } from "node:http2";
import { delimiter, isAbsolute, join, relative, resolve } from "node:path";
import { createInterface } from "node:readline";
import { validateVolumePath } from "best-sandbox";

const NL = String.fromCharCode(10);

const perlPty = [
  "use strict;",
  "use warnings;",
  "use POSIX qw(:fcntl_h :sys_wait_h setsid tcgetpgrp SIGINT SIGTERM SIGKILL SIGTSTP SIGHUP);",
  "my $NL = chr(10);",
  "my $NUL = chr(0);",
  "my $has_hires = eval { require Time::HiRes; 1 };",
  "sub now { return $has_hires ? Time::HiRes::time() : time(); }",
  "my ($cols, $rows, @argv) = @ARGV;",
  'die "Missing argv$NL" unless @argv;',
  "my ($TIOCPTYGRANT, $TIOCPTYUNLK, $TIOCPTYGNAME, $TIOCSCTTY, $TIOCSWINSZ) =",
  '  $^O eq "darwin"',
  "    ? (0x20007454, 0x20007452, 0x40807453, 0x20007461, 0x80087467)",
  "    : (0, 0x40045431, 0x80045430, 0x540e, 0x5414);",
  'my $mfd = POSIX::open("/dev/ptmx", O_RDWR | O_NOCTTY);',
  'die "openpt: $!$NL" unless defined $mfd;',
  'open(my $mfh, "+<&=", $mfd) or die "fdopen: $!$NL";',
  "my $slave;",
  'if ($^O eq "darwin") {',
  "  my $z = 0;",
  '  ioctl($mfh, $TIOCPTYGRANT, $z) or die "grant: $!$NL";',
  '  ioctl($mfh, $TIOCPTYUNLK, $z) or die "unlock: $!$NL";',
  "  my $buf = $NUL x 128;",
  '  ioctl($mfh, $TIOCPTYGNAME, $buf) or die "gname: $!$NL";',
  "  my $nul_pos = index($buf, $NUL);",
  "  $slave = $nul_pos >= 0 ? substr($buf, 0, $nul_pos) : $buf;",
  "} else {",
  '  my $zero = pack("i", 0);',
  '  ioctl($mfh, $TIOCPTYUNLK, $zero) or die "unlock: $!$NL";',
  '  my $n = pack("I", 0);',
  '  ioctl($mfh, $TIOCPTYGNAME, $n) or die "gptn: $!$NL";',
  '  $slave = "/dev/pts/" . unpack("I", $n);',
  "}",
  'my $ws = pack("SSSS", int($rows), int($cols), 0, 0);',
  "ioctl($mfh, $TIOCSWINSZ, $ws);",
  "my $pid = fork();",
  'die "fork: $!$NL" unless defined $pid;',
  "if ($pid == 0) {",
  "  close($mfh);",
  "  setsid();",
  "  my $sfd = POSIX::open($slave, O_RDWR);",
  '  die "open slave: $!$NL" unless defined $sfd;',
  '  open(my $sfh, "+<&=", $sfd) or die "sfdopen: $!$NL";',
  "  my $z = 0;",
  "  ioctl($sfh, $TIOCSCTTY, $z);",
  '  my $cws = pack("SSSS", int($rows), int($cols), 0, 0);',
  "  ioctl($sfh, $TIOCSWINSZ, $cws);",
  "  POSIX::dup2($sfd, 0);",
  "  POSIX::dup2($sfd, 1);",
  "  POSIX::dup2($sfd, 2);",
  "  close($sfh) if $sfd > 2;",
  "  { exec { $argv[0] } @argv; }",
  "  POSIX::_exit(127);",
  "}",
  "my %sigs = (SIGINT => SIGINT, SIGTERM => SIGTERM, SIGKILL => SIGKILL, SIGTSTP => SIGTSTP, SIGHUP => SIGHUP);",
  "$| = 1;",
  'print "P $pid$NL";',
  'my $pending = "";',
  "my ($stdin_open, $pty_open, $exited, $status, $terminating, $kill_at) = (1, 1, 0, 0, 0, 0);",
  "sub reap {",
  "  return if $exited;",
  "  my $r = waitpid($pid, WNOHANG);",
  "  if ($r == $pid || $r == -1) { $exited = 1; $status = $?; }",
  "}",
  "sub start_terminate {",
  "  my ($grace_ms) = @_;",
  "  return if $terminating;",
  "  $terminating = 1;",
  "  $grace_ms = 1000 if !defined($grace_ms) || $grace_ms < 0;",
  "  $kill_at = now() + ($grace_ms / 1000.0);",
  "  POSIX::kill(-$pid, SIGHUP);",
  "  reap();",
  "}",
  "while ($pty_open || !$exited) {",
  "  reap();",
  "  if ($terminating && !$exited && now() >= $kill_at) {",
  "    POSIX::kill(-$pid, SIGKILL);",
  "    reap();",
  "  }",
  "  last if !$pty_open && $exited;",
  '  my $rin = "";',
  "  vec($rin, 0, 1) = 1 if $stdin_open && !$terminating;",
  "  vec($rin, $mfd, 1) = 1 if $pty_open;",
  "  my $timeout = ($terminating || $exited) ? 0.05 : 0.2;",
  "  my $n = select(my $rout = $rin, undef, undef, $timeout);",
  "  next unless defined($n);",
  "  if ($pty_open && vec($rout, $mfd, 1)) {",
  '    my $chunk = "";',
  "    my $len = POSIX::read($mfd, $chunk, 8192);",
  "    if (!defined($len) || $len <= 0) { $pty_open = 0; }",
  '    else { print "O " . unpack("H*", $chunk) . $NL; }',
  "  } elsif ($exited && $pty_open) {",
  "    $pty_open = 0;",
  "  }",
  "  if ($stdin_open && !$terminating && vec($rout, 0, 1)) {",
  '    my $chunk = "";',
  "    my $len = POSIX::read(0, $chunk, 65536);",
  "    if (!defined($len) || $len <= 0) { $stdin_open = 0; start_terminate(1000); }",
  "    else {",
  "      $pending .= $chunk;",
  "      while ((my $idx = index($pending, $NL)) >= 0) {",
  "        my $line = substr($pending, 0, $idx);",
  "        $pending = substr($pending, $idx + 1);",
  "        my @parts = split(/ /, $line, 4);",
  '        my $cmd = $parts[0] // "";',
  '        if ($cmd eq "W") {',
  "          my $id = $parts[1];",
  '          my $bytes = pack("H*", $parts[2] // "");',
  "          my $ok = 1;",
  "          while (length($bytes) > 0) {",
  "            my $w = POSIX::write($mfd, $bytes, length($bytes));",
  "            if (!defined($w) || $w <= 0) { $ok = 0; last; }",
  "            $bytes = substr($bytes, $w);",
  "          }",
  '          print "A $id $ok$NL";',
  '        } elsif ($cmd eq "R") {',
  "          my ($id, $c, $r) = ($parts[1], int($parts[2]), int($parts[3]));",
  '          my $nws = pack("SSSS", $r, $c, 0, 0);',
  "          my $ok = ioctl($mfh, $TIOCSWINSZ, $nws) ? 1 : 0;",
  '          print "A $id $ok$NL";',
  '        } elsif ($cmd eq "F") {',
  "          my $id = $parts[1];",
  "          my $fg = tcgetpgrp($mfd);",
  '          print((defined($fg) && $fg > 0) ? "A $id 1 $fg$NL" : "A $id 0$NL");',
  '        } elsif ($cmd eq "S") {',
  '          my ($id, $name) = ($parts[1], $parts[2] // "");',
  "          my $snum = $sigs{$name};",
  "          my $fg = tcgetpgrp($mfd);",
  "          if (defined($snum) && defined($fg) && $fg > 0 && POSIX::kill(-$fg, $snum)) {",
  '            print "A $id 1 $fg$NL";',
  "          } else {",
  '            print "A $id 0$NL";',
  "          }",
  '        } elsif ($cmd eq "T") {',
  "          start_terminate(int($parts[1] // 1000));",
  "        }",
  "      }",
  "    }",
  "  }",
  "}",
  "close($mfh);",
  "if (!$exited) {",
  "  POSIX::kill(-$pid, SIGKILL);",
  "  waitpid($pid, 0);",
  "  $status = $?;",
  "}",
  "my $sig = $status & 127;",
  'my $code = $sig ? "-" : ($status >> 8);',
  'print "X $code " . ($sig ? $sig : "-") . $NL;',
].join(NL);

const pyPty = [
  "import fcntl, os, pty, select, signal, struct, sys, termios, time",
  "NL = chr(10)",
  "NL_B = bytes([10])",
  "cols, rows = int(sys.argv[1]), int(sys.argv[2])",
  "argv = sys.argv[3:]",
  "pid, fd = pty.fork()",
  "if pid == 0:",
  '    fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))',
  "    os.execvp(argv[0], argv)",
  "try:",
  '    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))',
  "except OSError:",
  "    pass",
  "def out(line):",
  "    sys.stdout.write(line + NL)",
  "    sys.stdout.flush()",
  'out(f"P {pid}")',
  "sigs = {",
  '    "SIGINT": signal.SIGINT,',
  '    "SIGTERM": signal.SIGTERM,',
  '    "SIGKILL": signal.SIGKILL,',
  '    "SIGTSTP": signal.SIGTSTP,',
  '    "SIGHUP": signal.SIGHUP,',
  "}",
  'pending = b""',
  "stdin_open = True",
  "pty_open = True",
  "exited = False",
  "status = 0",
  "terminating = False",
  "kill_at = 0.0",
  "def reap():",
  "    global exited, status",
  "    if exited:",
  "        return",
  "    try:",
  "        r, st = os.waitpid(pid, os.WNOHANG)",
  "        if r == pid:",
  "            exited = True",
  "            status = st",
  "    except ChildProcessError:",
  "        exited = True",
  "def start_terminate(grace_ms):",
  "    global terminating, kill_at",
  "    if terminating:",
  "        return",
  "    terminating = True",
  "    kill_at = time.monotonic() + max(0, grace_ms) / 1000.0",
  "    try:",
  "        os.killpg(pid, signal.SIGHUP)",
  "    except ProcessLookupError:",
  "        pass",
  "    reap()",
  "try:",
  "    while pty_open or not exited:",
  "        reap()",
  "        if terminating and not exited and time.monotonic() >= kill_at:",
  "            try:",
  "                os.killpg(pid, signal.SIGKILL)",
  "            except ProcessLookupError:",
  "                pass",
  "            reap()",
  "        if not pty_open and exited:",
  "            break",
  "        fds = []",
  "        if stdin_open and not terminating:",
  "            fds.append(0)",
  "        if pty_open:",
  "            fds.append(fd)",
  "        timeout = 0.05 if (terminating or exited) else 0.2",
  "        ready, _, _ = select.select(fds, [], [], timeout) if fds else ([], [], [])",
  "        if fd in ready:",
  "            try:",
  "                chunk = os.read(fd, 8192)",
  "            except OSError:",
  '                chunk = b""',
  "            if not chunk:",
  "                pty_open = False",
  "            else:",
  '                out("O " + chunk.hex())',
  "        elif exited and pty_open:",
  "            pty_open = False",
  "        if 0 in ready:",
  "            chunk = os.read(0, 65536)",
  "            if not chunk:",
  "                stdin_open = False",
  "                start_terminate(1000)",
  "            else:",
  "                pending += chunk",
  "                while NL_B in pending:",
  "                    line, pending = pending.split(NL_B, 1)",
  '                    parts = line.decode("utf-8", "replace").split(" ", 3)',
  '                    cmd = parts[0] if parts else ""',
  '                    if cmd == "W":',
  "                        rid = parts[1]",
  '                        data = bytes.fromhex(parts[2] if len(parts) > 2 else "")',
  "                        ok = 1",
  "                        try:",
  "                            while data:",
  "                                data = data[os.write(fd, data):]",
  "                        except OSError:",
  "                            ok = 0",
  '                        out(f"A {rid} {ok}")',
  '                    elif cmd == "R":',
  "                        rid, c, r = parts[1], int(parts[2]), int(parts[3])",
  "                        try:",
  '                            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", r, c, 0, 0))',
  '                            out(f"A {rid} 1")',
  "                        except OSError:",
  '                            out(f"A {rid} 0")',
  '                    elif cmd == "F":',
  "                        rid = parts[1]",
  "                        try:",
  "                            fg = os.tcgetpgrp(fd)",
  '                            out(f"A {rid} 1 {fg}" if fg > 0 else f"A {rid} 0")',
  "                        except OSError:",
  '                            out(f"A {rid} 0")',
  '                    elif cmd == "S":',
  '                        rid, name = parts[1], parts[2] if len(parts) > 2 else ""',
  "                        try:",
  "                            fg = os.tcgetpgrp(fd)",
  "                            if name in sigs and fg > 0:",
  "                                os.killpg(fg, sigs[name])",
  '                                out(f"A {rid} 1 {fg}")',
  "                            else:",
  '                                out(f"A {rid} 0")',
  "                        except OSError:",
  '                            out(f"A {rid} 0")',
  '                    elif cmd == "T":',
  "                        start_terminate(int(parts[1]) if len(parts) > 1 else 1000)",
  "finally:",
  "    try:",
  "        os.close(fd)",
  "    except OSError:",
  "        pass",
  "    if not exited:",
  "        try:",
  "            os.killpg(pid, signal.SIGKILL)",
  "        except ProcessLookupError:",
  "            pass",
  "        try:",
  "            _, status = os.waitpid(pid, 0)",
  "        except ChildProcessError:",
  "            pass",
  "if os.WIFSIGNALED(status):",
  '    out(f"X - {os.WTERMSIG(status)}")',
  "elif os.WIFEXITED(status):",
  '    out(f"X {os.WEXITSTATUS(status)} -")',
  "else:",
  '    out("X 1 -")',
].join(NL);

async function readBody(stream: ServerHttp2Stream, max: number) {
  const chunks: Buffer[] = [];
  for await (const b of stream) {
    max -= b.length;
    if (max < 0) throw Error("Input limit");
    chunks.push(b);
  }
  return Buffer.concat(chunks);
}

function resolveGuestDir(root: string, cwd: string) {
  if (!cwd || cwd.includes("\0")) throw Error("Invalid directory");
  const realRoot = resolve(root);
  if (cwd === "/") return realRoot;
  const rel = relative(realRoot, resolve(cwd));
  if (rel === "" || (!rel.startsWith("..") && !isAbsolute(rel)))
    return resolve(realRoot, rel);
  if (cwd.startsWith("/"))
    return join(realRoot, validateVolumePath(cwd.slice(1)));
  throw Error("Directory outside sandbox");
}

async function isExecutable(file: string) {
  try {
    const info = await stat(file);
    if (!info.isFile()) return false;
    await access(file, constants.X_OK);
    const fh = await open(file, "r");
    await fh.close();
    return true;
  } catch {
    return false;
  }
}

export async function which(command: string, env?: Record<string, string>) {
  if (!command || command.includes("\0")) return undefined;
  if (isAbsolute(command))
    return (await isExecutable(command)) ? command : undefined;
  if (command.includes("/")) throw Error("Relative executable path");
  const pathVar = env?.PATH ?? process.env.PATH ?? "/usr/bin:/bin";
  for (const dir of pathVar.split(delimiter)) {
    if (!dir) continue;
    const candidate = join(dir, command);
    if (await isExecutable(candidate)) return candidate;
  }
  return undefined;
}

export async function handleTerminalEnv(stream: ServerHttp2Stream) {
  await readBody(stream, 0);
  const defaultShell =
    (await which("/bin/bash")) ??
    (await which("/usr/bin/bash")) ??
    (await which("bash")) ??
    (await which("/bin/sh")) ??
    "/bin/sh";
  stream.end(JSON.stringify({ platform: "posix", defaultShell }));
}

export async function handleWhich(stream: ServerHttp2Stream) {
  const { command, env } = JSON.parse(
    (await readBody(stream, 65536)).toString(),
  );
  const found = await which(String(command ?? ""), env);
  if (!found) {
    stream.respond({ ":status": 404 });
    return stream.end();
  }
  stream.end(JSON.stringify({ path: found }));
}

export async function handleExec(
  stream: ServerHttp2Stream,
  root: string,
  children: Set<ChildProcess>,
  kill: (child: ChildProcess) => void,
) {
  const {
    argv,
    cwd,
    env,
    stdin,
    timeout = 30000,
    max = 1 << 20,
  } = JSON.parse((await readBody(stream, 1 << 20)).toString());
  if (
    !Array.isArray(argv) ||
    !argv.length ||
    argv.some((a) => typeof a !== "string" || !a || a.includes("\0"))
  )
    throw Error("Invalid argv");
  const dir = resolveGuestDir(root, cwd ?? "/");
  const mergedEnv: Record<string, string> = {
    ...(process.env as Record<string, string>),
  };
  for (const [k, v] of Object.entries((env as Record<string, unknown>) ?? {})) {
    if (
      k !== "BEST_SANDBOX_ROOT" &&
      typeof v === "string" &&
      !k.includes("\0") &&
      !v.includes("\0")
    )
      mergedEnv[k] = v;
  }
  const child = spawn(argv[0], argv.slice(1), {
    cwd: dir,
    env: mergedEnv,
    detached: process.platform !== "win32",
  });
  children.add(child);
  const out: Buffer[] = [],
    err: Buffer[] = [];
  const timer = setTimeout(() => kill(child), Math.min(timeout, 300000));
  stream.once("close", () => {
    if (children.has(child)) kill(child);
  });
  for (const [source, target] of [
    [child.stdout, out],
    [child.stderr, err],
  ] as const) {
    let left = max;
    source.on("data", (data: Buffer) => {
      if (left > 0) target.push(data.subarray(0, left));
      left -= data.length;
    });
  }
  child.once("error", () => stream.close());
  child.stdin.on("error", () => {});
  if (typeof stdin === "string") child.stdin.end(stdin);
  else child.stdin.end();
  child.on("exit", () => kill(child));
  child.once("close", (exitCode, signal) => {
    clearTimeout(timer);
    children.delete(child);
    stream.end(
      JSON.stringify({
        exitCode,
        signal,
        stdout: Buffer.concat(out).toString(),
        stderr: Buffer.concat(err).toString(),
      }),
    );
  });
}

async function pickPtyHelper(
  cols: number,
  rows: number,
  argv: string[],
): Promise<[string, string[]]> {
  const tail = [String(cols), String(rows), ...argv];
  if (process.platform === "darwin") {
    const perl = (await which("/usr/bin/perl")) ?? (await which("perl"));
    if (perl) return [perl, ["-e", perlPty, "--", ...tail]];
  } else {
    const py = await which("python3");
    if (py) return [py, ["-I", "-u", "-c", pyPty, ...tail]];
    const perl = (await which("/usr/bin/perl")) ?? (await which("perl"));
    if (perl) return [perl, ["-e", perlPty, "--", ...tail]];
  }
  throw Error("来宾缺少可用的 PTY 运行时（需要 perl 或 python3）");
}

const activeTerminals = new Set<ChildProcess>();
const terminalShellPids = new Set<number>();

export function killAllTerminals() {
  for (const pid of terminalShellPids) {
    try {
      process.kill(-pid, "SIGKILL");
    } catch {}
  }
  terminalShellPids.clear();
}

export function handleTerminal(
  stream: ServerHttp2Stream,
  root: string,
  children: Set<ChildProcess>,
  kill: (child: ChildProcess) => void,
) {
  stream.respond();
  const send = (frame: object) => {
    if (!stream.destroyed && !stream.writableEnded)
      stream.write(JSON.stringify(frame) + NL);
  };
  let child: ChildProcess | undefined;
  let shellPid: number | undefined;
  let opened = false;
  let closed = false;
  const fail = (message: string) => {
    if (closed) return;
    closed = true;
    send({ type: "error", message });
    stream.end();
  };
  const cleanup = () => {
    closed = true;
    if (child && children.has(child)) {
      try {
        child.stdin?.write("T 1000" + NL);
        child.stdin?.end();
      } catch {}
      const target = child;
      const targetShell = shellPid;
      setTimeout(() => {
        if (targetShell) {
          try {
            process.kill(-targetShell, "SIGKILL");
          } catch {}
        }
        if (children.has(target)) kill(target);
      }, 2000).unref();
    }
  };
  stream.on("close", cleanup);
  const rl = createInterface({ input: stream });
  rl.on("line", (line) => {
    let msg: Record<string, unknown>;
    try {
      msg = JSON.parse(line);
    } catch {
      return fail("Invalid terminal frame");
    }
    if (!opened) {
      if (msg.type !== "open") return fail("Expected open frame");
      opened = true;
      if (activeTerminals.size >= 16) return fail("沙盒终端数量已达上限");
      void (async () => {
        try {
          const argv = msg.argv as string[];
          const cols = Number(msg.cols ?? 80);
          const rows = Number(msg.rows ?? 24);
          if (
            !Array.isArray(argv) ||
            !argv.length ||
            argv.some((a) => typeof a !== "string" || !a || a.includes("\0"))
          )
            throw Error("Invalid terminal argv");
          if (
            !Number.isSafeInteger(cols) ||
            cols < 2 ||
            cols > 500 ||
            !Number.isSafeInteger(rows) ||
            rows < 1 ||
            rows > 200
          )
            throw Error("Invalid terminal dimensions");
          const dir = resolveGuestDir(root, String(msg.cwd ?? "/"));
          const [helperExe, helperArgs] = await pickPtyHelper(cols, rows, argv);
          if (closed) return;
          const mergedEnv: Record<string, string> = {
            ...(process.env as Record<string, string>),
            TERM:
              typeof msg.terminalType === "string" && msg.terminalType
                ? msg.terminalType
                : "xterm-256color",
            BASH_SILENCE_DEPRECATION_WARNING: "1",
          };
          for (const [k, v] of Object.entries(
            (msg.env as Record<string, unknown>) ?? {},
          )) {
            if (
              k !== "BEST_SANDBOX_ROOT" &&
              typeof v === "string" &&
              !k.includes("\0") &&
              !v.includes("\0")
            )
              mergedEnv[k] = v;
          }
          const proc = spawn(helperExe, helperArgs, {
            cwd: dir,
            env: mergedEnv,
            detached: process.platform !== "win32",
            stdio: ["pipe", "pipe", "pipe"],
          });
          child = proc;
          children.add(proc);
          activeTerminals.add(proc);
          let stderrText = "";
          proc.stderr?.on("data", (d: Buffer) => {
            if (stderrText.length < 4096) stderrText += d.toString();
          });
          let exitedSent = false;
          const outLines = createInterface({ input: proc.stdout! });
          outLines.on("line", (outLine) => {
            const space = outLine.indexOf(" ");
            const tag = space < 0 ? outLine : outLine.slice(0, space);
            const rest = space < 0 ? "" : outLine.slice(space + 1);
            if (tag === "P") {
              shellPid = Number(rest);
              if (shellPid > 0) terminalShellPids.add(shellPid);
              send({ type: "ready", pid: shellPid });
            } else if (tag === "O") {
              const raw = Buffer.from(rest, "hex");
              if (raw.length)
                send({ type: "output", data: raw.toString("base64") });
            } else if (tag === "A") {
              const [id, ok, value] = rest.split(" ");
              send({
                type: "ack",
                id: Number(id),
                ok: ok === "1",
                ...(value !== undefined ? { pgid: Number(value) } : {}),
              });
            } else if (tag === "X") {
              exitedSent = true;
              const [code, sig] = rest.split(" ");
              send({
                type: "exit",
                exitCode: code === "-" ? null : Number(code),
                signal: sig === "-" ? null : Number(sig),
              });
            }
          });
          proc.once("error", (err) => {
            children.delete(proc);
            activeTerminals.delete(proc);
            if (shellPid) terminalShellPids.delete(shellPid);
            fail(err.message);
          });
          proc.once("close", (code) => {
            children.delete(proc);
            activeTerminals.delete(proc);
            if (shellPid) terminalShellPids.delete(shellPid);
            if (!exitedSent && !closed) {
              if (stderrText.trim()) fail(stderrText.trim());
              else send({ type: "exit", exitCode: code, signal: null });
            }
            closed = true;
            if (!stream.destroyed && !stream.writableEnded) stream.end();
          });
        } catch (err) {
          fail(err instanceof Error ? err.message : String(err));
        }
      })();
      return;
    }
    if (!child || child.stdin?.destroyed || !child.stdin?.writable) return;
    if (msg.type === "write") {
      const hex = Buffer.from(String(msg.data ?? ""), "utf8").toString("hex");
      child.stdin.write(`W ${Number(msg.id)} ${hex}${NL}`);
    } else if (msg.type === "resize") {
      child.stdin.write(
        `R ${Number(msg.id)} ${Number(msg.cols)} ${Number(msg.rows)}${NL}`,
      );
    } else if (msg.type === "fg") {
      child.stdin.write(`F ${Number(msg.id)}${NL}`);
    } else if (msg.type === "signal") {
      child.stdin.write(`S ${Number(msg.id)} ${String(msg.signal ?? "")}${NL}`);
    } else if (msg.type === "terminate") {
      child.stdin.write(`T ${Number(msg.graceMs ?? 1000)}${NL}`);
    }
  });
}
