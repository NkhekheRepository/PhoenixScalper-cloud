import logging
import os
import json
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ValidationError:
    field: str
    message: str
    severity: str = "error"

    def __str__(self):
        return f"[{self.severity.upper()}] {self.field}: {self.message}"


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[ValidationError] = field(default_factory=list)

    def merge(self, other: 'ValidationResult'):
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)
        self.is_valid = self.is_valid and other.is_valid


class ConfigValidator:
    REQUIRED_TOP_LEVEL = ["strategy", "stake_currency", "dry_run", "exchange"]
    REQUIRED_EXCHANGE = ["name", "key", "secret"]
    OPTIONAL_PATHS = ["telegram", "api_server", "pairlists", "entry_pricing", "exit_pricing"]

    def __init__(self):
        pass

    def validate_config(self, config_path: str) -> ValidationResult:
        result = ValidationResult(is_valid=True)
        if not os.path.exists(config_path):
            result.errors.append(ValidationError("file", f"Config file not found: {config_path}"))
            result.is_valid = False
            return result
        try:
            with open(config_path) as f:
                config = json.load(f)
        except json.JSONDecodeError as e:
            result.errors.append(ValidationError("file", f"Invalid JSON: {e}"))
            result.is_valid = False
            return result
        self._validate_top_level(config, result)
        if "exchange" in config:
            self._validate_exchange(config["exchange"], result)
        if "telegram" in config:
            self._validate_telegram(config["telegram"], result)
        if "api_server" in config:
            self._validate_api_server(config["api_server"], result)
        if "pairlists" in config:
            self._validate_pairlists(config["pairlists"], result)
        self._validate_strategy_specific(config, result)
        return result

    def _validate_top_level(self, config: dict, result: ValidationResult):
        for field in self.REQUIRED_TOP_LEVEL:
            if field not in config:
                result.errors.append(ValidationError(field, "Missing required field"))
                result.is_valid = False
        if "max_open_trades" in config:
            if not isinstance(config["max_open_trades"], (int, float)) or config["max_open_trades"] < 0:
                result.warnings.append(ValidationError("max_open_trades", "Should be a positive integer or -1"))
        if "stake_amount" in config:
            val = config["stake_amount"]
            if not isinstance(val, (int, float)) or val <= 0:
                if val != "unlimited":
                    result.warnings.append(ValidationError("stake_amount", "Should be a positive number or 'unlimited'"))
        if "dry_run" in config and config["dry_run"] is False and "trading_mode" not in config:
            result.warnings.append(ValidationError("trading_mode", "Recommended for live trading"))

    def _validate_exchange(self, exchange: dict, result: ValidationResult):
        for field in self.REQUIRED_EXCHANGE:
            if field not in exchange:
                result.errors.append(ValidationError(f"exchange.{field}", "Missing required field"))
                result.is_valid = False
        if "pair_whitelist" in exchange:
            if len(exchange["pair_whitelist"]) < 2:
                result.warnings.append(ValidationError("exchange.pair_whitelist", "Less than 2 pairs configured"))
        if "pair_blacklist" not in exchange:
            result.warnings.append(ValidationError("exchange.pair_blacklist", "Missing — recommended to avoid unstable pairs"))

    def _validate_telegram(self, telegram: dict, result: ValidationResult):
        if "enabled" in telegram and telegram["enabled"]:
            if "token" not in telegram or not telegram["token"]:
                result.errors.append(ValidationError("telegram.token", "Missing token for enabled Telegram"))
                result.is_valid = False
            if "chat_id" not in telegram and "chat_ids" not in telegram:
                result.errors.append(ValidationError("telegram.chat_id", "Missing chat_id or chat_ids"))
                result.is_valid = False

    def _validate_api_server(self, api: dict, result: ValidationResult):
        if "enabled" in api and api["enabled"]:
            if "username" not in api:
                result.warnings.append(ValidationError("api_server.username", "Missing — API will be unprotected"))
            if "password" not in api:
                result.warnings.append(ValidationError("api_server.password", "Missing — API will be unprotected"))

    def _validate_pairlists(self, pairlists: List[dict], result: ValidationResult):
        if not pairlists:
            result.warnings.append(ValidationError("pairlists", "Empty pairlist configuration"))
        for i, pl in enumerate(pairlists):
            if "method" not in pl:
                result.errors.append(ValidationError(f"pairlists[{i}]", "Missing 'method' field"))
                result.is_valid = False

    def _validate_strategy_specific(self, config: dict, result: ValidationResult):
        strategy = config.get("strategy", "")
        if "PhoenixScalperV3" in strategy or "PhoenixScalperV2" in strategy:
            if "max_open_trades" in config:
                mot = config["max_open_trades"]
                if isinstance(mot, int) and mot < 1:
                    result.warnings.append(ValidationError("max_open_trades", f"Unlimited trades ({mot}) may overload the strategy"))
            if "timeframe" in config and config.get("timeframe") != "5m":
                result.warnings.append(ValidationError("timeframe", "PhoenixScalper is optimized for 5m"))


def validate_all(config_path: str) -> Tuple[bool, List[str]]:
    validator = ConfigValidator()
    result = validator.validate_config(config_path)
    messages = []
    for e in result.errors:
        messages.append(str(e))
    for w in result.warnings:
        messages.append(str(w))
    return result.is_valid, messages
