"""On-demand ECC reader over an immutable upstream snapshot; no Codex required."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request

from .catalog import ForgeError
from .ownership import replace_tree, verify


def latest_release():
    request = urllib.request.Request('https://api.github.com/repos/affaan-m/ECC/releases/latest',
        headers={'Accept':'application/vnd.github+json','User-Agent':'agent-intelliforge'})
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if token:
        # This header is only sent to the fixed GitHub API endpoint. urllib must
        # not forward it if the server redirects to another location.
        request.add_unredirected_header('Authorization','Bearer '+token)
    with urllib.request.urlopen(request,timeout=30) as stream:
        return json.load(stream)


def validate_originals(root, required):
    missing = sorted(name for name in required if not (root/'skills'/name/'SKILL.md').is_file())
    if missing:
        raise ForgeError('ECC release is missing required originals: ' + ', '.join(missing))


def prepare(home, agent, required, *, refresh=False):
    """Return (changed, backup) for the enclosing runtime transaction."""
    from .runtime import checked, files, owner
    destination = home / 'upstream'
    if destination.exists():
        verify(destination, owner('ecc-upstream', agent))
        if not refresh:
            validate_originals(destination, required)
            return False, None
    if not shutil.which('git'): raise ForgeError('The ECC source reader requires Git.')
    # Resolve a released version, then clone that tag. No branch-tip guess.
    release = latest_release()
    tag = release.get('tag_name')
    if release.get('draft') or release.get('prerelease') or not isinstance(tag, str) or not tag or tag.startswith('-'):
        raise ForgeError('No supported stable ECC release found')
    metadata = destination / 'INTELLIFORGE_UPSTREAM.json'
    if metadata.is_file() and json.loads(metadata.read_text(encoding='utf-8')).get('tag') == tag:
        validate_originals(destination, required)
        return False, None
    with tempfile.TemporaryDirectory(prefix='intelliforge-ecc-') as temporary:
        source = Path(temporary) / 'source'
        checked(['git', 'clone', '--depth', '1', '--branch', tag, 'https://github.com/affaan-m/ECC.git', str(source)], timeout=180)
        commit = checked(['git', '-C', str(source), 'rev-parse', 'HEAD']).strip()
        validate_originals(source, required)
        data = {name: raw for name, raw in files(source).items() if not name.startswith('.git/')}
        data['INTELLIFORGE_UPSTREAM.json'] = (json.dumps({'repository': 'affaan-m/ECC', 'tag': tag, 'commit': commit}, indent=2) + '\n').encode()
        return True, replace_tree(destination, owner('ecc-upstream', agent), data)


def main(bundle, agent, arguments):
    from .runtime import load, owner
    upstream = bundle.parent / 'upstream'; verify(upstream, owner('ecc-upstream', agent))
    module = load(bundle / 'ecc_on_demand.py', '_intelliforge_ecc_reader')
    parser = argparse.ArgumentParser()
    parser.add_argument('--cwd', type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('search', 'resolve', 'doctor'):
        command = commands.add_parser(action); command.add_argument('--json', action='store_true')
        if action != 'doctor': command.add_argument('query')
        if action in ('search', 'resolve'):
            command.add_argument('--no-refresh', action='store_true', help='Read the fixed portable snapshot; never refresh native state')
        if action == 'search':
            command.add_argument('--limit', type=int, choices=range(1,6), default=5)
            command.add_argument('--language')
    args = parser.parse_args(arguments)
    if args.action == 'resolve' and args.query in module.QA_SOURCES:
        try:
            module.qa_payload(bundle)
        except module.ManagementError as error:
            raise ForgeError(str(error)) from error
        row = module.qa_sources(bundle)[args.query]
        print(json.dumps(row, ensure_ascii=False) if args.json else row['path'])
        return 0
    skills = []
    for path in sorted((upstream / 'skills').glob('*/SKILL.md')):
        text = path.read_text(encoding='utf-8')
        description = next((line.removeprefix('description:').strip() for line in text.splitlines() if line.startswith('description:')), '')
        skills.append({'name': path.parent.name, 'description': description, 'path': str(path), 'skill_dir': str(path.parent), 'plugin_root': str(upstream)})
    required = {name for name in module.ENTRIES.values() if name}
    if required - {item['name'] for item in skills}: raise ForgeError('ECC snapshot is missing required originals')
    if args.action == 'search':
        try: value = {'matches': module.search_catalog(skills, args.query, args.cwd, args.limit, language=args.language)}
        except module.ManagementError as error: raise ForgeError(str(error)) from error
    elif args.action == 'resolve':
        found = [item for item in skills if item['name'] == args.query.removeprefix('ecc:')]
        if len(found) != 1: raise ForgeError('ECC skill is missing or ambiguous: ' + args.query)
        value = found[0]
    else:
        metadata = upstream / 'INTELLIFORGE_UPSTREAM.json'
        try:
            module.qa_payload(bundle)
        except module.ManagementError as error:
            raise ForgeError(str(error)) from error
        value = {'qa_sources': module.qa_sources(bundle), 'qa_tools': module.qa_tools(), 'ready': True, 'source': str(upstream), 'originals': len(skills),
                 'release': json.loads(metadata.read_text(encoding='utf-8')) if metadata.exists() else None,
                 'missing_optional_qa_originals': sorted({'product-lens','production-audit','e2e-testing'}
                                                         - {s['name'] for s in skills}),
                 'mcp': 'explicit host registration; unchanged upstream definitions'}
    if args.action == 'resolve' and not args.json: print(value['path'])
    else: print(json.dumps(value, ensure_ascii=False, indent=2))
    return 0
