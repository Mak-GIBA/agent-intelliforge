"""One invocation prepares runtimes and calls the official host registration CLIs."""
from __future__ import annotations

import argparse
import contextlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

from .catalog import ForgeError, MARKETPLACE, selection, distribution_root
from . import bootstrap_runtime, plugins, runtime, user_path
from .native_setup import setup_plan
from .ownership import atomic_write, check_path, verify
from .portable import native_command

REPOSITORY = 'https://github.com/Mak-GIBA/agent-intelliforge.git'
REMOTE_MCP = {'figma':('figma','https://mcp.figma.com/mcp'),
              'whimsical':('whimsical-remote','https://mcp.whimsical.com/mcp')}
FAILURES = (RuntimeError,OSError,ValueError,subprocess.SubprocessError)


def selected_plan(root, catalog, args, state):
    if args.all == bool(args.only): raise ForgeError('Choose exactly one of --all or --only')
    if (args.plugin or args.skills_dir or args.upstream_only or args.mode or args.migrate_legacy or args.visual_tools):
        raise ForgeError('--host-managed cannot be combined with the older installation/migration flags')
    kits = [kit for kit in catalog.values() if kit['plugin']['enabled']] if args.all else selection(args.only,catalog)
    plan = setup_plan(kits,args.agent,state)
    optional = list(dict.fromkeys(part for value in args.with_mcp for part in value.split(',')))
    if any(name not in ('office','figma','whimsical') for name in optional):
        raise ForgeError('--with-mcp supports office,figma,whimsical')
    if 'office' in optional and 'office' not in [kit['id'] for kit in kits]:
        raise ForgeError('Office MCP requires --only office or --all')
    if (args.memory_project is not None or args.memory_dir is not None) and 'workgraph' not in [kit['id'] for kit in kits]:
        raise ForgeError('Memory options require Workgraph selection')
    if args.memory_project is not None and (not args.memory_project.strip() or args.memory_project.startswith('-')):
        raise ForgeError('Invalid memory project name')
    plan.update(optional_mcp=optional, registration='official host CLI; Git marketplace',
                bootstrap='Git required; missing Node/host CLIs prepared in the user directory',
                memory={'project':args.memory_project or 'existing selection, otherwise agent-memory',
                        'directory':str(args.memory_dir.expanduser().absolute() if args.memory_dir else state/'memory/agent-memory')},
                unresolved='Login/OAuth and actual model tool use are separate from installation.')
    for row in plan['operations']:
        row['settings'] = ['owned runtime and user PATH', 'official host Plugin registration']
    return kits, plan


def distribution_ref(root, explicit=None):
    if explicit:
        if not re.fullmatch('[a-fA-F0-9]{40}',explicit): raise ForgeError('--marketplace-ref must be a full Git commit SHA')
        return explicit.lower()
    if (root/'.git').exists():
        revision = runtime.checked(['git','-C',str(root),'rev-parse','HEAD']).strip()
    else:
        try:
            direct = json.loads(importlib.metadata.distribution('agent-intelliforge').read_text('direct_url.json') or '{}')
            revision = direct.get('vcs_info',{}).get('commit_id','')
        except importlib.metadata.PackageNotFoundError: revision = ''
    if not re.fullmatch('[a-f0-9]{40}',revision):
        raise ForgeError('Install the CLI from a Git commit, or provide its build commit with --marketplace-ref')
    return revision


def runtime_preflight(kits, plan, state):
    definitions = {kit['id']:kit for kit in kits}
    for row in plan['operations']:
        home = state/row['agent']/row['kit']; check_path(home)
        if (home/'bundle').exists(): verify(home/'bundle',runtime.owner(row['kit'],row['agent']))
        current = runtime.settings(home)
        if current and current.get('registration') != 'host':
            raise ForgeError('Existing installation preserved; explicit migration is required')
        plugins.conflict_skills(definitions[row['kit']],row['agent'])


def canonical_source(value):
    if not isinstance(value,str): return None
    value = value.split('#',1)[0]
    if value.startswith('git@github.com:'): value = 'https://github.com/' + value.split(':',1)[1]
    if value.count('/')==1 and '://' not in value: value = 'https://github.com/' + value
    url = urlsplit(value)
    if url.scheme not in ('https','http') or not url.netloc or url.username or url.password: return None
    return (url.scheme.lower(),url.netloc.lower(),url.path.rstrip('/').removesuffix('.git').casefold())


def host_preflight(agent, kits, reference=None):
    value = json.loads(plugins.checked([agent,'plugin','marketplace','list','--json']))
    rows = value.get('marketplaces',value) if isinstance(value,dict) else value
    if isinstance(rows,dict): rows = [dict(item,name=name) for name,item in rows.items()]
    if not isinstance(rows,list): raise ForgeError('Unsupported Marketplace list protocol')
    found = False
    for row in rows:
        if row.get('name') != MARKETPLACE: continue
        source = row.get('marketplaceSource',row.get('source'))
        if isinstance(source,dict): source = source.get('source') or source.get('url') or source.get('repo')
        elif source in ('git','github'): source = row.get('url') or row.get('repo')
        if canonical_source(source) != canonical_source(REPOSITORY):
            raise ForgeError('Existing Marketplace uses another source; preserving ' + MARKETPLACE)
        if reference:
            location = row.get('root') or row.get('installLocation')
            if not location: raise ForgeError('Cannot verify existing Marketplace revision; configuration preserved')
            actual = plugins.checked(['git','-C',location,'rev-parse','HEAD']).strip()
            if actual != reference:
                raise ForgeError('Existing Marketplace uses a different commit; preserved. Update its Git reference with the official host commands first; see docs/native-install.md')
        if found: raise ForgeError('Ambiguous Marketplace registration')
        found = True
    installed = plugins.installed(agent)
    if not found and any(kit['id']+'@'+MARKETPLACE in installed for kit in kits):
        raise ForgeError('Unresolved existing Plugin registration preserved')
    return {'marketplace_present':found,'installed':installed}


def prepare_host_directories(agents):
    directories = []
    for agent in agents:
        path = Path(os.environ.get('CODEX_HOME',Path.home()/'.codex')) if agent=='codex' else Path(os.environ.get('CLAUDE_CONFIG_DIR',Path.home()/'.claude'))
        check_path(path); directories.append(path)
    for path in directories: path.mkdir(parents=True,exist_ok=True)


def mcp_configuration(agent):
    if agent == 'codex':
        value = json.loads(plugins.checked(['codex','mcp','list','--json']))
        if not isinstance(value,list): raise ForgeError('Unsupported Codex MCP list protocol')
        return {row['name']:row for row in value}
    # Claude `mcp get/list` performs remote health checks and has no JSON flag.
    # Read its user scope for comparison only; all writes still use `mcp add`.
    path = Path(os.environ['CLAUDE_CONFIG_DIR'])/'.claude.json' if os.environ.get('CLAUDE_CONFIG_DIR') else Path.home()/'.claude.json'
    check_path(path)
    value = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    servers = value.get('mcpServers',{})
    if not isinstance(servers,dict): raise ForgeError('Invalid existing user MCP configuration preserved')
    return servers


def mcp_specs(agent, selected, state, launcher):
    result = {}
    for provider in selected:
        if provider == 'office':
            result['office-workbench'] = {'type':'stdio','command':launcher,
                'args':['mcp','office','--agent',agent,'--state-dir',str(state)]}
        else:
            name,url = REMOTE_MCP[provider]; result[name] = {'type':'http','url':url}
    return result


def same_mcp(current, expected):
    if not isinstance(current,dict) or current.get('enabled') is False: return False
    transport = current.get('transport',current)
    if expected['type'] == 'http':
        return transport.get('type') in ('http','streamable_http') and transport.get('url') == expected['url']
    return (transport.get('type','stdio') == 'stdio' and transport.get('command') == expected['command']
            and transport.get('args',[]) == expected['args'])


def check_mcp(agent, specs):
    current = mcp_configuration(agent) if specs else {}
    for name,spec in specs.items():
        if name in current and not same_mcp(current[name],spec):
            raise ForgeError('Existing or disabled MCP configuration preserved: ' + name)
    return current


def register_mcp(agent, name, spec):
    if agent == 'codex' and spec['type'] == 'http':
        # `codex mcp add --url` starts an immediate OAuth login on supported hosts.
        # The official app-server config API registers only the selected key.
        source = distribution_root()/'tools/intelliforge/resources/runtime/ux-stack/ux-visual-design/scripts/design_mcp.py'
        module = runtime.load(source,'_host_mcp_registration')
        with module.AppServer(timeout=30) as client:
            service = module.DesignMCP(client); servers,version = service.configuration()
            if name in servers:
                if servers[name].get('url') == spec['url'] and servers[name].get('enabled',True): return
                raise ForgeError('Concurrent MCP configuration preserved: '+name)
            client.rpc('config/value/write',{'keyPath':'mcp_servers.'+name,'value':{'url':spec['url']},
                'mergeStrategy':'replace','expectedVersion':version,'filePath':str(client.config_file)})
            after,_ = service.configuration()
            if after.get(name,{}).get('url') != spec['url']: raise ForgeError('MCP registration was not confirmed: '+name)
        return
    command = [agent,'mcp','add']
    if agent == 'claude': command += ['--transport',spec['type'],'--scope','user']
    command += [name]
    if spec['type'] == 'http': command += [spec['url']] if agent == 'claude' else ['--url',spec['url']]
    else: command += ['--',spec['command'],*spec['args']]
    plugins.checked(command)


def prepare_runtime(root, kit, row, args, state):
    values = vars(args).copy(); values.update(action='setup', skills_dir=None)
    local = argparse.Namespace(**values)
    with contextlib.redirect_stdout(io.StringIO()):
        code = runtime.portable_action(root,[kit],{'operations':[row]},local,state)
    if code: raise ForgeError('Runtime preparation failed: ' + kit['id'])


def memory_project(agent, state, args):
    home = state/agent/'workgraph'; config = runtime.settings(home)
    policy = Path(config['policy'])/'config.json'; check_path(policy)
    value = json.loads(policy.read_text(encoding='utf-8'))
    helper = runtime.load(home/'bundle/workgraph_recall.py','_host_memory_settings')
    host = Path(os.environ.get('CODEX_HOME',Path.home()/'.codex')) if agent=='codex' else Path(os.environ.get('CLAUDE_CONFIG_DIR',Path.home()/'.claude'))
    service = helper.Recall(host); service.root = policy.parent
    selected = service.memory_settings().get('primaryProject')
    project = args.memory_project or selected or 'agent-memory'
    root = args.memory_dir.expanduser().absolute() if args.memory_dir else state/'memory/agent-memory'
    check_path(root)
    # Local registration never changes the default project or enables sharing/cloud.
    projects = json.loads(runtime.checked([*config['core_cli'],'project','list','--local','--json'],timeout=60))
    rows = projects.get('projects',projects) if isinstance(projects,dict) else projects
    if isinstance(rows,list): rows = {row.get('name'):row for row in rows}
    if not isinstance(rows,dict): raise ForgeError('Unsupported Basic Memory project list protocol')
    if project in rows:
        existing = rows[project]; existing = (existing.get('local_path') or existing.get('path')) if isinstance(existing,dict) else existing
        if args.memory_dir and (not existing or Path(existing).expanduser().absolute() != root):
            raise ForgeError('Existing memory project points elsewhere; configuration preserved')
    else:
        if (args.memory_project or selected) and not args.memory_dir:
            raise ForgeError('New explicit memory project needs --memory-dir; existing projects are preserved')
        runtime.checked([*config['core_cli'],'project','add',project,str(root),'--local'],timeout=120)
    value.setdefault('basicMemory',{})['primaryProject'] = project
    atomic_write(policy,(json.dumps(value,ensure_ascii=False)+'\n').encode())
    return project


def check_os_runtime(kit, agent, state):
    if kit['id'] == 'ux-stack':
        config = runtime.settings(state/agent/'ux-stack')
        directory = Path(config['browser'])
        source = ('const {chromium}=require("playwright"); '
                  '(async()=>{const browser=await chromium.launch({headless:true}); '
                  'console.log(browser.version()); await browser.close()})()'
                  '.catch(error=>{console.error(error.message);process.exitCode=1})')
        env = {**os.environ,'PLAYWRIGHT_BROWSERS_PATH':str(directory/'browsers')}
        try: runtime.checked(['node','-e',source],cwd=directory,env=env,timeout=30)
        except (ForgeError,OSError,subprocess.SubprocessError) as error:
            raise ForgeError('Chromium could not start: '+str(error)+' Check required OS libraries and retry; no OS packages were installed.') from error


def install(root, catalog, args, state):
    kits, plan = selected_plan(root,catalog,args,state)
    if not args.apply:
        if args.json: print(json.dumps(plan,ensure_ascii=False,indent=2))
        else:
            from .cli import show_plan
            show_plan(plan,False)
            print('Optional MCP: ' + (','.join(plan['optional_mcp']) or 'none'))
            print('Memory: ' + json.dumps(plan['memory'],ensure_ascii=False))
        return 0
    bootstrap_runtime.require_git()
    bootstrap_runtime.supported_platform()
    if not args.no_modify_path: user_path.preflight(state/'bootstrap/bin')
    runtime_preflight(kits,plan,state)
    reference = distribution_ref(root,args.marketplace_ref)
    agents = ['codex','claude'] if args.agent=='both' else [args.agent]
    rows = [dict(kit=row['kit'],agent=row['agent'],runtime='not_attempted',registration='not_attempted') for row in plan['operations']]
    report = {'results':rows,'optional_mcp':[],'authentication':'not_tested','model_tool_use':'not_tested','source_ref':reference}
    previous_path = os.environ.get('PATH',''); previous_state = os.environ.get('INTELLIFORGE_STATE_DIR')
    previous_utf8 = os.environ.get('PYTHONUTF8')
    previous_agent = os.environ.pop('INTELLIFORGE_AGENT',None)
    try:
        # Prepared Python CLIs must emit the UTF-8 decoded by the orchestrator,
        # including when launched from a Windows legacy code-page terminal.
        os.environ['PYTHONUTF8'] = '1'
        print('Preparing user-local runtimes and host CLIs...',file=sys.stderr,flush=True)
        bin_directory = bootstrap_runtime.prepare(root,state,agents)
        os.environ['PATH'] = str(bin_directory) + os.pathsep + previous_path
        os.environ['INTELLIFORGE_STATE_DIR'] = str(state)
        prepare_host_directories(agents)
        hosts = {agent:host_preflight(agent,kits,reference) for agent in agents}
        launcher = shutil.which('intelliforge')
        if not launcher: raise ForgeError('Prepared intelliforge launcher is unavailable')
        specs = {agent:mcp_specs(agent,plan['optional_mcp'],state,launcher) for agent in agents}
        existing_mcp = {agent:check_mcp(agent,specs[agent]) for agent in agents}
        report.update(user_path.expose(bin_directory,persist=not args.no_modify_path))
        definitions = {kit['id']:kit for kit in kits}
        for row,operation in zip(rows,plan['operations']):
            try:
                print('Preparing '+row['kit']+' for '+row['agent']+'...',file=sys.stderr,flush=True)
                prepare_runtime(root,definitions[row['kit']],operation,args,state)
                if row['kit']=='workgraph': row['memory_project'] = memory_project(row['agent'],state,args)
                check_os_runtime(definitions[row['kit']],row['agent'],state)
                row['runtime'] = 'prepared'
            except FAILURES:
                row['runtime'] = 'failed'; raise
        for agent in agents:
            print('Registering Plugins for '+agent+'...',file=sys.stderr,flush=True)
            if not hosts[agent]['marketplace_present']:
                source = REPOSITORY if agent=='codex' else REPOSITORY+'#'+reference
                command = [agent,'plugin','marketplace','add',source]
                if agent=='codex': command += ['--ref',reference]
                plugins.checked(command)
            for row in [item for item in rows if item['agent']==agent]:
                identity = row['kit']+'@'+MARKETPLACE
                try:
                    if identity not in hosts[agent]['installed']:
                        command = [agent,'plugin','add' if agent=='codex' else 'install',identity]
                        if agent=='claude': command += ['--scope','user']
                        plugins.checked(command)
                    if identity not in plugins.installed(agent): raise ForgeError('Host did not report Plugin registration: '+identity)
                    row['registration'] = 'registered'
                except FAILURES:
                    row['registration'] = 'failed'; raise
            for name,spec in specs[agent].items():
                print('Registering MCP '+name+' for '+agent+' (authentication is separate)...',file=sys.stderr,flush=True)
                if name not in existing_mcp[agent]: register_mcp(agent,name,spec)
                if not same_mcp(mcp_configuration(agent).get(name),spec): raise ForgeError('MCP registration was not confirmed: '+name)
                report['optional_mcp'].append({'agent':agent,'name':name,'registration':'registered','authentication':'not_tested'})
        for row in rows:
            row['diagnosis'] = runtime.diagnose(definitions[row['kit']],row['agent'],state)
            if row['diagnosis']['exit_code']: raise ForgeError('Installation diagnosis is incomplete; see results')
        report['installation_complete'] = True
    except FAILURES as error:
        report.update(installation_complete=False,error=str(error))
    finally:
        os.environ['PATH'] = previous_path
        if previous_state is None: os.environ.pop('INTELLIFORGE_STATE_DIR',None)
        else: os.environ['INTELLIFORGE_STATE_DIR'] = previous_state
        if previous_agent is not None: os.environ['INTELLIFORGE_AGENT'] = previous_agent
        else: os.environ.pop('INTELLIFORGE_AGENT',None)
        if previous_utf8 is None: os.environ.pop('PYTHONUTF8',None)
        else: os.environ['PYTHONUTF8'] = previous_utf8
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return int(not report['installation_complete'])
