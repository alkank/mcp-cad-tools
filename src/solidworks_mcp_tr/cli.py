"""Command line: `solidworks-mcp-tr [serve|doctor|install|uninstall|config|verify-audit]`."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from . import __version__
from .config import Settings

PROG = "solidworks-mcp-tr"


def _server_options(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("server options")
    g.add_argument("--workspace", help="Default folder for models, exports and screenshots (default ~/solidworks-mcp-tr).")
    g.add_argument("--root", action="append", default=[], help="Extra folder tools may read and write (repeatable).")
    g.add_argument("--read-only", action="store_true", help="Only allow tools that do not change models or files.")
    g.add_argument("--require-marking", action="store_true", help="Block exports of documents without an export-control marking property.")
    g.add_argument("--marking-property", help="Custom property holding the marking (default ExportControl).")
    g.add_argument("--audit-log", help="Audit log file (default <workspace>/audit/audit.jsonl).")
    g.add_argument("--no-audit", action="store_true", help="Disable the audit log.")
    g.add_argument("--no-launch", action="store_true", help="Do not start SolidWorks; require a running session.")
    g.add_argument("--up-axis", choices=("template", "y", "z"), help="Up axis of new parts and assemblies (default: as the template has it).")
    g.add_argument("--timeout", type=float, help="Seconds a tool call may take before it returns TIMEOUT (default 120).")
    g.add_argument("--allow-user-document-edits", action="store_true",
                   help="Let tools change documents the user opened without activate_document(allow_edit=true).")
    g.add_argument("--no-backups", action="store_true", help="Do not copy files to <workspace>/backups before overwriting them.")
    g.add_argument("--allow-raw-api", action="store_true",
                   help="Register sw_api and sw_api_batch, which can call any SolidWorks API member (full trust).")
    g.add_argument("--tool-mode", choices=("all", "discovery"),
                   help="all: list every tool (default); discovery: list only find_tools, describe_tool and call_tool.")


def _settings(ns: argparse.Namespace) -> Settings:
    s = Settings.from_env()
    if ns.workspace:
        s.workspace = Path(ns.workspace).expanduser().resolve()
    if ns.root:
        s.extra_roots += [Path(r).expanduser().resolve() for r in ns.root]
    if ns.read_only:
        s.read_only = True
    if ns.require_marking:
        s.require_marking = True
    if ns.marking_property:
        s.marking_property = ns.marking_property
    if ns.audit_log:
        s.audit_log = Path(ns.audit_log).expanduser().resolve()
    if ns.no_audit:
        s.audit_enabled = False
    if ns.no_launch:
        s.launch = False
    if ns.up_axis:
        s.up_axis = ns.up_axis
    if ns.timeout:
        s.timeout = ns.timeout
    if ns.allow_user_document_edits:
        s.protect_user_documents = False
    if ns.no_backups:
        s.backups = False
    if ns.allow_raw_api:
        s.allow_raw_api = True
    if ns.tool_mode:
        s.tool_mode = ns.tool_mode
    s.validate()
    return s


def _forward(ns: argparse.Namespace) -> list[str]:
    """Server options to bake into client configs."""
    out: list[str] = []
    if ns.workspace:
        out += ["--workspace", str(Path(ns.workspace).expanduser().resolve())]
    for r in ns.root:
        out += ["--root", str(Path(r).expanduser().resolve())]
    for flag in ("read_only", "require_marking", "no_audit", "no_launch", "allow_user_document_edits", "no_backups", "allow_raw_api"):
        if getattr(ns, flag):
            out.append("--" + flag.replace("_", "-"))
    if ns.marking_property:
        out += ["--marking-property", ns.marking_property]
    if ns.audit_log:
        out += ["--audit-log", str(Path(ns.audit_log).expanduser().resolve())]
    if ns.up_axis:
        out += ["--up-axis", ns.up_axis]
    if ns.timeout:
        out += ["--timeout", f"{ns.timeout:g}"]
    if ns.tool_mode:
        out += ["--tool-mode", ns.tool_mode]
    return out


def cmd_serve(ns: argparse.Namespace) -> int:
    from . import server

    server.configure(_settings(ns))
    server.mcp.run("stdio")
    return 0


def installed_versions() -> list[dict]:
    """SOLIDWORKS versions registered on this machine, from HKLM\\SOFTWARE\\SolidWorks and the COM ProgIDs."""
    import winreg

    from . import compat

    found: dict[int, dict] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "") as root:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                if name.startswith("SldWorks.Application.") and name.rsplit(".", 1)[1].isdigit():
                    major = int(name.rsplit(".", 1)[1])
                    found.setdefault(major, {"major": major, "name": compat.label(major), "progid": name})
    except OSError:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\SolidWorks") as k:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                if name.upper().startswith("SOLIDWORKS 20") and name[-4:].isdigit():
                    major = int(name[-4:]) - 1992
                    entry = found.setdefault(major, {"major": major, "name": compat.label(major)})
                    try:
                        with winreg.OpenKey(k, name + r"\Setup") as setup:
                            entry["folder"] = winreg.QueryValueEx(setup, "SolidWorks Folder")[0]
                    except OSError:
                        pass
    except OSError:
        pass
    for e in found.values():
        e.update(compat.support_status(e["major"]))
    return [found[m] for m in sorted(found)]


def cmd_doctor(ns: argparse.Namespace) -> int:
    from . import compat

    s = _settings(ns)
    ok = True

    def line(status: str, label: str, detail: str = "") -> None:
        print(f"[{status:^4}] {label}{(': ' + detail) if detail else ''}")

    line("ok", PROG, f"{__version__} on Python {sys.version.split()[0]} ({sys.executable})")
    line("info", "supported versions", ", ".join(compat.label(m) for m in compat.SUPPORTED) + f"; API data for {len(compat.matrix()['versions'])} versions")
    if sys.platform != "win32":
        line("FAIL", "platform", "SolidWorks automation needs Windows")
        return 1
    try:
        import pythoncom  # noqa: F401
        import win32com.client  # noqa: F401

        line("ok", "pywin32", "installed")
    except ImportError as e:
        line("FAIL", "pywin32", str(e))
        return 1
    versions = installed_versions()
    if not versions:
        ok = False
        line("FAIL", "SolidWorks installed", "SldWorks.Application is not registered; is SolidWorks installed?")
    for v in versions:
        status = "ok" if v.get("supported") else "warn"
        line(status, "installed", f"{v['name']}" + (f" ({v['note']})" if v.get("note") else "") + (f" in {v['folder']}" if v.get("folder") else ""))
    from .com import SW, configure, on_com

    configure(launch=s.launch, visible=True)

    def probe() -> dict:
        app = SW.app
        C = SW.C
        out = {"label": SW.version_label(), "revision": SW.revision(), "docs": app.GetDocumentCount(),
               "template": app.GetUserPreferenceStringValue(C.swDefaultTemplatePart)}
        exe = Path(app.GetExecutablePath())
        out["simulation"] = (exe / "Simulation" / "cosworks.dll").exists()
        return out

    try:
        info = on_com(probe)
        line("ok", "SolidWorks session", f"{info['label']} (revision {info['revision']}), {info['docs']} document(s) open")
        tpl = info["template"]
        line("ok" if tpl and Path(tpl).exists() else "warn", "part template", tpl or "not configured (Tools > Options > Default Templates)")
        line("ok" if info["simulation"] else "info", "Simulation add-in", "installed" if info["simulation"] else "not installed; the sim_* tools will refuse")
        if ns.check_templates and tpl:
            from . import registry
            from .orientation import classify

            registry.configure(s)
            up = on_com(lambda: classify(Path(tpl)))
            line("info", "part template orientation", f"{up.upper()} up")
    except Exception as e:  # noqa: BLE001
        ok = False
        line("FAIL", "SolidWorks session", str(e))
    try:
        s.workspace.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=s.workspace, prefix=".write-test-") as probe_file:
            probe_file.write(b"x")
        line("ok", "workspace", str(s.workspace))
    except OSError as e:
        ok = False
        line("FAIL", "workspace", f"{s.workspace}: {e}")
    line("ok" if s.audit_path else "warn", "audit log", str(s.audit_path) if s.audit_path else "disabled")
    modes = (("read-only", s.read_only), ("marking required", s.require_marking), ("raw API allowed", s.allow_raw_api),
             ("user documents editable", not s.protect_user_documents), ("no backups", not s.backups),
             ("discovery tool mode", s.tool_mode == "discovery"))
    line("info", "mode", ", ".join(m for m, on in modes if on) or "read/write, user documents protected, backups on")
    line("info", "new documents", f"up axis: {s.up_axis}; call time limit {s.timeout:g} s")
    return 0 if ok else 1


def cmd_verify_audit(ns: argparse.Namespace) -> int:
    from .audit import verify

    s = _settings(ns)
    path = Path(ns.file).expanduser() if ns.file else s.audit_path
    if path is None:
        print("Audit logging is disabled; pass the log file.")
        return 2
    ok, n, msg = verify(path)
    print(f"{'OK' if ok else 'TAMPERED'}: {path}: {msg}")
    return 0 if ok else 1


def cmd_install(ns: argparse.Namespace, remove: bool = False) -> int:
    from .install import run_install

    clients = [c.strip() for c in ns.client.split(",")] if ns.client else None
    return run_install(clients, _forward(ns), ns.dry_run, remove, ns.force)


def cmd_config(ns: argparse.Namespace) -> int:
    from .install import print_config

    print_config(ns.client, _forward(ns))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog=PROG, description="MCP server for SOLIDWORKS 2024-2027.")
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("serve", help="Run the MCP server over stdio (default).")
    _server_options(p)

    p = sub.add_parser("doctor", help="Check Python, pywin32, the installed SOLIDWORKS versions and the workspace.")
    _server_options(p)
    p.add_argument("--check-templates", action="store_true", help="Also report the up axis (Y or Z) of the default part template.")

    p = sub.add_parser("verify-audit", help="Verify the hash chain of an audit log.")
    _server_options(p)
    p.add_argument("file", nargs="?", help="Audit log file (default: the configured one).")

    for name, help_ in (("install", "Register the server with detected MCP clients."), ("uninstall", "Remove the server from MCP clients.")):
        p = sub.add_parser(name, help=help_)
        _server_options(p)
        p.add_argument("--client", help="Comma-separated: claude-code,claude-desktop,codex,cursor,vscode,windsurf,gemini,opencode.")
        p.add_argument("--dry-run", action="store_true", help="Print what would be written.")
        p.add_argument("--force", action="store_true", help="Configure named clients even if not detected.")

    p = sub.add_parser("config", help="Print configuration snippets for each client.")
    _server_options(p)
    p.add_argument("--client", help="Only this client.")

    ns = parser.parse_args(argv)
    if ns.command is None:
        ns = parser.parse_args(["serve", *(argv or sys.argv[1:])])
    if ns.command == "serve":
        return cmd_serve(ns)
    if ns.command == "doctor":
        return cmd_doctor(ns)
    if ns.command == "verify-audit":
        return cmd_verify_audit(ns)
    if ns.command == "install":
        return cmd_install(ns)
    if ns.command == "uninstall":
        return cmd_install(ns, remove=True)
    if ns.command == "config":
        return cmd_config(ns)
    parser.print_help()
    return 2
