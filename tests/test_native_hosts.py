"""Opt-in real host CLI tests; isolated profiles, no model or service credentials."""
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from agent_intelliforge.catalog import definitions
from agent_intelliforge.portable import native_command


@contextmanager
def git_marketplace(home, agent, env):
    """Serve a disposable Git publisher over loopback, including a real update."""
    source=home/'publisher';source.mkdir()
    for folder in ('.agents', '.claude-plugin'):
        shutil.copytree(ROOT/folder, source/folder)
    agents = ['codex','claude'] if agent=='both' else [agent]
    for selected in agents: shutil.copytree(ROOT/'plugins'/selected, source/'plugins'/selected)
    def git(*args):
        result=subprocess.run(['git','-c','user.name=Fixture','-c','user.email=fixture@localhost',
            '-c','commit.gpgsign=false',*args],cwd=source,env=env,capture_output=True,text=True,timeout=90)
        if result.returncode:raise AssertionError(result.stderr)
    git('init','--initial-branch=main');git('add','.');git('commit','-m','initial fixture')
    public=home/'http';public.mkdir();bare=public/'marketplace.git'
    git('clone','--bare',str(source),str(bare));git('--git-dir',str(bare),'update-server-info')
    exec_path=subprocess.run(['git','--exec-path'],env=env,capture_output=True,text=True,check=True).stdout.strip()
    backend=Path(exec_path)/('git-http-backend.exe' if os.name=='nt' else 'git-http-backend')
    class Quiet(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):self.git_request()
        def do_POST(self):self.git_request()
        def git_request(self):
            url=urlsplit(self.path)
            length=int(self.headers.get('Content-Length','0'))
            backend_env={**env,'GIT_PROJECT_ROOT':str(public),'GIT_HTTP_EXPORT_ALL':'1',
                'REQUEST_METHOD':self.command,'PATH_INFO':url.path,'QUERY_STRING':url.query,
                'CONTENT_TYPE':self.headers.get('Content-Type',''),'CONTENT_LENGTH':str(length),
                'GIT_PROTOCOL':self.headers.get('Git-Protocol','')}
            response=subprocess.run([str(backend)],env=backend_env,input=self.rfile.read(length),
                capture_output=True,timeout=90)
            separator=b'\r\n\r\n' if b'\r\n\r\n' in response.stdout else b'\n\n'
            headers,body=response.stdout.split(separator,1)
            rows=[line.split(':',1) for line in headers.decode().splitlines() if ':' in line]
            status=next((int(value.strip().split()[0]) for name,value in rows if name.lower()=='status'),200)
            self.send_response(status)
            for name,value in rows:
                if name.lower()!='status':self.send_header(name,value.strip())
            self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    def update():
        for selected in agents:
            plugin=source/'plugins'/selected/'repository-director'
            manifest=plugin/('plugin.json' if selected=='codex' else '.claude-plugin/plugin.json')
            value=json.loads(manifest.read_text(encoding='utf-8'));value['version']='9.9.9'
            manifest.write_text(json.dumps(value),encoding='utf-8')
            skill=plugin/'skills/repository-director/SKILL.md'
            skill.write_text(skill.read_text(encoding='utf-8')+'\nFixture publisher update.\n',encoding='utf-8')
        git('add','.');git('commit','-m','updated fixture');git('push',str(bare),'main')
        git('--git-dir',str(bare),'update-server-info')
    try:yield f'http://127.0.0.1:{server.server_port}/marketplace.git',update
    finally:server.shutdown();server.server_close();thread.join(timeout=5)


@unittest.skipUnless(os.environ.get('INTELLIFORGE_NATIVE_HOST_TESTS') == '1', 'Opt in to isolated real Codex/Claude Plugin CLI tests')
class NativeHostTests(unittest.TestCase):
    def host_round_trip(self, agent):
        self.assertIsNotNone(shutil.which(agent), agent + ' CLI is required when native host tests are enabled')
        with tempfile.TemporaryDirectory(prefix='intelliforge native 日本語 ') as temporary:
            home = Path(temporary); codex = home/'codex'; codex.mkdir()
            (codex/'config.toml').write_text('[features]\nhooks = false\n', encoding='utf-8')
            env = {**os.environ, 'HOME':str(home), 'USERPROFILE':str(home), 'CODEX_HOME':str(codex),
                   'CLAUDE_CONFIG_DIR':str(home/'claude'), 'XDG_CONFIG_HOME':str(home/'config'),
                   'INTELLIFORGE_STATE_DIR':str(home/'runtime'), 'PYTHONPATH':str(ROOT/'src'),
                   'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC':'1'}
            def run(*args):
                result = subprocess.run(native_command([agent,*args]), cwd=ROOT, env=env,
                    capture_output=True, text=True, encoding='utf-8', timeout=120)
                self.assertEqual(result.returncode, 0, agent+' '+' '.join(args[:3])+': '+result.stderr[-2500:]+result.stdout[-2500:])
                return result.stdout
            marketplace = git_marketplace(home, agent, env)
            source, update_publisher = marketplace.__enter__()
            self.addCleanup(marketplace.__exit__,None,None,None)
            run('plugin', 'marketplace', 'add', source)
            kits = [kit for kit in definitions(ROOT).values() if kit['plugin']['enabled']]
            for kit in kits:
                if agent == 'claude': run('plugin', 'validate', str(ROOT/'plugins/claude'/kit['id']))
                identity = kit['id']+'@agent-intelliforge'
                run('plugin', 'add' if agent == 'codex' else 'install', identity)
            listed = run('plugin', 'list', '--json')
            for kit in kits:
                self.assertIn(kit['id']+'@agent-intelliforge', listed)
                for skill in kit['skills']:
                    # Inspect the copy managed by the actual host, not the source tree.
                    cache=codex/'plugins/cache' if agent=='codex' else home/'claude/plugins/cache'
                    matches = [path for path in cache.rglob('SKILL.md') if path.parent.name == skill['name']]
                    self.assertTrue(matches, agent+' did not cache Skill '+skill['name'])
            result = subprocess.run([sys.executable,'-B','-m','agent_intelliforge.cli','setup','--agent',agent,
                '--only','repository-director','--apply'],env=env,capture_output=True,text=True,timeout=120)
            self.assertEqual(result.returncode,0,result.stderr)
            result = subprocess.run([sys.executable,'-B','-m','agent_intelliforge.cli','doctor','--agent',agent,
                '--plugin','--only','repository-director','--json'],env=env,capture_output=True,text=True,timeout=120)
            self.assertEqual(result.returncode,0,result.stderr+result.stdout)
            report = json.loads(result.stdout)['results'][0]
            self.assertTrue(report['runtime_ready'])
            self.assertTrue(report['plugin_registered'])
            update_publisher()
            run('plugin','marketplace','upgrade' if agent=='codex' else 'update','agent-intelliforge')
            run('plugin','add' if agent == 'codex' else 'update','repository-director@agent-intelliforge')
            cache=codex/'plugins/cache' if agent=='codex' else home/'claude/plugins/cache'
            self.assertTrue(any('Fixture publisher update.' in path.read_text(encoding='utf-8')
                for path in cache.rglob('SKILL.md') if path.parent.name=='repository-director'))
            fixture = home/'mcp fixture.py';fixture.write_text('pass\n',encoding='utf-8')
            args = ['mcp','add']
            if agent == 'claude': args += ['--transport','stdio','--scope','user']
            run(*args,'intelliforge-fixture','--',sys.executable,str(fixture))
            self.assertIn('intelliforge-fixture',run('mcp','get','intelliforge-fixture'))
            run('mcp','remove','intelliforge-fixture')
            for kit in kits:
                args = ['plugin','remove' if agent == 'codex' else 'uninstall',kit['id']+'@agent-intelliforge']
                if agent == 'claude': args += ['--keep-data']
                run(*args)
            self.assertTrue((home/'runtime'/agent/'repository-director/settings.json').is_file(), 'Host removal must retain separately prepared runtime')

    def test_codex_official_commands(self): self.host_round_trip('codex')
    def test_claude_official_commands(self): self.host_round_trip('claude')


if __name__ == '__main__': unittest.main()
