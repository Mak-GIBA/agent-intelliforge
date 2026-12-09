"""Expose owned launchers through the current process and the user's PATH only."""
from __future__ import annotations

import os
from pathlib import Path
import shlex

from .catalog import ForgeError
from .ownership import atomic_write, check_path

BEGIN = '# agent-intelliforge native PATH:begin'
END = '# agent-intelliforge native PATH:end'


def shell_profile():
    shell = Path(os.environ.get('SHELL', '/bin/bash')).name
    if shell == 'zsh':
        return Path(os.environ.get('ZDOTDIR', Path.home())) / '.zshrc'
    if shell == 'bash':
        return Path.home() / '.bashrc'
    raise ForgeError('Use Bash/Zsh or add the prepared bin directory to your user PATH manually')


def path_block(directory):
    quoted = shlex.quote(str(directory))
    return f'{BEGIN}\ncase ":$PATH:" in *:{quoted}:*) ;; *) export PATH={quoted}:"$PATH" ;; esac\n{END}'


def notify_windows_environment():
    if os.name != 'nt': return True  # Allows registry contracts on other OSes.
    import ctypes
    from ctypes import wintypes
    # Notify the shell after HKCU changes, as required by WM_SETTINGCHANGE:
    # https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-settingchange
    send = ctypes.windll.user32.SendMessageTimeoutW
    send.argtypes = [wintypes.HWND,wintypes.UINT,wintypes.WPARAM,ctypes.c_void_p,
                     wintypes.UINT,wintypes.UINT,ctypes.POINTER(ctypes.c_size_t)]
    send.restype = wintypes.LPARAM
    result = ctypes.c_size_t()
    return bool(send(0xffff,0x1a,0,ctypes.cast(ctypes.c_wchar_p('Environment'),ctypes.c_void_p),
                     0x2,1000,ctypes.byref(result)))


def preflight(directory=None, *, windows=None):
    windows = os.name == 'nt' if windows is None else windows
    if not windows:
        path = shell_profile(); check_path(path)
        body = path.read_text(encoding='utf-8') if path.exists() else ''
        if body.count(BEGIN) != body.count(END) or body.count(BEGIN) > 1:
            raise ForgeError('Edited native PATH block preserved: ' + str(path))
        if BEGIN in body and body.index(BEGIN) > body.index(END):
            raise ForgeError('Invalid native PATH block preserved: ' + str(path))
        if directory is not None and BEGIN in body:
            block = body[body.index(BEGIN):body.index(END)+len(END)]
            if block != path_block(directory): raise ForgeError('Edited or different native PATH block preserved: ' + str(path))


def expose(directory, *, windows=None, persist=True):
    """Expose this selection without deleting tools or altering the system PATH."""
    windows = os.name == 'nt' if windows is None else windows
    directory = Path(directory).absolute(); check_path(directory)
    if persist: preflight(directory,windows=windows)
    if not persist:
        target = 'not modified; use the prepared bin directory'
    elif windows:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
            try: value, kind = winreg.QueryValueEx(key, 'Path')
            except FileNotFoundError: value, kind = '', winreg.REG_EXPAND_SZ
            if str(directory).casefold() not in [part.rstrip('\\').casefold() for part in value.split(';')]:
                winreg.SetValueEx(key, 'Path', 0, kind, str(directory) + (';' if value else '') + value)
        target = ('user PATH; reopen the terminal' if notify_windows_environment()
                  else 'user PATH; sign out and back in to refresh the environment')
    else:
        path = shell_profile(); body = path.read_text(encoding='utf-8') if path.exists() else ''
        block = path_block(directory)
        if BEGIN in body:
            start = body.index(BEGIN); finish = body.index(END, start) + len(END)
            body = body[:start] + block + body[finish:]
        else:
            body = body.rstrip('\n') + ('\n' if body else '') + block + '\n'
        atomic_write(path, body.encode('utf-8')); target = str(path)
    # Internal preparation must use the selected runtime even before a new terminal opens.
    parts = os.environ.get('PATH', '').split(os.pathsep)
    os.environ['PATH'] = os.pathsep.join([str(directory), *[p for p in parts if p != str(directory)]])
    return {'user_path':target, 'restart_terminal':persist, 'managed_bin':str(directory)}
