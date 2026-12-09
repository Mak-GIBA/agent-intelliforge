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
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from agent_intelliforge import cli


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


class BootstrapEntryTests(unittest.TestCase):
    def test_posix_bootstrap_preview_needs_no_python_or_git(self):
        if os.name=='nt': self.skipTest('POSIX entry point')
        result=subprocess.run(['sh',str(ROOT/'install_native.sh'),'--agent','both','--all'],
            capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('PREVIEW',result.stdout)
        self.assertIn('Git',result.stdout)

    def test_powershell_entry_is_distributed(self):
        self.assertTrue((ROOT/'install_native.ps1').is_file())


if __name__=='__main__': unittest.main()
