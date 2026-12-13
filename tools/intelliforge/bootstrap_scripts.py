"""Render the small initial entrypoints from the reviewed uv runtime pins."""
import json
import shlex


def render(root):
    versions = json.loads((root/'tools/kotonoha/assets/kotonoha/scripts/runtime-versions.json').read_text(encoding='utf-8'))
    directory = root/'tools/intelliforge/bootstrap'
    cases = []
    for platform, pattern in (('linux-x64','Linux-x86_64'),('darwin-x64','Darwin-x86_64'),('darwin-arm64','Darwin-arm64')):
        spec = versions['platforms'][platform]['uv']
        cases.append('    '+pattern+') url='+shlex.quote(spec['url'])+'; digest='+shlex.quote(spec['sha256'])+';;')
    shell = (directory/'install_native.sh.in').read_text(encoding='utf-8').replace('@UV_CASES@','\n'.join(cases))
    spec = versions['platforms']['win32-x64']['uv']
    powershell = (directory/'install_native.ps1.in').read_text(encoding='utf-8').replace('@UV_URL@',spec['url']).replace('@UV_SHA@',spec['sha256'])
    return {'install_native.sh':shell.encode(), 'install_native.ps1':powershell.encode()}
