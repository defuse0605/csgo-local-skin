"""公共界面骨架。筛选控制器在 ui/inventory.py。"""
from tkinter import ttk
import tkinter as tk
from contract import InventoryAPI, KINDS, TEAMS

BG, PANEL, LINE = "#101720", "#192431", "#324356"
FG, MUTED, ACCENT = "#edf3fa", "#a9b9ca", "#83e7c0"
FONT = "Microsoft YaHei UI"


def setup_style(parent):
    style = ttk.Style(parent)
    style.theme_use("clam")
    style.configure("Inv.Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=FG, rowheight=44, borderwidth=0, font=(FONT,10))
    style.map("Inv.Treeview", background=[("selected","#214942")],
              foreground=[("selected","#dafff2")])
    style.configure("Inv.Treeview.Heading", background="#233243", foreground=MUTED,
                    borderwidth=0, relief="flat", padding=(6,10), font=(FONT,9,"bold"))
    style.map("Inv.Treeview.Heading",background=[("active","#2f4153")])
    style.configure("Inv.TCombobox",padding=(8,6),arrowsize=12,arrowcolor=ACCENT,
                    background=PANEL,bordercolor=LINE,lightcolor=LINE,darkcolor=LINE)
    style.map("Inv.TCombobox",fieldbackground=[("readonly",PANEL)],
              foreground=[("readonly",FG)],selectbackground=[("readonly",PANEL)],
              selectforeground=[("readonly",FG)])


class InventoryBase(tk.Frame):
    def __init__(self, parent, api: InventoryAPI):
        super().__init__(parent, bg=BG)
        self.api = api
        setup_style(self)
        self.columnconfigure(0,weight=1)
        self.rowconfigure(3,weight=1)
        self.keyword = tk.StringVar(self,"")
        self.kind = tk.StringVar(self,"全部")
        self.team = tk.StringVar(self,"全部")
        self.total = tk.StringVar(self,"0 件")
        self.detail = tk.StringVar(self,"")
        self.row_by_id = {}

        top = tk.Frame(self,bg=BG)
        self.header = top
        top.grid(row=0,column=0,sticky="ew",pady=(0,20))
        tk.Frame(top,bg=ACCENT,width=4,height=32).pack(side="left",padx=(0,12))
        tk.Label(top,text="本地饰品库",font=(FONT,21,"bold"),bg=BG,fg=FG).pack(side="left")
        tk.Label(top,textvariable=self.total,font=(FONT,11),bg=BG,fg=MUTED).pack(side="left",padx=16)
        badge = "本地模拟 · 自动保存" if getattr(api,"auto_saved",False) else "离线演示   /   模拟数据"
        tk.Label(top,text=badge,font=(FONT,10),bg="#1b3935",
                 fg=ACCENT,padx=12,pady=6).pack(side="right")

        bar=tk.Frame(self,bg=BG)
        bar.grid(row=1,column=0,sticky="ew",pady=(0,18))
        bar.columnconfigure(0,weight=1)
        for index,caption in enumerate(("搜索名称、涂装或编号","类别","已装备阵营")):
            tk.Label(bar,text=caption,fg=MUTED,bg=BG,font=(FONT,9)).grid(row=0,column=index,sticky="w",pady=(0,5))
        wrap=tk.Frame(bar,bg=PANEL,highlightthickness=1,highlightbackground=LINE)
        wrap.grid(row=1,column=0,sticky="nsew",padx=(0,12))
        self.entry=tk.Entry(wrap,textvariable=self.keyword,fg=FG,bg=PANEL,insertbackground=ACCENT,
                            relief="flat",font=(FONT,11),width=12)
        self.entry.pack(fill="both",expand=True,padx=10,pady=5)
        for n,(attr,var,values) in enumerate((("kind_box",self.kind,KINDS),("team_box",self.team,TEAMS)),1):
            widget=ttk.Combobox(bar,textvariable=var,values=values,state="readonly",
                                width=11,font=(FONT,10),style="Inv.TCombobox")
            widget.grid(row=1,column=n,sticky="ns",padx=(0,12))
            setattr(self,attr,widget)
        self.reset_button=tk.Button(bar,text="重置筛选",bg="#314151",fg=FG,padx=14,
            activebackground=ACCENT,activeforeground=BG,relief="flat",font=(FONT,10),cursor="hand2")
        self.reset_button.grid(row=1,column=3,sticky="ns")

        pane=tk.Frame(self,bg=PANEL)
        pane.grid(row=3,column=0,sticky="nsew")
        pane.columnconfigure(0,weight=1)
        pane.rowconfigure(0,weight=1)
        cols=(("uid","编号",68),("kind","类别",58),("model","款式",132),("finish","涂装",157),
              ("name","自定义名称",106),("teams","已装备",92),("wear","磨损",84))
        self.table=ttk.Treeview(pane,show="headings",selectmode="browse",height=5,
                                columns=tuple(c[0] for c in cols),style="Inv.Treeview")
        for key,caption,width in cols:
            self.table.heading(key,text=caption,anchor="w")
            self.table.column(key,width=width,minwidth=50,anchor="w")
        scroll=ttk.Scrollbar(pane,orient="vertical",command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.grid(row=0,column=0,sticky="nsew")
        scroll.grid(row=0,column=1,sticky="ns")
        self.empty=tk.Label(pane,text="没有匹配的饰品，请调整筛选条件",fg=MUTED,bg=PANEL,font=(FONT,12))
        self.table.bind("<<TreeviewSelect>>",self._select)
        tk.Label(self,textvariable=self.detail,font=(FONT,10),fg=ACCENT,bg=BG,anchor="w",
                 justify="left",wraplength=810).grid(row=4,column=0,sticky="ew",pady=(16,0))

    def render(self, rows):
        selected=self.table.selection()
        self.table.delete(*self.table.get_children())
        self.row_by_id={row.uid:row for row in rows}
        self.total.set(f"{len(rows)} 件")
        for row in rows:
            sides=" / ".join(row.equipped) or "未装备"
            self.table.insert("", "end", iid=row.uid,values=(
                row.uid,row.kind,row.model,row.finish,row.nickname or "—",sides,f"{row.wear:.5f}"))
        if not rows:
            self.empty.place(relx=.5,rely=.55,anchor="center")
            self.detail.set("")
            return
        self.empty.place_forget()
        keep=selected[0] if selected and selected[0] in self.row_by_id else rows[0].uid
        self.table.selection_set(keep)
        self.table.see(keep)
        self._select()

    def _select(self,*_):
        keys=self.table.selection()
        row=self.row_by_id.get(keys[0]) if keys else None
        self.detail.set(f"#{row.uid}    {row.model}  ·  {row.finish}        模板 {row.seed}        磨损 {row.wear:.5f}" if row else "")
