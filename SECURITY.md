# Security policy

## Model

solidworks-mcp-tr lets an AI agent operate SOLIDWORKS on your workstation.

- It communicates over stdio only. It opens no network ports, makes no network requests and collects no telemetry.
- It exposes a fixed set of tools. It never runs macros or VBA. Raw API access (`sw_api`, `sw_api_batch`) exists
  only when the server is started with `--allow-raw-api`; without that flag those tools are not registered at all.
- File paths are confined to the workspace and folders added with `--root`; absolute paths elsewhere and `..`
  escapes are rejected.
- Documents the engineer opened are read-only for tools that change models, until the agent calls
  `activate_document(..., allow_edit=true)` (which it should only do after asking). `--allow-user-document-edits`
  turns this off.
- A file a tool is about to overwrite is first copied to `<workspace>\backups` (`--no-backups` turns this off).
- Every tool call is recorded in a hash-chained audit log that `solidworks-mcp-tr verify-audit` checks.
- `--read-only` limits the agent to tools that do not change models or files.
- `--require-marking` blocks neutral-format exports of documents without an export-control marking.

What it does not do:

- It does not control what the connected AI model sees. Tool results (dimensions, names, file paths, images of the
  model) go to whichever model the client uses. Make sure the model and client are approved for your data.
- It is not a sandbox. SOLIDWORKS runs with your Windows permissions, and documents can reference files outside the
  allowed folders. With `--allow-raw-api` the agent can call any SOLIDWORKS API member, including ones that write
  files anywhere SOLIDWORKS can.
- The audit log proves integrity, not existence: someone with access to the file can delete it.
- It does not certify compliance with any standard (ITAR, EAR, AS9100, ...).

## Reporting a vulnerability

Report security issues privately through GitHub's "Report a vulnerability" (Security Advisories) on
https://github.com/alkank/mcp-cad-tools rather than in public issues, with steps to reproduce and the version.
