"""Launcher for the unpacked source tree or the portable release."""
import sys,os,hashlib,json,ctypes
from pathlib import Path
ROOT=Path(__file__).resolve().parent
APP=ROOT/'08-player'
sys.path.insert(0,str(APP))
for key in ('TCL_LIBRARY','TK_LIBRARY','TCLLIBPATH','PYTHONHOME','PYTHONPATH'):
    os.environ.pop(key,None)
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, 'reconfigure'):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

def integrity():
    manifest=json.loads((ROOT/'package.json').read_bytes())
    for name,digest in manifest.items():
        f=ROOT/name
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=digest:
            raise RuntimeError('程序文件缺失或有改动，请重新解压发布包。\n'+name)

def main(action):
    if action!='restore':integrity()
    if action=='integrity':
        print('完整性校验通过。')
        return
    import common as c,preview as p
    if action=='restore':
        p.restore()
        return
    import desk
    if action=='open':
        desk.main()
        return
    if action!='check':raise ValueError('未知操作')
    import tkinter as tk,numpy,PIL.Image
    import locations,resources
    print('Steam 客户端',c.STEAM)
    print('CS:GO 目录',c.BASE)
    print('默认显示','1400×1050 全屏' if locations.full_supported() else '1280×720 窗口')
    if (ROOT/'runtime').is_dir() and not all(Path(m.__file__).resolve().is_relative_to(ROOT) for m in (numpy,PIL.Image,tk,c,p,desk,resources)):
        raise RuntimeError('未加载随附的本地组件')
    if not os.access(c.CS,os.W_OK):raise RuntimeError('当前账号没有游戏文件夹的写入权限。')
    from session_lock import holding
    with holding('prepare'):
        p.preflight()
        store=desk.DisplaySession()
        store._usable()
        root=tk.Tk()
        root.withdraw()
        try:
            desk.install(root,store,desk.app.build(root,store))
            root.update_idletasks()
        finally:root.destroy()
        p.ct_defaults(True,True)
        p._prepare('all',gloves=any(k=='glove' for k in desk.shared(store)))
    for mode in p.USP_MODES:
        if c.exists(p.server_cfg(mode)):print('已有同名配置，USP-S 开关不可用',p.server_cfg(mode))
    if 'steam.exe' not in c.current():print('启动游戏前请先登录 Steam。')
    print('自检通过。没有启动游戏，也没有写入游戏目录。')

if __name__=='__main__':
    action=sys.argv[1] if len(sys.argv)>1 else 'open'
    try:main(action)
    except Exception as exc:
        message=str(exc) or type(exc).__name__
        if (APP/'active-session.json').exists():
            message+='\n请先确认游戏已完全退出，再用本文件夹的「恢复原版.cmd」。'
        if action=='open':
            ctypes.windll.user32.MessageBoxW(None,message,'CSGO 本地换肤',0x10)
        else:print('未完成',message)
        sys.exit(1)
