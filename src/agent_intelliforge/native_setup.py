"""Prepare owned runtimes; official host managers retain plugin and MCP ownership."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from .catalog import ForgeError
from .ownership import check_path, verify
from .portable import native_command

MEMORY_VERSION = '0.24.1'


def setup_plan(kits, agent, state):
    from .cli import inspect_plan
    if any(not kit['plugin']['enabled'] for kit in kits):
        raise ForgeError('setup supports the seven Plugin kits; Herdr uses its existing native route')
    plan = inspect_plan(kits, agent, True, state)
    for row in plan['operations']:
        if row['method'] != 'plugin' or row.get('migration'):
            raise ForgeError('Existing native installation requires a separate explicit migration')
        row['destinations'] = [str(state / row['agent'] / row['kit'])]
        row['settings'] = ['owned runtime and dependencies only; host Plugin/MCP registration is unchanged']
    plan['unresolved'] = 'Prepare runtimes first, then add Plugins/MCP through the official host commands.'
    return plan


def memory_version(command):
    if (not isinstance(command, list) or not command or
            any(not isinstance(arg, str) or not arg for arg in command) or not Path(command[0]).is_absolute()):
        raise ForgeError('Basic Memory needs an absolute, prepared CLI; run intelliforge setup --only workgraph --apply')
    try:
        result = subprocess.run(native_command([*command, '--version']), capture_output=True,
                                text=True, encoding='utf-8', timeout=10)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ForgeError('Prepared Basic Memory CLI is unavailable; repair its runtime with setup') from error
    match = re.search(r'Basic Memory version:\s*(\d+\.\d+\.\d+)', result.stdout)
    if result.returncode or not match or match[1] != MEMORY_VERSION:
        raise ForgeError(f'Workgraph supports Basic Memory {MEMORY_VERSION}; existing CLI/data were preserved')
    return command


def prepare_memory(home, config):
    """Reuse a verified binding; provision a pinned, private Core if none exists."""
    from .runtime import checked, dependency_directory, python_in, workgraph_cli
    policy = home / 'policy/config.json'
    check_path(policy)
    existing = json.loads(policy.read_text(encoding='utf-8')) if policy.exists() else {}
    command = existing.get('recallCli') or config.get('core_cli')
    if not command:
        command = workgraph_cli().get('recallCli')
    if not command:
        uv = shutil.which('uv')
        if not uv: raise ForgeError('Install uv before preparing the Workgraph runtime')
        directory = dependency_directory(home, 'basic-memory') / 'venv'
        checked([uv, 'venv', '--python', '3.12', str(directory)], timeout=300)
        checked([uv, 'pip', 'install', '--python', str(python_in(directory)), '--prerelease', 'allow',
                 'basic-memory==' + MEMORY_VERSION], timeout=600)
        executable = directory / ('Scripts/basic-memory.exe' if sys.platform == 'win32' else 'bin/basic-memory')
        command = [str(executable)]
    config['core_cli'] = memory_version(command)


def mcp_run(server, agent, state):
    from .runtime import environment, kit_run, owner, settings
    if server == 'office':
        try: return kit_run('office', agent, ['mcp'], state)
        except ForgeError as error:
            raise ForgeError('Office runtime unavailable; run intelliforge setup --agent ' + agent + ' --only office --apply. ' + str(error)) from error
    home = state / agent / 'workgraph'
    if not (home / 'settings.json').is_file():
        raise ForgeError('Run intelliforge setup --agent ' + agent + ' --only workgraph --apply first')
    verify(home / 'bundle', owner('workgraph', agent))
    config = settings(home)
    if not config.get('policy'): raise ForgeError('Workgraph runtime is incomplete; run setup --only workgraph --apply')
    policy = Path(config['policy']) / 'config.json'; check_path(policy)
    command = memory_version(json.loads(policy.read_text(encoding='utf-8')).get('recallCli'))
    return subprocess.call(native_command([*command, 'mcp']), env=environment(home, agent, state))
