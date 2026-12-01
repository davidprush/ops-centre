"""ops-core: plain library for the Ops Centre contracts.

Schemas and loaders (``ops-app/2`` and ``/1``, ``ops-health/1``, ``ops-role/1``, ``ops-machine/1``, ``ops-hostmap/1``,
``ops-shared/1``, ``ops-models/1``, ``ops-reloc-plan/1``, ``ops-reloc-event/1``, ``ops-replica-plan/1``,
``ops-action-plan/1``),
``pick_backend()`` (0.2.0: model-broker routes and swap-safe placement), the relocation engine (0.3.0: plan, typed
approval, fleet lock, scrubbed 0600 journal and the 8-step state machine with rollback; 0.4.0: live-driver hooks with a
pre-move backup, the nuzehub-server live lock and replica add / remove; 0.5.0: machine-action plans and approvals
for rename, change-IP, merge, remove and add, and approvals that routine collector writes cannot expire; 0.6.0:
``sshush-keys/1`` validation and scrubbing and the Keys-card SSHush handoff records; 0.8.0: ``ops_core.deploy``, the
Deploy-card documents (``ops-deploy-inventory/1``, ``ops-deploy-fleet/1``, ``ops-deploy-plan/1``), Homebrew / settings
/ theme plans with typed phrases and per-item acknowledgement, Undo plans, the vendored HUDdy pack and example
profiles, and the 0600 Deploy journal; 0.9.0: ``ops_core.research``, ``ops-research-plan/1`` plans and typed approvals
for the research role, local-model jobs and online Grok Bot requests, and ``ops_core.status``, the minimal
``grokbot-status.json`` loader, the cap verdict and the test-overridable GrokExchange path helper; 0.10.0: the same
loader also reads the status file's top bots and recent ``https://`` Page links, a compatible extension for the Grok
Bot window), the secrets scrubber, the Cite formatter, config loading and a scrubbing logger. Importing it starts
nothing: no threads, no listeners, no network, no files written.
"""

from __future__ import annotations

from .backend import Backend, Decision, HostInventory, ModelSettings, Placement, pick_backend, placement, route_label
from .cite import Cite, CiteRecord, CiteRefused, format_cite
from .constants import HOSTS
from .health import build_health, ensure_health, health_errors, mark_invalid
from .hostmap import default_hostmap, load_hostmap, private_addresses
from .keys import HandoffJournal, KeysRefused, parse_keys_output, validate_keys
from .log import get_logger
from .machine import load_machine, machine_errors
from .manifest import AppManifest, load_manifest, loads_manifest, manifest_errors
from .models import build_models, host_inventory, models_errors, pull_check
from .relocate import (
    SECRET_PATTERNS,
    Approval,
    ApprovalExpired,
    FleetLock,
    Journal,
    LockHeld,
    MoveResult,
    RelocationRefused,
    Relocator,
    approval_phrase,
    build_plan,
    is_secret_path,
)
from .research import ResearchJournal, ResearchRefused, check_approval, plan_assign_role, plan_local, plan_online
from .role import load_role, loads_role, role_errors
from .scrub import Findings, SecretFound, scan, scan_obj, scrub, scrub_obj
from .shared import load_shared
from .status import CapThresholds, GrokbotStatus, cap_verdict, exchange_dirs, exchange_root, load_status, status_path
from .validate import ValidationFailed

__version__ = "0.10.2"

__all__ = [
    "HOSTS", "SECRET_PATTERNS", "AppManifest", "Approval", "ApprovalExpired", "Backend", "CapThresholds", "Cite",
    "CiteRecord", "GrokbotStatus", "ResearchJournal", "ResearchRefused", "cap_verdict", "check_approval",
    "exchange_dirs",
    "exchange_root", "load_status", "plan_assign_role", "plan_local", "plan_online", "status_path",
    "CiteRefused", "Decision", "Findings", "FleetLock", "HandoffJournal", "HostInventory", "Journal", "KeysRefused",
    "LockHeld", "ModelSettings",
    "MoveResult", "Placement", "RelocationRefused", "Relocator", "SecretFound", "ValidationFailed", "__version__",
    "approval_phrase", "build_health", "build_models", "build_plan", "default_hostmap", "ensure_health", "format_cite",
    "get_logger", "health_errors", "host_inventory", "is_secret_path", "load_hostmap", "load_machine", "load_manifest",
    "load_role", "load_shared", "loads_manifest", "loads_role", "machine_errors", "manifest_errors", "mark_invalid",
    "models_errors", "parse_keys_output", "pick_backend", "placement", "private_addresses", "pull_check", "role_errors",
    "route_label",
    "scan", "scan_obj", "scrub", "scrub_obj", "validate_keys",
]
