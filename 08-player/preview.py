"""Single local listen-server session. Only touches the build matched by INDEX_SHA."""
import os,sys,json,time,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import common as c
from common import check,sha,read,create,require,exists,regular,HOME,APP,STEAM,INDEX_SHA
from atomic_io import cleanup_sidecars
from session_lock import holding
BASE=c.BASE
STATE=HOME/'active-session.json'
INVENTORY=APP/'local/inventory.json'
def files():
    cs=BASE/'csgo'
    overlay=BASE/'csgo_tempcontent'
    check(BASE.resolve()==BASE and cs.resolve()==cs,'游戏目录路径异常')
    return (cs/'pak01_dir.vpk',cs/'desk7-original.backup',cs/'desk7-index.stage',overlay,
            dict(script=overlay/'scripts/vscripts/mapspawn.nut',d7ak=overlay/'materials/desk7/d7ak.vtf',d7knife=overlay/'materials/desk7/d7knife.vtf'))
def idle():
    check(not {'csgo.exe','cs2.exe'} & c.current(),'请先完整退出游戏')
STOCK_ITEMS='510e09b68a01d88edba2342972960025fd6484aaaa58365fcf47d8513de79623'
ITEM_HASHES={
    (True,False):'187524c5d87033449072bb51c2091867c1b85571688a983b4f1437c842ed5bbc',
    (False,True):'10bf2cde526eaf7959eb408ec004eb436953ae1738b633f858302c1cb9cf3e93',
    (True,True):'d6c4a34cfa09da2966a200c4de364a770b041f75863a4c9bf6ba5c9c8fd470d9',
}
CT_MODES=('all','allguns','ct','ctboth')
def ct_defaults(m4,usp):
    import re
    raw=read(item_files()[0])
    check(sha(raw)==STOCK_ITEMS,'物品定义版本已变，请重新核对 CT 栏位')
    output=raw
    line=b'\t\t\t"default_slot_item"\t\t"1"\r\n'
    slots=[]
    if m4:slots.append((b'rifle1',[(16,b'weapon_m4a1'),(60,b'weapon_m4a1_silencer')]))
    if usp:slots.append((b'secondary0',[(32,b'weapon_hkp2000'),(61,b'weapon_usp_silencer')]))
    for name,weapons in slots:
        slot=b'\t\t\t"item_sub_position"\t\t"'+name+b'"'
        for i,(mid,entity) in enumerate(weapons):
            hits=re.findall(rb'^\t\t"'+str(mid).encode()+rb'"\s*\{\s*"name"\s*"'+entity+rb'".*?^\t\t\}',raw,re.M|re.S)
            check(len(hits)==1,'武器定义不唯一')
            part=hits[0]
            check(part.count(slot)==1 and part.count(line)==1-i,'CT 默认栏位不匹配')
            modified=part.replace(line,b'') if not i else part.replace(slot,line+slot)
            output=output.replace(part,modified,1)
    check(len(output)==len(raw) and sha(output)==ITEM_HASHES[m4,usp],'CT 栏位校验失败')
    return output

def item_files():
    folder=BASE/'csgo/scripts/items'
    check(folder.resolve()==folder,'物品定义目录异常')
    return folder/'items_game.txt',folder/'desk8-items.backup',folder/'desk8-items.stage'

def apply_items(data):
    expected=sha(data)
    check(expected in ITEM_HASHES.values(),'CT 设置校验失败')
    src,bak,tmp=item_files()
    require(src,STOCK_ITEMS)
    create(bak,read(src))
    require(bak,STOCK_ITEMS)
    create(tmp,data)
    require(tmp,expected)
    idle()
    require(src,STOCK_ITEMS)
    os.replace(tmp,src)
    require(src,expected)
    print('本局 CT 默认武器已按所选栏位切换。',flush=True)

def restore_items(meta):
    expected=meta.get('digest',ITEM_HASHES[True,False])
    check(expected in ITEM_HASHES.values(),'会话的 CT 设置校验失败')
    src,bak,tmp=item_files()
    if sha(read(src))==expected:
        require(bak,STOCK_ITEMS)
        for n in range(15):
            try:
                require(src,expected)
                os.replace(bak,src)
                break
            except PermissionError:
                if n==14:raise
                time.sleep(.5)
        os.utime(src,ns=(meta['atime'],meta['mtime']))
    require(src,STOCK_ITEMS)
    for path,h in [(bak,STOCK_ITEMS),(tmp,expected)]:
        if exists(path):
            require(path,h)
            path.unlink()
    print('items_game.txt 原版 SHA-256 已恢复。',flush=True)

def preflight():
    idle()
    cleanup_sidecars(HOME, ('active-session', 'shared-looks'))
    cleanup_sidecars(HOME, ('shared-looks',), suffixes=('.stage',))
    p,bak,tmp,overlay,paths=files()
    cleanup_sidecars(p.parent, ('desk7-original.backup', 'desk7-index.stage', 'pak01_dir.vpk'))
    cleanup_sidecars(item_files()[0].parent, ('desk8-items.backup', 'desk8-items.stage', 'items_game.txt'))
    for f in [STATE,*item_files()[1:],bak,tmp,overlay,p.parent/'desk6-original.backup']:
        check(not exists(f),'已有测试或临时文件，请先恢复 '+f.name)
    check(sha(read(p))==INDEX_SHA,'游戏版本不匹配，或有其他预览尚未恢复。请先退出其他版本，确认使用与本程序一致的 CS:GO。')
    require(BASE/'csgo.exe','de96c3b37e3aaedcf4d6a24c5f6c30acd60f3593e8d452dd9857d682ea3fb114')
    require(p.parent/'gameinfo.txt','af6a607e3ff53d75077b588873796387fbd1d9f44ec8ad450e8a5acad776dbaa')
    require(p.parent/'scripts/vscripts/mapspawn.nut','825b0b88afefea70009e854e194d051764935fcd1ace04338bfd3428ef37c635')
    regular(STEAM)
def prepare(mode,gloves=False):
    from finish import build,variable_texture
    with holding('prepare'):
        return _prepare(mode, gloves)

def _prepare(mode,gloves=False):
    from finish import build,variable_texture
    preflight()
    p=files()[0]
    stamp,items=c.snapshot(INVENTORY,mode,gloves)
    old=read(p)
    new,extra=build(old,items)
    from gloves import TYPES
    check(not extra,'直接预览不应写入附加脚本')
    c.check_stamp(INVENTORY,mode,stamp)
    print('预览检查通过，目标记录数',len(items),'配色纹理数',sum(i['model_id'] in TYPES or variable_texture(i['paint_id']) for i in items),flush=True)
    return stamp,old,new,extra
USP_CFG=b'echo [Desk8] CT starting pistol override\r\nmp_ct_default_secondary "weapon_usp_silencer"\r\nmp_ct_default_secondary\r\n'
USP_MODES=('casual','competitive','competitive2v2','deathmatch')
def server_cfg(mode='casual'):
    check(mode in USP_MODES,'无效的出生手枪模式')
    path=BASE/'csgo/cfg'/('gamemode_'+mode+'_server.cfg')
    check(path.resolve()==path,'本地配置路径不符')
    return path

def usp_config(token):
    check(isinstance(token,str) and len(token)==32 and all(ch in '0123456789abcdef' for ch in token),'临时配置标识异常')
    return b'// Local preview '+token.encode('ascii')+b'\r\n'+USP_CFG

def clean_usp(rec):
    if 'usp_token' in rec:
        data=usp_config(rec['usp_token'])
        modes=USP_MODES
    elif 'usp_cfg' in rec:
        check(rec['usp_cfg']==sha(USP_CFG),'临时配置记录异常')
        data,modes=USP_CFG,('casual',)
    else:return
    failed=[]
    for mode in modes:
        try:
            path=server_cfg(mode)
            if exists(path):
                require(path,sha(data))
                path.unlink()
        except (OSError,ValueError) as exc:failed.append(str(exc))
    check(not failed,'临时配置未完全清理：'+'，'.join(failed))
    print('临时 CT 出生配置已清理。',flush=True)

def stage(mode,m4=False,usp=False,gloves=False):
    with holding('preview'):
        return _stage(mode, m4, usp, gloves)

def _stage(mode,m4=False,usp=False,gloves=False):
    stamp,old,new,extra=_prepare(mode,gloves)
    p,bak,tmp,overlay,paths=files()
    st=regular(p)
    record={'schema':8,'base':INDEX_SHA,'preview':sha(new),'app':stamp,'mtime':st.st_mtime_ns,'atime':st.st_atime_ns,
            'artifacts':{k:sha(v) for k,v in extra.items()}}
    if m4 or usp:
        check(mode in CT_MODES,'仅双方或 CT 枪械模式可切换 CT 栏位')
        item_blob=ct_defaults(m4,usp)
        stat=regular(item_files()[0])
        record['items']=dict(atime=stat.st_atime_ns,mtime=stat.st_mtime_ns,digest=sha(item_blob))
    if usp:
        for game_mode in USP_MODES:
            cfg=server_cfg(game_mode)
            check(not exists(cfg),'本地已有 '+cfg.name+'，保留原文件，请取消 USP-S')
        record['usp_token']=os.urandom(16).hex()
    create(STATE,json.dumps(record).encode('ascii'))
    try:
        create(bak,old)
        os.utime(bak,ns=(st.st_atime_ns,st.st_mtime_ns))
        require(bak,INDEX_SHA)
        create(tmp,new)
        require(tmp,record['preview'])
        overlay.mkdir()
        for k,data in extra.items():
            f=paths[k]
            f.parent.mkdir(parents=True,exist_ok=True)
            check(f.resolve()==f,'临时目录发生变化')
            create(f,data)
            require(f,record['artifacts'][k])
        c.check_stamp(INVENTORY,mode,stamp)
        idle()
        require(p,INDEX_SHA)
        check(p.stat().st_ino==st.st_ino and p.stat().st_mtime_ns==st.st_mtime_ns,'原版文件已更新')
        os.replace(tmp,p)
        require(p,record['preview'])
        if usp:
            data=usp_config(record['usp_token'])
            for game_mode in USP_MODES:
                cfg=server_cfg(game_mode)
                create(cfg,data)
                require(cfg,sha(data))
        if m4 or usp:apply_items(item_blob)
        print('备份及本次预览索引均已核实。',flush=True)
    except BaseException:
        _restore()
        raise
def archive_config(folder):
    src=folder/'serverconfig.vdf'
    if not exists(src):return
    digest=sha(read(src))
    dest=STATE.parent/'local-records'
    check(dest.resolve()==dest,'留档路径错误')
    dest.mkdir(exist_ok=True)
    check(not dest.lstat().st_file_attributes&1024,'不能在重定向位置留档')
    dst=dest/('serverconfig-'+digest[:16]+'.vdf')
    if exists(dst):
        require(dst,digest)
        require(src,digest)
        src.unlink()
    else:
        create(dst,read(src))
        require(dst,digest)
        require(src,digest)
        src.unlink()
def clear_soundcache_dirs(overlay):
    # With audio enabled the game may create this empty tree in -tempcontent.
    # Only remove ordinary empty directories. Never traverse links or delete files.
    maps=overlay/'maps'
    cache=maps/'soundcache'
    for d in (overlay,maps,cache):
        if not exists(d) or d.lstat().st_file_attributes&1024 or not d.is_dir() or d.resolve()!=d:
            return
    if set(overlay.iterdir())!={maps} or set(maps.iterdir())!={cache}:return
    for d in (cache,maps,overlay):
        if any(d.iterdir()):return
        d.rmdir()

def restore():
    with holding('restore'):
        return _restore()

def _restore():
    idle()
    cleanup_sidecars(HOME, ('active-session', 'shared-looks'))
    p,bak,tmp,overlay,paths=files()
    cleanup_sidecars(p.parent, ('desk7-original.backup', 'desk7-index.stage', 'pak01_dir.vpk'))
    cleanup_sidecars(item_files()[0].parent, ('desk8-items.backup', 'desk8-items.stage', 'items_game.txt'))
    if not exists(STATE):
        require(p,INDEX_SHA)
        check(not exists(bak) and not exists(tmp),'遇到未配对的备份，请保留文件')
        clear_soundcache_dirs(overlay)
        print('原版索引正常，无待恢复会话。')
        return
    rec=json.loads(read(STATE))
    check(rec['schema']==8 and rec['base']==INDEX_SHA and set(rec['artifacts'])<=set(paths),'恢复记录不匹配')
    item_error=None
    if 'items' in rec or 'm4' in rec:
        try:restore_items(rec.get('items',rec.get('m4')))
        except Exception as exc:item_error=exc
    digest=rec['preview']
    check(isinstance(digest,str) and len(digest)==64 and digest!=INDEX_SHA,'索引记录错误')
    if sha(read(p))==digest:
        require(bak,INDEX_SHA)
        for n in range(15):
            try:
                require(p,digest)
                os.replace(bak,p)
                break
            except PermissionError:
                if n==14:raise
                time.sleep(1)
        os.utime(p,ns=(rec['atime'],rec['mtime']))
    require(p,INDEX_SHA)
    print('原版索引 SHA-256 已恢复。',flush=True)
    for f,h in [(tmp,digest),(bak,INDEX_SHA)]+[(paths[k],v) for k,v in rec['artifacts'].items()]:
        if exists(f):
            require(f,h)
            f.unlink()
    if exists(overlay):
        check(overlay.resolve()==overlay and not overlay.lstat().st_file_attributes&1024,'临时目录异常')
        archive_config(overlay)
        folders={overlay}|{x for k in rec['artifacts'] for x in paths[k].parents if x==overlay or overlay in x.parents}
        for d in sorted(folders,key=lambda x:-len(x.parts)):
            if exists(d) and d.resolve()==d and not d.lstat().st_file_attributes&1024 and not any(d.iterdir()):d.rmdir()
        clear_soundcache_dirs(overlay)
        if exists(overlay):print('保留了游戏生成的其他文件，重新预览前请检查临时目录。')
    clean_usp(rec)
    if item_error is not None:raise item_error
    STATE.unlink()
    print('恢复完成，现可关闭预览工具。',flush=True)
def launch(mode,windowed=False,m4=False,usp=False,gloves=False,*,progress=lambda state:None,cancel=None):
    with holding('preview'):
        return _launch(mode, windowed, m4, usp, gloves, progress=progress, cancel=cancel)

def _launch(mode,windowed=False,m4=False,usp=False,gloves=False,*,progress=lambda state:None,cancel=None):
    check('steam.exe' in c.current(),'请先登录 Steam')
    args=[str(STEAM),'-applaunch','4465480','-insecure','-tempcontent','-novid','-nojoy','-nohltv','-ip','127.0.0.1','-port','27065']
    from locations import full_supported
    windowed=windowed or not full_supported()
    args+=['-windowed','-w','1280','-h','720'] if windowed else ['-fullscreen','-w','1400','-h','1050']
    args+=['+sv_lan','1']
    check((BASE/'csgo.exe').is_file(),'未找到游戏，请确认 Steam 游戏库位置。')
    _stage(mode,m4,usp,gloves)
    try:
        idle()
        if cancel is not None and cancel.is_set():return 'cancelled'
        subprocess.Popen(args,cwd=STEAM.parent,creationflags=subprocess.CREATE_NO_WINDOW)
        progress('waiting')
        print('请从主菜单进入本地人机对局，选择 '+('T 或 CT' if c.MODES[mode][0]=='ALL' else c.MODES[mode][0])+'。正常买枪或拾取。请保持本工具运行，退出到桌面后自动恢复。',flush=True)
        limit=time.monotonic()+165
        stopping=None
        while 'csgo.exe' not in c.current():
            if cancel is not None and cancel.is_set():
                if stopping is None:stopping=time.monotonic()+2
                if time.monotonic()>=stopping:return 'cancelled'
            check(time.monotonic()<limit,'Steam 在 165 秒内没有启动游戏。请确认库中已停止启动，再重新预览。')
            time.sleep(1)
        progress('playing')
    finally:
        # A delayed Steam start can race a cancellation or timeout.
        while 'csgo.exe' in c.current():
            progress('playing')
            time.sleep(1)
        progress('restoring')
        _restore()
def cli(args,*,progress=None,cancel=None):
    if args==['--restore']:return restore()
    gloves='--gloves' in args
    if gloves:
        check(args.count('--gloves')==1 and args[0] in ('--check','--preview'),'手套选项无效')
        args=[a for a in args if a!='--gloves']
    m4,usp='--m4a1s' in args,'--usp' in args
    if m4 or usp:
        check(args[0]=='--preview' and all(args.count(x)<=1 for x in ('--m4a1s','--usp')),'CT 选项无效')
        args=[a for a in args if a not in ('--m4a1s','--usp')]
    check(len(args) in (1,2,3) and args[0] in ('--preview','--check'),'请选择预览、检查或恢复')
    mode=args[1] if len(args)>1 else 'guns'
    check(mode in c.MODES and (len(args)<3 or args[2]=='--windowed'),'不支持此模式')
    if args[0]=='--check':
        with holding('prepare'):
            return _prepare(mode,gloves)
    elif progress is None and cancel is None:return launch(mode,len(args)==3,m4,usp,gloves)
    else:return launch(mode,len(args)==3,m4,usp,gloves,progress=progress or (lambda state:None),cancel=cancel)
if __name__=='__main__':
    try:cli(sys.argv[1:])
    except (Exception,KeyboardInterrupt) as err:
        print('停止',err)
        if exists(STATE):print('请退出游戏后运行 restore.cmd，保留恢复记录与备份。')
        sys.exit(1)
