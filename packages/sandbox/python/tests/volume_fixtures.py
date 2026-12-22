from best_sandbox import MemoryVolume, VolumeCapabilities


def work_mounts():
    """A fresh writable volume for tests that exchange files across scripts."""
    return {"/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())}
