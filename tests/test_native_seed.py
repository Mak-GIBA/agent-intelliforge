"""Opt-in initial entrypoint with only Git and OS utilities visible on PATH."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get('INTELLIFORGE_SEED_TESTS')=='1','Opt in to network bootstrap from the published commit')
class NativeSeedTests(unittest.TestCase):
    def test_git_only_bootstrap_prepares_and_registers_both_hosts(self):
        with tempfile.TemporaryDirectory(prefix='seed 日本語 ') as temporary:
            home=Path(temporary);tools=home/'os-bin';tools.mkdir()
            env={key:value for key,value in os.environ.items() if not key.startswith(('UV_','BASIC_MEMORY_'))}
            env.update(HOME=str(home),USERPROFILE=str(home),CODEX_HOME=str(home/'codex'),
                CLAUDE_CONFIG_DIR=str(home/'claude'),XDG_CONFIG_HOME=str(home/'config'),SHELL='/bin/bash',
                INTELLIFORGE_STATE_DIR=str(home/'runtime'),CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1',
                GIT_CONFIG_COUNT='1',GIT_CONFIG_KEY_0='core.longpaths',GIT_CONFIG_VALUE_0='true')
            options=['--agent','both','--only','repository-director','--apply','--json','--no-modify-path']
            if os.name=='nt':
                powershell=shutil.which('powershell') or shutil.which('pwsh')
                self.assertTrue(powershell)
                git=Path(shutil.which('git')).parent
                env['PATH']=os.pathsep.join([str(git),str(Path(powershell).parent),str(Path(os.environ['SystemRoot'])/'System32')])
                command=[powershell,'-NoProfile','-File',str(ROOT/'install_native.ps1'),*options]
            else:
                excluded=('python','node','npm','npx','uv','codex','claude','intelliforge','basic-memory','bm')
                for folder in ('/usr/bin','/bin'):
                    for path in Path(folder).iterdir():
                        if path.name.startswith(excluded) or not path.is_file() or (tools/path.name).exists():continue
                        (tools/path.name).symlink_to(path)
                env['PATH']=str(tools)
                command=['/bin/sh',str(ROOT/'install_native.sh'),*options]
            for tool in ('uv','python','python3','node','codex','claude'):
                self.assertIsNone(shutil.which(tool,path=env['PATH']),tool+' must start absent')
            result=subprocess.run(command,env=env,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=900)
            self.assertEqual(result.returncode,0,result.stderr[-5000:]+result.stdout[-5000:])
            # PowerShell may print download progress before the CLI's JSON document.
            output=result.stdout[result.stdout.index('{'):]
            report=json.loads(output)
            self.assertTrue(report['installation_complete'])
            self.assertTrue(all(row['diagnosis']['plugin_registered'] for row in report['results']))
            self.assertTrue((home/'runtime/bootstrap/seed/.native-bootstrap-owner').is_file())
            self.assertTrue((home/'runtime/bootstrap/runtime/settings.json').is_file())
            self.assertFalse((home/'.bashrc').exists())


if __name__=='__main__':unittest.main()
