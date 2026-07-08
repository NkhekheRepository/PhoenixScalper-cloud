import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "DataValidator":
        from core.data_validator import DataValidator as _m
        return _m
    if name == "DatasetRegistry":
        from core.dataset_registry import DatasetRegistry as _m
        return _m
    if name == "DynamicCapitalAllocator":
        from core.strategy_allocator import DynamicCapitalAllocator as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["DataValidator", "DatasetRegistry", "DynamicCapitalAllocator"]
