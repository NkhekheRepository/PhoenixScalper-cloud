import logging
import subprocess
import sys
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)


class DockerHelper:
    @staticmethod
    def _run(cmd: List[str], capture: bool = True) -> Tuple[int, str]:
        try:
            if capture:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                return r.returncode, r.stdout.strip() + r.stderr.strip()
            else:
                r = subprocess.run(cmd, timeout=120)
                return r.returncode, ""
        except FileNotFoundError:
            return -1, "docker command not found"
        except subprocess.TimeoutExpired:
            return -1, "command timed out"

    @staticmethod
    def is_installed() -> bool:
        code, _ = DockerHelper._run(["docker", "--version"])
        return code == 0

    @staticmethod
    def container_running(name: str) -> bool:
        code, out = DockerHelper._run(["docker", "ps", "--filter", f"name={name}", "--format", "{{.Names}}"])
        if code != 0:
            return False
        return name in out

    @staticmethod
    def container_exists(name: str) -> bool:
        code, out = DockerHelper._run(["docker", "ps", "-a", "--filter", f"name={name}", "--format", "{{.Names}}"])
        if code != 0:
            return False
        return name in out

    @staticmethod
    def stop_container(name: str) -> bool:
        code, _ = DockerHelper._run(["docker", "stop", name])
        return code == 0

    @staticmethod
    def remove_container(name: str) -> bool:
        code, _ = DockerHelper._run(["docker", "rm", name])
        return code == 0

    @staticmethod
    def restart_container(name: str) -> bool:
        code, _ = DockerHelper._run(["docker", "restart", name])
        return code == 0

    @staticmethod
    def get_container_logs(name: str, tail: int = 50) -> str:
        _, out = DockerHelper._run(["docker", "logs", "--tail", str(tail), name])
        return out

    @staticmethod
    def get_container_stats(name: str) -> dict:
        code, out = DockerHelper._run(
            ["docker", "stats", "--no-stream", "--format",
             "{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}", name]
        )
        if code != 0 or not out:
            return {}
        parts = out.strip().split("\t")
        if len(parts) >= 4:
            return {"name": parts[0], "cpu": parts[1], "memory": parts[2], "network": parts[3]}
        return {}

    @staticmethod
    def build_image(tag: str = "phoenix-scalper:latest", dockerfile: str = "Dockerfile",
                    context: str = ".") -> bool:
        code, out = DockerHelper._run(
            ["docker", "build", "-t", tag, "-f", dockerfile, context]
        )
        if code != 0:
            logger.error(f"Docker build failed:\n{out}")
        return code == 0

    @staticmethod
    def run_container(name: str, tag: str = "phoenix-scalper:latest",
                      env_file: str = ".env", ports: Optional[List[str]] = None,
                      volumes: Optional[List[str]] = None, detach: bool = True) -> bool:
        cmd = ["docker", "run"]
        if detach:
            cmd.append("-d")
        cmd.extend(["--name", name])
        if env_file:
            cmd.extend(["--env-file", env_file])
        for p in (ports or []):
            cmd.extend(["-p", p])
        for v in (volumes or []):
            cmd.extend(["-v", v])
        cmd.append(tag)
        code, out = DockerHelper._run(cmd)
        if code != 0:
            logger.error(f"Docker run failed:\n{out}")
        return code == 0
