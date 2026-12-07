"""
Zero-Dependency Shell Completion Generator for Omni-One CLI.
============================================================
Dynamically introspects Omni-One's Typer application (`registered_commands` and
`registered_groups`) so generated `bash`, `zsh`, and `fish` completion scripts
never drift as new commands or subcommand groups are added.

Design guarantees:
- Zero third-party imports at module import time (pure Python stdlib);
  `omni_one.cli.app` is imported lazily only when `collect_cli_commands(app=None)`
  is called.
- 100% deterministic output: sorted commands, sorted subcommands, stable formatting.
- Safe shell token validation for `prog_name`, commands, and subcommands.
- Pure sidecar: never mutates `app` or caller-provided command maps.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

SUPPORTED_SHELLS: tuple[str, ...] = ("bash", "zsh", "fish")
COMPLETION_SCHEMA_VERSION: str = "completion-1.0"

COMMON_FLAGS: tuple[str, ...] = (
    "--demo",
    "--folder",
    "--out",
    "--json",
    "--markdown",
    "--base",
    "--channel",
    "--zip",
    "--verify",
    "--help",
    "--shop",
    "--seed",
    "--format",
    "--locale",
    "--claim",
    "--tax-rate",
    "--client",
    "--dry-run",
)

_FLAG_VALUE_CHOICES: dict[str, tuple[str, ...]] = {
    "--channel": ("slack", "discord", "teams", "email"),
    "--base": ("USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CNY", "CHF", "MXN", "SEK", "NZD", "SGD"),
    "--client": ("claude", "claude-code", "cursor", "windsurf", "print"),
    "--locale": ("en", "es", "zh", "fr", "de"),
}

_FLAG_META: dict[str, tuple[str, str]] = {
    "--demo": ("Run with deterministic golden demo data", "bool"),
    "--folder": ("Local shop data folder path", "dir"),
    "--out": ("Output file or directory path", "file"),
    "--json": ("Emit machine-readable JSON output", "bool"),
    "--markdown": ("Emit GitHub-Flavored Markdown report", "bool"),
    "--base": ("Target reporting base currency (ISO-4217)", "choices"),
    "--channel": ("Notification target channel", "choices"),
    "--zip": ("Output path for deterministic ZIP archive", "file"),
    "--verify": ("Verify an existing proof, disclosure, or audit packet", "file"),
    "--help": ("Show command help message and exit", "bool"),
    "--shop": ("Shop display name", "value"),
    "--seed": ("Deterministic demo seed integer", "value"),
    "--format": ("Output format selector", "value"),
    "--locale": ("Draft language locale", "choices"),
    "--claim": ("Selective-disclosure VCP claim ID", "value"),
    "--tax-rate": ("Estimated income tax reserve percentage", "value"),
    "--client": ("Desktop IDE MCP client target", "choices"),
    "--dry-run": ("Preview changes without writing to disk", "bool"),
}

_COMMAND_DESCRIPTIONS: dict[str, str] = {
    "audit-packet": "Build or offline-verify a self-verifying CPA audit packet",
    "auto": "Auto-detect folder data and run matching closes",
    "briefing": "Build Seller OS profitability and action briefing",
    "cashflow-close": "Run cashflow close with payouts, bills, and runway",
    "checklist": "Manage persistent per-shop Action Done-List",
    "close": "Run 5-minute Daily Close bundle with VCP proof",
    "completion": "Generate shell completion script for bash, zsh, or fish",
    "demo": "Run golden Seller OS demo briefing",
    "diff": "Cryptographic close diff and exact profit variance bridge",
    "digest": "Render standalone zero-CDN Morning Brief HTML",
    "doctor": "Check local Python environment, dependencies, and pipeline",
    "done": "Mark a checklist action item done",
    "evaluate": "Run 500-record deterministic evaluation harness",
    "export": "Export Seller briefing KPIs and actions to CSV",
    "fee-audit": "Audit marketplace fees, hidden surcharges, and payout variances",
    "forecast-close": "Run inventory forecast close with stockout dates and POs",
    "fx": "Multi-currency FX normalization and exposure sensitivity",
    "history": "View longitudinal close journal, streaks, and cost catalog",
    "ledger": "Export balanced double-entry general ledger (QBO, Xero, Beancount)",
    "mcp": "MCP JSON-RPC 2.0 server and desktop IDE client setup",
    "micro-close": "Run micro-business daily close bundle",
    "notify": "Format Daily Close payloads for Slack, Discord, Teams, or Email",
    "onboard": "60-second workspace setup with verified first close",
    "operations": "Run full methodology loop (briefing, ontology, workshop, audit)",
    "ops-close": "Run operations close bundle",
    "pipeline-close": "Run pipeline evidence and cost verdict close",
    "portfolio": "Consolidate multi-shop closes with hierarchical Merkle proof",
    "prove": "Issue or verify zero-PII VCP selective-disclosure certificate",
    "reputation-close": "Run review reply queue and star repair close",
    "returns-close": "Run returns and refund leakage close",
    "revops-close": "Run revenue operations pipeline close",
    "rollup-close": "Run multi-shop portfolio ranking rollup close",
    "scenarios": "Run 12 deterministic Seller scenarios",
    "sentinel": "Run longitudinal MAD/IQR/OLS Margin Sentinel drift audit",
    "serve": "Start local FastAPI HTTP server",
    "simulate": "Run counterfactual What-If profit simulator",
    "verify": "Cryptographically verify a VCP close bundle",
    "version": "Print Omni-One version and schema metadata",
    "vision-close": "Run offline receipt OCR vision close",
    "watch": "Watch a local shop folder and auto-close on changes",
}

_SUBCOMMAND_DESCRIPTIONS: dict[tuple[str, str], str] = {
    ("mcp", "config"): "Print or validate MCP server configuration",
    ("mcp", "inspect"): "Run in-process MCP JSON-RPC capability handshake check",
    ("mcp", "install"): "Install Omni-One MCP server into Claude, Cursor, or Windsurf",
    ("mcp", "serve"): "Run Omni-One MCP JSON-RPC 2.0 server over stdio",
    ("mcp", "uninstall"): "Remove Omni-One MCP server from desktop IDE config",
}

_PROG_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")

__all__ = [
    "COMMON_FLAGS",
    "COMPLETION_SCHEMA_VERSION",
    "SUPPORTED_SHELLS",
    "collect_cli_commands",
    "generate_completion_script",
    "install_hint",
]


def _normalize_shell(shell: str) -> str:
    """Validate and lowercase `shell`, raising `ValueError` with supported shells."""
    if not isinstance(shell, str):
        supported = ", ".join(SUPPORTED_SHELLS)
        raise ValueError(f"Unsupported shell {shell!r}. Supported shells: {supported}")
    norm = shell.strip().lower()
    if norm not in SUPPORTED_SHELLS:
        supported = ", ".join(SUPPORTED_SHELLS)
        raise ValueError(f"Unsupported shell {shell!r}. Supported shells: {supported}")
    return norm


def _validate_prog_name(prog_name: str) -> str:
    """Validate executable name to prevent invalid identifiers or shell injection."""
    if not isinstance(prog_name, str):
        raise ValueError(f"Invalid prog_name {prog_name!r}: expected non-empty string.")
    clean = prog_name.strip()
    if not clean or not _PROG_NAME_RE.match(clean):
        raise ValueError(
            f"Invalid prog_name {prog_name!r}: must match {_PROG_NAME_RE.pattern}."
        )
    return clean


def _validate_token(token: str, *, kind: str = "command") -> str:
    """Validate a CLI command or subcommand token for safe shell interpolation."""
    if not isinstance(token, str):
        raise ValueError(f"Invalid {kind} name {token!r}: expected string.")
    clean = token.strip()
    if not clean or not _TOKEN_RE.match(clean):
        raise ValueError(
            f"Invalid {kind} name {token!r}: must match {_TOKEN_RE.pattern}."
        )
    return clean


def _safe_ident(name: str) -> str:
    """Convert a CLI name such as `omni-one` into a valid shell identifier `omni_one`."""
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def _escape_single_quotes(text: str) -> str:
    """Escape text for single-quoted shell strings without introducing newlines."""
    single_line = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    return single_line.replace("'", "'\"'\"'")


def _escape_zsh_desc(text: str) -> str:
    """Escape text for zsh `_describe` / `_arguments` single-quoted descriptions."""
    single_line = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    return single_line.replace("\\", "\\\\").replace(":", "\\:").replace("'", "'\"'\"'")


def _is_hidden(obj: Any) -> bool:
    """Return True only when a Typer CommandInfo/TyperInfo explicitly marks `hidden=True`."""
    if getattr(obj, "hidden", False) is True:
        return True
    typer_inst = getattr(obj, "typer_instance", None)
    info = getattr(typer_inst, "info", None)
    return getattr(info, "hidden", False) is True


def _extract_command_name(cmd_info: Any) -> str | None:
    """Resolve a Typer `CommandInfo` name matching Typer's `get_command_name` semantics."""
    raw_name = getattr(cmd_info, "name", None)
    if isinstance(raw_name, str) and raw_name.strip():
        return raw_name.strip()
    callback = getattr(cmd_info, "callback", None)
    cb_name = getattr(callback, "__name__", None)
    if isinstance(cb_name, str) and cb_name.strip():
        return cb_name.strip().lower().replace("_", "-")
    return None


def _extract_group_name(group_info: Any) -> str | None:
    """Resolve a Typer `TyperInfo` group name safely across `DefaultPlaceholder` values."""
    raw_name = getattr(group_info, "name", None)
    if isinstance(raw_name, str) and raw_name.strip():
        return raw_name.strip()
    typer_inst = getattr(group_info, "typer_instance", None)
    info = getattr(typer_inst, "info", None)
    info_name = getattr(info, "name", None)
    if isinstance(info_name, str) and info_name.strip():
        return info_name.strip()
    callback = getattr(group_info, "callback", None)
    cb_name = getattr(callback, "__name__", None)
    if isinstance(cb_name, str) and cb_name.strip():
        return cb_name.strip().lower().replace("_", "-")
    return None


def _collect_subcommands(sub_app: Any) -> list[str]:
    """Collect sorted unique subcommand names from a nested Typer application."""
    subs: set[str] = set()
    for cmd_info in getattr(sub_app, "registered_commands", ()) or ():
        if _is_hidden(cmd_info):
            continue
        name = _extract_command_name(cmd_info)
        if name:
            subs.add(name)
    for nested_grp in getattr(sub_app, "registered_groups", ()) or ():
        if _is_hidden(nested_grp):
            continue
        nested_name = _extract_group_name(nested_grp)
        if nested_name:
            subs.add(nested_name)
        else:
            nested_inst = getattr(nested_grp, "typer_instance", None)
            if nested_inst is not None:
                subs.update(_collect_subcommands(nested_inst))
    return sorted(subs)


def collect_cli_commands(app: Any | None = None) -> dict[str, list[str]]:
    """Introspect a Typer CLI app into a sorted `{command: [subcommands...]}` mapping.

    - Top-level leaf commands map to `[]`.
    - Subcommand groups (such as `mcp`) map to their sorted list of subcommands.
    - When `app` is `None`, lazily imports `omni_one.cli.app` so completions stay
      automatically synchronized with all registered CLI commands.
    """
    if app is None:
        from omni_one.cli import app as cli_app

        app = cli_app

    discovered: dict[str, set[str]] = {}

    for cmd_info in getattr(app, "registered_commands", ()) or ():
        if _is_hidden(cmd_info):
            continue
        cmd_name = _extract_command_name(cmd_info)
        if cmd_name:
            discovered.setdefault(cmd_name, set())

    for group_info in getattr(app, "registered_groups", ()) or ():
        if _is_hidden(group_info):
            continue
        group_name = _extract_group_name(group_info)
        sub_app = getattr(group_info, "typer_instance", None)
        if group_name:
            subs = discovered.setdefault(group_name, set())
            if sub_app is not None:
                subs.update(_collect_subcommands(sub_app))
        elif sub_app is not None:
            # Unnamed `add_typer(sub_app)` flattens commands onto the parent CLI.
            for flattened_cmd, flattened_subs in collect_cli_commands(sub_app).items():
                discovered.setdefault(flattened_cmd, set()).update(flattened_subs)

    return {cmd: sorted(subs) for cmd, subs in sorted(discovered.items())}


def _normalize_command_map(commands: Mapping[str, Sequence[str]]) -> dict[str, list[str]]:
    """Validate and return a clean, sorted, non-mutating copy of `commands`."""
    if not isinstance(commands, Mapping):
        raise ValueError("commands must be a mapping of command names to subcommand sequences.")
    normalized: dict[str, list[str]] = {}
    for raw_cmd, raw_subs in commands.items():
        cmd = _validate_token(raw_cmd, kind="command")
        if raw_subs is None:
            sub_list: list[str] = []
        elif isinstance(raw_subs, (str, bytes)) or not isinstance(raw_subs, Sequence):
            raise ValueError(
                f"Subcommands for {cmd!r} must be a sequence of strings, got {type(raw_subs).__name__}."
            )
        else:
            sub_list = sorted({_validate_token(s, kind="subcommand") for s in raw_subs})
        normalized[cmd] = sub_list
    return dict(sorted(normalized.items()))


def _command_desc(cmd: str, prog_name: str) -> str:
    return _COMMAND_DESCRIPTIONS.get(cmd, f"Run {prog_name} {cmd} command")


def _subcommand_desc(group: str, sub: str) -> str:
    return _SUBCOMMAND_DESCRIPTIONS.get((group, sub), f"Run {group} {sub} subcommand")


def install_hint(shell: str, *, prog_name: str = "omni-one") -> str:
    """Return a concise 1-line copy-paste install command for `bash`, `zsh`, or `fish`."""
    norm_shell = _normalize_shell(shell)
    prog = _validate_prog_name(prog_name)
    if norm_shell == "bash":
        return f"echo 'eval \"$({prog} completion bash)\"' >> ~/.bashrc && source ~/.bashrc"
    if norm_shell == "zsh":
        return f"echo 'eval \"$({prog} completion zsh)\"' >> ~/.zshrc && source ~/.zshrc"
    return (
        f"mkdir -p ~/.config/fish/completions && "
        f"{prog} completion fish > ~/.config/fish/completions/{prog}.fish"
    )


def _render_bash_script(prog: str, commands: dict[str, list[str]]) -> str:
    func_name = f"_{_safe_ident(prog)}_completions"
    top_words = " ".join(commands.keys())
    flag_words = " ".join(COMMON_FLAGS)

    sub_case_blocks: list[str] = []
    for cmd, subs in commands.items():
        if subs:
            sub_words = " ".join(subs)
            sub_case_blocks.append(
                f"            {cmd})\n"
                f'                COMPREPLY=( $(compgen -W "{sub_words}" -- "${{cur}}") )\n'
                f"                return 0\n"
                f"                ;;"
            )
        elif cmd == "completion":
            shell_words = " ".join(SUPPORTED_SHELLS)
            sub_case_blocks.append(
                f"            completion)\n"
                f'                COMPREPLY=( $(compgen -W "{shell_words}" -- "${{cur}}") )\n'
                f"                return 0\n"
                f"                ;;"
            )

    sub_dispatch_block = ""
    if sub_case_blocks:
        cases = "\n".join(sub_case_blocks)
        sub_dispatch_block = (
            '\n    if [ "${COMP_CWORD}" -eq 2 ] && [[ "${cur}" != -* ]]; then\n'
            '        case "${cmd}" in\n'
            f"{cases}\n"
            "        esac\n"
            "    fi\n"
        )

    channel_words = " ".join(_FLAG_VALUE_CHOICES["--channel"])
    base_words = " ".join(_FLAG_VALUE_CHOICES["--base"])
    client_words = " ".join(_FLAG_VALUE_CHOICES["--client"])
    locale_words = " ".join(_FLAG_VALUE_CHOICES["--locale"])

    lines = [
        f"# Shell completion for {prog} (bash)",
        f"# Schema: {COMPLETION_SCHEMA_VERSION}",
        f"# Install: {install_hint('bash', prog_name=prog)}",
        "",
        f"{func_name}() {{",
        "    local cur prev cmd commands flags",
        "    COMPREPLY=()",
        '    cur="${COMP_WORDS[COMP_CWORD]}"',
        '    prev=""',
        '    if [ "${COMP_CWORD}" -gt 0 ]; then',
        '        prev="${COMP_WORDS[COMP_CWORD-1]}"',
        "    fi",
        "",
        f'    commands="{top_words}"',
        f'    flags="{flag_words}"',
        "",
        '    case "${prev}" in',
        "        --folder)",
        '            COMPREPLY=( $(compgen -d -- "${cur}") )',
        "            return 0",
        "            ;;",
        "        --out|--zip|--verify)",
        '            COMPREPLY=( $(compgen -f -- "${cur}") )',
        "            return 0",
        "            ;;",
        "        --channel)",
        f'            COMPREPLY=( $(compgen -W "{channel_words}" -- "${{cur}}") )',
        "            return 0",
        "            ;;",
        "        --base)",
        f'            COMPREPLY=( $(compgen -W "{base_words}" -- "${{cur}}") )',
        "            return 0",
        "            ;;",
        "        --client)",
        f'            COMPREPLY=( $(compgen -W "{client_words}" -- "${{cur}}") )',
        "            return 0",
        "            ;;",
        "        --locale)",
        f'            COMPREPLY=( $(compgen -W "{locale_words}" -- "${{cur}}") )',
        "            return 0",
        "            ;;",
        "    esac",
        "",
        '    if [ "${COMP_CWORD}" -eq 1 ]; then',
        '        if [[ "${cur}" == -* ]]; then',
        '            COMPREPLY=( $(compgen -W "--help" -- "${cur}") )',
        "        else",
        '            COMPREPLY=( $(compgen -W "${commands}" -- "${cur}") )',
        "        fi",
        "        return 0",
        "    fi",
        "",
        '    cmd="${COMP_WORDS[1]}"',
    ]

    body = "\n".join(lines) + sub_dispatch_block
    tail = "\n".join(
        [
            "",
            '    if [[ "${cur}" == -* ]]; then',
            '        COMPREPLY=( $(compgen -W "${flags}" -- "${cur}") )',
            "        return 0",
            "    fi",
            "",
            '    COMPREPLY=( $(compgen -f -- "${cur}") )',
            "    return 0",
            "}",
            "",
            f"complete -F {func_name} {prog}",
            "",
        ]
    )
    return body + tail


def _zsh_flag_spec(flag: str) -> str:
    desc, kind = _FLAG_META.get(flag, (f"Pass {flag} option", "bool"))
    escaped_desc = _escape_zsh_desc(desc)
    if kind == "bool":
        return f"'{flag}[{escaped_desc}]'"
    if kind == "dir":
        return f"'{flag}[{escaped_desc}]:directory:_path_files -/'"
    if kind == "file":
        return f"'{flag}[{escaped_desc}]:path:_files'"
    if kind == "choices":
        choices = " ".join(_FLAG_VALUE_CHOICES.get(flag, ()))
        label = flag.lstrip("-")
        return f"'{flag}[{escaped_desc}]:{label}:({choices})'"
    label = flag.lstrip("-")
    return f"'{flag}[{escaped_desc}]:{label}:'"


def _render_zsh_script(prog: str, commands: dict[str, list[str]]) -> str:
    func_name = f"_{_safe_ident(prog)}_completions"
    autoload_name = f"_{prog}"

    cmd_entries = [
        f"        '{cmd}:{_escape_zsh_desc(_command_desc(cmd, prog))}'"
        for cmd in commands
    ]
    flag_entries = [f"        {_zsh_flag_spec(flag)}" for flag in COMMON_FLAGS]

    arg_cases: list[str] = []
    for cmd, subs in commands.items():
        if subs:
            var_name = f"subcmds_{_safe_ident(cmd)}"
            sub_lines = "\n".join(
                f"                        '{sub}:{_escape_zsh_desc(_subcommand_desc(cmd, sub))}'"
                for sub in subs
            )
            arg_cases.append(
                f"                {cmd})\n"
                f"                    local -a {var_name}\n"
                f"                    {var_name}=(\n"
                f"{sub_lines}\n"
                f"                    )\n"
                f"                    if (( CURRENT == 2 )); then\n"
                f"                        _describe -t subcommands '{cmd} subcommands' {var_name}\n"
                f"                    else\n"
                f"                        _arguments -s $common_flags '*:file:_files'\n"
                f"                    fi\n"
                f"                    ;;"
            )
        elif cmd == "completion":
            shell_lines = "\n".join(
                f"                        '{sh}:Generate {sh} completion script'"
                for sh in SUPPORTED_SHELLS
            )
            arg_cases.append(
                "                completion)\n"
                "                    if (( CURRENT == 2 )); then\n"
                "                        local -a shells\n"
                "                        shells=(\n"
                f"{shell_lines}\n"
                "                        )\n"
                "                        _describe -t shells 'supported shells' shells\n"
                "                    else\n"
                "                        _arguments -s $common_flags\n"
                "                    fi\n"
                "                    ;;"
            )

    cases_joined = "\n".join(arg_cases)
    if cases_joined:
        cases_joined += "\n"

    lines = [
        f"#compdef {prog}",
        f"# Shell completion for {prog} (zsh)",
        f"# Schema: {COMPLETION_SCHEMA_VERSION}",
        f"# Install: {install_hint('zsh', prog_name=prog)}",
        "",
        f"{func_name}() {{",
        "    local context state state_descr line",
        "    typeset -A opt_args",
        "",
        "    local -a commands",
        "    commands=(",
        *cmd_entries,
        "    )",
        "",
        "    local -a common_flags",
        "    common_flags=(",
        *flag_entries,
        "    )",
        "",
        "    _arguments -C \\",
        "        '(- *)'{-h,--help}'[Show command help message and exit]' \\",
        "        '1:command:->command' \\",
        "        '*::arg:->args'",
        "",
        '    case "$state" in',
        "        command)",
        f"            _describe -t commands '{prog} commands' commands",
        "            ;;",
        "        args)",
        '            case "${line[1]}" in',
        f"{cases_joined}                *)",
        "                    _arguments -s $common_flags '*:file:_files'",
        "                    ;;",
        "            esac",
        "            ;;",
        "    esac",
        "}",
        "",
        f'if [ "${{funcstack[1]:-}}" = "{func_name}" ] || [ "${{funcstack[1]:-}}" = "{autoload_name}" ]; then',
        f'    {func_name} "$@"',
        "elif (( $+functions[compdef] )); then",
        f"    compdef {func_name} {prog}",
        "fi",
        "",
    ]
    return "\n".join(lines)


def _render_fish_script(prog: str, commands: dict[str, list[str]]) -> str:
    lines = [
        f"# Shell completion for {prog} (fish)",
        f"# Schema: {COMPLETION_SCHEMA_VERSION}",
        f"# Install: {install_hint('fish', prog_name=prog)}",
        "",
        f"complete -c {prog} -f",
        "",
        "# Top-level commands",
    ]

    for cmd in commands:
        desc = _escape_single_quotes(_command_desc(cmd, prog))
        lines.append(
            f"complete -c {prog} -n '__fish_use_subcommand' -a '{cmd}' -d '{desc}'"
        )

    for cmd, subs in commands.items():
        if subs:
            subs_joined = " ".join(subs)
            lines.append("")
            lines.append(f"# Subcommand group: {cmd}")
            cond = (
                f"__fish_seen_subcommand_from {cmd}; "
                f"and not __fish_seen_subcommand_from {subs_joined}"
            )
            for sub in subs:
                sdesc = _escape_single_quotes(_subcommand_desc(cmd, sub))
                lines.append(
                    f"complete -c {prog} -n '{cond}' -a '{sub}' -d '{sdesc}'"
                )
        elif cmd == "completion":
            shells_joined = " ".join(SUPPORTED_SHELLS)
            lines.append("")
            lines.append("# Shells for completion command")
            cond = (
                "__fish_seen_subcommand_from completion; "
                f"and not __fish_seen_subcommand_from {shells_joined}"
            )
            for sh in SUPPORTED_SHELLS:
                lines.append(
                    f"complete -c {prog} -n '{cond}' -a '{sh}' "
                    f"-d 'Generate {sh} completion script'"
                )

    lines.append("")
    lines.append("# Common flags")
    for flag in COMMON_FLAGS:
        long_opt = flag.lstrip("-")
        desc, kind = _FLAG_META.get(flag, (f"Pass {flag} option", "bool"))
        esc_desc = _escape_single_quotes(desc)
        if flag == "--help":
            lines.append(
                f"complete -c {prog} -l help -s h -d '{esc_desc}'"
            )
        elif kind == "bool":
            lines.append(
                f"complete -c {prog} -n 'not __fish_use_subcommand' "
                f"-l {long_opt} -d '{esc_desc}'"
            )
        elif kind in ("dir", "file"):
            lines.append(
                f"complete -c {prog} -n 'not __fish_use_subcommand' "
                f"-l {long_opt} -r -F -d '{esc_desc}'"
            )
        elif kind == "choices":
            choices = " ".join(_FLAG_VALUE_CHOICES.get(flag, ()))
            lines.append(
                f"complete -c {prog} -n 'not __fish_use_subcommand' "
                f"-l {long_opt} -r -f -a '{choices}' -d '{esc_desc}'"
            )
        else:
            lines.append(
                f"complete -c {prog} -n 'not __fish_use_subcommand' "
                f"-l {long_opt} -r -d '{esc_desc}'"
            )

    lines.append("")
    return "\n".join(lines)


def generate_completion_script(
    shell: str,
    *,
    prog_name: str = "omni-one",
    commands: dict[str, list[str]] | None = None,
) -> str:
    """Generate a standalone shell completion script for `bash`, `zsh`, or `fish`.

    Parameters
    ----------
    shell:
        Target shell name (`"bash"`, `"zsh"`, or `"fish"`, case-insensitive).
    prog_name:
        Executable name to register completions for (default `"omni-one"`).
    commands:
        Optional `{command: [subcommands...]}` mapping. When `None`, commands are
        dynamically introspected from `omni_one.cli.app` via `collect_cli_commands()`.

    Raises
    ------
    ValueError
        If `shell` is unsupported or `prog_name` / command tokens are invalid.
    """
    norm_shell = _normalize_shell(shell)
    prog = _validate_prog_name(prog_name)
    resolved_commands = (
        collect_cli_commands() if commands is None else _normalize_command_map(commands)
    )

    if norm_shell == "bash":
        return _render_bash_script(prog, resolved_commands)
    if norm_shell == "zsh":
        return _render_zsh_script(prog, resolved_commands)
    return _render_fish_script(prog, resolved_commands)
