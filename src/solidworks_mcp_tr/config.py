"""Runtime settings, resolved from CLI flags and environment variables (prefix SOLIDWORKS_MCP_TR_)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ENV = "SOLIDWORKS_MCP_TR_"
DEFAULT_WORKSPACE = Path.home() / "solidworks-mcp-tr"
DEFAULT_MARKING_PROPERTY = "ExportControl"


def _env(name: str) -> str | None:
    return os.environ.get(ENV + name)


def _flag(name: str) -> bool:
    return (_env(name) or "").strip().lower() in ("1", "true", "yes", "on", "evet")


@dataclass
class Settings:
    # Default folder for saved models, exports, drawings and screenshots. Relative paths resolve here.
    workspace: Path = DEFAULT_WORKSPACE
    # Extra folders (besides the workspace) that tools may read from and write to.
    extra_roots: list[Path] = field(default_factory=list)
    # Only allow tools that do not change models or files.
    read_only: bool = False
    # Refuse exports to neutral formats (STEP, IGES, STL, PDF, DXF, ...) unless the document carries
    # a non-empty export-control marking property.
    require_marking: bool = False
    marking_property: str = DEFAULT_MARKING_PROPERTY
    # Hash-chained JSON Lines audit log of every tool call; None disables it.
    audit_log: Path | None = None
    audit_enabled: bool = True
    # Start SolidWorks when it is not running, and keep its window visible.
    launch: bool = True
    visible: bool = True
    # Up axis of new parts and assemblies: "template" (whatever the template has), "y" or "z".
    up_axis: str = "template"
    # Seconds a tool call may take before it returns TIMEOUT (long tools such as simulations get more).
    timeout: float = 120.0
    # Documents the user opened are read-only for the agent until activate_document(allow_edit=true).
    protect_user_documents: bool = True
    # Copy a file to <workspace>/backups before a tool overwrites it.
    backups: bool = True
    # Register sw_api and sw_api_batch: full access to the SolidWorks COM API (off by default).
    allow_raw_api: bool = False
    # "all": list every tool; "discovery": list only find_tools, describe_tool and call_tool (smaller context).
    tool_mode: str = "all"

    @classmethod
    def from_env(cls) -> Settings:
        s = cls()
        if v := _env("WORKSPACE"):
            s.workspace = Path(v).expanduser()
        if v := _env("ROOTS"):
            s.extra_roots = [Path(p).expanduser() for p in v.split(os.pathsep) if p]
        s.read_only = _flag("READ_ONLY")
        s.require_marking = _flag("REQUIRE_MARKING")
        if v := _env("MARKING_PROPERTY"):
            s.marking_property = v
        if v := _env("AUDIT_LOG"):
            s.audit_log = Path(v).expanduser()
        if _flag("NO_AUDIT"):
            s.audit_enabled = False
        if _flag("NO_LAUNCH"):
            s.launch = False
        if v := _env("UP_AXIS"):
            s.up_axis = v.strip().lower()
        if v := _env("TIMEOUT"):
            s.timeout = float(v)
        if _flag("ALLOW_USER_DOCUMENT_EDITS"):
            s.protect_user_documents = False
        if _flag("NO_BACKUPS"):
            s.backups = False
        s.allow_raw_api = _flag("ALLOW_RAW_API")
        if v := _env("TOOL_MODE"):
            s.tool_mode = v.strip().lower()
        s.validate()
        return s

    def validate(self) -> None:
        if self.up_axis not in ("template", "y", "z"):
            raise ValueError(f"up_axis must be template, y or z, not {self.up_axis!r}")
        if self.tool_mode not in ("all", "discovery"):
            raise ValueError(f"tool_mode must be all or discovery, not {self.tool_mode!r}")
        if self.timeout <= 0:
            raise ValueError("timeout must be positive")

    @property
    def roots(self) -> list[Path]:
        return [self.workspace.resolve(), *(p.resolve() for p in self.extra_roots)]

    @property
    def audit_path(self) -> Path | None:
        if not self.audit_enabled:
            return None
        return (self.audit_log or self.workspace / "audit" / "audit.jsonl").resolve()

    @property
    def backup_dir(self) -> Path:
        return self.workspace.resolve() / "backups"
