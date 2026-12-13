"""Real native hosts; disposable user profiles, no authentication/model calls."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from agent_intelliforge import cli, host_install
from test_native_hosts import git_marketplace


@unittest.skipUnless(os.environ.get('INTELLIFORGE_NATIVE_HOST_TESTS')=='1','Opt in to isolated host registration tests')
class HostInstallE2ETests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('INTELLIFORGE_FULL_INSTALL_TESTS')=='1','Opt in to all seven runtime downloads')
    def test_all_seven_runtimes_and_office_mcp_on_both_hosts(self):
        with tempfile.TemporaryDirectory(prefix='all plugins 日本語 ') as temporary:
            home=Path(temporary)
            env={key:value for key,value in os.environ.items() if not key.startswith('BASIC_MEMORY_')}
            env.update(HOME=str(home),USERPROFILE=str(home),CODEX_HOME=str(home/'codex'),
                CLAUDE_CONFIG_DIR=str(home/'claude'),XDG_CONFIG_HOME=str(home/'config'),
                BASIC_MEMORY_CONFIG_DIR=str(home/'basic-memory'),INTELLIFORGE_STATE_DIR=str(home/'runtime'),
                PYTHONPATH=str(ROOT/'src'),SHELL='/bin/bash',CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1')
            if os.name!='nt':
                tools=home/'os-bin';tools.mkdir()
                for folder in ('/usr/bin','/bin'):
                    for path in Path(folder).iterdir():
                        if path.is_file() and not (tools/path.name).exists() and not path.name.startswith(('basic-memory','bm')):
                            (tools/path.name).symlink_to(path)
                for name in ('uv','node','npm','codex','claude'):
                    target=shutil.which(name)
                    if target and not (tools/name).exists():(tools/name).symlink_to(target)
                env['PATH']=str(tools)
            with patch.dict(os.environ,env,clear=True),git_marketplace(home,'both',env) as (source,update):
                revision=subprocess.check_output(['git','-C',str(home/'publisher'),'rev-parse','HEAD'],text=True).strip()
                with patch.object(host_install,'REPOSITORY',source),contextlib.redirect_stdout(io.StringIO()) as output:
                    code=cli.main(['install','--host-managed','--agent','both','--all','--with-mcp','office',
                        '--apply','--json','--no-modify-path','--marketplace-ref',revision])
                report=json.loads(output.getvalue())
                self.assertEqual(code,0,output.getvalue())
                self.assertTrue(report['installation_complete']);self.assertEqual(len(report['results']),14)
                self.assertTrue(all(row['diagnosis']['runtime_ready'] for row in report['results']))
                self.assertEqual(len(report['optional_mcp']),2)
                self.assertEqual(report['model_tool_use'],'not_tested')

    def test_one_command_registers_both_hosts_and_reruns_without_replacing_settings(self):
        for agent in ('codex','claude'): self.assertIsNotNone(shutil.which(agent),agent+' CLI required')
        with tempfile.TemporaryDirectory(prefix='one command 日本語 ') as temporary:
            home=Path(temporary)
            env={**os.environ,'HOME':str(home),'USERPROFILE':str(home),'CODEX_HOME':str(home/'codex'),
                'CLAUDE_CONFIG_DIR':str(home/'claude'),'XDG_CONFIG_HOME':str(home/'config'),
                'INTELLIFORGE_STATE_DIR':str(home/'runtime'),'PYTHONPATH':str(ROOT/'src'),
                'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC':'1','SHELL':'/bin/bash'}
            with patch.dict(os.environ,env), git_marketplace(home,'both',env) as (source,update):
                revision=subprocess.run(['git','-C',str(home/'publisher'),'rev-parse','HEAD'],capture_output=True,text=True,check=True).stdout.strip()
                for attempt in range(2):
                    with patch.object(host_install,'REPOSITORY',source), contextlib.redirect_stdout(io.StringIO()) as output:
                        code=cli.main(['install','--host-managed','--agent','both','--only','repository-director',
                            '--with-mcp','figma','--apply','--json','--no-modify-path','--marketplace-ref',revision])
                    report=json.loads(output.getvalue())
                    self.assertEqual(code,0,output.getvalue())
                    self.assertTrue(report['installation_complete'])
                    self.assertEqual(len(report['results']),2)
                    self.assertTrue(all(row['diagnosis']['plugin_registered'] for row in report['results']))
                    self.assertEqual(len(report['optional_mcp']),2)
                    self.assertEqual(report['authentication'],'not_tested')
                    self.assertEqual(report['user_path'],'not modified; use the prepared bin directory')
            self.assertFalse((home/'.bashrc').exists())

    @unittest.skipIf(os.name=='nt','POSIX empty tool PATH; Windows seed is tested by its native bootstrap job')
    def test_missing_node_and_hosts_are_prepared_in_user_directory(self):
        with tempfile.TemporaryDirectory(prefix='fresh native 日本語 ') as temporary:
            home=Path(temporary);tools=home/'os-bin';tools.mkdir()
            # Keep OS tools and Git, hide all programming/agent runtimes from lookup.
            excluded=('python','node','npm','npx','uv','codex','claude','intelliforge','basic-memory','bm')
            for folder in ('/usr/bin','/bin'):
                for path in Path(folder).iterdir():
                    if path.name.startswith(excluded) or not path.is_file() or (tools/path.name).exists():continue
                    (tools/path.name).symlink_to(path)
            env={**os.environ,'HOME':str(home),'USERPROFILE':str(home),'CODEX_HOME':str(home/'codex'),
                'CLAUDE_CONFIG_DIR':str(home/'claude'),'INTELLIFORGE_STATE_DIR':str(home/'runtime'),
                'XDG_CONFIG_HOME':str(home/'config'),'SHELL':'/bin/bash','PYTHONPATH':str(ROOT/'src')}
            with git_marketplace(home,'both',env) as (source,update):
                revision=subprocess.run(['git','-C',str(home/'publisher'),'rev-parse','HEAD'],capture_output=True,text=True,check=True).stdout.strip()
                env['PATH']=str(tools)
                with patch.dict(os.environ,env), patch.object(host_install,'REPOSITORY',source), contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertIsNone(shutil.which('node'));self.assertIsNone(shutil.which('codex'));self.assertIsNone(shutil.which('claude'))
                    code=cli.main(['install','--host-managed','--agent','both','--only','repository-director',
                        '--apply','--json','--no-modify-path','--marketplace-ref',revision])
            self.assertEqual(code,0,output.getvalue())
            report=json.loads(output.getvalue());self.assertTrue(report['installation_complete'])
            settings=json.loads((home/'runtime/bootstrap/runtime/settings.json').read_text())
            self.assertIn(str(home),settings['node'])
            self.assertEqual(set(settings['commands']) & {'codex','claude'},{'codex','claude'})
            self.assertFalse((home/'.bashrc').exists())


if __name__=='__main__':unittest.main()
