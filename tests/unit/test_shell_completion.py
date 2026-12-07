"""Unit tests for the zero-dependency dynamic shell completion generator."""
from __future__ import annotations

import copy
import shutil
import subprocess
import sys

import pytest
import typer

from omni_one.packs.shell_completion import (
    COMMON_FLAGS,
    COMPLETION_SCHEMA_VERSION,
    SUPPORTED_SHELLS,
    collect_cli_commands,
    generate_completion_script,
    install_hint,
)

REQUIRED_COMMON_FLAGS = (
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
)

CORE_CLI_COMMANDS = (
    "audit-packet",
    "briefing",
    "close",
    "diff",
    "digest",
    "doctor",
    "done",
    "fx",
    "ledger",
    "mcp",
    "notify",
    "onboard",
    "prove",
    "sentinel",
    "serve",
    "simulate",
    "verify",
    "watch",
)


def test_constants_and_schema_version() -> None:
    assert SUPPORTED_SHELLS == ("bash", "zsh", "fish")
    assert COMPLETION_SCHEMA_VERSION == "completion-1.0"
    for flag in REQUIRED_COMMON_FLAGS:
        assert flag in COMMON_FLAGS


def test_zero_third_party_import_on_module_load() -> None:
    """Importing shell_completion must not eagerly import typer or omni_one.cli."""
    code = (
        "import sys, omni_one.packs.shell_completion as sc; "
        "assert 'typer' not in sys.modules, 'typer eagerly imported'; "
        "assert 'omni_one.cli' not in sys.modules, 'omni_one.cli eagerly imported'; "
        "assert sc.SUPPORTED_SHELLS == ('bash', 'zsh', 'fish')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_collect_cli_commands_introspects_live_cli() -> None:
    cmds = collect_cli_commands()
    assert isinstance(cmds, dict)
    assert list(cmds.keys()) == sorted(cmds.keys())

    for expected in CORE_CLI_COMMANDS:
        assert expected in cmds, f"missing expected CLI command: {expected}"

    assert cmds["close"] == []
    assert cmds["audit-packet"] == []
    assert cmds["mcp"] == sorted(cmds["mcp"])
    for sub in ("serve", "install", "uninstall", "inspect"):
        assert sub in cmds["mcp"]


def test_collect_cli_commands_dynamic_non_drift_and_edge_cases() -> None:
    """Dynamically discovers newly registered commands/groups and omits hidden ones."""
    custom_app = typer.Typer(add_completion=False)
    mcp_sub = typer.Typer()
    named_sub = typer.Typer(name="workspace")
    flat_sub = typer.Typer()
    hidden_sub = typer.Typer()

    @custom_app.command()
    def close() -> None:
        pass

    @custom_app.command(name="fee-audit")
    def fee_audit_cmd() -> None:
        pass

    @custom_app.command()
    def portfolio() -> None:
        pass

    @custom_app.command()
    def completion() -> None:
        pass

    @custom_app.command()
    def version() -> None:
        pass

    @custom_app.command(hidden=True)
    def secret_internal() -> None:
        pass

    @mcp_sub.command("serve")
    def _serve() -> None:
        pass

    @mcp_sub.command("install")
    def _install() -> None:
        pass

    @mcp_sub.command("inspect")
    def _inspect() -> None:
        pass

    @mcp_sub.command("config")
    def _config() -> None:
        pass

    @mcp_sub.command("debug-hidden", hidden=True)
    def _debug_hidden() -> None:
        pass

    @named_sub.command()
    def init_shop() -> None:
        pass

    @flat_sub.command()
    def quick_check() -> None:
        pass

    @hidden_sub.command()
    def noop() -> None:
        pass

    custom_app.add_typer(mcp_sub, name="mcp")
    custom_app.add_typer(named_sub)
    custom_app.add_typer(flat_sub)
    custom_app.add_typer(hidden_sub, name="hidden-group", hidden=True)

    discovered = collect_cli_commands(custom_app)
    assert discovered == {
        "close": [],
        "completion": [],
        "fee-audit": [],
        "mcp": ["config", "inspect", "install", "serve"],
        "portfolio": [],
        "quick-check": [],
        "version": [],
        "workspace": ["init-shop"],
    }
    assert "secret-internal" not in discovered
    assert "hidden-group" not in discovered
    assert "debug-hidden" not in discovered["mcp"]


def test_bash_completion_script_syntax_and_runtime_behavior() -> None:
    bash_bin = shutil.which("bash")
    assert bash_bin is not None, "bash must be available in test environment"

    script = generate_completion_script("bash")
    assert "complete -F _omni_one_completions omni-one" in script
    assert COMPLETION_SCHEMA_VERSION in script

    for cmd in CORE_CLI_COMMANDS:
        assert cmd in script
    for sub in ("serve", "install", "uninstall", "inspect"):
        assert sub in script
    for flag in REQUIRED_COMMON_FLAGS:
        assert flag in script

    # Syntax validation via `bash -n`
    syntax_check = subprocess.run(
        [bash_bin, "-n"],
        input=script,
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax_check.returncode == 0, f"bash -n failed: {syntax_check.stderr}"

    # Also validate syntax when `completion` command + future commands exist
    v25_cmds = {
        "close": [],
        "fee-audit": [],
        "portfolio": [],
        "completion": [],
        "version": [],
        "mcp": ["config", "inspect", "install", "serve"],
    }
    v25_script = generate_completion_script("bash", commands=v25_cmds)
    v25_syntax = subprocess.run(
        [bash_bin, "-n"],
        input=v25_script,
        capture_output=True,
        text=True,
        check=False,
    )
    assert v25_syntax.returncode == 0, f"bash -n failed on v25 script: {v25_syntax.stderr}"

    # Runtime verification of bash completion function via COMP_WORDS / COMPREPLY
    harness = (
        f"{v25_script}\n"
        'COMP_WORDS=(omni-one "po"); COMP_CWORD=1; _omni_one_completions; printf "TOP:%s\\n" "${COMPREPLY[*]}"\n'
        'COMP_WORDS=(omni-one mcp ""); COMP_CWORD=2; _omni_one_completions; printf "MCP:%s\\n" "${COMPREPLY[*]}"\n'
        'COMP_WORDS=(omni-one completion ""); COMP_CWORD=2; _omni_one_completions; printf "SH:%s\\n" "${COMPREPLY[*]}"\n'
        'COMP_WORDS=(omni-one close "--"); COMP_CWORD=2; _omni_one_completions; printf "FLG:%s\\n" "${COMPREPLY[*]}"\n'
        'COMP_WORDS=(omni-one notify --channel ""); COMP_CWORD=3; _omni_one_completions; printf "CH:%s\\n" "${COMPREPLY[*]}"\n'
    )
    run_proc = subprocess.run(
        [bash_bin, "-c", harness],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run_proc.returncode == 0, run_proc.stderr
    out_lines = dict(line.split(":", 1) for line in run_proc.stdout.strip().splitlines())
    assert out_lines["TOP"] == "portfolio"
    assert set(out_lines["MCP"].split()) == {"config", "inspect", "install", "serve"}
    assert set(out_lines["SH"].split()) == {"bash", "zsh", "fish"}
    for flag in REQUIRED_COMMON_FLAGS:
        assert flag in out_lines["FLG"].split()
    assert set(out_lines["CH"].split()) == {"slack", "discord", "teams", "email"}


def test_zsh_completion_script_structure_and_contents() -> None:
    script = generate_completion_script("zsh")
    assert script.splitlines()[0] == "#compdef omni-one"
    assert "_omni_one_completions()" in script
    assert "compdef _omni_one_completions omni-one" in script
    assert COMPLETION_SCHEMA_VERSION in script

    for cmd in CORE_CLI_COMMANDS:
        assert f"'{cmd}:" in script
    for sub in ("serve", "install", "uninstall", "inspect"):
        assert f"'{sub}:" in script
    for flag in REQUIRED_COMMON_FLAGS:
        assert f"'{flag}[" in script

    # Verify custom commands including `completion` render clean shell choices
    v25_script = generate_completion_script(
        "zsh",
        commands={"completion": [], "fee-audit": [], "mcp": ["config", "serve"]},
    )
    assert "'fee-audit:" in v25_script
    assert "'config:" in v25_script
    assert "'bash:" in v25_script
    assert "'zsh:" in v25_script
    assert "'fish:" in v25_script


def test_fish_completion_script_structure_and_contents() -> None:
    script = generate_completion_script("fish")
    assert "complete -c omni-one -f" in script
    assert COMPLETION_SCHEMA_VERSION in script

    for cmd in CORE_CLI_COMMANDS:
        assert f"complete -c omni-one -n '__fish_use_subcommand' -a '{cmd}'" in script
    for sub in ("serve", "install", "uninstall", "inspect"):
        assert f"-a '{sub}'" in script
    for flag in REQUIRED_COMMON_FLAGS:
        long_opt = flag.lstrip("-")
        assert f"-l {long_opt}" in script


def test_custom_prog_name_and_case_insensitive_shell() -> None:
    bash_upper = generate_completion_script("BASH", prog_name="omni-cli")
    bash_lower = generate_completion_script("  bash ", prog_name="omni-cli")
    assert bash_upper == bash_lower
    assert "complete -F _omni_cli_completions omni-cli" in bash_upper

    zsh_script = generate_completion_script("Zsh", prog_name="omni-cli")
    assert zsh_script.splitlines()[0] == "#compdef omni-cli"
    assert "compdef _omni_cli_completions omni-cli" in zsh_script

    fish_script = generate_completion_script("FISH", prog_name="omni-cli")
    assert "complete -c omni-cli -f" in fish_script

    # Custom prog_name script must still pass `bash -n`
    bash_bin = shutil.which("bash")
    assert bash_bin is not None
    proc = subprocess.run([bash_bin, "-n"], input=bash_upper, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr


def test_determinism_and_purity_no_mutation() -> None:
    raw_commands = {
        "zeta": [],
        "alpha": [],
        "mcp": ["serve", "config", "serve", "install"],
    }
    snapshot = copy.deepcopy(raw_commands)

    for sh in SUPPORTED_SHELLS:
        first = generate_completion_script(sh, commands=raw_commands)
        second = generate_completion_script(sh, commands=raw_commands)
        assert first == second
        assert first.endswith("\n")
        assert raw_commands == snapshot


@pytest.mark.parametrize("bad_shell", ["powershell", "pwsh", "cmd", "tcsh", "", "   "])
def test_unknown_shell_raises_value_error_listing_supported_shells(bad_shell: str) -> None:
    with pytest.raises(ValueError) as exc_info:
        generate_completion_script(bad_shell)
    msg = str(exc_info.value)
    for sh in SUPPORTED_SHELLS:
        assert sh in msg

    with pytest.raises(ValueError) as hint_exc:
        install_hint(bad_shell)
    hint_msg = str(hint_exc.value)
    for sh in SUPPORTED_SHELLS:
        assert sh in hint_msg


@pytest.mark.parametrize("bad_prog", ["", "   ", "omni one", "omni;rm -rf /", "$(whoami)"])
def test_invalid_prog_name_rejected(bad_prog: str) -> None:
    with pytest.raises(ValueError):
        generate_completion_script("bash", prog_name=bad_prog)
    with pytest.raises(ValueError):
        install_hint("bash", prog_name=bad_prog)


def test_invalid_command_token_rejected() -> None:
    with pytest.raises(ValueError):
        generate_completion_script("bash", commands={"bad cmd;": []})
    with pytest.raises(ValueError):
        generate_completion_script("bash", commands={"mcp": ["ok", "bad'sub"]})


def test_install_hints_are_concise_one_liners() -> None:
    bash_hint = install_hint("bash")
    zsh_hint = install_hint("zsh")
    fish_hint = install_hint("fish")

    for hint, sh in ((bash_hint, "bash"), (zsh_hint, "zsh"), (fish_hint, "fish")):
        assert "\n" not in hint
        assert f"omni-one completion {sh}" in hint

    assert "~/.bashrc" in bash_hint
    assert "~/.zshrc" in zsh_hint
    assert "~/.config/fish/completions/omni-one.fish" in fish_hint

    custom_fish = install_hint("fish", prog_name="omni-dev")
    assert "omni-dev completion fish" in custom_fish
    assert "omni-dev.fish" in custom_fish
