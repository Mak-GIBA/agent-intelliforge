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

    def test_doctor_reports_runtime_separately_from_plugin_presence(self):
        with patch.object(runtime, 'prepare_dependencies'):
            self.assertEqual(self.setup_cli('--only', 'repository-director', '--apply')[0], 0)
        with patch.object(runtime.shutil, 'which', return_value='/fixture/codex'), patch.object(runtime.plugins, 'installed', return_value=set()):
            report = runtime.diagnose(definitions(ROOT)['repository-director'], 'codex', self.state)
        self.assertTrue(report['runtime_ready'])
        self.assertFalse(report['plugin_registered'])
        self.assertEqual(report['mcp_authentication'], 'not_tested')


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
                ' print(json.dumps({"jsonrpc":"2.0","id":request["id"],"result":{"tools":[]}}),flush=True)\n')
            policy = home / 'policy'; policy.mkdir()
            (policy / 'config.json').write_text(json.dumps({'recallCli': [sys.executable, str(server)]}))
            (home / 'settings.json').write_text(json.dumps({'owner':runtime.owner('workgraph', 'codex'), 'method':'plugin', 'registration':'host', 'policy':str(policy)}))
            env = {**os.environ, 'PYTHONPATH': str(ROOT / 'src')}
            result = subprocess.run([sys.executable, '-B', '-m', 'agent_intelliforge.cli', 'mcp', 'workgraph', '--state-dir', str(state)],
                input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n', capture_output=True, text=True, env=env, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {'jsonrpc':'2.0','id':1,'result':{'tools':[]}})


if __name__ == '__main__':
    unittest.main()
