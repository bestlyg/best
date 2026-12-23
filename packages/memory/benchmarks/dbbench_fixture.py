"""为原生数据库任务和离线审计启动独立 MySQL 实例。"""

from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from types import SimpleNamespace


@contextmanager
def mysql_fixture(image: str):
    """仅启动私有 Unix socket 上的临时数据库，无网络、无外部业务目录。"""
    import mysql.connector

    image_id = subprocess.check_output(
        ["docker", "image", "inspect", image, "--format", "{{.Id}}"], text=True,
    ).strip()
    root_password = secrets.token_hex(24)
    with TemporaryDirectory(prefix="best-memory-dbbench-") as temporary:
        sockets = Path(temporary) / "socket"
        sockets.mkdir(mode=0o777)
        sockets.chmod(0o777)  # 仅容器内 MySQL 用户写入，外层临时目录限制访问。
        socket_path = sockets / "mysql.sock"
        environment = dict(os.environ, MYSQL_ROOT_PASSWORD=root_password)
        container = subprocess.check_output([
            "docker", "run", "--rm", "--detach", "--pull", "never", "--network", "none",
            "--memory", "768m", "--cpus", "1", "--pids-limit", "128",
            "-e", "MYSQL_ROOT_PASSWORD", "--mount", f"type=bind,src={sockets},dst=/bench/socket",
            image_id, "--socket=/bench/socket/mysql.sock", "--skip-networking", "--local-infile=0",
            "--secure-file-priv=NULL", "--max-connections=16", "--innodb-buffer-pool-size=128M",
        ], text=True, env=environment).strip()
        try:
            settings = {"unix_socket": str(socket_path), "connection_timeout": 5,
                        "read_timeout": 30, "write_timeout": 30, "allow_local_infile": False}
            deadline = monotonic() + 120
            while True:
                try:
                    with mysql.connector.connect(user="root", password=root_password, **settings) as conn:
                        with conn.cursor() as cursor:
                            # 官方镜像先运行临时进程初始化数据库，再由 PID 1 接管同一套接字。
                            cursor.execute(
                                "SELECT VERSION() FROM performance_schema.threads "
                                "WHERE NAME='thread/sql/main' AND THREAD_OS_ID=1"
                            )
                            ready = cursor.fetchone()
                    if ready:
                        version = ready[0]
                        break
                except mysql.connector.Error:
                    pass
                if monotonic() >= deadline:
                    raise RuntimeError("Isolated MySQL fixture did not start")
                sleep(1)
            yield SimpleNamespace(settings=settings, password=root_password,
                                  image_id=image_id, version=version)
        finally:
            subprocess.run(["docker", "stop", "--time", "5", container], check=True,
                           stdout=subprocess.DEVNULL, timeout=30)
