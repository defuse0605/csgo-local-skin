"""Find the Steam client and the installed 4465480 library, never the CS2 app."""
import os,re,winreg,ctypes,struct
from pathlib import Path

def clients():
    for hive,key,name in [
        (winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam','SteamPath'),
        (winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\Valve\Steam','InstallPath'),
        (winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Valve\Steam','InstallPath')]:
        try:
            with winreg.OpenKey(hive,key) as k:
                value=winreg.QueryValueEx(k,name)[0]
            if value:yield Path(value)
        except OSError:pass
    for env in ('ProgramFiles(x86)','ProgramFiles'):
        if os.getenv(env):yield Path(os.environ[env])/'Steam'

def pairs(path):
    try:
        if path.stat().st_size>4194304:return []
        text=path.read_text('utf-8-sig')
    except (OSError,UnicodeError):return []
    return [(k.lower(),v.replace('\\\\','\\')) for k,v in
            re.findall(r'^\s*"([^"]+)"\s*"([^"]*)"',text,re.M)]

def game_at(library):
    if not library.is_absolute() or not library.drive.endswith(':'):return
    apps=library/'steamapps'
    data=dict(pairs(apps/'appmanifest_4465480.acf'))
    folder=data.get('installdir','')
    if data.get('appid')!='4465480' or not folder or re.search(r'[/\\:]',folder) or folder in ('.','..'):return
    game=apps/'common'/folder
    if (game/'csgo.exe').is_file() and (game/'csgo/pak01_dir.vpk').is_file():
        return game.resolve()

def locate(roots=None):
    seen=set()
    for root in (clients() if roots is None else roots):
        if root in seen or not root.is_absolute() or not root.drive.endswith(':'):continue
        seen.add(root)
        client=root/'steam.exe'
        if not client.is_file():continue
        libraries=[root]
        for vdf in ('steamapps/libraryfolders.vdf','config/libraryfolders.vdf'):
            libraries.extend(Path(v) for k,v in pairs(root/vdf) if k=='path' or k.isdecimal())
        for lib in dict.fromkeys(libraries):
            game=game_at(lib)
            if game:return client.resolve(),game
    if not seen or not any((r/'steam.exe').is_file() for r in seen):
        raise RuntimeError('未找到 Steam。请先在这台电脑上安装并登录 Steam。')
    raise RuntimeError('未找到 Steam 版 CS:GO（4465480）。请确认游戏已经安装，所在的库已在 Steam 中启用，并从 Steam 正常启动过一次。仅安装 CS2 无法使用。')

def full_supported():
    buf=ctypes.create_string_buffer(220)
    for i in range(10000):
        struct.pack_into('<H',buf,68,len(buf))
        if not ctypes.windll.user32.EnumDisplaySettingsW(None,i,buf):break
        if struct.unpack_from('<II',buf,172)==(1400,1050):return True
    return False
