"""One invocation prepares runtimes and delegates registration to native hosts."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from agent_intelliforge import cli, host_install, bootstrap_runtime, user_path
from agent_intelliforge.catalog import ForgeError, definitions


class HostInstallCLITests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='host install 日本語 ')
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.state = self.home/'state'
        environment = patch.dict(os.environ, {
            'HOME':str(self.home), 'USERPROFILE':str(self.home),
            'CODEX_HOME':str(self.home/'codex'), 'CLAUDE_CONFIG_DIR':str(self.home/'claude'),
            'INTELLIFORGE_STATE_DIR':str(self.state),
        })
        environment.start(); self.addCleanup(environment.stop)

    def command(self, *arguments):
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            try: code = cli.main(['install', '--host-managed', *arguments])
            except SystemExit as failure: code = failure.code
        return code, output.getvalue(), error.getvalue()

    def test_all_preview_has_fourteen_operations_and_no_side_effects(self):
        with patch.object(subprocess, 'run', side_effect=AssertionError('preview process')):
            code, output, error = self.command('--agent','both','--all','--json')
        self.assertEqual(code, 0, error)
        plan = json.loads(output)
        self.assertEqual(len(plan['operations']),14)
        self.assertNotIn('herdr', {row['kit'] for row in plan['operations']})
        self.assertFalse(self.state.exists())

    def test_preview_contains_only_explicit_optional_mcp(self):
        code, output, error = self.command('--only','office','--with-mcp','office,figma','--json')
        self.assertEqual(code,0,error)
        self.assertEqual(json.loads(output)['optional_mcp'], ['office','figma'])
        self.assertFalse(self.state.exists())

    def test_selection_and_new_route_flags_are_unambiguous(self):
        for flags in ([], ['--all','--only','office'], ['--only','herdr'],
                      ['--all','--plugin'], ['--only','kotonoha','--with-mcp','office'],
                      ['--only','office','--with-mcp','unknown'], ['--only','office','--memory-dir','unused']):
            with self.subTest(flags=flags):
                self.assertNotEqual(self.command(*flags)[0],0)
        self.assertFalse(self.state.exists())

    def test_missing_git_stops_before_downloads_or_settings(self):
        with patch('shutil.which', return_value=None), patch.object(subprocess,'run',side_effect=AssertionError('network/host process')):
            code, _, error = self.command('--only','repository-director','--apply')
        self.assertNotEqual(code,0)
        self.assertIn('Git',error)
        self.assertIn('git-scm.com/install',error)
        self.assertFalse(self.state.exists())

    def fixture_flow(self, **changes):
        defaults = dict(require_git='git', supported_platform='linux-x64',
                        prepare=self.home/'bin')
        defaults.update(changes)
        stack=contextlib.ExitStack()
        for name,value in defaults.items():
            if isinstance(value,Exception): stack.enter_context(patch.object(bootstrap_runtime,name,side_effect=value))
            else: stack.enter_context(patch.object(bootstrap_runtime,name,return_value=value))
        stack.enter_context(patch.object(user_path,'preflight'))
        stack.enter_context(patch.object(user_path,'expose',return_value={'restart_terminal':True}))
        stack.enter_context(patch.object(host_install,'distribution_ref',return_value='a'*40))
        stack.enter_context(patch.object(host_install,'host_preflight',return_value={'marketplace_present':True,'installed':set()}))
        stack.enter_context(patch.object(host_install.shutil,'which',return_value=str(self.home/'bin/intelliforge')))
        return stack

    def test_all_runtime_preparation_precedes_registration_and_reports_auth_separately(self):
        seen=[];present=set()
        def prepare(*arguments):
            self.assertEqual(os.environ.get('PYTHONUTF8'),'1')
            seen.append(('prepare',arguments[1]['id']))
        def register(command, **kwargs):
            seen.append(('register',command[-1]));present.add(command[-1]);return ''
        with self.fixture_flow(), patch.object(host_install,'prepare_runtime',side_effect=prepare), patch.object(host_install.plugins,'checked',side_effect=register), patch.object(host_install.plugins,'installed',side_effect=lambda agent:present), patch.object(host_install.runtime,'diagnose',return_value={'exit_code':0}):
            code,output,error=self.command('--only','repository-director,kotonoha','--apply')
        self.assertEqual(code,0,error+output)
        self.assertEqual([row[0] for row in seen],['prepare','prepare','register','register'])
        report=json.loads(output)
        self.assertTrue(report['installation_complete'])
        self.assertEqual(report['authentication'],'not_tested')
        self.assertEqual(report['model_tool_use'],'not_tested')

    def test_preparation_failure_preserves_progress_and_does_not_register(self):
        with self.fixture_flow(), patch.object(host_install,'prepare_runtime',side_effect=[None,ForgeError('fixture dependency failed')]), patch.object(host_install.plugins,'checked') as register:
            code,output,_=self.command('--only','repository-director,kotonoha','--apply')
        self.assertEqual(code,1)
        report=json.loads(output)
        self.assertEqual([row['runtime'] for row in report['results']],['prepared','failed'])
        self.assertTrue(all(row['registration']=='not_attempted' for row in report['results']))
        register.assert_not_called()

    def test_registration_failure_is_not_success_and_keeps_prepared_runtimes(self):
        with self.fixture_flow(), patch.object(host_install,'prepare_runtime'), patch.object(host_install.plugins,'checked',side_effect=ForgeError('fixture registration failed')):
            code,output,_=self.command('--only','repository-director,kotonoha','--apply')
        report=json.loads(output)
        self.assertEqual(code,1)
        self.assertEqual([row['runtime'] for row in report['results']],['prepared','prepared'])
        self.assertEqual([row['registration'] for row in report['results']],['failed','not_attempted'])

    def test_standalone_conflict_stops_before_preparing_missing_hosts(self):
        skill=self.home/'.agents/skills/repository-director';skill.mkdir(parents=True)
        (skill/'SKILL.md').write_text('user-owned')
        with self.fixture_flow(), patch.object(bootstrap_runtime,'prepare') as prepare:
            code,_,error=self.command('--only','repository-director','--apply')
        self.assertNotEqual(code,0);self.assertIn('Standalone',error)
        prepare.assert_not_called()
        self.assertEqual((skill/'SKILL.md').read_text(),'user-owned')

    def test_missing_node_download_failure_is_reported_without_traceback(self):
        with self.fixture_flow(prepare=RuntimeError('fixture download failed')):
            code,output,error=self.command('--only','repository-director','--apply')
        self.assertEqual(code,1,error)
        self.assertFalse(json.loads(output)['installation_complete'])
        self.assertNotIn('Traceback',error)


class HostRegistrationTests(unittest.TestCase):
    def test_existing_marketplace_must_match_the_requested_distribution_commit(self):
        value={'marketplaces':[{'name':'agent-intelliforge','root':'/fixture',
            'marketplaceSource':{'source':host_install.REPOSITORY}}]}
        for revision in ('a'*40,'b'*40):
            with patch.object(host_install.plugins,'checked',side_effect=[json.dumps(value),revision]),patch.object(host_install.plugins,'installed',return_value=set()):
                if revision=='a'*40:self.assertTrue(host_install.host_preflight('codex',[],revision)['marketplace_present'])
                else:
                    with self.assertRaisesRegex(ForgeError,'different commit'):host_install.host_preflight('codex',[],'a'*40)

    def test_git_marketplace_sources_use_actual_host_protocols(self):
        fixtures={
            'codex':{'marketplaces':[{'name':'agent-intelliforge','marketplaceSource':{'sourceType':'git','source':host_install.REPOSITORY}}]},
            'claude':[{'name':'agent-intelliforge','source':'git','url':host_install.REPOSITORY+'#main'}],
        }
        for agent,value in fixtures.items():
            with self.subTest(agent=agent), patch.object(host_install.plugins,'checked',return_value=json.dumps(value)), patch.object(host_install.plugins,'installed',return_value=set()):
                self.assertTrue(host_install.host_preflight(agent,[])['marketplace_present'])

    def test_local_or_different_marketplace_source_is_preserved(self):
        for source in ('/a/local/marketplace','https://example.invalid/another.git'):
            value={'marketplaces':[{'name':'agent-intelliforge','marketplaceSource':{'source':source}}]}
            with patch.object(host_install.plugins,'checked',return_value=json.dumps(value)):
                with self.assertRaisesRegex(ForgeError,'preserving'):host_install.host_preflight('codex',[])

    def test_mcp_comparison_keeps_custom_or_disabled_entries(self):
        expected={'type':'http','url':'https://mcp.figma.com/mcp'}
        self.assertTrue(host_install.same_mcp({'transport':{'type':'streamable_http','url':expected['url']}},expected))
        self.assertFalse(host_install.same_mcp({'enabled':False,'transport':expected},expected))
        self.assertFalse(host_install.same_mcp({'type':'http','url':'https://other.invalid'},expected))
        with patch.object(host_install,'mcp_configuration',return_value={'figma':{'type':'http','url':'https://other.invalid'}}):
            with self.assertRaisesRegex(ForgeError,'preserved'):host_install.check_mcp('claude',{'figma':expected})

    def test_optional_mcp_add_uses_official_user_scope_and_no_oauth(self):
        spec={'type':'stdio','command':'intelliforge','args':['mcp','office','--agent','claude']}
        with patch.object(host_install.plugins,'checked') as run:
            host_install.register_mcp('claude','office-workbench',spec)
        self.assertEqual(run.call_args.args[0],['claude','mcp','add','--transport','stdio','--scope','user','office-workbench','--','intelliforge',*spec['args']])

    def test_claude_user_mcp_inspection_does_not_connect_to_service(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ,{'CLAUDE_CONFIG_DIR':temporary}), patch.object(subprocess,'run',side_effect=AssertionError('health probe')):
            path=Path(temporary)/'.claude.json';path.write_text('{"mcpServers":{"figma":{"type":"http","url":"https://mcp.figma.com/mcp"}}}')
            self.assertIn('figma',host_install.mcp_configuration('claude'))

    def test_codex_remote_registration_uses_official_api_without_login(self):
        from unittest.mock import MagicMock
        client=MagicMock();client.config_file=Path('/fixture/config.toml')
        factory=MagicMock();factory.return_value.__enter__.return_value=client
        service=MagicMock();service.configuration.side_effect=[({},'before'),({'figma':{'url':'https://mcp.figma.com/mcp'}},'after')]
        module=SimpleNamespace(AppServer=factory,DesignMCP=lambda connection:service)
        with patch.object(host_install.runtime,'load',return_value=module),patch.object(host_install.plugins,'checked',side_effect=AssertionError('interactive login')):
            host_install.register_mcp('codex','figma',{'type':'http','url':'https://mcp.figma.com/mcp'})
        self.assertEqual(client.rpc.call_args.args[0],'config/value/write')
        self.assertEqual(client.rpc.call_args.args[1]['expectedVersion'],'before')


class UserRuntimeTests(unittest.TestCase):
    def test_release_metadata_credential_is_not_forwarded_on_redirect(self):
        from agent_intelliforge import ecc_port
        import urllib.request
        with patch.dict(os.environ,{'GH_TOKEN':'fixture-not-a-secret'}),patch.object(ecc_port.urllib.request,'urlopen') as request:
            request.return_value.__enter__.return_value=io.BytesIO(b'{"tag_name":"v1.0.0"}')
            self.assertEqual(ecc_port.latest_release()['tag_name'],'v1.0.0')
        original=request.call_args.args[0]
        self.assertEqual(original.full_url,'https://api.github.com/repos/affaan-m/ECC/releases/latest')
        redirected=urllib.request.HTTPRedirectHandler().redirect_request(original,None,302,'moved',{},'https://example.invalid/elsewhere')
        self.assertIsNone(redirected.get_header('Authorization'))

    def test_supported_platforms_and_minimum_versions(self):
        for system,machine,release in [('Linux','x86_64',{'ID':'ubuntu','VERSION_ID':'24.04'}),('Linux','x86_64',{'ID':'debian','VERSION_ID':'12'}),('Darwin','arm64',{})]:
            with patch.object(bootstrap_runtime.platform,'system',return_value=system), patch.object(bootstrap_runtime.platform,'machine',return_value=machine), patch.object(bootstrap_runtime.platform,'freedesktop_os_release',return_value=release), patch.object(bootstrap_runtime.platform,'mac_ver',return_value=('13.0','','')):
                self.assertIn(bootstrap_runtime.supported_platform(),('linux-x64','darwin-arm64'))
        with patch.object(bootstrap_runtime.platform,'system',return_value='Linux'),patch.object(bootstrap_runtime.platform,'machine',return_value='x86_64'),patch.object(bootstrap_runtime.platform,'freedesktop_os_release',return_value={'ID':'alpine','VERSION_ID':'3.20'}):
            with self.assertRaises(ForgeError):bootstrap_runtime.supported_platform()

    def test_missing_host_is_installed_under_private_prefix_and_reused(self):
        with tempfile.TemporaryDirectory() as temporary:
            state=Path(temporary);node_root=state/'bootstrap/runtime/node-fixture'
            def fetch(spec,destination):
                (destination/'include/node').mkdir(parents=True)
                (destination/'bin').mkdir()
                (destination/'bin'/('node.exe' if os.name=='nt' else 'node')).write_text('fixture')
                (destination/'bin'/('uv.exe' if os.name=='nt' else 'uv')).write_text('fixture')
            helper=SimpleNamespace(__file__=str(ROOT/'tools/kotonoha/assets/kotonoha/scripts/writing_runtime.py'),
                fetch=fetch,verify=lambda destination:None,npm_path=lambda node:str(Path(node).parent/'npm-cli.js'))
            with patch.object(bootstrap_runtime,'supported_platform',return_value='linux-x64'), patch.object(user_path,'preflight'), patch.object(host_install.runtime,'load',return_value=helper), patch.object(bootstrap_runtime.shutil,'which',return_value=None), patch.object(bootstrap_runtime,'node_is_supported',return_value=False), patch.object(bootstrap_runtime,'host_command',return_value=[sys.executable]), patch.object(host_install.runtime,'checked',return_value='help') as run:
                bootstrap_runtime.prepare(ROOT,state,['codex'])
            install=[call.args[0] for call in run.call_args_list if 'install' in call.args[0]][0]
            self.assertIn('--prefix',install);self.assertIn(str(state),install[install.index('--prefix')+1])
            self.assertIn('@openai/codex@0.173.0',install)
            with patch.object(bootstrap_runtime,'supported_platform',return_value='linux-x64'), patch.object(user_path,'preflight'), patch.object(host_install.runtime,'load',return_value=helper), patch.object(bootstrap_runtime.shutil,'which',side_effect=lambda name:str(state/'bootstrap/bin/codex') if name=='codex' else None), patch.object(bootstrap_runtime,'node_is_supported',return_value=True), patch.object(host_install.runtime,'checked',return_value='help') as run:
                bootstrap_runtime.prepare(ROOT,state,['codex'])
            self.assertFalse(any('install' in call.args[0] for call in run.call_args_list))

    def test_official_package_bin_map_controls_native_entrypoint_on_every_os(self):
        with tempfile.TemporaryDirectory() as temporary:
            prefix=Path(temporary);packages=prefix/('node_modules' if os.name=='nt' else 'lib/node_modules')
            package=packages/'@anthropic-ai/claude-code';(package/'bin').mkdir(parents=True)
            (package/'package.json').write_text('{"bin":{"claude":"bin/claude.exe"}}')
            executable=package/'bin/claude.exe';executable.write_bytes(b'fixture native binary')
            self.assertEqual(bootstrap_runtime.host_command(prefix,'claude',sys.executable),[str(executable)])

    def test_owned_launchers_preserve_literal_arguments_and_refuse_edits(self):
        if os.name=='nt':self.skipTest('POSIX launcher execution; Windows argv tested separately')
        with tempfile.TemporaryDirectory(prefix='native 日本語 ') as temporary:
            root=Path(temporary);directory=root/'bootstrap/bin'
            bootstrap_runtime.write_launchers(directory,{'node':[sys.executable,'-c','import sys,json;print(json.dumps(sys.argv[1:]))']})
            literal='日本語 & echo unwanted | > file'
            result=subprocess.run([str(directory/'node'),literal],capture_output=True,text=True,check=True)
            self.assertEqual(json.loads(result.stdout),[literal])
            (directory/'node').write_text('user edit')
            with self.assertRaisesRegex(ForgeError,'Edited'):bootstrap_runtime.write_launchers(directory,{'node':[sys.executable]})

    def test_windows_owned_launcher_resolves_without_shell(self):
        from agent_intelliforge.portable import native_command
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary);path=directory/'codex.cmd';body=b'fixture'
            path.write_bytes(body)
            import hashlib
            registry={'owner':bootstrap_runtime.OWNER,'commands':{'codex':[sys.executable,'fixture.py']},'files':{'codex.cmd':hashlib.sha256(body).hexdigest()}}
            (directory/bootstrap_runtime.LAUNCHERS).write_text(json.dumps(registry))
            with patch('shutil.which',return_value=str(path)):
                self.assertEqual(native_command(['codex','literal & argument'],windows=True),[sys.executable,'fixture.py','literal & argument'])
            with patch('shutil.which',return_value=str(directory/'CODEX.CMD')):
                self.assertEqual(native_command(['codex','literal & argument'],windows=True),[sys.executable,'fixture.py','literal & argument'])

    def test_user_path_block_is_repeatable_and_keeps_other_profile_contents(self):
        if os.name=='nt':self.skipTest('POSIX profile; Windows registry tested separately')
        with tempfile.TemporaryDirectory(prefix='path 日本語 ') as temporary, patch.dict(os.environ,{'HOME':temporary,'SHELL':'/bin/bash','PATH':'/usr/bin'}):
            profile=Path(temporary)/'.bashrc';profile.write_text('# existing user settings\n')
            directory=Path(temporary)/'bin';directory.mkdir()
            user_path.expose(directory);first=profile.read_text();user_path.expose(directory)
            self.assertEqual(first,profile.read_text())
            self.assertIn('# existing user settings',first)
            self.assertEqual(first.count(user_path.BEGIN),1)
            checked=subprocess.run(['/bin/sh','-c',first+'\nprintf "%s" "$PATH"'],capture_output=True,text=True,check=True)
            self.assertIn(str(directory),checked.stdout)

    def test_foreign_bootstrap_directory_is_not_adopted(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'user.txt').write_text('keep')
            with self.assertRaisesRegex(ForgeError,'Unmanaged'):bootstrap_runtime.owned_directory(root)
            self.assertEqual((root/'user.txt').read_text(),'keep')

    def test_windows_user_path_uses_only_current_user_registry(self):
        from unittest.mock import MagicMock
        registry=MagicMock();registry.HKEY_CURRENT_USER='user';registry.REG_EXPAND_SZ=2
        registry.QueryValueEx.return_value=('old-user-bin',2)
        with tempfile.TemporaryDirectory() as temporary, patch.dict(sys.modules,{'winreg':registry}), patch.dict(os.environ,{'PATH':'unchanged-system'}),patch.object(user_path,'notify_windows_environment',return_value=True) as notify:
            user_path.expose(Path(temporary),windows=True)
        notify.assert_called_once()
        self.assertEqual(registry.CreateKey.call_args.args,('user','Environment'))
        self.assertIn('old-user-bin',registry.SetValueEx.call_args.args[-1])


class MemoryProjectTests(unittest.TestCase):
    def run_selection(self, existing, *, selected=None, name=None, memory_dir=None):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        state=Path(temporary.name);home=state/'claude/workgraph';policy=home/'policy';policy.mkdir(parents=True)
        (policy/'config.json').write_text('{"mode":"smart","host":"claude"}')
        settings={'owner':host_install.runtime.owner('workgraph','claude'),'policy':str(policy),'core_cli':[sys.executable]}
        (home/'settings.json').write_text(json.dumps(settings))
        service=SimpleNamespace(memory_settings=lambda:{'primaryProject':selected})
        helper=SimpleNamespace(Recall=lambda host:service)
        with patch.object(host_install.runtime,'load',return_value=helper), patch.object(host_install.runtime,'checked',side_effect=[json.dumps({'projects':existing}), 'registered']) as commands:
            result=host_install.memory_project('claude',state,SimpleNamespace(memory_project=name,memory_dir=memory_dir))
        return result,json.loads((policy/'config.json').read_text()),commands.call_args_list

    def test_fresh_project_is_local_and_does_not_change_global_default(self):
        result,policy,commands=self.run_selection([])
        self.assertEqual(result,'agent-memory');self.assertEqual(policy['mode'],'smart')
        self.assertEqual(policy['basicMemory']['primaryProject'],'agent-memory')
        self.assertIn('--local',commands[1].args[0]);self.assertNotIn('--default',commands[1].args[0])

    def test_existing_project_selection_is_preserved(self):
        result,policy,commands=self.run_selection([{'name':'existing','local_path':'~/notes'}],selected='existing')
        self.assertEqual(result,'existing');self.assertEqual(len(commands),1)

    def test_unavailable_existing_project_is_not_replaced_by_a_local_project(self):
        with self.assertRaisesRegex(ForgeError,'existing projects are preserved'):
            self.run_selection([],selected='cloud-project')

    def test_existing_project_directory_cannot_be_changed(self):
        with self.assertRaisesRegex(ForgeError,'preserved'):
            self.run_selection([{'name':'existing','local_path':'/different'}],selected='existing',memory_dir=Path('/new'))


class BootstrapEntryTests(unittest.TestCase):
    def test_linked_bootstrap_marker_does_not_adopt_a_destination(self):
        if os.name=='nt':self.skipTest('POSIX symlink fixture')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);state=root/'state';base=state/'bootstrap/seed';base.mkdir(parents=True)
            outside=root/'user-marker';outside.write_text(bootstrap_runtime.OWNER+'\n')
            (base/'.native-bootstrap-owner').symlink_to(outside)
            result=subprocess.run(['/bin/sh',str(ROOT/'install_native.sh'),'--all','--apply','--state-dir',str(state),'--marketplace-ref','a'*40],capture_output=True,text=True,timeout=15)
            self.assertNotEqual(result.returncode,0);self.assertIn('Linked bootstrap marker',result.stderr)
            self.assertEqual(outside.read_text(),bootstrap_runtime.OWNER+'\n')
            self.assertEqual(len(list(base.iterdir())),1)

    def test_missing_git_does_not_create_bootstrap_state(self):
        if os.name=='nt':self.skipTest('POSIX entry point')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            env={**os.environ,'PATH':str(root),'HOME':str(root),'INTELLIFORGE_STATE_DIR':str(root/'state')}
            result=subprocess.run(['/bin/sh',str(ROOT/'install_native.sh'),'--all','--apply'],env=env,capture_output=True,text=True,timeout=10)
            self.assertNotEqual(result.returncode,0);self.assertIn('Git is required',result.stderr)
            self.assertFalse((root/'state').exists())

    def test_posix_bootstrap_preview_needs_no_python_or_git(self):
        if os.name=='nt': self.skipTest('POSIX entry point')
        result=subprocess.run(['sh',str(ROOT/'install_native.sh'),'--agent','both','--all'],
            capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('PREVIEW',result.stdout)
        self.assertIn('Git',result.stdout)

    def test_powershell_entry_is_distributed(self):
        self.assertTrue((ROOT/'install_native.ps1').is_file())

    @unittest.skipUnless(os.name=='nt','Native Windows PowerShell preview')
    def test_windows_bootstrap_preview(self):
        import shutil
        for executable in ('powershell','pwsh'):
            if not shutil.which(executable):continue
            result=subprocess.run([executable,'-NoProfile','-File',str(ROOT/'install_native.ps1'),'--all'],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr);self.assertIn('PREVIEW',result.stdout)


if __name__=='__main__': unittest.main()
