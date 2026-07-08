#!/usr/bin/env python3
"""
Deployment script for PhoenixScalper.

Builds the Docker image, validates config, manages container lifecycle.

Usage:
    python scripts/deploy.py build [--tag phoenix-scalper:latest]
    python scripts/deploy.py start [--name phoenix-scalper] [--env .env]
    python scripts/deploy.py stop [--name phoenix-scalper]
    python scripts/deploy.py restart [--name phoenix-scalper]
    python scripts/deploy.py validate [--config config.json]
    python scripts/deploy.py status [--name phoenix-scalper]
"""
import argparse
import logging
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("deploy")


def cmd_build(args):
    from core.deployment import DockerHelper
    logger.info(f"Building image {args.tag}...")
    ok = DockerHelper.build_image(tag=args.tag, dockerfile=args.dockerfile, context=args.context)
    if ok:
        logger.info(f"Image {args.tag} built successfully")
    else:
        logger.error("Build failed")
        sys.exit(1)


def cmd_start(args):
    from core.deployment import DockerHelper
    if DockerHelper.container_running(args.name):
        logger.info(f"Container {args.name} already running")
        return
    if DockerHelper.container_exists(args.name):
        DockerHelper.remove_container(args.name)
    ports = [f"{args.api_port}:8080"] if args.api_port else ["8080:8080"]
    volumes = []
    if args.config:
        abs_config = os.path.abspath(args.config)
        volumes.append(f"{abs_config}:/freqtrade/config.json:ro")
    if args.user_data:
        abs_ud = os.path.abspath(args.user_data)
        volumes.append(f"{abs_ud}:/freqtrade/user_data")
    env_file = args.env if os.path.exists(args.env or "") else None
    ok = DockerHelper.run_container(
        name=args.name, tag=args.tag,
        env_file=env_file, ports=ports, volumes=volumes,
    )
    if ok:
        logger.info(f"Container {args.name} started")
    else:
        logger.error("Failed to start container")
        sys.exit(1)


def cmd_stop(args):
    from core.deployment import DockerHelper
    if DockerHelper.container_running(args.name):
        DockerHelper.stop_container(args.name)
        logger.info(f"Container {args.name} stopped")
    else:
        logger.info(f"Container {args.name} not running")


def cmd_restart(args):
    from core.deployment import DockerHelper
    if DockerHelper.container_exists(args.name):
        DockerHelper.restart_container(args.name)
        logger.info(f"Container {args.name} restarted")
    else:
        logger.error(f"Container {args.name} does not exist")
        sys.exit(1)


def cmd_validate(args):
    from core.deployment import ConfigValidator
    validator = ConfigValidator()
    result = validator.validate_config(args.config)
    for e in result.errors:
        logger.error(str(e))
    for w in result.warnings:
        logger.warning(str(w))
    if result.is_valid:
        logger.info("Config is valid")
    else:
        logger.error("Config has errors")
        sys.exit(1)


def cmd_status(args):
    from core.deployment import DockerHelper
    if not DockerHelper.is_installed():
        logger.error("Docker not installed")
        sys.exit(1)
    running = DockerHelper.container_running(args.name)
    exists = DockerHelper.container_exists(args.name)
    logger.info(f"Docker: installed")
    logger.info(f"Container {args.name}: {'running' if running else 'stopped' if exists else 'not found'}")
    if running:
        stats = DockerHelper.get_container_stats(args.name)
        if stats:
            logger.info(f"  CPU: {stats.get('cpu', 'N/A')}")
            logger.info(f"  Memory: {stats.get('memory', 'N/A')}")
        logs = DockerHelper.get_container_logs(args.name, tail=5)
        if logs:
            logger.info(f"  Recent logs:\n{logs[:500]}")


def main():
    parser = argparse.ArgumentParser(description="PhoenixScalper Deployment")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build")
    p_build.add_argument("--tag", default="phoenix-scalper:latest")
    p_build.add_argument("--dockerfile", default="Dockerfile")
    p_build.add_argument("--context", default=".")

    p_start = sub.add_parser("start")
    p_start.add_argument("--name", default="phoenix-scalper")
    p_start.add_argument("--tag", default="phoenix-scalper:latest")
    p_start.add_argument("--env", default=".env")
    p_start.add_argument("--config", default=None)
    p_start.add_argument("--user-data", default=None)
    p_start.add_argument("--api-port", default="8080")

    p_stop = sub.add_parser("stop")
    p_stop.add_argument("--name", default="phoenix-scalper")

    p_restart = sub.add_parser("restart")
    p_restart.add_argument("--name", default="phoenix-scalper")

    p_validate = sub.add_parser("validate")
    p_validate.add_argument("--config", default="config.json")

    p_status = sub.add_parser("status")
    p_status.add_argument("--name", default="phoenix-scalper")

    args = parser.parse_args()
    {"build": cmd_build, "start": cmd_start, "stop": cmd_stop,
     "restart": cmd_restart, "validate": cmd_validate,
     "status": cmd_status}[args.command](args)


if __name__ == "__main__":
    main()
