"""The desktop shortcut runs under pythonw, so status and errors need a real window."""
import sys, time, threading, queue
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
sys.path.insert(0,str(Path(__file__).resolve().parent))
import preview

def run(args):
    root=tk.Tk()
    root.title('CSGO 本地换肤 · 启动状态')
    root.resizable(False,False)
    events=queue.SimpleQueue()
    cancel=threading.Event()
    panel=ttk.Frame(root,padding=20)
    panel.pack()
    title=ttk.Label(panel,font=('Microsoft YaHei UI',12,'bold'))
    title.pack(anchor='w')
    info=ttk.Label(panel,wraplength=416,justify='left',width=58)
    info.pack(anchor='w',pady=(8,14))
    action=ttk.Button(panel)
    action.pack(anchor='e')
    status='preparing'
    since=time.monotonic()
    def close():
        if status=='waiting':
            if messagebox.askyesno('取消等待','请先在 Steam 点停止，确认游戏没有运行。现在恢复原文件吗？',parent=root,default='no'):
                if status=='waiting':
                    cancel.set()
                    show('cancelling')
        elif status=='error':root.destroy()
        else:root.iconify()
    def show(state,reason=''):
        nonlocal status,since
        status=state
        since=time.monotonic()
        heading,detail,button={
          'preparing':('正在准备本地预览','正在检查装备、生成贴图并备份原版资源。','最小化'),
          'waiting':('等待 Steam 启动游戏','如果已在 Steam 点了停止，请点击下方按钮取消等待并恢复原文件。','已在 Steam 停止，取消等待'),
          'cancelling':('正在确认游戏已停止','若游戏已启动，将等你手动退出后再恢复。','最小化'),
          'playing':('游戏已启动','请保持此窗口运行。完整退出游戏后将自动恢复原文件。','最小化'),
          'restoring':('正在恢复原文件','正在还原并核对资源，请稍候。','最小化'),
          'error':('未能完成预览',reason,'关闭')
        }[state]
        title.configure(text=heading)
        info.configure(text=detail)
        action.configure(text=button,command=close)
        if state=='error':root.deiconify();root.lift()
    def worker():
        try:
            preview.cli(['--preview',*args],progress=events.put,cancel=cancel)
        except Exception as exc:
            text=str(exc)
            if preview.STATE.exists():text+='\n请先检查是否有其他预览在运行。游戏和预览均已退出时，可用 恢复原版.cmd 恢复。'
            events.put(('error',text))
        else:events.put('done')
    def refresh():
        while not events.empty():
            event=events.get()
            if event=='done':
                root.destroy()
                return
            if isinstance(event,tuple):show(*event)
            elif event!=status:show(event)
        if status=='waiting':
            title.configure(text='等待 Steam 启动游戏  ·  %d 秒'%int(time.monotonic()-since))
        root.after(200,refresh)
    root.protocol('WM_DELETE_WINDOW',close)
    show('preparing')
    threading.Thread(target=worker,daemon=False).start()
    refresh()
    root.mainloop()

if __name__=='__main__':run(sys.argv[1:])
