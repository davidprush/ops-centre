"""Write the JSON Schema files shipped in ops_core/schemas/ (draft 2020-12). The JSON files are what ships; this
script is kept so the schemas can be regenerated and reviewed in one place.

Usage: python tools/gen-schemas.py
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "packages/ops-core/src/ops_core/schemas"
D = "https://json-schema.org/draft/2020-12/schema"
HOSTS = ["airhub", "alphapro", "airclient", "botmachine", "mediaserver"]
ID = {"type": "string", "pattern": "^[a-z0-9-]+$", "minLength": 1, "maxLength": 64}
VERSION = {"type": "string", "pattern": r"^[0-9]+(\.[0-9]+)*((a|b|rc)[0-9]+)?(\.post[0-9]+)?(\.dev[0-9]+)?$",
           "maxLength": 40}
UTC = {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z$"}
STATE_TOKEN = {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]*$", "maxLength": 40}
NO_PATH_TEXT = {"type": "string", "maxLength": 80, "pattern": r"^[^/\\~\n\r]*$"}
LAUNCH_VALUE = {"type": "string", "minLength": 1, "maxLength": 200,
                "pattern": "^[^;&|`$<>(){}\\[\\]*?!~#'\"\\\\\\n\\r\\t]+$"}
ARGV = {"type": "array", "minItems": 1, "maxItems": 32,
        "items": {"type": "string", "minLength": 1, "maxLength": 400, "pattern": "^[^\\n\\r\\x00]+$"}}
HOSTLIST = {"type": "array", "items": {"enum": HOSTS}, "uniqueItems": True, "minItems": 1}
MODEL_STATE = {"enum": ["answering", "not-answering", "not-installed", "disabled"]}
ADDRESS = {"anyOf": [{"type": "null"}, {"type": "string", "format": "ipv4"}, {"type": "string", "format": "ipv6"},
                     {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$"}]}


def app(version: int) -> dict:
    props = {
        "schema": {"const": f"ops-app/{version}"},
        "id": ID,
        "name": {"type": "string", "minLength": 1, "maxLength": 80},
        "version": VERSION,
        "kind": {"enum": ["app", "theme-pack", "service"]},
        "audience": {"const": "david"},
        "hosts": HOSTLIST,
        "uses_work_ssd": {"type": "boolean"},
        "uses_models": {"type": "boolean"},
        "launch": {"type": "object", "propertyNames": {"enum": HOSTS}, "additionalProperties": LAUNCH_VALUE},
        "health": {"type": "object", "required": ["command"], "additionalProperties": False,
                   "properties": {"command": ARGV, "timeout_s": {"type": "number", "exclusiveMinimum": 0, "maximum": 2}}},
        "roles": {"type": "object", "additionalProperties": False,
                  "properties": {"provides": {"type": "array", "items": ID, "uniqueItems": True}}},
    }
    required = ["schema", "id", "name", "version", "audience", "hosts", "health"]
    if version == 2:
        required.insert(4, "kind")
    return {"$schema": D, "title": f"ops-app/{version}", "type": "object", "required": required,
            "additionalProperties": False, "properties": props}


HEALTH = {
    "$schema": D, "title": "ops-health/1", "type": "object", "additionalProperties": False,
    "required": ["schema", "app", "version", "host", "checked_at", "status", "summary", "theme", "resources"],
    "properties": {
        "schema": {"const": "ops-health/1"},
        "app": ID,
        "version": VERSION,
        "host": {"enum": HOSTS},
        "checked_at": UTC,
        "status": {"enum": ["ok", "warn", "down", "unknown"]},
        "summary": NO_PATH_TEXT,
        "theme": {"type": "object", "required": ["id", "source"], "additionalProperties": False,
                  "properties": {"id": ID, "source": {"type": "string", "maxLength": 60,
                                                      "pattern": "^[a-z0-9-]+( [0-9][0-9A-Za-z.+-]*)?$"}}},
        "resources": {"type": "object", "required": ["swap_used_mb", "swap_guard", "rss_mb"], "additionalProperties": False,
                      "properties": {"swap_used_mb": {"type": ["number", "null"], "minimum": 0},
                                     "swap_guard": {"enum": ["ok", "warn", "stop", None]},
                                     "rss_mb": {"type": ["number", "null"], "minimum": 0}}},
        "models": {"type": "object", "propertyNames": {"pattern": "^[a-z0-9-]+$", "not": {"pattern": "grok|xai"}},
                   "additionalProperties": MODEL_STATE, "maxProperties": 8},
        "storage": {"type": "object", "propertyNames": {"pattern": "^[a-z0-9_-]+$"}, "maxProperties": 16,
                    "additionalProperties": {"anyOf": [{"type": "integer"}, {"type": "boolean"}, STATE_TOKEN]}},
        "last_run": {"type": "object", "additionalProperties": False, "required": ["at", "status"],
                     "properties": {"at": UTC, "status": {"enum": ["ok", "warn", "down", "unknown"]}}},
        "counters": {"type": "object", "propertyNames": {"pattern": "^[a-z0-9_-]+$"}, "maxProperties": 32,
                     "additionalProperties": {"type": ["integer", "boolean"]}},
        "checks": {"type": "array", "maxItems": 10, "items": {
            "type": "object", "required": ["id", "status"], "additionalProperties": False,
            "properties": {"id": ID, "status": {"enum": ["ok", "warn", "down", "unknown"]}, "detail": NO_PATH_TEXT}}},
    },
}

ROLE = {
    "$schema": D, "title": "ops-role/1", "type": "object", "additionalProperties": False,
    "required": ["schema", "id", "app", "class", "allowed_hosts"],
    "properties": {
        "schema": {"const": "ops-role/1"},
        "id": ID,
        "app": ID,
        "class": {"enum": ["service", "pinned-hardware", "pinned-policy", "client", "capability", "label"]},
        "allowed_hosts": HOSTLIST,
        "requires": {"type": "object", "additionalProperties": False, "properties": {
            "app_installed": {"type": "boolean"},
            "ollama": {"type": "boolean"},
            "library": STATE_TOKEN,
            "disk_free_gb": {"type": "number", "minimum": 0},
            "ram_free_gb": {"type": "number", "minimum": 0},
            "manual_permissions": {"type": "array", "items": {"type": "string", "pattern": "^[a-z0-9:._-]+$"}},
            "secrets_present": {"type": "array", "items": {"type": "string", "pattern": "^[a-z0-9._-]+$"}},
            "roles": {"type": "array", "items": ID}}},
        "data": {"type": "object", "additionalProperties": False, "properties": {
            "paths": {"type": "array", "items": {"type": "string", "pattern": "^(~/)?[A-Za-z0-9._ /-]+$", "maxLength": 200}},
            "exclude": {"type": "array", "items": {"type": "string", "minLength": 1, "maxLength": 100}},
            "max_gb": {"type": "number", "minimum": 0}}},
        "service": {"type": "object", "additionalProperties": False, "properties": {
            "stop": ARGV, "start": ARGV, "ready": ARGV,
            "ready_timeout_s": {"type": "number", "exclusiveMinimum": 0, "maximum": 600}}},
        "clients": {"type": "object", "additionalProperties": False, "properties": {
            "switch": {"type": "array", "items": {"type": "string", "pattern": "^[a-z-]+:[A-Za-z0-9._:-]+$"}}}},
    },
}

TEMPERATURE = {"oneOf": [
    {"type": "object", "required": ["state"], "additionalProperties": False, "properties": {"state": {"const": "unknown"}}},
    {"type": "object", "required": ["state", "celsius", "source"], "additionalProperties": False,
     "properties": {"state": {"const": "read"}, "celsius": {"type": "number", "minimum": -40, "maximum": 130},
                    "source": STATE_TOKEN}}]}
VOLUME_STATE = {"enum": ["mounted-writable", "mounted-readonly", "not-mounted", "check-failed", "absent"]}
LINK = {"type": "object", "required": ["link"], "additionalProperties": False,
        "properties": {"address": ADDRESS, "link": {"enum": ["up", "down", "unknown"]}}}
MACHINE = {
    "$schema": D, "title": "ops-machine/1", "type": "object", "additionalProperties": False,
    "required": ["schema", "host", "sampled_at", "cpu_pct", "load", "ram", "swap_used_mb", "temperature", "disks",
                 "volumes", "uptime_s", "power", "network", "models"],
    "properties": {
        "schema": {"const": "ops-machine/1"},
        "host": {"enum": HOSTS},
        "sampled_at": UTC,
        "cpu_pct": {"type": "number", "minimum": 0, "maximum": 100},
        "load": {"type": "array", "items": {"type": "number", "minimum": 0}, "minItems": 3, "maxItems": 3},
        "ram": {"type": "object", "required": ["used_mb", "total_mb"], "additionalProperties": False,
                "properties": {"used_mb": {"type": "number", "minimum": 0}, "total_mb": {"type": "number", "minimum": 1}}},
        "swap_used_mb": {"type": "number", "minimum": 0},
        "temperature": TEMPERATURE,
        "disks": {"type": "array", "maxItems": 16, "items": {
            "type": "object", "required": ["volume", "free_gb"], "additionalProperties": False,
            "properties": {"volume": {"type": "string", "pattern": "^[A-Za-z0-9 ._-]{1,40}$"},
                           "free_gb": {"type": "number", "minimum": 0}}}},
        "volumes": {"type": "object", "required": ["work", "models"], "additionalProperties": False,
                    "properties": {"work": VOLUME_STATE, "models": VOLUME_STATE}},
        "uptime_s": {"type": "integer", "minimum": 0},
        "power": {"type": "object", "required": ["source"], "additionalProperties": False,
                  "properties": {"source": {"enum": ["ac", "battery", "unknown"]},
                                 "battery_pct": {"type": ["integer", "null"], "minimum": 0, "maximum": 100}}},
        "network": {"type": "object", "additionalProperties": False, "required": ["lan", "thunderbolt"],
                    "properties": {"lan": LINK, "thunderbolt": LINK}},
        "models": {"type": "object", "required": ["ollama", "lmstudio"], "additionalProperties": False,
                   "properties": {"ollama": MODEL_STATE, "lmstudio": MODEL_STATE}},
        "apps": {"type": "object", "propertyNames": {"pattern": "^[a-z0-9-]+$"}, "additionalProperties": VERSION,
                 "maxProperties": 32},
        "theme_hashes": {"type": "object", "propertyNames": {"pattern": "^[a-z0-9._-]+$"}, "maxProperties": 32,
                         "additionalProperties": {"type": "string", "pattern": "^[0-9a-f]{64}$"}},
    },
}

MACHINE_ENTRY = {
    "type": "object", "required": ["name", "status"], "additionalProperties": False,
    "properties": {
        "name": {"enum": HOSTS},
        "display_name": {"type": "string", "maxLength": 40, "pattern": "^[A-Za-z0-9 ._-]+$"},
        "model": {"type": ["string", "null"], "maxLength": 60, "pattern": "^[A-Za-z0-9 ._()-]+$"},
        "lan_address": ADDRESS,
        "local_name": {"anyOf": [{"type": "null"}, {"type": "string", "pattern": r"^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.(local|test|example|invalid)$"}]},
        "thunderbolt_address": ADDRESS,
        "link": {"enum": ["thunderbolt", "lan", "wifi", "tailnet", "unknown"]},
        "ssh_alias": {"type": ["string", "null"], "pattern": "^[A-Za-z0-9._-]+$", "maxLength": 64},
        "status": {"enum": ["active", "observe-only", "removed"]},
    },
}
HOSTMAP = {"$schema": D, "title": "ops-hostmap/1", "type": "object", "additionalProperties": False,
           "required": ["schema", "machines"],
           "properties": {"schema": {"const": "ops-hostmap/1"},
                          "machines": {"type": "array", "items": MACHINE_ENTRY, "maxItems": 16}}}

LOOPBACK_URL = {"type": "string", "pattern": r"^http://(127\.0\.0\.1|localhost|\[::1\]):[0-9]{2,5}/{0,1}$"}
SHARED = {
    "$schema": D, "title": "ops-shared/1", "type": "object", "additionalProperties": False,
    "required": ["schema"],
    "properties": {
        "schema": {"const": "ops-shared/1"},
        "theme": ID,
        "models": {"type": "object", "additionalProperties": False, "properties": {
            "policy": {"enum": ["ollama-first", "rules-only"]},
            "lmstudio_fallback": {"type": "boolean"},
            "ollama_url": LOOPBACK_URL, "lmstudio_url": LOOPBACK_URL}},
        "swap_guard": {"type": "object", "additionalProperties": False, "properties": {
            "warn_mb": {"type": "integer", "minimum": 0}, "stop_mb": {"type": "integer", "minimum": 0}}},
        "collector": {"type": "object", "additionalProperties": False, "properties": {
            "interval_s": {"type": "integer", "minimum": 10, "maximum": 86400}}},
        "host": {"type": "object", "additionalProperties": False, "properties": {
            "id": {"enum": HOSTS}, "lan_address": ADDRESS, "thunderbolt_address": ADDRESS}},
    },
}

FILES = {"ops-app-1.json": app(1), "ops-app-2.json": app(2), "ops-health-1.json": HEALTH, "ops-role-1.json": ROLE,
         "ops-machine-1.json": MACHINE, "ops-hostmap-1.json": HOSTMAP, "ops-shared-1.json": SHARED}
OUT.mkdir(parents=True, exist_ok=True)
for name, schema in FILES.items():
    (OUT / name).write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", sorted(FILES))
