"""Shared constants (Spec 2.1 §5.6, S2 brief Defaults 8-9)."""

from __future__ import annotations

from .hostlist import host_ids

HOSTS: tuple[str, ...] = host_ids()  # F1: from the host-map config (ops_core/data/hosts.json defaults)
HOST_STATUSES: tuple[str, ...] = ("active", "observe-only", "removed")
HEALTH_STATUSES: tuple[str, ...] = ("ok", "warn", "down", "unknown")
MODEL_STATES: tuple[str, ...] = ("answering", "not-answering", "not-installed", "disabled")
SWAP_GUARDS: tuple[str, ...] = ("ok", "warn", "stop")
APP_SCHEMAS: tuple[str, ...] = ("ops-app/1", "ops-app/2")
SCHEMA_FILES: dict[str, str] = {
    "ops-app/1": "ops-app-1.json",
    "ops-app/2": "ops-app-2.json",
    "ops-health/1": "ops-health-1.json",
    "ops-role/1": "ops-role-1.json",
    "ops-machine/1": "ops-machine-1.json",
    "ops-hostmap/1": "ops-hostmap-1.json",
    "ops-shared/1": "ops-shared-1.json",
    "ops-models/1": "ops-models-1.json",
    "ops-reloc-plan/1": "ops-reloc-plan-1.json",
    "ops-action-plan/1": "ops-action-plan-1.json",
    "ops-reloc-event/1": "ops-reloc-event-1.json",
    "ops-replica-plan/1": "ops-replica-plan-1.json",
    "ops-research-plan/1": "ops-research-plan-1.json",
}
HEALTH_MAX_BYTES = 8 * 1024
HEALTH_TIMEOUT_S = 2.0
