"""Add team loadout shortcuts to the existing local inventory. Use its single atomic commit."""
from pathlib import Path
import sys,subprocess,os
import tkinter as tk
from tkinter import ttk,messagebox
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parent))
import common as c
import finish as f
import knife_catalog as knives
sys.path.insert(0,str(c.APP))
import app
from service import Item
from local_store import LocalSession
from ui.board import FONT,FG,MUTED,ACCENT
import gloves
MODELS,PAIRS=c.catalogue()
# Only complete in-game textures (styles 7/9) are offered for guns/knives.
# Gloves keep their existing local approximate preview.
VISIBLE={(m,p):v for (m,p),v in PAIRS.items()
         if m in gloves.TYPES or f.PAINTS[p]['style'] in (7,9)}
AVAILABLE={m for m,p in VISIBLE}
KROWS=[dict(x,name=MODELS[m]['name']) for (m,p),x in VISIBLE.items() if m in f.KNIVES]

class DisplaySession(LocalSession):
    """Filter views only. Backup, import and validation still use the full catalogue."""
    def rows(self,*args,**kwargs):
        def visible(item):
            return item.equipped or (item.model_id,item.paint_id) in VISIBLE
        return tuple(r for r in super().rows(*args,**kwargs) if visible(self.get(r.uid)))
    def models(self):
        allowed=AVAILABLE | {i.model_id for i in self._items.values() if i.equipped}
        return tuple(m for m in super().models() if m['model_id'] in allowed)
    def finishes(self,model_id):
        # An older backup may contain an equipped item outside the current selection.
        worn={i.paint_id for i in self._items.values() if i.equipped and i.model_id==model_id}
        return tuple(v for v in super().finishes(model_id)
                     if (model_id,v['paint_id']) in VISIBLE or v['paint_id'] in worn)
def equipped(api,team='T'):
    return {i.model_id:i for i in (api.get(r.uid) for r in api.rows()) if team in i.equipped}
def shared(api):
    rows=[vars_as_row(api.get(r.uid)) for r in api.rows()]
    return c.shared_items(rows,c.overrides())
def vars_as_row(i):
    return dict(model_id=i.model_id,paint_id=i.paint_id,seed=i.seed,equipped=i.equipped)
def label(row):
    mid,pid=row['model_id'],row['paint_id']
    return MODELS[mid]['name']+' · '+PAIRS[mid,pid]['finish']+' #'+str(pid)
def describe(i):
    if not i:return '未装备'
    return MODELS[i.model_id]['name']+'  ·  '+PAIRS[i.model_id,i.paint_id]['finish']+'   #'+str(i.paint_id)
def options(mid):
    if mid in gloves.TYPES:
        return [dict(v,hint='本地近似预览') for (m,p),v in PAIRS.items() if m==mid]
    rows=knives.options(KROWS,mid)['rows'] if mid in f.KNIVES else c.guns.gun_options(VISIBLE,mid)
    return [dict(v,hint='内置贴图') for v in rows]
def plan(api,mid,pid,team='T'):
    c.check((mid in f.GUNS or mid in f.KNIVES or mid in gloves.TYPES) and (mid,pid) in PAIRS and team in MODELS[mid]['teams'],'未找到这个组合')
    # Writes must include hidden inventory entries too.
    pool=dict(api._items)
    same=next((i for i in pool.values() if i.model_id==mid and i.paint_id==pid and team in i.equipped),None)
    if same:return None,'已经装备'
    same=next((i for i in pool.values() if i.model_id==mid and i.paint_id==pid),None)
    old=next((i for i in pool.values() if team in i.equipped and MODELS[i.model_id]['slot']==MODELS[mid]['slot']),None)
    if old:pool[old.uid]=replace(old,equipped=tuple(t for t in old.equipped if t!=team))
    x=PAIRS[mid,pid]
    if same:
        target=replace(same,equipped=tuple(t for t in ('T','CT') if t==team or t in same.equipped))
        note='装备库存中已有的 #'+target.uid+'，保留它的磨损和模板。'
    elif old and old.model_id==mid and set(old.equipped)=={team}:
        wear=max(x['minimum'],min(old.wear,x['maximum']))
        target=replace(old,paint_id=pid,wear=wear)
        note='更新 #'+old.uid+' 的涂装，保留原编号、昵称和模板。'
        if wear!=old.wear:note+='磨损将调至 '+str(wear)+'。'
    else:
        used=set(pool)|set(api.source.items)
        uid=max([9000]+[int(k) for k in used])+1
        if uid>9999999999999999:uid=next(i for i in range(9001,9002+len(used)) if str(i) not in used)
        target=Item(str(uid),mid,pid,'',x['minimum'],0,None,(team,))
        note='新增一件本地模拟饰品，使用最低磨损和模板 0。'
    pool[target.uid]=target
    return pool,describe(target)+'\n\n'+note+'\n只调整 '+team+' 栏位，保存前自动备份。'
def install(root,api,view):
    import picker
    root.title('本地饰品库  ·  本地换肤')
    root.minsize(1050,650)
    root.geometry('1180x750')
    bg='#142334'
    bar=tk.Frame(view,bg=bg,padx=14,pady=10)
    bar.grid(row=6,column=0,sticky='ew',pady=(12,0))
    bar.grid_columnconfigure(1,weight=1)
    stat=tk.StringVar()
    mode=tk.StringVar(value='枪械 + 刀')
    side=tk.StringVar(value='双方')
    from locations import full_supported
    windowed=tk.BooleanVar(value=not full_supported())
    wear_gloves=tk.BooleanVar(value=False)
    glove_note=tk.StringVar()
    suppressed=tk.BooleanVar(value=False)
    usp_var=tk.BooleanVar(value=False)
    def button(label,col,cmd,highlight=False):
        b=tk.Button(bar,text=label,font=(FONT,10,'bold'),bg=ACCENT if highlight else '#263d52',
             activebackground='#6cd5ac',activeforeground='#0a1d21',fg='#0a1d21' if highlight else FG,
             padx=11,pady=5,bd=0,relief='flat',command=cmd,cursor='hand2')
        b.grid(row=0,column=col,padx=(0,8),sticky='ew')
        return b
    def current():
        side_name=side.get()
        if side_name=='双方':
            return {row['model_id']:row for row in shared(api).values()}
        return {mid:vars_as_row(i) for mid,i in equipped(api,side_name).items()}
    def sync():
        try:
            worn=current()
            selected=next((i for mid,i in worn.items() if mid in gloves.TYPES),None)
            glove_note.set(label(selected) if selected else '未选择手套')
            guns=sum(m in f.GUNS for m in worn)
            blade=next((MODELS[m]['name'] for m in worn if m in f.KNIVES),'未选刀具')
            stat.set(f'{guns} 把枪  ·  '+blade+('  ·  可换边' if side.get()=='双方' else ''))
        except Exception as exc:
            stat.set(str(exc))
        modes.configure(values=('枪械 + 刀','仅枪械','仅刀具'))
    def choose(is_knife=False,is_glove=False):
        try:
            team=side.get()
            snapshot=c.overrides() if team=='双方' else None
            worn=current()
            k=next((v for mid,v in worn.items() if mid in f.KNIVES),None)
            choices=[]
            if is_glove:
                old=next((v for mid,v in worn.items() if mid in gloves.TYPES),None)
                for m in sorted(gloves.TYPES):
                    a=MODELS[m]
                    choices.append(dict(paint_id=m,finish=a['name'],finish_en=a['english'],hint=str(len(options(m)))+' 款'))
                mid=picker.choose(root,team+' · 选择手套类型',choices,old['model_id'] if old else None)
            elif is_knife:
                for m in sorted(AVAILABLE.intersection(f.KNIVES)):
                    a=MODELS[m]
                    compatible=bool(k and k['paint_id'] in knives.shared(KROWS,k['model_id'],m))
                    hint='可沿用当前涂装' if compatible else str(len(options(m)))+' 款'
                    choices.append(dict(paint_id=m,finish=a['name'],finish_en=a['english'],hint=hint))
                mid=picker.choose(root,team+' · 选择刀型',choices,k['model_id'] if k else None)
                old=k
            else:
                if team=='双方':
                    rows=[MODELS[m] for m in sorted(f.GUNS,key=lambda x:(x not in c.RECOMMENDED,x))]
                else:
                    rows=c.guns.list_guns(MODELS,team)
                for a in rows:
                    m=a['model_id']
                    hint='已装 · '+PAIRS[m,worn[m]['paint_id']]['finish'] if m in worn else str(len(options(m)))+' 款'
                    choices.append(dict(paint_id=m,finish=a['name'],finish_en=a['english'],hint=hint))
                mid=picker.choose(root,team+'  ·  选择枪械',choices,None)
                old=worn.get(mid)
            if mid is None:return
            default=old['paint_id'] if old and (mid,old['paint_id']) in VISIBLE else None
            pid=picker.choose(root,MODELS[mid]['name']+'  ·  '+team+' 涂装',options(mid),default)
            if pid is None:return
            if team=='双方':
                if messagebox.askokcancel('保存双阵营外观',label(dict(model_id=mid,paint_id=pid))+'\n\n双方共用此外观。将保存到双阵营方案，保留原来的单阵营库存。',parent=root):
                    c.save_override(mid,pid,snapshot)
                    if is_glove:wear_gloves.set(True)
                    sync()
                return
            new,note=plan(api,mid,pid,team)
            if new is None:
                if is_glove:wear_gloves.set(True)
                messagebox.showinfo('当前选择',note,parent=root)
                return
            if messagebox.askokcancel('确认保存本地装备',note,parent=root):
                api._apply(new)
                if is_glove:wear_gloves.set(True)
                view.refresh()
                sync()
        except Exception as exc:messagebox.showerror('未更换装备',str(exc),parent=root)
    def start():
        try:
            team=side.get()
            chosen={'双方':('all','allguns','allknife'),'T':('both','guns','knife'),'CT':('ctboth','ct','ctknife')}[team][('枪械 + 刀','仅枪械','仅刀具').index(mode.get())]
            c.check(not {'csgo.exe','cs2.exe'}&c.current(),'请先完整退出当前游戏')
            c.check('steam.exe' in c.current(),'请先登录 Steam')
            c.check(not c.exists(c.HOME/'active-session.json'),'预览尚未结束。若已在 Steam 停止，请在启动状态窗口取消等待。若预览窗口已关闭且游戏已退出，请运行 恢复原版.cmd。')
            api._expected()
            _,items=c.snapshot(api.path,chosen,wear_gloves.get())
            display='\n'.join('     /     '.join(label(v) for v in items[i:i+2]) for i in range(0,len(items),2))
            note=('同一局可选 T 或 CT，共用枪同款。' if team=='双方' else '本局请选择 '+team+'。')+'枪械按正常规则购买或拾取。'
            m4=suppressed.get() and team!='T' and c.MODES[chosen][1]
            usp=usp_var.get() and team!='T' and c.MODES[chosen][1]
            if m4 or usp:
                weapons='、'.join(name for include,name in [(m4,'M4A1-S'),(usp,'USP-S')] if include)
                note+='\n本局 CT 默认武器切换为 '+weapons+'。将完整备份并临时修改 items_game.txt，退出后还原校验。'
            if usp:note+='\n临时设置休闲、竞技、搭档和标准死斗的 CT 默认手枪，含人机。随机配枪或升级武器仍按模式规则发放。'
            if wear_gloves.get():note+='\n手套为第一人称近似预览，两个阵营共用本次选择。'
            if c.MODES[chosen][2]:
                note+='\n默认刀直接显示所选第一人称刀型，出生后可立即按 3。军备竞赛金刀保持原样。'
            display_mode='1280×720 窗口' if windowed.get() else '1400×1050 (4:3) 全屏'
            note=display_mode+'启动，进入主菜单后请选择本地人机对局。\n'+note
            if not messagebox.askokcancel('仅限本机人机预览',display+'\n\n'+note+'\n\n将备份并临时替换 CS:GO 资源索引。保持预览工具打开，完整退出后自动恢复。',parent=root):return
            cmd=[sys.executable,'-I','-B','-X','utf8','-u',str(c.HOME/'run_ui.py'),chosen]
            if m4:cmd.append('--m4a1s')
            if usp:cmd.append('--usp')
            if wear_gloves.get():cmd.append('--gloves')
            if windowed.get():cmd.append('--windowed')
            subprocess.Popen(cmd,cwd=c.HOME,creationflags=subprocess.CREATE_NEW_CONSOLE)
        except Exception as exc:messagebox.showwarning('暂时无法预览',str(exc),parent=root)
    teams=ttk.Combobox(bar,values=('双方','T','CT'),width=6,textvariable=side,state='readonly')
    teams.grid(row=0,column=0,padx=(0,12),ipady=4)
    tk.Label(bar,textvariable=stat,bg=bg,fg=FG,font=(FONT,10),anchor='w',wraplength=168,justify='left').grid(row=0,column=1,sticky='ew')
    button('换枪与涂装',2,choose)
    knife_button=button('换刀与涂装',3,lambda:choose(True))
    modes=ttk.Combobox(bar,width=10,textvariable=mode,state='readonly')
    modes.grid(row=0,column=4,padx=(0,10),ipady=4)
    side.trace_add('write',lambda *_:sync())
    view.total.trace_add('write',lambda *_:sync())
    tk.Checkbutton(bar,text='窗口',variable=windowed,bg=bg,activebackground=bg,fg=MUTED,activeforeground=FG,selectcolor='#233243',font=(FONT,10)).grid(row=0,column=5,padx=(0,10))
    opt=tk.Checkbutton(bar,text='M4A1-S',variable=suppressed,bg=bg,activebackground=bg,fg=FG,activeforeground=FG,selectcolor='#233243',font=(FONT,10))
    opt.grid(row=0,column=6,padx=(0,8))
    pistol=tk.Checkbutton(bar,text='USP-S',variable=usp_var,bg=bg,activebackground=bg,fg=FG,activeforeground=FG,selectcolor='#233243',font=(FONT,10))
    pistol.grid(row=0,column=7,padx=(0,6))
    def switch(*_):
        enabled=side.get()!='T' and mode.get()!='仅刀具'
        if not enabled:
            suppressed.set(False)
            usp_var.set(False)
        pistol.configure(state='normal' if enabled else 'disabled')
        opt.configure(state='normal' if enabled else 'disabled')
    side.trace_add('write',switch)
    mode.trace_add('write',switch)
    switch()
    button('启动预览',8,start,True)
    strip=tk.Frame(bar,bg=bg)
    strip.grid(row=1,column=0,columnspan=9,sticky='ew',pady=(8,0))
    tk.Checkbutton(strip,text='启用手套',variable=wear_gloves,bg=bg,activebackground=bg,fg=FG,activeforeground=FG,selectcolor='#233243',font=(FONT,10,'bold')).pack(side='left')
    tk.Button(strip,text='选择手套与涂装',font=(FONT,10),bg='#263d52',activebackground='#6cd5ac',fg=FG,activeforeground='#0a1d21',padx=11,pady=4,bd=0,relief='flat',command=lambda:choose(is_glove=True),cursor='hand2').pack(side='left',padx=(12,14))
    tk.Label(strip,textvariable=glove_note,font=(FONT,10),fg=ACCENT,bg=bg).pack(side='left')
    tk.Label(strip,text='第一人称本地预览  ·  不影响真实库存',font=(FONT,9),fg=MUTED,bg=bg).pack(side='right')
    sync()
    return bar
def main():
    root=tk.Tk()
    root.withdraw()
    try:
        api=DisplaySession()
        if not app.recover(root,api):root.destroy();return
        view=app.build(root,api)
        install(root,api,view)
    except Exception as e:
        messagebox.showerror('启动失败',str(e),parent=root)
        root.destroy()
        return
    root.deiconify()
    root.mainloop()
if __name__=='__main__':main()
