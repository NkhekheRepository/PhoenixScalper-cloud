import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "ConfigValidator":
        from core.deployment.config_validator import ConfigValidator as _m
        return _m
    if name == "validate_all":
        from core.deployment.config_validator import validate_all as _m
        return _m
    if name == "DockerHelper":
        from core.deployment.docker_helper import DockerHelper as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["ConfigValidator", "validate_all", "DockerHelper"]
