//! Install a fail-closed syscall policy on the sandbox child via Bubblewrap.
//! The host-side runner, volume backend and control-plane client are unaffected.
use anyhow::Result;
use std::{
    io::{Seek, Write},
    os::unix::{io::AsRawFd, process::CommandExt},
    process::Command,
};

// Linux UAPI audit architectures. The filter is native-endian classic BPF.
#[cfg(target_arch = "x86_64")]
const ARCH: u32 = 0xc000003e;
#[cfg(target_arch = "aarch64")]
const ARCH: u32 = 0xc00000b7;
#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
compile_error!("Linux isolation requires a reviewed seccomp architecture");

pub fn restrict(cmd: &mut Command) -> Result<()> {
    let mut policy = tempfile::tempfile()?;
    let fd = policy.as_raw_fd();
    let mut emit = |op: u16, yes: u8, no: u8, k: u32| -> std::io::Result<()> {
        policy.write_all(&op.to_ne_bytes())?;
        policy.write_all(&[yes, no])?;
        policy.write_all(&k.to_ne_bytes())
    };
    const LOAD: u16 = 0x20;
    const EQUAL: u16 = 0x15;
    const AT_LEAST: u16 = 0x35;
    const RETURN: u16 = 0x06;
    const DENY: u32 = libc::SECCOMP_RET_ERRNO | libc::EPERM as u32;
    // seccomp_data starts with the syscall number at byte 0 and arch at 4.
    emit(LOAD, 0, 0, 4)?;
    emit(EQUAL, 1, 0, ARCH)?;
    emit(RETURN, 0, 0, libc::SECCOMP_RET_KILL_PROCESS)?;
    emit(LOAD, 0, 0, 0)?;
    emit(AT_LEAST, 0, 1, 1 << 30)?; // reject non-native ABI numbers
    emit(RETURN, 0, 0, libc::SECCOMP_RET_KILL_PROCESS)?;
    for syscall in [
        libc::SYS_connect,
        libc::SYS_sendmsg,
        libc::SYS_sendmmsg,
        libc::SYS_io_uring_setup,
        libc::SYS_io_uring_enter,
        libc::SYS_io_uring_register,
    ] {
        emit(EQUAL, 0, 1, syscall as u32)?;
        emit(RETURN, 0, 0, DENY)?;
    }
    // send() on an internal socket pair is sendto(..., NULL, 0). Check
    // both halves of args[4], the destination address pointer.
    emit(EQUAL, 0, 6, libc::SYS_sendto as u32)?;
    for offset in [48, 52] {
        emit(LOAD, 0, 0, offset)?;
        emit(EQUAL, 1, 0, 0)?;
        emit(RETURN, 0, 0, DENY)?;
    }
    emit(RETURN, 0, 0, libc::SECCOMP_RET_ALLOW)?;
    policy.rewind()?;
    cmd.arg("--seccomp").arg(fd.to_string());
    // Keep the policy alive until spawn. Only the child inherits this fd.
    unsafe {
        cmd.pre_exec(move || {
            libc::umask(0o077);
            if libc::fcntl(policy.as_raw_fd(), libc::F_SETFD, 0) == -1
                || libc::prctl(libc::PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1
            {
                return Err(std::io::Error::last_os_error());
            }
            Ok(())
        });
    }
    Ok(())
}
