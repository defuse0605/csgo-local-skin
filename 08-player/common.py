"""File and catalogue boundaries for the local preview."""
from pathlib import Path
import csv,hashlib,io,json,os,stat,subprocess,sys
HOME=Path(__file__).resolve().parent
ROOT=HOME.parent
APP=ROOT/'04-local-inventory'
from locations import locate
from atomic_io import write_bytes, cleanup_sidecars
STEAM,BASE=locate()
CS=BASE/'csgo'
INDEX_SHA='a9ffaa07380d70e1b4362007cf50351c25844905e200c0e6c20c7d10cfe1364a'
CAT_SHA='d05682dbfdd15f62f4b1e09d37bb0f3fe5284f969f15db1dd08ddc338785b0b3'
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def exists(p):return os.path.lexists(p)
def regular(p):
    st=p.lstat()
    check(p.resolve()==p and st.st_nlink==1 and not (st.st_file_attributes&1024) and stat.S_ISREG(st.st_mode),'路径异常 '+p.name)
    return st
def read(p):
    limit=42 if p.name in ('pak01_dir.vpk','desk7-index.stage') else 16
    check(regular(p).st_size<=limit*1024*1024,'文件过大 '+p.name)
    return p.read_bytes()
def create(p,raw):
    # Exclusive create: write a sibling temp, fsync, then replace. Never leave a
    # half-written destination that later code could treat as valid.
    write_bytes(p, raw, exclusive=True)
def require(p,digest):
    check(sha(read(p))==digest,'文件校验不匹配，请保留现场 '+p.name)
def current():
    exe=Path(os.environ['SystemRoot'])/'System32/tasklist.exe'
    out=subprocess.check_output([str(exe),'/fo','csv','/nh'],creationflags=subprocess.CREATE_NO_WINDOW)
    names={r[0].lower() for r in csv.reader(io.StringIO(out.decode('mbcs','replace'))) if r}
    check('tasklist.exe' in names,'无法确认游戏运行状态')
    return names
def catalogue():
    b=read(APP/'data/catalog.json')
    check(sha(b)==CAT_SHA,'APP 目录版本不匹配')
    d=json.loads(b)
    return {m['model_id']:m for m in d['models']},{(f['model_id'],f['paint_id']):f for f in d['finishes']}
require(HOME/'gun_loadout.py','a04d4b8c09567989aeda0062c9c00208f75bd38792895bf072543fed59b5c1ea')
import gun_loadout as guns

# Shared profile contains only explicit appearance overrides, never real inventory data.
RECOMMENDED={7: 921, 8: 455, 9: 344, 10: 919, 11: 438, 13: 661, 16: 309, 17: 433, 19: 359, 23: 810, 24: 556, 26: 508, 33: 696, 34: 734, 38: 597, 39: 1151, 40: 624, 60: 984}
PROFILE=HOME/'shared-looks.json'
MODES={'guns':('T',True,False),'ct':('CT',True,False),'both':('T',True,True),
       'knife':('T',False,True),'ctboth':('CT',True,True),'ctknife':('CT',False,True),
       'all':('ALL',True,True),'allguns':('ALL',True,False),'allknife':('ALL',False,True)}
def overrides():
    if not exists(PROFILE):return {}
    data=json.loads(read(PROFILE))
    models,pairs=catalogue()
    check(type(data) is dict and len(data)<=36,'双阵营设置错误')
    for k,pair in data.items():
        check(type(pair) is list and len(pair)==2 and all(type(n) is int for n in pair) and tuple(pair) in pairs,'双阵营涂装无效')
        m=pair[0]
        check(k==(models[m]['category'] if models[m]['category']!='gun' else str(m)) and models[m]['category'] in ('gun','knife','glove'),'双阵营装备类型错误')
    return data

def save_override(mid,pid,expected):
    models,pairs=catalogue()
    check(type(mid)==type(pid)==int and (mid,pid) in pairs and models[mid]['category'] in ('gun','knife','glove'),'涂装无效')
    key=models[mid]['category'] if models[mid]['category']!='gun' else str(mid)
    changed=dict(expected)
    changed[key]=[mid,pid]
    cleanup_sidecars(HOME, ('shared-looks',), suffixes=('.tmp', '.stage'))
    buf=json.dumps(changed,sort_keys=True,indent=2).encode()
    check(overrides()==expected,'双阵营设置已变化，请重新选择')
    if exists(PROFILE):
        old=read(PROFILE)
        folder=HOME/'local-records'
        check(folder.resolve()==folder,'留档目录异常')
        folder.mkdir(exist_ok=True)
        copy=folder/('shared-'+sha(old)[:16]+'.json')
        if not exists(copy):create(copy,old)
        require(copy,sha(old))
    write_bytes(PROFILE, buf, exclusive=False)
    require(PROFILE, sha(buf))

def shared_items(rows,custom):
    models,pairs=catalogue()
    selected={}
    def key(mid):return models[mid]['category'] if models[mid]['category']!='gun' else str(mid)
    for side in ('CT','T'):
        for row in rows:
            mid=row['model_id']
            if side in row['equipped'] and models[mid]['category'] in ('gun','knife','glove'):
                selected[key(mid)]=dict(row)
    for mid,pid in RECOMMENDED.items():
        selected.setdefault(str(mid),dict(model_id=mid,paint_id=pid,seed=0))
    for slot,(mid,pid) in custom.items():
        prior=selected.get(slot,{})
        selected[slot]=dict(model_id=mid,paint_id=pid,seed=prior.get('seed',0) if prior.get('model_id')==mid else 0)
    check(all((i['model_id'],i['paint_id']) in pairs for i in selected.values()),'双阵营清单无效')
    return selected

def snapshot(file,mode,gloves=False):
    check(mode in MODES,'预览模式错误')
    team,has_guns,has_knife=MODES[mode]
    models,pairs=catalogue()
    raw=read(file)
    doc=json.loads(raw)
    data=doc['data']
    check(data['schema']==1 and doc['sha256']==sha(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()),'库存格式或摘要不正确')
    got={}
    uids=set()
    for i in data['items']:
        mid,pid=i['model_id'],i['paint_id']
        check(type(mid)==type(pid)==int and (mid,pid) in pairs and i['uid'] not in uids,'库存物品无效或重复')
        uids.add(i['uid'])
        f=pairs[mid,pid]
        check(type(i['seed'])==int and 0<=i['seed']<=1000 and type(i['wear']) in (float,int) and f['minimum']<=i['wear']<=f['maximum'],'模板或磨损无效')
        check(type(i['equipped'])==list and len(set(i['equipped']))==len(i['equipped']) and set(i['equipped'])<=set(models[mid]['teams']),'阵营错误')
        if team!='ALL' and team in i['equipped']:
            slot=models[mid]['slot']
            check(slot not in got,'阵营栏位冲突')
            got[slot]=i
    planned=guns.plan_guns(models,pairs,data['items'],'T' if team=='ALL' else team)
    if team=='ALL':
        custom=overrides()
        got=shared_items(data['items'],custom)
        chosen=[v for v in got.values() if models[v['model_id']]['category']=='gun']
    else:
        by_mid={i['model_id']:i for i in got.values()}
        chosen=[by_mid[i['model_id']] for i in planned]
    items=sorted(chosen,key=lambda i:i['model_id']) if has_guns else []
    if has_guns:check(items,'请先装备枪械涂装')
    if has_knife:
        blade=next((i for i in got.values() if models[i['model_id']]['category']=='knife'),None)
        check(blade is not None,'请先装备刀具，或选择仅枪械')
        items.append(dict(blade,preview_team=team))
    if gloves:
        glove=next((i for i in got.values() if models[i['model_id']]['category']=='glove'),None)
        check(glove is not None,'请先选择手套款式')
        items.append(glove)
    for i in items:
        mid,pid=i['model_id'],i['paint_id']
        print(team+' ·',models[mid]['name'],pairs[mid,pid]['finish'],'#'+str(pid),flush=True)
    result=sha(raw) if team!='ALL' else sha(raw+json.dumps(custom,sort_keys=True).encode())
    return result,items

def check_stamp(file,mode,stamp):
    raw=read(file)
    if MODES[mode][0]=='ALL':
        raw+=json.dumps(overrides(),sort_keys=True).encode()
    check(sha(raw)==stamp,'装备设置发生变化，请重新启动预览')
