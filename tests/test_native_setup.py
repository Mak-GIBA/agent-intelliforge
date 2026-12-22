"""Runtime preparation is separate from official host plugin/MCP registration."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from agent_intelliforge import cli, ownership, runtime
from agent_intelliforge.catalog import definitions


class NativeSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='native 日本語 space-')
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / 'state'
        self.env = patch.dict(os.environ, {'HOME': self.temp.name, 'USERPROFILE': self.temp.name,
            'CODEX_HOME': str(Path(self.temp.name) / 'codex'), 'CLAUDE_CONFIG_DIR': str(Path(self.temp.name) / 'claude')})
        self.env.start()
        self.addCleanup(self.env.stop)

    def setup_cli(self, *options):
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            code = cli.main(['setup', '--state-dir', str(self.state), *options])
        return code, output.getvalue(), error.getvalue()


    def test_ecc_setup_refresh_and_rollback(self):
        from agent_intelliforge import ecc_port
        release = {'tag_name': 'v2.2.3'}

        def git(args, **kwargs):
            if args[1] == 'clone':
                for name in ('python-patterns','error-handling','security-review','tdd-workflow','product-lens'):
                    path = Path(args[-1])/'skills'/name/'SKILL.md'
                    path.parent.mkdir(parents=True)
                    path.write_text('---\nname: '+name+'\ndescription: Test\n---\nbody', encoding='utf-8')
            return 'b'*40

        with patch.object(ecc_port, 'latest_release', return_value=release) as lookup, patch.object(runtime, 'checked', side_effect=git):
            for agent in ('codex','claude'):
                opts = ['--only','ecc','--agent',agent]
                release['tag_name'] = 'v2.2.3'
                lookup.reset_mock()
                self.assertEqual(self.setup_cli(*opts, '--refresh-ecc')[0], 0)
                lookup.assert_not_called()
                for _ in range(2):
                    code, _, error = self.setup_cli(*opts, '--apply')
                    self.assertEqual(code, 0, error)
                lookup.assert_called_once()
                home = self.state/agent/'ecc'
                record = home/'upstream/INTELLIFORGE_UPSTREAM.json'
                release['tag_name'] = 'v3'
                with patch.object(runtime, 'prepare_dependencies', side_effect=ValueError('fixture failure')):
                    self.assertNotEqual(self.setup_cli(*opts,'--refresh-ecc','--apply')[0], 0)
                self.assertEqual(json.loads(record.read_text())['tag'], 'v2.2.3')
                self.assertEqual(self.setup_cli(*opts,'--refresh-ecc','--apply')[0], 0)
                self.assertEqual(json.loads(record.read_text())['tag'], 'v3')
                text = (ROOT/'plugins'/agent/'ecc/skills/product-qa/SKILL.md').read_text(encoding='utf-8')
                command = text.split('`')[1].split()
                self.assertEqual(command[:5], ['intelliforge','kit-run','engineering-stack','--agent',agent])
                with patch.dict(os.environ, {'INTELLIFORGE_STATE_DIR':str(self.state)}), contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(cli.main(command[1:]+['--no-refresh']), 0)
                self.assertEqual(json.loads(output.getvalue())['name'], 'product-lens')
                for provider in ('qa-only','dogfood'):
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        runtime.kit_run('ecc',agent,['resolve',provider,'--json','--no-refresh'],self.state)
                    original = Path(json.loads(output.getvalue())['path'])
                    self.assertIn('name: '+provider, original.read_text(encoding='utf-8'))

    def test_preview_has_no_files_or_host_processes(self):
        with patch.object(subprocess, 'run', side_effect=AssertionError('preview process')), patch.object(subprocess, 'call', side_effect=AssertionError('preview process')):
            code, output, error = self.setup_cli('--agent', 'both', '--only', 'repository-director', '--json')
        self.assertEqual(code, 0, error)
        self.assertFalse(self.state.exists())
        operations = json.loads(output)['operations']
        self.assertEqual([r['agent'] for r in operations], ['codex', 'claude'])
        self.assertTrue(all(r['method'] == 'plugin' for r in operations))

    def test_selection_is_required_and_herdr_is_not_a_plugin(self):
        for options in [[], ['--only', 'herdr']]:
            with self.subTest(options=options):
                code, _, _ = self.setup_cli(*options, '--apply')
                self.assertNotEqual(code, 0)
        self.assertFalse(self.state.exists())

    def test_prepare_then_repeat_keeps_settings_without_host_registration(self):
        with patch.object(runtime, 'prepare_dependencies'), patch.object(runtime.plugins, 'manage', side_effect=AssertionError('host mutation')), patch.object(runtime.plugins, 'preflight', side_effect=AssertionError('host registration')):
            for agent in ('codex', 'claude'):
                code, _, error = self.setup_cli('--agent', agent, '--only', 'repository-director', '--apply')
                self.assertEqual(code, 0, error)
                home = self.state / agent / 'repository-director'
                config = json.loads((home / 'settings.json').read_text())
                config['custom'] = 'keep'
                (home / 'settings.json').write_text(json.dumps(config))
                code, _, error = self.setup_cli('--agent', agent, '--only', 'repository-director', '--apply')
                self.assertEqual(code, 0, error)
                self.assertEqual(json.loads((home / 'settings.json').read_text())['custom'], 'keep')
                ownership.verify(home / 'bundle', runtime.owner('repository-director', agent))
                self.assertFalse((self.state / agent / 'marketplace').exists())
                self.assertFalse((self.state / agent / 'plugin-registrations.json').exists())

    def test_legacy_skills_stop_before_dependencies(self):
        skill = Path(self.temp.name) / '.agents/skills/repository-director'
        skill.mkdir(parents=True)
        (skill / 'SKILL.md').write_text('user skill')
        with patch.object(runtime, 'prepare_dependencies') as prepare:
            code, _, error = self.setup_cli('--only', 'repository-director', '--apply')
        self.assertNotEqual(code, 0)
        prepare.assert_not_called()
        self.assertEqual((skill / 'SKILL.md').read_text(), 'user skill')

    def test_claude_project_selection_is_saved_only_in_runtime_policy(self):
        def prepare(kit, agent, home, bundle, config, state):
            policy=home/'policy';policy.mkdir(exist_ok=True)
            path=policy/'config.json'
            if not path.exists():path.write_text('{"mode":"smart"}')
            config['policy']=str(policy)
        def core(home, config):config['core_cli']=[sys.executable]
        with patch.object(runtime, 'prepare_dependencies', side_effect=prepare), patch('agent_intelliforge.native_setup.prepare_memory', side_effect=core):
            self.assertEqual(self.setup_cli('--agent','claude','--only','workgraph','--memory-project','fixture-memory','--apply')[0],0)
            self.assertEqual(self.setup_cli('--agent','claude','--only','workgraph','--apply')[0],0)
        policy=json.loads((self.state/'claude/workgraph/policy/config.json').read_text())
        self.assertEqual(policy['basicMemory']['primaryProject'],'fixture-memory')
        self.assertEqual(policy['host'],'claude')
        self.assertFalse((Path(self.temp.name)/'codex').exists())
        self.assertFalse((Path(self.temp.name)/'claude').exists())

    def test_failed_update_restores_bundle_and_runtime_settings(self):
        with patch.object(runtime, 'prepare_dependencies'):
            self.assertEqual(self.setup_cli('--only', 'repository-director', '--apply')[0], 0)
        home = self.state / 'codex/repository-director'
        before = (home / 'settings.json').read_bytes()
        manifest = (home / 'bundle/.intelliforge.json').read_bytes()
        with patch.object(runtime, 'prepare_dependencies', side_effect=ValueError('fixture failure')):
            code, _, _ = self.setup_cli('--only', 'repository-director', '--apply')
        self.assertNotEqual(code, 0)
        self.assertEqual(before, (home / 'settings.json').read_bytes())
        self.assertEqual(manifest, (home / 'bundle/.intelliforge.json').read_bytes())

    def test_foreign_runtime_is_preserved(self):
        home = self.state / 'codex/repository-director'
        home.mkdir(parents=True)
        (home / 'settings.json').write_text('{"owner":"someone-else"}')
        with patch.object(runtime, 'prepare_dependencies') as prepare:
            code, _, _ = self.setup_cli('--only', 'repository-director', '--apply')
        self.assertNotEqual(code, 0)
        prepare.assert_not_called()

    def test_setup_does_not_take_over_a_managed_plugin_install(self):
        home = self.state / 'codex/repository-director'
        home.mkdir(parents=True)
        (home / 'settings.json').write_text(json.dumps({'owner':runtime.owner('repository-director', 'codex'),
            'method':'plugin', 'installed':True}))
        with patch.object(runtime, 'prepare_dependencies') as prepare:
            code, _, error = self.setup_cli('--only', 'repository-director', '--apply')
        self.assertNotEqual(code, 0)
        self.assertIn('migration', error)
        prepare.assert_not_called()

    def test_managed_installer_cannot_unregister_a_host_managed_plugin(self):
        with patch.object(runtime, 'prepare_dependencies'):
            self.assertEqual(self.setup_cli('--only', 'repository-director', '--apply')[0], 0)
        for command in ('install', 'update', 'uninstall'):
            with self.subTest(command=command), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), patch.object(runtime.plugins, 'manage') as manage:
                code = cli.main([command, '--plugin', '--only', 'repository-director', '--state-dir', str(self.state), '--apply'])
                self.assertNotEqual(code, 0)
                manage.assert_not_called()

    def test_doctor_reports_runtime_separately_from_plugin_presence(self):
        with patch.object(runtime, 'prepare_dependencies'):
            self.assertEqual(self.setup_cli('--only', 'repository-director', '--apply')[0], 0)
        with patch.object(runtime.shutil, 'which', return_value='/fixture/codex'), patch.object(runtime.plugins, 'installed', return_value=set()):
            report = runtime.diagnose(definitions(ROOT)['repository-director'], 'codex', self.state)
        self.assertTrue(report['runtime_ready'])
        self.assertFalse(report['plugin_registered'])
        self.assertEqual(report['mcp_authentication'], 'not_tested')

    def test_doctor_detects_stale_runtime_version(self):
        with patch.object(runtime, 'prepare_dependencies'):
            self.assertEqual(self.setup_cli('--only', 'repository-director', '--apply')[0], 0)
        path = self.state / 'codex/repository-director/settings.json'
        config = json.loads(path.read_text());config['package_version'] = 'stale'
        path.write_text(json.dumps(config))
        with patch.object(runtime.shutil, 'which', return_value='/fixture/codex'), patch.object(runtime.plugins, 'installed', return_value={'repository-director@agent-intelliforge'}):
            report = runtime.diagnose(definitions(ROOT)['repository-director'], 'codex', self.state)
        self.assertFalse(report['runtime_ready'])
        self.assertEqual(report['exit_code'], 1)

    def test_doctor_detects_mismatched_host_plugin_version(self):
        with patch.object(runtime, 'prepare_dependencies'):
            self.assertEqual(self.setup_cli('--only', 'repository-director', '--apply')[0], 0)
        with patch.object(runtime.shutil, 'which', return_value='/fixture/codex'), patch.object(runtime.plugins, 'installed', return_value={'repository-director@agent-intelliforge'}), patch.object(runtime.plugins, 'installed_versions', return_value={'repository-director@agent-intelliforge':'0.0.1'}):
            report = runtime.diagnose(definitions(ROOT)['repository-director'], 'codex', self.state)
        self.assertEqual(report['plugin_version'], '0.0.1')
        self.assertEqual(report['exit_code'], 1)


class MemoryPreparationTests(unittest.TestCase):
    def test_claude_memory_settings_need_no_codex_configuration(self):
        source = ROOT/'tools/intelliforge/resources/runtime/workgraph/workgraph_recall.py'
        helper = runtime.load(source, '_native_memory_project_test')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);host=root/'claude';work=root/'work';work.mkdir()
            service=helper.Recall(host,workdir=work)
            service.root=root/'policy';service.root.mkdir()
            (service.root/'config.json').write_text(json.dumps({'host':'claude','basicMemory':{'primaryProject':'runtime-project'}}))
            self.assertEqual(service.memory_settings()['primaryProject'], 'runtime-project')
            (work/'.claude').mkdir()
            (work/'.claude/basic-memory.json').write_text('{"basicMemory":{"primaryProject":"project-override"}}')
            self.assertEqual(service.memory_settings()['primaryProject'], 'project-override')
            self.assertFalse((root/'.codex').exists())

    def test_existing_binding_is_verified_without_provisioning(self):
        from agent_intelliforge import native_setup
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary);(home/'policy').mkdir()
            command = [sys.executable, 'fixture-memory.py']
            (home/'policy/config.json').write_text(json.dumps({'recallCli':command}))
            with patch.object(native_setup, 'memory_version', return_value=command) as version, patch.object(runtime, 'checked', side_effect=AssertionError('unexpected install')):
                config = {};native_setup.prepare_memory(home, config)
            version.assert_called_once_with(command)
            self.assertEqual(config['core_cli'], command)

    def test_missing_core_uses_pinned_private_python_environment(self):
        from agent_intelliforge import native_setup
        with tempfile.TemporaryDirectory() as temporary, patch.object(runtime, 'workgraph_cli', return_value={}), patch.object(native_setup.shutil, 'which', return_value='/fixture/uv'), patch.object(runtime, 'checked', return_value='') as commands, patch.object(native_setup, 'memory_version', side_effect=lambda command: command):
            config = {};native_setup.prepare_memory(Path(temporary), config)
            self.assertEqual(commands.call_args_list[0].args[0][:4], ['/fixture/uv', 'venv', '--python', '3.12'])
            self.assertIn('basic-memory==0.24.1', commands.call_args_list[1].args[0])
            self.assertIn(temporary, config['core_cli'][0])

    def test_incompatible_core_is_rejected_without_writes(self):
        from agent_intelliforge.native_setup import memory_version
        from agent_intelliforge.catalog import ForgeError
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'Basic Memory version: 0.99.0', '')):
            with self.assertRaisesRegex(ForgeError, 'preserved'): memory_version([sys.executable])


class MCPLauncherTests(unittest.TestCase):
    def test_unprepared_mcp_reports_error_only_on_stderr(self):
        with tempfile.TemporaryDirectory() as temporary, contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            code = cli.main(['mcp', 'workgraph', '--state-dir', temporary])
        self.assertNotEqual(code, 0)
        self.assertEqual(output.getvalue(), '')
        self.assertIn('setup', error.getvalue())

    def test_office_mcp_uses_prepared_office_entry(self):
        with patch.object(runtime, 'kit_run', return_value=0) as run:
            self.assertEqual(cli.main(['mcp', 'office', '--agent', 'claude']), 0)
        self.assertEqual(run.call_args.args[:3], ('office', 'claude', ['mcp']))

    def test_memory_server_preserves_jsonrpc_stdio(self):
        with tempfile.TemporaryDirectory(prefix='mcp 日本語 ') as temporary:
            state = Path(temporary); home = state / 'codex/workgraph'
            source = ROOT / 'tools/intelliforge/resources/runtime/workgraph'
            ownership.replace_tree(home / 'bundle', runtime.owner('workgraph', 'codex'), runtime.files(source))
            server = state / 'memory.py'
            server.write_text('import sys,json\n'
                'if sys.argv[-1]=="--version": print("Basic Memory version: 0.24.1");sys.exit()\n'
                'for line in sys.stdin:\n'
                ' request=json.loads(line)\n'
                ' if "id" not in request: continue\n'
                ' result={"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"fixture","version":"1"}} if request["method"]=="initialize" else {"tools":[]}\n'
                ' print(json.dumps({"jsonrpc":"2.0","id":request["id"],"result":result}),flush=True)\n')
            policy = home / 'policy'; policy.mkdir()
            (policy / 'config.json').write_text(json.dumps({'recallCli': [sys.executable, str(server)]}))
            (home / 'settings.json').write_text(json.dumps({'owner':runtime.owner('workgraph', 'codex'), 'method':'plugin', 'registration':'host', 'policy':str(policy)}))
            env = {**os.environ, 'PYTHONPATH': str(ROOT / 'src')}
            result = subprocess.run([sys.executable, '-B', '-m', 'agent_intelliforge.cli', 'mcp', 'workgraph', '--state-dir', str(state)],
                input='{"jsonrpc":"2.0","id":0,"method":"initialize"}\n{"jsonrpc":"2.0","method":"notifications/initialized"}\n{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n', capture_output=True, text=True, env=env, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            responses = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual(len(responses), 2)
            self.assertEqual(responses[0]['result']['serverInfo']['name'], 'fixture')
            self.assertEqual(responses[1], {'jsonrpc':'2.0','id':1,'result':{'tools':[]}})


class WindowsLauncherTests(unittest.TestCase):
    def test_current_claude_npm_layout_uses_native_exe_without_shell(self):
        from agent_intelliforge.portable import native_command
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); shim = root/'claude.cmd';shim.touch()
            binary = root/'node_modules/@anthropic-ai/claude-code/bin/claude.exe'
            binary.parent.mkdir(parents=True);binary.write_bytes(b'MZ fixture')
            with patch('shutil.which', return_value=str(shim)):
                self.assertEqual(native_command(['claude','plugin','list'],windows=True),[str(binary),'plugin','list'])


if __name__ == '__main__':
    unittest.main()
