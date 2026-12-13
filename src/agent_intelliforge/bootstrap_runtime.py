"""Prepare missing Node/host CLIs in owned, user-local directories."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys

from .catalog import ForgeError, safe_relative
from .ownership import atomic_write, check_path
from .portable import native_command
from . import user_path

HOST_PACKAGES = {'codex':'@openai/codex@0.173.0', 'claude':'@anthropic-ai/claude-code@2.1.335'}
LAUNCHERS = '.intelliforge-launchers.json'
OWNER = 'agent-intelliforge/native-bootstrap'
COMMANDS = ('intelliforge','uv','node','npm','codex','claude')


def supported_platform():
    machine = platform.machine().lower(); system = platform.system()
    architecture = 'x64' if machine in ('amd64','x86_64') else 'arm64' if machine in ('arm64','aarch64') else None
    if system == 'Windows' and architecture == 'x64':
        if sys.getwindowsversion().build >= 22000: return 'win32-x64'
    elif system == 'Darwin' and architecture:
        if int(platform.mac_ver()[0].split('.')[0]) >= 13: return 'darwin-' + architecture
    elif system == 'Linux' and architecture == 'x64':
        release = platform.freedesktop_os_release()
        version = tuple(int(part) for part in release.get('VERSION_ID','0').split('.') if part.isdigit())
        if ((release.get('ID') == 'ubuntu' and version >= (22,4)) or
                (release.get('ID') == 'debian' and version >= (12,))): return 'linux-x64'
    raise ForgeError('Automatic installation supports Windows 11 x64, macOS 13+ x64/ARM64, Ubuntu 22.04+/Debian 12+ x64')


def require_git():
    git = shutil.which('git')
    if not git:
        raise ForgeError('Git is required. Install it first: https://git-scm.com/install/ (no changes made)')
    if sys.platform == 'darwin' and Path(git).resolve() == Path('/usr/bin/git'):
        probe = subprocess.run(['xcode-select','-p'], capture_output=True, timeout=10)
        if probe.returncode:
            raise ForgeError('Git needs Command Line Tools: https://git-scm.com/install/mac (no changes made)')
    result = subprocess.run([git, '--version'], capture_output=True, text=True, timeout=10)
    if result.returncode or not re.search(r'git version (\d+)\.(\d+)', result.stdout):
        raise ForgeError('Git is unavailable: https://git-scm.com/install/')
    return git


def owned_directory(path):
    path = Path(path); check_path(path); marker = path/'.native-bootstrap-owner'
    if marker.exists():
        check_path(marker)
        if marker.read_text(encoding='utf-8').strip() != OWNER: raise ForgeError('Foreign bootstrap directory preserved: ' + str(path))
    elif path.exists() and any(path.iterdir()):
        raise ForgeError('Unmanaged bootstrap directory preserved: ' + str(path))
    else:
        path.mkdir(parents=True, exist_ok=True); atomic_write(marker, (OWNER+'\n').encode())
    return path


def read_launchers(directory):
    path = Path(directory)/LAUNCHERS; check_path(path)
    value = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'owner':OWNER,'commands':{},'files':{}}
    if value.get('owner') != OWNER: raise ForgeError('Foreign launcher registry preserved')
    for name, expected in value['files'].items():
        if Path(name).name != name: raise ForgeError('Invalid launcher name')
        target = path.parent/name; check_path(target)
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise ForgeError('Edited launcher preserved: ' + name)
    return value


def write_launchers(directory, commands):
    directory = Path(directory); check_path(directory)
    previous = read_launchers(directory)
    planned = {}
    for name, command in commands.items():
        if name not in COMMANDS or not Path(command[0]).is_absolute():
            raise ForgeError('Invalid native launcher binding')
        filename = name + ('.cmd' if os.name == 'nt' else '')
        target = directory/filename; check_path(target)
        if target.exists() and filename not in previous['files']:
            # uv owns its own entrypoint; do not replace it with our launcher.
            if name == 'intelliforge' and str(target) == shutil.which(name): continue
            raise ForgeError('Unmanaged launcher preserved: ' + str(target))
        if os.name == 'nt':
            body = ('@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
                    + 'set "PATH=' + str(directory).replace('%','%%') + ';%PATH%"\r\n'
                    + 'set "INTELLIFORGE_STATE_DIR=' + str(directory.parent.parent).replace('%','%%') + '"\r\n'
                    + subprocess.list2cmdline(command).replace('%','%%') + ' %*\r\n')
        else:
            body = ('#!/bin/sh\nexport PATH=' + shlex.quote(str(directory)) + ':"$PATH"\n'
                    + 'export INTELLIFORGE_STATE_DIR=' + shlex.quote(str(directory.parent.parent)) + '\n'
                    + 'exec ' + shlex.join(command) + ' "$@"\n')
        planned[filename] = body.encode('utf-8')
    directory.mkdir(parents=True, exist_ok=True)
    for filename, body in planned.items():
        atomic_write(directory/filename, body); (directory/filename).chmod(0o755)
        previous['files'][filename] = hashlib.sha256(body).hexdigest()
    previous['commands'].update(commands)
    atomic_write(directory/LAUNCHERS, (json.dumps(previous,ensure_ascii=False,indent=2)+'\n').encode())


def managed_command(path):
    """Resolve our Windows launchers without cmd.exe or argument re-parsing."""
    path = Path(path)
    name = path.stem.casefold()
    if name not in COMMANDS or not (path.parent/LAUNCHERS).is_file(): return None
    value = read_launchers(path.parent)
    if path.name.casefold() not in {key.casefold() for key in value['files']}: return None
    command = value['commands'].get(name)
    if not isinstance(command, list) or not command or not Path(command[0]).is_absolute():
        raise ForgeError('Invalid prepared launcher command')
    return command


def node_is_supported(command):
    try:
        result = subprocess.run(native_command([command,'--version']),capture_output=True,text=True,timeout=10)
        return result.returncode == 0 and result.stdout.strip().startswith('v24.')
    except (OSError,subprocess.SubprocessError): return False


def host_command(prefix, agent, node):
    packages = prefix/('node_modules' if os.name=='nt' else 'lib/node_modules')
    package = packages/HOST_PACKAGES[agent].rsplit('@',1)[0]
    manifest = json.loads((package/'package.json').read_text(encoding='utf-8'))
    entry = manifest.get('bin'); entry = entry.get(agent) if isinstance(entry,dict) else entry
    if not isinstance(entry,str): raise ForgeError('Official host package has no CLI entrypoint: '+agent)
    executable = package/safe_relative(entry)
    if not executable.is_file() or not executable.resolve().is_relative_to(prefix.resolve()):
        raise ForgeError('Official host package entrypoint is unavailable: '+agent)
    # Current Claude npm uses bin/claude.exe on POSIX as well as Windows.
    return [node,str(executable)] if executable.suffix in ('.js','.cjs','.mjs') else [str(executable)]


def prepare(root, state, agents):
    from .runtime import load, checked, dependency_directory
    platform_key = supported_platform()
    directory = owned_directory(state/'bootstrap/runtime')
    settings = directory/'settings.json'; check_path(settings)
    saved = json.loads(settings.read_text(encoding='utf-8')) if settings.exists() else {}
    bin_directory = state/'bootstrap/bin'
    read_launchers(bin_directory)
    helper = load(root/'tools/intelliforge/resources/runtime/kotonoha/assets/kotonoha/scripts/writing_runtime.py', '_native_node_runtime')
    versions = json.loads((Path(helper.__file__).parent/'runtime-versions.json').read_text(encoding='utf-8'))
    uv = saved.get('uv') or shutil.which('uv')
    uv_archive = directory/('uv-'+versions['uv'])
    if not uv:
        if uv_archive.exists(): helper.verify(uv_archive)
        else: helper.fetch(versions['platforms'][platform_key]['uv'], uv_archive)
        uv = str(next(path for path in uv_archive.rglob('uv.exe' if os.name=='nt' else 'uv') if path.is_file()))
    elif saved.get('uv_archive'):
        helper.verify(Path(saved['uv_archive']))
    node = saved.get('node') or shutil.which('node')
    if not node or not node_is_supported(node):
        destination = directory/('node-'+versions['node'])
        if destination.exists(): helper.verify(destination)
        else: helper.fetch(versions['platforms'][platform_key]['node'], destination)
        node = str(next(path for path in destination.rglob('node.exe' if os.name=='nt' else 'node') if path.is_file()))
    elif saved.get('node_archive'):
        helper.verify(Path(saved['node_archive']))
    node = str(Path(node).absolute()); npm = helper.npm_path(node)
    commands = dict(saved.get('commands',{}))
    commands.update(uv=[str(Path(uv).absolute())], node=[node], npm=[node,npm], intelliforge=[sys.executable,'-m','agent_intelliforge.cli'])
    # Add Node before npm lifecycle scripts; these subprocesses may use `env node`.
    write_launchers(bin_directory, commands)
    before_path = os.environ.get('PATH','')
    os.environ['PATH'] = str(bin_directory) + os.pathsep + before_path
    try:
        for agent in agents:
            existing = shutil.which(agent)
            if existing:
                checked([existing,'plugin','--help'],timeout=20)
                continue
            prefix = dependency_directory(directory,'host-'+agent)
            # npm's prefix is private. No npm/user/system configuration is changed.
            checked([node,npm,'install','--global','--prefix',str(prefix),HOST_PACKAGES[agent],
                     '--no-audit','--no-fund','--cache',str(directory/'npm-cache')],timeout=600)
            command = host_command(prefix,agent,node)
            checked([*command,'plugin','--help'],timeout=20)
            commands[agent] = command
            atomic_write(settings,(json.dumps({'node':node,'commands':commands},ensure_ascii=False)+'\n').encode())
            write_launchers(bin_directory, commands)
        archive = directory/('node-'+versions['node'])
        atomic_write(settings,(json.dumps({'uv':uv,'uv_archive':str(uv_archive) if uv_archive.exists() else None,
                                          'node':node,'node_archive':str(archive) if archive.exists() else None,
                                          'commands':commands},ensure_ascii=False)+'\n').encode())
    finally:
        os.environ['PATH'] = before_path
    return bin_directory
