"""Independent SEO Spider desktop workspace. Python + Tk, no external services."""
import csv, json, queue, threading, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from dataclasses import asdict
from collections import Counter
from crawler import Crawler, Page, RULES, FREE_LIMIT

VIEWS={
 'Internal': [('url','Address',390),('status','Status',70),('indexability','Indexability',155),('title','Title',250),('depth','Depth',70),('words','Words',70)],
 'Response Codes':[('url','Address',390),('status','Status Code',100),('redirect','Redirect URL',260),('ms','Response ms',100),('error','Error',220)],
 'Page Titles':[('url','Address',390),('title','Title',360),('indexability','Indexability',160)],
 'Meta Description':[('url','Address',390),('description','Meta Description',500)],
 'H1':[('url','Address',390),('h1','H1',380),('h1_count','Count',70)],
 'H2':[('url','Address',390),('h2','H2',450)],
 'Canonicals':[('url','Address',390),('canonical','Canonical',390),('indexability','Indexability',150)],
 'Directives':[('url','Address',390),('robots','Robots Directives',350),('indexability','Indexability',160)],
 'Images':[('url','Source page',450),('missing_alt','Images Missing Alt',150)],
 'Content':[('url','Address',390),('words','Word Count',100),('bytes','Bytes',100),('lang','Language',100)],
 'External':[('url','Source page',390),('external','Discovered external links (not fetched)',480)],
}

def safe_csv(v):
    s=' | '.join(map(str,v)) if isinstance(v,list) else str(v)
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('Independent SEO Spider • 0.1'); self.geometry('1440x880'); self.minsize(1000,620); self.pages=[]; self.visible=[]; self.events=queue.Queue(); self.worker=None; self.issue=None; self.view='Internal'; self.sort_key=None; self.reverse=False
        self.configure(bg='#eef1f4'); style=ttk.Style(self); style.theme_use('clam'); style.configure('Treeview',rowheight=25,background='#ffffff',fieldbackground='#ffffff',foreground='#263342'); style.configure('Treeview.Heading',background='#e5eaf0',foreground='#172839',padding=5); style.map('Treeview',background=[('selected','#cce6e2')],foreground=[('selected','#132d30')]); style.configure('TButton',padding=6); style.configure('TNotebook.Tab',padding=(8,6)); style.configure('TFrame',background='#eef1f4'); style.configure('TLabel',background='#eef1f4',foreground='#253445')
        men=tk.Menu(self); f=tk.Menu(men,tearoff=0); f.add_command(label='Open crawl…',command=self.open); f.add_command(label='Save crawl…',command=self.save); f.add_command(label='Export filtered CSV…',command=self.export); f.add_separator(); f.add_command(label='Exit',command=self.close); men.add_cascade(label='File',menu=f); self.config(menu=men)
        top=ttk.Frame(self,padding=10); top.pack(fill='x'); ttk.Label(top,text='SEO SPIDER',font=('TkDefaultFont',15,'bold')).pack(side='left',padx=(0,12)); self.url=tk.StringVar(value='https://'); ttk.Entry(top,textvariable=self.url).pack(side='left',fill='x',expand=True); ttk.Label(top,text='Limit').pack(side='left',padx=(10,3)); self.limit=tk.StringVar(value=str(FREE_LIMIT)); ttk.Spinbox(top,from_=1,to=FREE_LIMIT,textvariable=self.limit,width=6).pack(side='left'); self.start_btn=ttk.Button(top,text='Start',command=self.start); self.start_btn.pack(side='left',padx=5); self.pause_btn=ttk.Button(top,text='Pause',command=self.toggle,state='disabled'); self.pause_btn.pack(side='left'); self.stop_btn=ttk.Button(top,text='Stop',command=self.stop,state='disabled'); self.stop_btn.pack(side='left',padx=5)
        self.status=tk.StringVar(value='Ready • Free edition: 2,000 URLs per crawl • Local processing'); ttk.Label(self,textvariable=self.status,padding=(10,5)).pack(fill='x'); self.progress=ttk.Progressbar(self,maximum=FREE_LIMIT); self.progress.pack(fill='x',padx=10,pady=(0,8))
        pan=ttk.Panedwindow(self,orient='horizontal'); pan.pack(fill='both',expand=True,padx=10,pady=(0,10)); left=ttk.Frame(pan); right=ttk.Frame(pan,padding=(8,0)); pan.add(left,weight=4); pan.add(right,weight=1)
        self.tabs=ttk.Notebook(left); self.tabs.pack(fill='x'); self.tab_names=list(VIEWS)
        for name in self.tab_names: self.tabs.add(ttk.Frame(self.tabs),text=name)
        self.tabs.bind('<<NotebookTabChanged>>',self.change_view)
        filterbar=ttk.Frame(left,padding=(0,6)); filterbar.pack(fill='x'); ttk.Label(filterbar,text='Filter').pack(side='left'); self.query=tk.StringVar(); ttk.Entry(filterbar,textvariable=self.query,width=26).pack(side='left',padx=5); self.query.trace_add('write',lambda *_:self.refresh()); self.status_filter=tk.StringVar(value='All'); c=ttk.Combobox(filterbar,state='readonly',textvariable=self.status_filter,values=['All','2xx','3xx','4xx','5xx','Blocked','Noindex'],width=11); c.pack(side='left'); c.bind('<<ComboboxSelected>>',lambda _:self.refresh()); ttk.Button(filterbar,text='Clear issue',command=self.clear_issue).pack(side='left',padx=5); ttk.Button(filterbar,text='Export',command=self.export).pack(side='right'); self.count=tk.StringVar(); ttk.Label(filterbar,textvariable=self.count).pack(side='right',padx=8)
        vert=ttk.Panedwindow(left,orient='vertical'); vert.pack(fill='both',expand=True); tableframe=ttk.Frame(vert); bottom=ttk.Frame(vert); vert.add(tableframe,weight=3); vert.add(bottom,weight=1)
        self.table=self.tree(tableframe); self.table.bind('<<TreeviewSelect>>',self.inspect)
        self.details=ttk.Notebook(bottom); self.details.pack(fill='both',expand=True); self.detail_widgets={}
        for name in ['URL Details','Inlinks','Outlinks','Issues']:
            frame=ttk.Frame(self.details); self.details.add(frame,text=name); widget=tk.Text(frame,height=8,wrap='word',font=('TkFixedFont',10),bg='#fff',fg='#253445',relief='flat'); scrollbar=ttk.Scrollbar(frame,command=widget.yview); widget.configure(yscrollcommand=scrollbar.set); scrollbar.pack(side='right',fill='y'); widget.pack(fill='both',expand=True); widget.configure(state='disabled'); self.detail_widgets[name]=widget
        ttk.Label(right,text='AUDIT OVERVIEW',font=('TkDefaultFont',11,'bold')).pack(anchor='w',pady=(4,8)); self.summary=tk.StringVar(value='No crawl yet'); ttk.Label(right,textvariable=self.summary,wraplength=280).pack(anchor='w',pady=(0,10)); ttk.Label(right,text='Issues • click to filter',font=('TkDefaultFont',10,'bold')).pack(anchor='w'); side=ttk.Frame(right); side.pack(fill='both',expand=True); self.issues=self.tree(side); self.issues.configure(columns=('name','count'),show='headings'); self.issues.heading('name',text='Issue / priority'); self.issues.heading('count',text='URLs'); self.issues.column('name',width=245); self.issues.column('count',width=50,anchor='e'); self.issues.bind('<<TreeviewSelect>>',self.select_issue); self.remedy=tk.StringVar(value='Select an issue to see guidance.'); ttk.Label(right,textvariable=self.remedy,wraplength=280).pack(anchor='w',pady=8)
        self.protocol('WM_DELETE_WINDOW',self.close); self.refresh(); self.after(150,self.poll)
    def tree(self,parent):
        parent.rowconfigure(0,weight=1); parent.columnconfigure(0,weight=1); tree=ttk.Treeview(parent,show='headings',selectmode='browse'); y=ttk.Scrollbar(parent,orient='vertical',command=tree.yview); x=ttk.Scrollbar(parent,orient='horizontal',command=tree.xview); tree.configure(yscrollcommand=y.set,xscrollcommand=x.set); tree.grid(row=0,column=0,sticky='nsew'); y.grid(row=0,column=1,sticky='ns'); x.grid(row=1,column=0,sticky='ew'); return tree
    def start(self):
        if self.worker and self.worker.is_alive(): return
        if not messagebox.askyesno('Crawl authorization','Only crawl a website you own or have permission to audit. Continue?'): return
        try:
            n=int(self.limit.get()); self.crawler=Crawler(self.url.get(),n,callback=lambda p:self.events.put(('page',p)))
        except Exception as e: messagebox.showerror('Invalid crawl settings',str(e)); return
        self.pages=[]; self.issue=None; self.progress.configure(maximum=self.crawler.limit,value=0); self.start_btn.configure(state='disabled'); self.pause_btn.configure(state='normal',text='Pause'); self.stop_btn.configure(state='normal'); self.refresh(); self.refresh_issues()
        def work():
            try: self.crawler.crawl(); self.events.put(('done',self.crawler.termination))
            except Exception as e: self.events.put(('done',str(e)))
        self.worker=threading.Thread(target=work,daemon=True); self.worker.start(); self.status.set('Crawling…')
    def poll(self):
        changed=False
        while True:
            try: event,data=self.events.get_nowait()
            except queue.Empty: break
            if event=='page': self.pages.append(data); changed=True; self.progress.configure(value=len(self.pages)); self.status.set(f'Crawling • {len(self.pages)} / {self.crawler.limit} URL records')
            elif event=='done': self.status.set(f'{data} • {len(self.pages)} URLs'); self.start_btn.configure(state='normal'); self.pause_btn.configure(state='disabled',text='Pause'); self.stop_btn.configure(state='disabled'); changed=True
        if changed: self.refresh(); self.refresh_issues()
        self.after(250,self.poll)
    def toggle(self):
        if self.crawler.pause.is_set(): self.crawler.pause.clear(); self.pause_btn.configure(text='Pause')
        else: self.crawler.pause.set(); self.pause_btn.configure(text='Resume'); self.status.set('Pausing…')
    def stop(self):
        if hasattr(self,'crawler'): self.crawler.stop.set(); self.status.set('Stopping…')
    def close(self): self.stop(); self.destroy()
    def change_view(self,event):
        self.view=self.tab_names[self.tabs.index('current')]; self.sort_key=None; self.refresh()
    def clear_issue(self): self.issue=None; self.remedy.set('Select an issue to see guidance.'); self.refresh()
    def select_issue(self,event):
        sel=self.issues.selection()
        if not sel: return
        self.issue=sel[0]; self.remedy.set(RULES[self.issue][2]); self.refresh()
    def refresh_issues(self):
        counts=Counter(i for p in self.pages for i in p.issues); self.issues.delete(*self.issues.get_children()); order={'High':0,'Warning':1,'Opportunity':2,'Info':3}; self.summary.set(f'{len(self.pages):,} URLs • {sum(p.indexability=="Indexable candidate" for p in self.pages):,} indexable candidates\n{sum(counts.values()):,} findings • {len(counts)} issue types')
        for issue,count in sorted(counts.items(),key=lambda x:(order[RULES[x[0]][0]],-x[1],x[0])): self.issues.insert('', 'end',iid=issue,values=(f'{RULES[issue][0]} · {issue}',count))
    def sort(self,key): self.reverse=not self.reverse if self.sort_key==key else False; self.sort_key=key; self.refresh()
    def refresh(self):
        if not hasattr(self,'table'): return
        cols=VIEWS[self.view]; self.table.configure(columns=[x[0] for x in cols]); self.table.delete(*self.table.get_children()); q=self.query.get().casefold(); sf=self.status_filter.get(); self.visible=[]
        for p in self.pages:
            if self.issue and self.issue not in p.issues: continue
            if q and q not in ' '.join([p.url,p.title,p.description,p.h1,p.error]).casefold(): continue
            if sf.endswith('xx') and p.status//100!=int(sf[0]): continue
            if sf in ('Blocked','Noindex') and p.indexability!=sf: continue
            if self.view=='External' and not p.external: continue
            self.visible.append(p)
        if self.sort_key: self.visible.sort(key=lambda p:getattr(p,self.sort_key),reverse=self.reverse)
        for k,title,width in cols: self.table.heading(k,text=title,command=lambda k=k:self.sort(k)); self.table.column(k,width=width,minwidth=60,stretch=False)
        for i,p in enumerate(self.visible): self.table.insert('', 'end',iid=str(i),values=[(' | '.join(getattr(p,k)) if isinstance(getattr(p,k),list) else getattr(p,k)) for k,_,_ in cols])
        self.count.set(f'{len(self.visible):,} URLs'+(' • filtered' if self.issue else ''))
    def inspect(self,event):
        sel=self.table.selection()
        if not sel: return
        p=self.visible[int(sel[0])]; details={ 'URL Details':'\n'.join(f'{k}: {v}' for k,v in asdict(p).items() if k not in ('links','external','issues')), 'Inlinks':'\n'.join(x.url for x in self.pages if p.url in x.links) or 'No observed followed links', 'Outlinks':'\n'.join(p.links+p.external) or 'No observed links', 'Issues':'\n\n'.join(f'{RULES[i][0]} — {i}\n{RULES[i][2]}' for i in p.issues) or 'No findings in implemented rules' }
        for name,content in details.items(): w=self.detail_widgets[name]; w.configure(state='normal'); w.delete('1.0','end'); w.insert('1.0',content); w.configure(state='disabled')
    def export(self):
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]);
        if not path: return
        try:
            with open(path,'w',encoding='utf-8-sig',newline='') as f:
                writer=csv.writer(f); cols=VIEWS[self.view]; writer.writerow([title for _,title,_ in cols]); writer.writerows([[safe_csv(getattr(p,k)) for k,_,_ in cols] for p in self.visible])
        except OSError as e: messagebox.showerror('Export failed',str(e))
    def save(self):
        path=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('Crawl file','*.json')]);
        if path:
            try:
                with open(path,'w',encoding='utf-8') as f: json.dump({'version':1,'pages':[asdict(p) for p in self.pages]},f,ensure_ascii=False,indent=2)
            except OSError as e: messagebox.showerror('Save failed',str(e))
    def open(self):
        if self.worker and self.worker.is_alive(): messagebox.showinfo('Crawl active','Stop the current crawl first.'); return
        path=filedialog.askopenfilename(filetypes=[('Crawl file','*.json')]);
        if not path: return
        try:
            with open(path,encoding='utf-8') as f: data=json.load(f)
            if data['version']!=1 or len(data['pages'])>FREE_LIMIT: raise ValueError('Unsupported file version or size')
            pages=[Page(**p) for p in data['pages']]
            if any(i not in RULES for p in pages for i in p.issues): raise ValueError('Unknown issue rule')
            self.pages=pages; self.issue=None; self.refresh(); self.refresh_issues(); self.progress.configure(value=0); self.status.set(f'Loaded {len(self.pages)} URLs')
        except (OSError,ValueError,TypeError,KeyError) as e: messagebox.showerror('Open failed',str(e))

if __name__=='__main__': App().mainloop()
