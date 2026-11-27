import tkinter as tk
from tkinter import ttk, simpledialog, messagebox, filedialog
import subprocess, threading, queue, json, os, socket, tempfile, secrets, time, shutil, base64, ipaddress
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import pychromecast
import lan
import localstream
import dlna
import go2rtc_setup
import webbrowser
import settings
import device_menu
from preview_scale import preview_image
from PIL import ImageTk
ROOT=Path(__file__).resolve().parent
CAST_MODES={
 "Stabiel (15 s)":(3,5), "Sneller (12 s)":(3,4), "Snel (9 s)":(3,3),
 "Fast (6 s)":(2,3), "Ultra (3 s)":(1,3)
}
def cast_profile(mode):return CAST_MODES.get(mode,CAST_MODES["Stabiel (15 s)"])
class App:
 def __init__(self,r):
  self.r=r; r.title('Eufy Nest Bridge 0.27.6'); r.geometry('1380x920');r.minsize(1080,760); self.q=queue.Queue(); self.proc=None; self.devices={}; self.cast=None; self.castmap={}; self.cast_busy=False; self.extra_targets=set(); self.browser=None; self.session=None; self.server=None; self.closed=False; self.previewwin=None; self.previewproc=None; self.previewframe=None; self.previewlock=threading.Lock(); self.previewimg=None; self.logwin=None; self.logbox=None; self.log_history=[]
  self.tmp=tempfile.TemporaryDirectory(); self.base=Path(self.tmp.name); self.token=secrets.token_urlsafe(24); self.base.joinpath(self.token).mkdir()
  self.user=tk.StringVar(); self.password=tk.StringVar(); self.device=tk.StringVar(); self.target=tk.StringVar(); self.seconds=tk.StringVar(value='60'); self.auto=tk.BooleanVar(value=False); self.safe=tk.BooleanVar(value=False)
  self.saved=settings.load();self.protocol_prefs=dict(self.saved.get('protocol_prefs',{}));self.preview_raw=None;self.saved_user=self.saved.get('user','');self.remember=tk.BooleanVar(value=bool(self.saved.get('remember',False)));self.reconnect=tk.BooleanVar(value=bool(self.saved.get('reconnect',False)));self.autosave_job=None;self.known_hosts=set(self.saved.get('known_hosts',[]));self.castmode=tk.StringVar(value=self.saved.get('castmode','Stabiel (15 s)'));self.target_summary=tk.StringVar()
  self.p2pmode=tk.StringVar(value=self.saved.get("p2pmode","Automatisch"));self.route_status=tk.StringVar(value="P2P: nog niet verbonden");self.buffer_status=tk.StringVar(value="HLS: wacht op beeld");self.adaptive=tk.BooleanVar(value=self.saved.get("adaptive",True));self.active_p2p=None;self.transport=tk.StringVar(value=self.saved.get("transport","HLS (bestaande profielen)"))
  self.go_status=tk.StringVar(value="go2rtc: controleren…");self.go_busy=False;self.go_ok=False;self.warm_stream=None;self.warm_dir=None;self.warm_enabled=tk.BooleanVar(value=bool(self.saved.get("warm_enabled",False)));self.warm_status=tk.StringVar(value="Snelle start: uit")
  self.apply_theme()
  main=ttk.Frame(r,padding=18,style='App.TFrame'); main.pack(fill='both',expand=True)
  hero=ttk.Frame(main,style='Hero.TFrame',padding=(18,16)); hero.pack(fill='x',pady=(0,12))
  titlebar=ttk.Frame(hero,style='Hero.TFrame'); titlebar.pack(fill='x')
  lefttitle=ttk.Frame(titlebar,style='Hero.TFrame'); lefttitle.pack(side='left',fill='x',expand=True)
  ttk.Label(lefttitle,text='EUFY / NEST BRIDGE',style='HeroTitle.TLabel').pack(anchor='w')
  ttk.Label(lefttitle,text='Modern live dashboard voor Eufy camera, Google Cast en DLNA-schermen',style='HeroSub.TLabel').pack(anchor='w',pady=(2,0))
  topactions=ttk.Frame(titlebar,style='Hero.TFrame'); topactions.pack(side='right')
  ttk.Button(topactions,text='Activiteitenlog',style='Ghost.TButton',command=self.open_log_window).pack(side='left',padx=(0,8))
  ttk.Button(topactions,text='LAN-detectie',style='Secondary.TButton',command=self.lan_window).pack(side='left')

  body=tk.PanedWindow(main,orient='horizontal',bg='#d6e1f0',bd=0,sashwidth=8,sashpad=1,showhandle=True,opaqueresize=True);body.pack(fill='both',expand=True)
  left_shell=ttk.Frame(body,style='App.TFrame');right=ttk.Frame(body,style='App.TFrame')
  body.add(left_shell,minsize=390,width=600);body.add(right,minsize=340,stretch='always')
  self.split=body
  self.left_canvas=tk.Canvas(left_shell,bg='#eef3f9',highlightthickness=0,bd=0)
  left_scroll=ttk.Scrollbar(left_shell,orient='vertical',command=self.left_canvas.yview);left_scroll.pack(side='right',fill='y')
  self.left_canvas.pack(side='left',fill='both',expand=True);self.left_canvas.configure(yscrollcommand=left_scroll.set)
  left=ttk.Frame(self.left_canvas,style='App.TFrame');self.left_content=left
  left_id=self.left_canvas.create_window((0,0),window=left,anchor='nw')
  left.bind('<Configure>',lambda e:self.left_canvas.configure(scrollregion=self.left_canvas.bbox('all')))
  self.left_canvas.bind('<Configure>',lambda e:self.left_canvas.itemconfigure(left_id,width=e.width))
  r.bind_all('<MouseWheel>',self.scroll_left,add='+');r.bind_all('<Button-4>',self.scroll_left,add='+');r.bind_all('<Button-5>',self.scroll_left,add='+')

  tabs=ttk.Notebook(left);tabs.pack(fill="x",pady=(0,8))
  dashboard=ttk.Frame(tabs,padding=6);basic=ttk.Frame(tabs,padding=6);advanced=ttk.Frame(tabs,padding=6)
  for pane,title in [(dashboard,"Dashboard"),(basic,"Instellingen"),(advanced,"Geavanceerd")]:tabs.add(pane,text=title)
  self.profile=tk.StringVar(value=self.saved.get("smart_profile","Aangepast"));self.profile_note=tk.StringVar();self.profile_busy=False
  account=self.collapsible(basic,'Account & beveiliging',True)
  for label,var,mask in [('Gedeeld Eufy-account',self.user,''),('Wachtwoord',self.password,'*')]:
   row=ttk.Frame(account,style='CardInner.TFrame');row.pack(fill='x',pady=4);ttk.Label(row,text=label,style='Muted.TLabel').pack(anchor='w');ttk.Entry(row,textvariable=var,show=mask,style='Modern.TEntry').pack(fill='x')
  ttk.Checkbutton(account,text='Ik gebruik een apart, gedeeld Eufy-account',variable=self.safe,style='Card.TCheckbutton').pack(anchor='w',pady=(4,8))
  accbtns=ttk.Frame(account,style='CardInner.TFrame');accbtns.pack(fill='x')
  ttk.Button(accbtns,text='1. Verbind Eufy',style='Accent.TButton',command=self.connect).pack(anchor='w',pady=3)
  ttk.Checkbutton(accbtns,text='Wachtwoord onthouden (DPAPI)',variable=self.remember,style='Card.TCheckbutton').pack(anchor='w',pady=2)
  ttk.Checkbutton(accbtns,text='Automatisch Eufy verbinden',variable=self.reconnect,style='Card.TCheckbutton').pack(anchor='w',pady=2)
  prefrow=ttk.Frame(account,style='CardInner.TFrame');prefrow.pack(fill='x',pady=(10,0))
  ttk.Button(prefrow,text='Instellingen opslaan',style='Secondary.TButton',command=self.save_now).pack(side='left')
  ttk.Button(prefrow,text='Wachtwoord vergeten',style='Ghost.TButton',command=self.forget_password).pack(side='left',padx=8)

  routecard=ttk.LabelFrame(dashboard,text='Live route',style='Card.TLabelframe',padding=12); routecard.pack(fill='x',pady=(0,10))
  sourcebox=ttk.LabelFrame(routecard,text='EUFY  /  Videobron',style='Source.TLabelframe',padding=10);sourcebox.pack(fill='x',pady=(0,10))
  ttk.Label(sourcebox,text='Kies één Eufy-camera',style='Muted.TLabel').pack(anchor='w')
  self.dev=ttk.Combobox(sourcebox,textvariable=self.device,state='readonly',style='Modern.TCombobox');self.dev.pack(fill='x',pady=6);self.dev.set('Selecteer deurbel na verbinden')
  ttk.Label(sourcebox,text='De gekozen deurbel activeert de cast-route voor jouw geselecteerde schermen.',style='Muted.TLabel',wraplength=360).pack(anchor='w')
  dest=ttk.LabelFrame(routecard,text='CAST  /  Beeldschermen',style='Dest.TLabelframe',padding=10);dest.pack(fill='x')
  controls=ttk.Frame(dest,style='CardInner.TFrame');controls.pack(fill='x')
  ttk.Button(controls,text='Opnieuw zoeken',style='Secondary.TButton',command=self.discover).pack(side='left')
  ttk.Button(controls,text='TV via IP',style='Ghost.TButton',command=self.add_cast_ip).pack(side='left',padx=6)
  ttk.Button(controls,text='Alles',style='Ghost.TButton',command=self.select_all_screens).pack(side='left')
  ttk.Button(controls,text='Geen',style='Ghost.TButton',command=lambda:self.set_screen_selection(set())).pack(side='left',padx=6)
  sc=ttk.Frame(dest,style='CardInner.TFrame');sc.pack(fill='x',pady=6)
  self.screen_canvas=tk.Canvas(sc,height=150,bg='#f6f8fc',highlightthickness=0);self.screen_canvas.pack(side='left',fill='x',expand=True)
  scroll=ttk.Scrollbar(sc,orient='vertical',command=self.screen_canvas.yview);scroll.pack(side='right',fill='y');self.screen_canvas.configure(yscrollcommand=scroll.set)
  self.screen_list=ttk.Frame(self.screen_canvas,style='List.TFrame');self.screen_window=self.screen_canvas.create_window((0,0),window=self.screen_list,anchor='nw')
  self.screen_list.bind('<Configure>',lambda e:self.screen_canvas.configure(scrollregion=self.screen_canvas.bbox('all')));self.screen_canvas.bind('<Configure>',lambda e:self.screen_canvas.itemconfigure(self.screen_window,width=e.width))
  self.screen_vars={};self.screen_canvas.bind('<MouseWheel>',self.scroll_screens);ttk.Label(dest,textvariable=self.target_summary,style='Status.TLabel',wraplength=440).pack(anchor='w',pady=(4,0))

  actions=ttk.LabelFrame(dashboard,text='Acties',style='Card.TLabelframe',padding=12); actions.pack(fill='x',pady=(0,10))
  btnrow=ttk.Frame(actions,style='CardInner.TFrame');btnrow.pack(fill='x')
  ttk.Button(btnrow,text='3. Livebeeld op PC',style='Secondary.TButton',command=lambda:self.start(False,True)).pack(side='left')
  ttk.Button(btnrow,text='4. Test livebeeld → CAST',style='Accent.TButton',command=self.test_cast_camera).pack(side='left',padx=6)
  btnrow=ttk.Frame(actions,style='CardInner.TFrame');btnrow.pack(fill='x',pady=(4,0))
  ttk.Button(btnrow,text='Stop beeld',style='Ghost.TButton',command=self.stop).pack(side='left')
  ttk.Button(btnrow,text='Simuleer aanbellen → CAST',style='Ghost.TButton',command=self.test_cast_camera).pack(side='left',padx=6)
  optrow=ttk.Frame(basic,style='CardInner.TFrame');optrow.pack(fill='x',pady=(10,0))
  ttk.Label(optrow,text='Weergaveduur (sec)',style='Muted.TLabel').pack(side='left')
  ttk.Entry(optrow,textvariable=self.seconds,width=6,style='Modern.TEntry').pack(side='left',padx=(6,10))
  optrow=ttk.Frame(actions,style='CardInner.TFrame');optrow.pack(fill='x')
  self.auto_button=tk.Button(optrow,command=self.toggle_auto,relief='flat',padx=12,pady=6,font=('Segoe UI',10,'bold'),activeforeground='white',borderwidth=0,highlightthickness=0);self.auto_button.pack(anchor='w',pady=5)
  self.refresh_auto_button();optrow=ttk.Frame(advanced,style='CardInner.TFrame');optrow.pack(fill='x');ttk.Label(optrow,text='Cast-start',style='Muted.TLabel').pack(side='left',padx=(12,6));ttk.Combobox(optrow,textvariable=self.castmode,values=tuple(CAST_MODES),state='readonly',width=16,style='Modern.TCombobox').pack(side='left')

  profiles=ttk.LabelFrame(basic,text='Kijkervaring',padding=12);profiles.pack(fill='x',pady=8)
  ttk.Label(profiles,text='Kies een profiel; technische keuzes worden automatisch ingesteld.',wraplength=330).pack(anchor='w')
  for name,description in [('Snel','Directe MP4-stream met voorbereide server.'),('Gebalanceerd','HLS met 9 seconden startbuffer; alleen Google Cast.'),('Stabiel','HLS met 15 seconden startbuffer; alleen Google Cast.')]:
   ttk.Button(profiles,text=name,style='Secondary.TButton',command=lambda n=name:self.apply_profile(n)).pack(fill='x',pady=(8,0))
   ttk.Label(profiles,text=description,wraplength=330).pack(anchor='w')
  ttk.Label(profiles,textvariable=self.profile,style='Status.TLabel').pack(anchor='w',pady=6)
  ttk.Label(profiles,textvariable=self.profile_note,wraplength=330).pack(anchor='w')
  ttk.Label(profiles,text='DLNA gebruikt altijd de bestaande MP4-route. Beeldkwaliteit blijft gelijk.',wraplength=330).pack(anchor='w',pady=4)
  net=self.collapsible(advanced,'Netwerk & streaming',True)
  nr=ttk.Frame(net,style='CardInner.TFrame');nr.pack(fill='x')
  ttk.Label(nr,text='P2P-modus',style='Muted.TLabel').pack(side='left');ttk.Combobox(nr,textvariable=self.p2pmode,values=('Automatisch','Alleen lokaal'),state='readonly',width=16,style='Modern.TCombobox').pack(side='left',padx=8);ttk.Label(net,text='P2P-wijziging actief na herstart app',style='Muted.TLabel').pack(anchor='w');ttk.Checkbutton(net,text='Bufferadvies automatisch',variable=self.adaptive,style='Card.TCheckbutton').pack(anchor='w')
  tr=ttk.Frame(net,style='CardInner.TFrame');tr.pack(fill='x',pady=6);ttk.Label(tr,text='Streamingroute',style='Muted.TLabel').pack(side='left');ttk.Combobox(tr,textvariable=self.transport,values=('HLS (bestaande profielen)','go2rtc MP4 (experiment)'),state='readonly',width=22,style='Modern.TCombobox').pack(side='left',fill='x',expand=True,padx=4);ttk.Button(net,text='Open lokale go2rtc-speler',style='Ghost.TButton',command=self.open_local_player).pack(anchor='w')
  gr=ttk.Frame(net,style='CardInner.TFrame');gr.pack(fill='x',pady=(0,4));ttk.Label(gr,textvariable=self.go_status,style='Status.TLabel').pack(side='left');ttk.Button(gr,text='go2rtc herstellen',style='Ghost.TButton',command=lambda:self.ensure_go2rtc(True)).pack(side='right')
  ttk.Checkbutton(net,text='Snelle start: go2rtc gereedhouden',variable=self.warm_enabled,style='Card.TCheckbutton',command=self.update_warm).pack(anchor='w',pady=(4,0))
  ttk.Label(net,textvariable=self.warm_status,style='Muted.TLabel',wraplength=330).pack(anchor='w')
  sr=ttk.Frame(net,style='CardInner.TFrame');sr.pack(fill='x',pady=(4,0));ttk.Label(sr,textvariable=self.route_status,style='Muted.TLabel',wraplength=330).pack(anchor='w');ttk.Label(sr,textvariable=self.buffer_status,style='Muted.TLabel',wraplength=330).pack(anchor='w')

  lanbar=ttk.Frame(advanced,style='App.TFrame');lanbar.pack(fill='x',pady=(0,6))
  ttk.Button(lanbar,text='Lokale netwerkdetails tonen / verbergen',style='Ghost.TButton',command=lambda:self.lan_panel.pack_forget() if self.lan_panel.winfo_manager() else self.lan_panel.pack(fill='both',pady=(0,10))).pack(side='left')
  self.lan_busy=False; self.lan_rows=[]; self.lan_notes=[]; self.lanwin=None
  panel=ttk.LabelFrame(advanced,text='HomeBase 1 / lokale apparaten',style='Card.TLabelframe',padding=10);self.lan_panel=panel
  self.mainstatus=ttk.Label(panel,text='Detectie wordt gestart',style='Muted.TLabel');self.mainstatus.pack(anchor='w')
  self.mainlist=ttk.Treeview(panel,columns=('ip','mac','name','hint','rtsp'),show='headings',height=4,style='Modern.Treeview');self.mainlist.pack(fill='x',pady=6)
  for c,t,w in zip(('ip','mac','name','hint','rtsp'),('IP','MAC','Hostnaam','Fabrikant / herkenning','RTSP'),(105,135,150,230,200)):self.mainlist.heading(c,text=t);self.mainlist.column(c,width=w)
  bar=ttk.Frame(panel,style='CardInner.TFrame');bar.pack(fill='x');ttk.Button(bar,text='Opnieuw scannen',style='Secondary.TButton',command=lambda:self.scan_lan(True)).pack(side='left');ttk.Label(bar,text='Handmatig IP:',style='Muted.TLabel').pack(side='left',padx=(10,4));self.manualip=tk.StringVar();ttk.Entry(bar,textvariable=self.manualip,width=18,style='Modern.TEntry').pack(side='left');ttk.Button(bar,text='Controleer IP',style='Ghost.TButton',command=self.manual_lan).pack(side='left',padx=6);self.mainlist.bind('<<TreeviewSelect>>',self.pick_ip)

  display=ttk.LabelFrame(right,text='Live videospeler',style='Card.TLabelframe',padding=12);display.pack(fill='both',expand=True)
  header=ttk.Frame(display,style='CardInner.TFrame');header.pack(fill='x',pady=(0,8))
  self.source=ttk.Label(header,text='BRON: GEEN — selecteer een camera en start Livebeeld op PC',style='PlayerTitle.TLabel');self.source.pack(anchor='w',fill='x');header.bind('<Configure>',lambda e:self.source.configure(wraplength=max(100,e.width-10)))
  ttk.Button(header,text='Volledig scherm',style='Secondary.TButton',command=self.fullscreen).pack(anchor='e');r.bind('<Escape>',lambda e:r.attributes('-fullscreen',False))
  self.preview_area=tk.Frame(display,bg='#0f172a',width=720,height=480,highlightthickness=1,highlightbackground='#d6e1f0');self.preview_area.pack(fill='both',expand=True);self.preview_area.pack_propagate(False)
  self.previewlabel=tk.Label(self.preview_area,text='Geen videobeeld',anchor='center',bg='#0f172a',fg='#ffffff',font=('Segoe UI',12));self.previewlabel.place(relx=0,rely=0,relwidth=1,relheight=1)
  self.blank=tk.PhotoImage(width=1,height=1);self.previewlabel.configure(image=self.blank,compound='center');self.preview_area.bind('<Configure>',lambda e:self.draw_preview())
  footer=ttk.Frame(display,style='CardInner.TFrame');footer.pack(fill='x',pady=(8,0))
  self.media_info=ttk.Label(footer,text='Codec: — | Bronresolutie: — | FPS: —',style='Muted.TLabel');self.media_info.pack(anchor='w',fill='x');footer.bind('<Configure>',lambda e:self.media_info.configure(wraplength=max(100,e.width-10)))
  ttk.Button(footer,text='Troubleshooting / logboek',style='Ghost.TButton',command=self.open_log_window).pack(side='right')

  self.restore_settings();self.refresh_auto_button();self.profile_note.set("Bestaande instellingen behouden; kies een profiel om ze te wijzigen.");
  for var in (self.transport,self.castmode,self.warm_enabled,self.adaptive,self.p2pmode):var.trace_add("write",self.profile_changed)
  if not self.saved.get("user"):tabs.select(basic)
  self.refresh_auto_button();self.render_screens();r.after(1200,self.ensure_go2rtc);self.log('v0.27.6: instellingen geladen; automatisch aanbellen '+('aan' if self.auto.get() else 'uit')+'.');r.protocol('WM_DELETE_WINDOW',self.close);r.after(100,self.poll);r.after(500,lambda:self.scan_lan(True));r.after(800,self.discover)
 def profile_changed(self,*args):
  if not self.profile_busy:
   self.profile.set('Aangepast');self.profile_note.set('Technische instellingen handmatig gewijzigd.');self.schedule_save()
 def apply_profile(self,name):
  if self.session:
   self.profile_note.set('Stop eerst het livebeeld om een profiel te wijzigen.');return
  self.profile_busy=True
  try:
   has_dlna=any('[DLNA' in n for n in self.selected_names())
   direct=name=='Snel' or has_dlna
   self.transport.set('go2rtc MP4 (experiment)' if direct else 'HLS (bestaande profielen)')
   self.castmode.set('Snel (9 s)' if name in ('Snel','Gebalanceerd') else 'Stabiel (15 s)')
   self.warm_enabled.set(direct);self.adaptive.set(True);self.profile.set(name)
   self.profile_note.set('DLNA vereist MP4; dezelfde directe route blijft actief.' if has_dlna else 'Profiel actief bij de volgende stream.')
  finally:self.profile_busy=False
  self.save_preferences();self.r.after_idle(self.update_warm);self.log('Kijkprofiel: '+name)
 def collapsible(self,parent,title,expanded=True):
  shell=ttk.Frame(parent,style='CardInner.TFrame',padding=8);shell.pack(fill='x',pady=(0,10))
  panel=ttk.Frame(shell,style='CardInner.TFrame',padding=(4,8))
  def toggle():
   if panel.winfo_manager():panel.pack_forget();button.configure(text='＋  '+title)
   else:panel.pack(fill='x');button.configure(text='−  '+title)
  button=ttk.Button(shell,text=('−  ' if expanded else '＋  ')+title,style='Ghost.TButton',command=toggle);button.pack(fill='x')
  if expanded:panel.pack(fill='x')
  return panel
 def scroll_left(self,event):
  widget=event.widget
  # Nested device list and comboboxes retain their own wheel behaviour.
  while widget is not None:
   if widget is self.screen_canvas or widget is self.screen_list or isinstance(widget,(ttk.Combobox,tk.Text,ttk.Treeview)):return
   if widget is self.left_canvas:
    delta=getattr(event,'delta',0);step=-1 if getattr(event,'num',0)==4 or delta>0 else 1
    self.left_canvas.yview_scroll(step*3,'units');return 'break'
   widget=getattr(widget,'master',None)
 def apply_theme(self):
  self.r.configure(bg='#eef3f9');self.r.option_add('*Font','{Segoe UI} 10')
  st=ttk.Style(self.r);st.theme_use('clam')
  st.configure('.',background='#eef3f9',foreground='#16324f',font=('Segoe UI',10),bordercolor='#d7e3f1',lightcolor='#ffffff',darkcolor='#d7e3f1',troughcolor='#eef3f9',fieldbackground='#ffffff')
  st.configure('App.TFrame',background='#eef3f9')
  st.configure('Hero.TFrame',background='#ffffff',relief='flat')
  st.configure('HeroTitle.TLabel',background='#ffffff',foreground='#16324f',font=('Segoe UI',22,'bold'))
  st.configure('HeroSub.TLabel',background='#ffffff',foreground='#5d7391',font=('Segoe UI',10))
  st.configure('TLabel',background='#eef3f9',foreground='#16324f')
  st.configure('Muted.TLabel',background='#eef3f9',foreground='#5d7391')
  st.configure('Status.TLabel',background='#eef3f9',foreground='#1459a8',font=('Segoe UI',10,'bold'))
  st.configure('PlayerTitle.TLabel',background='#eef3f9',foreground='#16324f',font=('Segoe UI',11,'bold'))
  st.configure('Card.TLabelframe',background='#ffffff',borderwidth=1,relief='solid')
  st.configure('Card.TLabelframe.Label',background='#ffffff',foreground='#16324f',font=('Segoe UI',10,'bold'))
  st.configure('Source.TLabelframe',background='#ffffff',borderwidth=1,relief='solid')
  st.configure('Source.TLabelframe.Label',background='#ffffff',foreground='#b42332',font=('Segoe UI',10,'bold'))
  st.configure('Dest.TLabelframe',background='#ffffff',borderwidth=1,relief='solid')
  st.configure('Dest.TLabelframe.Label',background='#ffffff',foreground='#137244',font=('Segoe UI',10,'bold'))
  st.configure('TFrame',background='#eef3f9');st.configure('CardInner.TFrame',background='#ffffff');st.configure('List.TFrame',background='#f6f8fc')
  st.configure('Accent.TButton',background='#1677ff',foreground='#ffffff',padding=(12,8),borderwidth=0)
  st.map('Accent.TButton',background=[('active','#0f63d1'),('pressed','#0c56b8')])
  st.configure('Secondary.TButton',background='#ebf3ff',foreground='#1459a8',padding=(12,8),borderwidth=0)
  st.map('Secondary.TButton',background=[('active','#d9eaff'),('pressed','#c8e0ff')])
  st.configure('Ghost.TButton',background='#f4f7fb',foreground='#4d6480',padding=(11,8),borderwidth=0)
  st.map('Ghost.TButton',background=[('active','#e9eff7'),('pressed','#dce7f3')])
  st.configure('TCheckbutton',background='#ffffff',foreground='#4d6480')
  st.configure('Card.TCheckbutton',background='#ffffff',foreground='#4d6480')
  st.map('TCheckbutton',background=[('active','#ffffff')]);st.map('Card.TCheckbutton',background=[('active','#ffffff')])
  st.configure('Modern.TCombobox',fieldbackground='#ffffff',foreground='#16324f',arrowcolor='#4d6480',padding=4)
  st.map('Modern.TCombobox',fieldbackground=[('readonly','#ffffff')],foreground=[('readonly','#16324f')])
  st.configure('Modern.TEntry',fieldbackground='#ffffff',foreground='#16324f',padding=6)
  st.configure('Treeview',background='#ffffff',fieldbackground='#ffffff',foreground='#16324f',rowheight=26,bordercolor='#d7e3f1');st.configure('Modern.Treeview',background='#ffffff',fieldbackground='#ffffff',foreground='#16324f',rowheight=26,bordercolor='#d7e3f1')
  st.configure('Treeview.Heading',background='#f7faff',foreground='#4d6480',font=('Segoe UI',9,'bold'));st.configure('Modern.Treeview.Heading',background='#f7faff',foreground='#4d6480',font=('Segoe UI',9,'bold'))
  st.map('Treeview',background=[('selected','#dceafe')]);st.map('Modern.Treeview',background=[('selected','#dceafe')])
  self.r.option_add('*TCombobox*Listbox.background','#ffffff');self.r.option_add('*TCombobox*Listbox.foreground','#16324f')
 def open_log_window(self):
  if self.logwin and self.logwin.winfo_exists():self.logwin.lift();self.logwin.focus_force();return
  self.logwin=tk.Toplevel(self.r);self.logwin.title('Activiteitenlog / Troubleshooting');self.logwin.geometry('980x560');self.logwin.configure(bg='#eef3f9')
  wrap=ttk.Frame(self.logwin,padding=16,style='App.TFrame');wrap.pack(fill='both',expand=True)
  head=ttk.Frame(wrap,style='App.TFrame');head.pack(fill='x',pady=(0,10))
  ttk.Label(head,text='Activiteitenlog',style='HeroTitle.TLabel').pack(anchor='w')
  ttk.Label(head,text='Gebruik dit scherm voor troubleshooting, kopiëren en exporteren van logs.',style='HeroSub.TLabel').pack(anchor='w')
  bar=ttk.Frame(wrap,style='App.TFrame');bar.pack(fill='x',pady=(0,8))
  ttk.Button(bar,text='Kopieer log',style='Secondary.TButton',command=self.copy_log).pack(side='left')
  ttk.Button(bar,text='Opslaan als .txt',style='Ghost.TButton',command=self.save_log_file).pack(side='left',padx=6)
  ttk.Button(bar,text='Leegmaken',style='Ghost.TButton',command=self.clear_log).pack(side='left')
  ttk.Button(bar,text='Sluiten',style='Ghost.TButton',command=self.logwin.destroy).pack(side='right')
  card=ttk.LabelFrame(wrap,text='Loguitvoer',style='Card.TLabelframe',padding=8);card.pack(fill='both',expand=True)
  self.logbox=tk.Text(card,width=80,height=24,state='disabled',wrap='word',font=('Consolas',9),background='#0f172a',foreground='#e2e8f0',insertbackground='white',relief='flat',padx=10,pady=10)
  self.logbox.pack(fill='both',expand=True)
  self.logbox.configure(state='normal');self.logbox.delete('1.0','end');self.logbox.insert('end',''.join(self.log_history));self.logbox.see('end');self.logbox.configure(state='disabled')
  self.logwin.protocol('WM_DELETE_WINDOW',self.logwin.destroy)
 def save_log_file(self):
  filename=filedialog.asksaveasfilename(parent=self.logwin or self.r,title='Activiteitenlog opslaan',defaultextension='.txt',filetypes=[('Tekstbestand','*.txt'),('Alle bestanden','*.*')])
  if not filename:return
  Path(filename).write_text(''.join(self.log_history),encoding='utf-8')
  self.log('Activiteitenlog opgeslagen: '+str(filename))
 def clear_log(self):
  self.log_history=[]
  if self.logbox and self.logbox.winfo_exists():
   self.logbox.configure(state='normal');self.logbox.delete('1.0','end');self.logbox.configure(state='disabled')
 def restore_settings(self):
  d=self.saved
  for var,key,default in [(self.user,'user',''),(self.device,'device','Selecteer deurbel na verbinden'),(self.target,'target',''),(self.seconds,'seconds','60'),(self.manualip,'manualip','')]:
   var.set(d.get(key) or default)
  self.safe.set(bool(d.get('safe',False)));self.auto.set(bool(d.get('auto',False)));self.extra_targets=set(d.get('extra_targets',[]))
  if self.remember.get() and self.user.get():
   try:self.password.set(settings.get_password(self.user.get()) or '');self.log('Versleuteld wachtwoord geladen.' if self.password.get() else 'Geen opgeslagen wachtwoord gevonden.')
   except Exception:self.log('Windows-kluis niet beschikbaar; vul wachtwoord handmatig in.')
  for var in (self.user,self.device,self.target,self.seconds,self.manualip,self.safe,self.auto,self.remember,self.reconnect,self.castmode,self.p2pmode,self.adaptive,self.transport,self.warm_enabled):var.trace_add('write',self.schedule_save)
  self.transport.trace_add("write",lambda *a:self.r.after_idle(self.update_warm))
  self.update_target_summary()
  self.target.trace_add('write',lambda *a:self.update_target_summary())
  if self.reconnect.get() and self.safe.get() and self.password.get():self.r.after(1800,self.connect)
 def refresh_auto_button(self):
  enabled=self.auto.get()
  color='#176b43' if enabled else '#7c343b'
  self.auto_button.configure(text='Automatisch bij aanbellen: '+('AAN' if enabled else 'UIT'),bg=color,fg='white',activebackground=color)
 def toggle_auto(self):
  self.auto.set(not self.auto.get())
  self.refresh_auto_button()
  if self.autosave_job is not None:
   self.r.after_cancel(self.autosave_job);self.autosave_job=None
  self.save_preferences()
  self.log('Automatisch bij aanbellen: '+('AAN' if self.auto.get() else 'UIT')+' (actief)')
 def schedule_save(self,*args):
  if self.autosave_job:self.r.after_cancel(self.autosave_job)
  self.autosave_job=self.r.after(500,self.save_preferences)
 def save_preferences(self):
  self.autosave_job=None
  try:
   user=self.user.get().strip()
   if self.saved_user and (self.saved_user!=user or not self.remember.get()) and self.saved.get('remember'):
    settings.forget(self.saved_user)
   d=dict(user=user,device=self.device.get(),target=self.target.get(),seconds=self.seconds.get(),manualip=self.manualip.get(),safe=self.safe.get(),auto=self.auto.get(),remember=self.remember.get(),reconnect=self.reconnect.get(),extra_targets=sorted(self.extra_targets),protocol_prefs=self.protocol_prefs,known_hosts=sorted(self.known_hosts),castmode=self.castmode.get(),p2pmode=self.p2pmode.get(),adaptive=self.adaptive.get(),transport=self.transport.get(),warm_enabled=self.warm_enabled.get(),smart_profile=self.profile.get())
   settings.save(d);self.saved=d;self.saved_user=user
  except Exception as e:self.log('Instellingen opslaan mislukt: '+type(e).__name__)
 def save_now(self):
  if self.remember.get() and self.user.get().strip() and self.password.get():
   try:
    settings.set_password(self.user.get().strip(),self.password.get());self.log('Wachtwoord versleuteld opgeslagen en gecontroleerd (DPAPI).')
   except Exception as e:self.log('Wachtwoord NIET opgeslagen: '+type(e).__name__);messagebox.showerror('Wachtwoordopslag','Versleuteld opslaan mislukt: '+type(e).__name__);return False
  self.save_preferences();self.log('Instellingen opgeslagen.');return True
 def forget_password(self):
  try:
   for user in {self.saved_user,self.user.get().strip()}-{''}:settings.forget(user)
   self.remember.set(False);self.reconnect.set(False);self.password.set('');self.save_preferences();self.log('Opgeslagen wachtwoord verwijderd.')
  except Exception:self.log('Verwijderen uit Windows-kluis mislukt.')
 def fullscreen(self):
  self.r.attributes('-fullscreen',not bool(self.r.attributes('-fullscreen')))
 def copy_log(self):
  data=''.join(self.log_history).rstrip()
  self.r.clipboard_clear();self.r.clipboard_append(data)
 def pick_ip(self,event):
  sel=self.mainlist.selection()
  if sel:self.manualip.set(self.mainlist.item(sel[0],'values')[0])
 def manual_lan(self):
  if self.lan_busy:return
  ip=self.manualip.get().strip();self.lan_busy=True;self.render_lan()
  def work():
   try:rows,notes=lan.manual(ip)
   except Exception as e:rows,notes=[],[str(e)]
   self.q.put(dict(type='lan',rows=rows,notes=notes))
  threading.Thread(target=work,daemon=True).start()
 def lan_window(self):
  if self.lanwin and self.lanwin.winfo_exists(): self.lanwin.lift();return
  self.lanwin=tk.Toplevel(self.r);self.lanwin.title('Lokale netwerkdetectie');self.lanwin.geometry('950x450')
  f=ttk.Frame(self.lanwin,padding=12);f.pack(fill='both',expand=True)
  ttk.Label(f,text='Automatische LAN-detectie — geen account nodig',font=('Segoe UI',14,'bold')).pack(anchor='w')
  ttk.Label(f,text='IP/MAC zijn geen bewijs dat een apparaat Eufy is. Een open poort is geen bevestigde videostream.',wraplength=900).pack(anchor='w',pady=6)
  row=ttk.Frame(f);row.pack(fill='x');ttk.Button(row,text='Vernieuw lokale lijst',command=lambda:self.scan_lan(False)).pack(side='left');ttk.Button(row,text='Scan eigen subnet + RTSP-poort',command=lambda:self.scan_lan(True)).pack(side='left',padx=8)
  self.lanstatus=ttk.Label(f,text='');self.lanstatus.pack(anchor='w',pady=5)
  cols=('ip','mac','name','hint','rtsp');self.lantree=ttk.Treeview(f,columns=cols,show='headings');self.lantree.pack(fill='both',expand=True)
  for c,title,w in zip(cols,('IP-adres','MAC-adres','Hostnaam','Fabrikant / herkenning','RTSP-controle'),(115,145,170,210,250)):self.lantree.heading(c,text=title);self.lantree.column(c,width=w)
  self.render_lan()
 def render_lan(self):
  self.mainlist.delete(*self.mainlist.get_children())
  self.mainlist.tag_configure('eufy',foreground='#087f45');
  for row in self.lan_rows:self.mainlist.insert('', 'end',values=row,tags=('eufy',) if row[3].startswith('Mogelijk') else ())
  count=sum(r[3].startswith('Mogelijk') for r in self.lan_rows)
  self.mainstatus.configure(text='Bezig met zoeken...' if self.lan_busy else f'{len(self.lan_rows)} apparaten; {count} mogelijke Eufy-apparaten. Geen modelbevestiging. '+ ' '.join(self.lan_notes))
  if not self.lanwin or not self.lanwin.winfo_exists():return
  self.lantree.delete(*self.lantree.get_children())
  self.lantree.tag_configure('eufy',foreground='#087f45');
  for row in self.lan_rows:self.lantree.insert('', 'end',values=row,tags=('eufy',) if row[3].startswith('Mogelijk') else ())
  self.lanstatus.configure(text='Bezig met zoeken...' if self.lan_busy else f'{len(self.lan_rows)} apparaten. '+' '.join(self.lan_notes))
 def scan_lan(self,active):
  if self.lan_busy:return
  self.lan_busy=True;self.render_lan();self.log('LAN: '+('subnetscan gestart' if active else 'lokale netwerktabel lezen'))
  def work():
   try:
    rows,notes=lan.scan(active);self.q.put(dict(type='lan',rows=rows,notes=notes))
   except Exception as e:self.q.put(dict(type='lan',rows=[],notes=[str(e)]))
  threading.Thread(target=work,daemon=True).start()
 def log(self,s):
  line=time.strftime('%H:%M:%S')+'  '+str(s)+'\n';self.log_history.append(line)
  if self.logbox and self.logbox.winfo_exists():
   self.logbox.configure(state='normal');self.logbox.insert('end',line);self.logbox.see('end');self.logbox.configure(state='disabled')
 def send(self,m):
  if not self.proc or self.proc.poll() is not None: raise RuntimeError('Eufy is niet verbonden')
  self.proc.stdin.write(json.dumps(m)+'\n');self.proc.stdin.flush()
 def connect(self):
  if self.proc and self.proc.poll() is None:return
  if not self.safe.get() or not self.user.get() or not self.password.get():messagebox.showwarning('Account','Gebruik een apart gedeeld account en vul beide velden in.');return
  if self.save_now() is False:return
  try:
   self.proc=subprocess.Popen(['node',str(ROOT/'bridge.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   def read():
    for line in self.proc.stdout:
     try:
      m=json.loads(line)
      if m.get('type')=='frame':
       if (active:=self.session) and active['id']==m['id'] and not active['test']:
        with self.previewlock:self.previewframe=(m['id'],m['source'],base64.b64decode(m['data']))
      else:self.q.put(m)
     except ValueError:pass # raw SDK logs can contain credentials
    self.q.put({'type':'disconnected'})
   threading.Thread(target=read,daemon=True).start(); self.active_p2p=self.p2pmode.get();self.route_status.set('P2P: '+self.active_p2p+' · route onbekend');self.send(dict(cmd='connect',p2p_mode=self.active_p2p,user=self.user.get(),password=self.password.get(),cache=str(Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'EufyNestBridge'/'session')));self.log('Eufy aanmelden...')
  except Exception as e:self.log(e)
 def discover(self):
  if self.cast_busy:return
  self.cast_busy=True;self.log('Zoeken naar Cast-apparaten (mDNS + bekende IP-adressen)...');hosts=sorted(self.known_hosts)
  def work():
   try:
    casts,browser=pychromecast.get_chromecasts(timeout=8,known_hosts=hosts);self.q.put(dict(type='casts',casts=casts,browser=browser))
   except Exception as e:self.q.put(dict(type='casterror',message=str(e)))
  def scan_dlna():
   try:self.q.put(dict(type='dlna',devices=dlna.discover()))
   except Exception as e:self.q.put(dict(type='log',message='DLNA zoeken mislukt: '+str(e)))
  threading.Thread(target=scan_dlna,daemon=True).start()
  threading.Thread(target=work,daemon=True).start()
 def draw_preview(self):
  if not self.preview_raw or not self.session or not self.session.get('preview'):return
  image=preview_image(self.preview_raw,self.session.get('source_size'),(self.preview_area.winfo_width(),self.preview_area.winfo_height()))
  self.previewimg=ImageTk.PhotoImage(image);self.previewlabel.configure(image=self.previewimg,text='')
 def show_preview(self):
  self.preview_raw=None
  self.previewlabel.configure(image=self.blank,text='Wachten op eerste videoframe...',compound='center')
 def selected_names(self):
  primary=self.target.get();return ([primary] if primary else [])+sorted(self.extra_targets-{primary})
 def update_target_summary(self):
  names=set(self.selected_names());groups=self.screen_groups();active=[device_menu.base_name(device_menu.preferred_route([n for n in routes if n in names],names,self.protocol_prefs,key)) for key,routes in groups.items() if names.intersection(routes)];self.target_summary.set(f'{len(active)} geselecteerd: '+(', '.join(active) or 'geen'))
 def add_cast_ip(self):
  raw=simpledialog.askstring('TV toevoegen','Lokaal IPv4-adres van de TV/Chromecast (TV ingeschakeld):',parent=self.r)
  if not raw:return
  try:
   ip=ipaddress.IPv4Address(raw.strip());assert ip.is_private and not (ip.is_loopback or ip.is_unspecified or ip.is_link_local), 'Gebruik een lokaal IP-adres.'
  except (ValueError,AssertionError):messagebox.showwarning('IP','Vul een geldig lokaal IPv4-adres in.');return
  self.known_hosts.add(str(ip));self.save_preferences();self.log('Bekend Cast-IP toegevoegd: '+str(ip));self.discover()
 def screen_groups(self):
  return device_menu.group_routes(self.castmap,self.selected_names(),self.protocol_prefs)
 def scroll_screens(self,event):
  step=-int(event.delta/120) if event.delta else 0
  if not step and event.delta:step=-1 if event.delta>0 else 1
  self.screen_canvas.yview_scroll(step,'units');return 'break'
 def bind_screen_scroll(self,widget):
  widget.bind('<MouseWheel>',self.scroll_screens)
  for child in widget.winfo_children():self.bind_screen_scroll(child)
 def select_all_screens(self):
  self.set_screen_selection({device_menu.preferred_route(routes,self.selected_names(),self.protocol_prefs,key) for key,routes in self.screen_groups().items()})
 def render_screens(self):
  selected=set(self.selected_names());self.screen_vars={};self.screen_choices={};scroll_pos=self.screen_canvas.yview()[0]
  for widget in self.screen_list.winfo_children():widget.destroy()
  groups=self.screen_groups()
  if not groups:ttk.Label(self.screen_list,text='Nog geen schermen gevonden. Zet de TV aan en zoek opnieuw.').pack(anchor='w');return
  for key,routes in sorted(groups.items(),key=lambda x:device_menu.base_name(x[1][0]).casefold()):
   name=device_menu.preferred_route(routes,selected,self.protocol_prefs,key)
   row=ttk.Frame(self.screen_list);row.pack(fill='x',pady=2)
   button=tk.Button(row,anchor='w',relief='flat',bd=0,padx=8,pady=4,font=('Segoe UI',10),command=lambda k=key:self.toggle_screen(k))
   button.pack(side='left',fill='x',expand=True);self.screen_vars[key]=button
   options={device_menu.protocol(n):n for n in routes};v=tk.StringVar(value=device_menu.protocol(name));self.screen_choices[key]=(routes,options,v)
   combo=ttk.Combobox(row,textvariable=v,values=list(options),state='readonly',width=13);combo.pack(side='right',padx=4);combo.bind('<<ComboboxSelected>>',lambda e,k=key:self.change_protocol(k))
   ttk.Label(row,text='Gevonden' if name in self.castmap else 'Offline',foreground='#137244' if name in self.castmap else '#526579').pack(side='right')
   self.bind_screen_scroll(row)
  self.refresh_screen_buttons();self.screen_list.update_idletasks();self.screen_canvas.configure(scrollregion=self.screen_canvas.bbox('all'));self.screen_canvas.yview_moveto(scroll_pos)
 def refresh_screen_buttons(self):
  selected=set(self.selected_names())
  for key,button in self.screen_vars.items():
   routes,options,v=self.screen_choices[key];name=options[v.get()];active=bool(set(routes)&selected)
   button.configure(text=('✓  Geselecteerd   ' if active else '□  Selecteren   ')+device_menu.base_name(name),bg='#d9f3e5' if active else '#f0f4f9',fg='#145c3d' if active else '#16324f',activebackground='#cce7f8',activeforeground='#16324f')
  self.update_target_summary()
 def change_protocol(self,key):
  routes,options,v=self.screen_choices[key];name=options[v.get()];self.protocol_prefs[key]=name
  selected=set(self.selected_names());active=bool(selected.intersection(routes));selected.difference_update(routes)
  if active:selected.add(name)
  self.set_screen_selection(selected)
 def toggle_screen(self,key):
  routes,options,v=self.screen_choices[key];name=options[v.get()];self.protocol_prefs[key]=name
  selected=set(self.selected_names());active=bool(selected.intersection(routes));selected.difference_update(routes)
  if not active:selected.add(name)
  self.set_screen_selection(selected,False)
 def set_screen_selection(self,names,render=True):
  names=set(names);primary=self.target.get()
  if primary not in names:primary=next(iter(sorted(names & set(self.castmap))),next(iter(sorted(names)),''))
  self.extra_targets=names-{primary};self.target.set(primary);self.update_target_summary();self.save_preferences()
  if render:self.render_screens()
  else:self.refresh_screen_buttons()
  self.log('Schermen opgeslagen: '+(', '.join(self.selected_names()) or 'geen'))
 def available_targets(self):
  names=self.selected_names();names=[device_menu.preferred_route([n for n in routes if n in names],names,self.protocol_prefs,key) for key,routes in self.screen_groups().items() if set(routes).intersection(names)];available=[(n,self.castmap[n]) for n in names if n in self.castmap]
  dlna_hosts={str(c.cast_info.host) for n,c in available if isinstance(c,dlna.Renderer)}
  available=[(n,c) for n,c in available if isinstance(c,dlna.Renderer) or str(c.cast_info.host) not in dlna_hosts]
  seen=set();unique=[]
  for n,c in available:
   host=str(c.cast_info.host)
   if host in seen:continue
   seen.add(host);unique.append((n,c))
  available=unique
  missing=[n for n in names if n not in self.castmap]
  if missing:self.log('Niet gevonden; overgeslagen: '+', '.join(missing))
  return available
 def prepare_cast(self,s):
  # Prepare only the transport; do not interrupt currently playing media.
  def work(name,c):
   try:
    c.wait(timeout=10)
    if self.session is s:self.q.put(dict(type="log",message=f"{name}: Cast-verbinding voorbereid na {time.monotonic()-s['start']:.1f} s"))
   except Exception as e:
    if self.session is s:self.q.put(dict(type="log",message=f"{name}: voorbereiding niet gelukt; normale Cast-poging blijft beschikbaar."))
  for name,c in s["targets"]:threading.Thread(target=work,args=(name,c),daemon=True).start()
 def discard_warm(self):
  stream,folder=self.warm_stream,self.warm_dir
  self.warm_stream=None;self.warm_dir=None
  if stream:stream.close()
  if folder:shutil.rmtree(folder,ignore_errors=True)
 def update_warm(self):
  if self.closed:return
  if not self.warm_enabled.get() or self.transport.get()!='go2rtc MP4 (experiment)':
   self.discard_warm();self.warm_status.set('Snelle start: uit');return
  if self.session:self.warm_status.set('Snelle start: camerasessie actief');return
  if not self.go_ok or self.go_busy:self.warm_status.set('Snelle start: wacht op go2rtc');return
  if self.warm_stream and self.warm_stream.proc.poll() is None:return
  self.discard_warm()
  self.warm_status.set('Snelle start: lokale server voorbereiden')
  folder=Path(tempfile.mkdtemp(prefix='warm-',dir=self.base))
  try:
   started=time.monotonic();self.warm_stream=localstream.LocalStream(ROOT,folder);self.warm_dir=folder
   self.warm_status.set('Snelle start: gereed (camera uit)');self.log(f'Performance: go2rtc vooraf gereed in {time.monotonic()-started:.2f} s; geen camera gestart.')
  except Exception as e:
   shutil.rmtree(folder,ignore_errors=True);self.warm_status.set('Snelle start: normale start beschikbaar');self.log('Performance: voorbereiden mislukt: '+type(e).__name__)
 def acquire_local(self,folder):
  started=time.monotonic()
  if self.warm_enabled.get() and self.warm_stream and self.warm_stream.proc.poll() is None:
   stream,workdir=self.warm_stream,self.warm_dir;self.warm_stream=None;self.warm_dir=None
   self.session['warm_dir']=workdir;self.warm_status.set('Snelle start: camerasessie actief');self.log('Performance: vooraf gestarte go2rtc overgenomen.');return stream
  self.discard_warm();stream=localstream.LocalStream(ROOT,folder);self.log(f'Performance: normale go2rtc-start {time.monotonic()-started:.2f} s.');return stream
 def ensure_go2rtc(self,repair=False):
  if self.go_busy:return
  if repair and self.session:self.log("Stop eerst het livebeeld voordat je go2rtc herstelt.");return
  if repair:self.discard_warm()
  self.go_busy=True;self.go_status.set("go2rtc: controleren / installeren…")
  def work():
   try:
    result=go2rtc_setup.install(ROOT,repair,lambda msg:self.q.put(dict(type="log",message=msg)))
    self.q.put(dict(type="goresult",ok=True,message=result))
   except Exception as e:self.q.put(dict(type="goresult",ok=False,message="go2rtc: "+str(e)))
  threading.Thread(target=work,daemon=True).start()
 def open_local_player(self):
  s=self.session
  if not s or not s.get("local"):
   self.log("Kies go2rtc MP4, stop de huidige sessie en start Test livebeeld → CAST; open daarna deze speler.");return
  webbrowser.open(s["local"].base+"/stream.html?src=doorbell&mode=webrtc")
 def cast_current(self):
  s=self.session
  if not s or s['test']:self.log('Start eerst Livebeeld op PC.');return
  if 'shown' not in s:self.log('Cast wordt voorbereid terwijl de camera start.')
  targets=self.available_targets()
  if not targets:self.log('Selecteer eerst een bereikbaar scherm.');return
  if s['cast'] is not None:self.log('Cast al actief of wordt voorbereid; bestaande sessie behouden.');return
  if targets[0][0]!=s.get('target'):self.log('Doelscherm gewijzigd; stop eerst en start Test livebeeld → CAST.');return
  if not s.get('url'):self.log('Geen Cast-server beschikbaar; stop en selecteer eerst een Nest Hub.');return
  try:
   self.send(dict(cmd='cast',id=s['id']));s['cast']=targets[0][1];s['targets']=targets;s['sent']=False;s['cast_start']=time.monotonic();s['preview']=False;self.prepare_cast(s);self.log('Cast aangevraagd voor huidige camerastream naar '+s['target'])
  except Exception as e:self.log(e)
 def test_cast_camera(self):
  self.request_camera_cast('TEST', interactive=True)
 def request_camera_cast(self, origin, interactive=False):
  if not self.devices.get(self.device.get()):
   self.log(origin+': geen geldige camera geselecteerd; Cast niet gestart.')
   if interactive:messagebox.showwarning('Camera','Selecteer een verbonden Eufy-camera.')
   return
  targets=self.available_targets()
  if not targets:
   self.log(origin+': geen geselecteerde schermen bereikbaar; Cast niet gestart.')
   if interactive:messagebox.showwarning('Cast','Selecteer minstens één gevonden Nest Hub of televisie.')
   return
  self.log(origin+' ECHTE CAMERA → CAST: '+', '.join(n for n,c in targets))
  self.start(False,False)
 def handle_ring(self,m):
  self.log('Aanbellen: '+m['name'])
  if not self.auto.get():
   self.log('Aanbellen genegeerd: Automatisch bij aanbellen staat UIT.');return
  selected=self.devices.get(self.device.get())
  if not selected:
   self.log('Aanbellen genegeerd: selecteer eerst de deurbel als camera.');return
  if selected!=m.get('sn'):
   self.log('Aanbellen genegeerd: geselecteerde camera komt niet overeen met de deurbel ('+self.device.get()+').');return
  self.request_camera_cast('ECHT AANBELLEN')
 def start(self,test,preview_only=False):
  if not preview_only and not self.session and self.profile.get() in ("Snel","Gebalanceerd","Stabiel"):
   direct=self.profile.get()=="Snel" or any("[DLNA" in n for n in self.selected_names())
   if direct!=(self.transport.get()=="go2rtc MP4 (experiment)"):self.apply_profile(self.profile.get())
  if self.transport.get()=="go2rtc MP4 (experiment)" and not self.go_ok:
   self.log("go2rtc nog niet gereed. Wacht op status Gereed en probeer opnieuw; HLS blijft beschikbaar.")
   if not self.go_busy:self.ensure_go2rtc()
   return
  if test:self.log('Synthetische videobron uitgeschakeld.');return
  if self.session and not test and not self.session['test'] and self.session['camera']==self.device.get():
   if not preview_only:self.cast_current()
   else:self.session['preview']=True;self.log('Camera is al actief; Windows-weergave ingeschakeld.')
   return
  if self.session:
   self.stop('Bronwissel');self.r.after(1500,lambda:self.start(test,preview_only));return
  with self.previewlock:self.previewframe=None
  try:
   duration=int(self.seconds.get());assert 15<=duration<=120,'Kies 15–120 seconden'
   targets=self.available_targets();primary=targets[0][0] if targets else ''
   if not preview_only and not targets:raise RuntimeError('Selecteer minstens één gevonden Nest Hub / Chromecast.')
   cast=targets[0][1] if targets else None;sn=None if test else self.devices[self.device.get()];assert test or (self.proc and self.proc.poll() is None),'Verbind Eufy eerst'
   # determine address on route to actual Cast device
   ip=None
   if cast and (not preview_only or not test):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
     sock.connect((str(cast.cast_info.host),8009));ip=sock.getsockname()[0]
   sid=secrets.token_urlsafe(18);folder=self.base/self.token/sid;folder.mkdir();self.session={'id':sid,'folder':folder,'cast':None if preview_only else cast,'test':test,'preview':preview_only,'duration':duration,'start':time.monotonic(),'sent':False,'ff':None,'target':primary,'targets':targets,'buffer_segments':cast_profile(self.castmode.get())[1],'segment_seconds':cast_profile(self.castmode.get())[0],'camera':self.device.get(),'extras':[], 'sn':sn}
   if self.transport.get()=='go2rtc MP4 (experiment)':
    self.session['local']=self.acquire_local(folder);self.log('go2rtc gestart: API en RTSP alleen op deze pc; experimentele MP4-uitvoer.')
   if ip and not self.server:
    base=self.base; prefix='/'+self.token+'/';app=self
    class Handler(SimpleHTTPRequestHandler):
     def __init__(self,*a,**kw):super().__init__(*a,directory=str(base),**kw)
     def do_GET(self):
      import urllib.parse
      p=urllib.parse.unquote(self.path.split('?')[0]); parts=p.split('/')
      if not p.startswith(prefix) or len(parts)!=4 or '..' in p:self.send_error(404);return
      if parts[-1]=='doorbell.ts':
       sess=app.session
       if not sess or sess['id']!=parts[2] or not sess.get('local'):self.send_error(404);return
       proc=None;total=0
       try:
        proc=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-rtsp_transport','tcp','-i',sess['local'].publish,'-map','0:v:0','-map','0:a:0?','-c','copy','-f','mpegts','-mpegts_flags','+resend_headers','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.send_response(200);self.send_header('Content-Type','video/mp2t');self.send_header('Connection','close');self.send_header('contentFeatures.dlna.org','DLNA.ORG_OP=00;DLNA.ORG_CI=0;DLNA.ORG_FLAGS=01700000000000000000000000000000');self.send_header('transferMode.dlna.org','Streaming');self.end_headers();self.close_connection=True
        while app.session is sess:
         data=proc.stdout.read1(16384)
         if not data:break
         self.wfile.write(data);self.wfile.flush();total+=len(data)
       except (OSError,ValueError) as e:app.q.put(dict(type='log',message='DLNA TS overdracht: '+type(e).__name__))
       finally:
        if proc:
         if proc.poll() is None:proc.kill()
         proc.wait();proc.stdout.close()
        app.q.put(dict(type='log',message=f'DLNA TS overdracht beëindigd; {total} bytes verzonden'))
       return
      if parts[-1]=='live.mp4':
       sess=app.session
       if not sess or sess['id']!=parts[2] or not sess.get('local'):self.send_error(404);return
       from urllib.request import urlopen
       try: upstream=urlopen(sess['local'].base+'/api/stream.mp4?src=doorbell',timeout=10)
       except OSError:self.send_error(503);return
       self.send_response(200);self.send_header('Content-Type','video/mp4');self.send_header('Connection','close');self.end_headers();self.close_connection=True
       try:
        with upstream:
         while app.session is sess:
          data=upstream.read1(16384)
          if not data:break
          self.wfile.write(data);self.wfile.flush()
       except (OSError,ValueError) as e:app.q.put(dict(type='log',message='HTTP MP4 overdracht beëindigd: '+type(e).__name__))
       return
      if not parts[-1].endswith(('.m3u8','.ts')):self.send_error(404);return
      super().do_GET()
     def do_HEAD(self):
      parts=self.path.split('?')[0].split('/');sess=app.session
      if len(parts)==4 and parts[1]==app.token and sess and parts[2]==sess['id'] and parts[3] in ('live.mp4','doorbell.ts') and sess.get('local'):
       self.send_response(200);self.send_header('Content-Type','video/mp2t' if parts[3]=='doorbell.ts' else 'video/mp4');self.send_header('Connection','close');self.end_headers();self.close_connection=True;return
      if not self.path.startswith(prefix):self.send_error(404);return
      super().do_HEAD()
     def list_directory(self,path):self.send_error(404);return None
     def end_headers(self):self.send_header('Access-Control-Allow-Origin','*');self.send_header('Cache-Control','no-store');super().end_headers()
     def log_message(self,fmt,*a):
      # Log filenames only, not the secret URL.
      if len(a)>=2:
       self.server.bridge_queue.put(dict(type='log',message='HTTP '+str(a[1])+' '+str(a[0]).split(' ')[0]+' '+self.path.split('?')[0].rsplit('/',1)[-1]))
     def do_OPTIONS(self):
      self.send_response(204);self.send_header('Access-Control-Allow-Methods','GET, HEAD, OPTIONS');self.send_header('Access-Control-Allow-Headers','Range, Content-Type');self.end_headers()
     extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.m3u8':'application/vnd.apple.mpegurl','.ts':'video/mp2t'}
    self.server=ThreadingHTTPServer((ip,0),Handler);self.server.bridge_queue=self.q;threading.Thread(target=self.server.serve_forever,daemon=True).start()
   self.session['url']=f'http://{ip}:{self.server.server_port}/{self.token}/{sid}/live.'+('mp4' if self.session.get('local') else 'm3u8') if ip and self.server else None
   self.source.configure(text='BRON: TESTVIDEO (geen camera)' if test else 'BRON: EUFY CAMERA — '+self.device.get());self.media_info.configure(text='Codec: — | Bronresolutie: — | FPS: —' if not test else 'Testbron: 640 × 360');self.show_preview()
   self.session['camera_request']=time.monotonic();self.log(f"Performance: camera-opdracht na {self.session['camera_request']-self.session['start']:.2f} s voorbereiding.")
   self.send(dict(cmd='start',sn=sn,id=sid,folder=str(folder),cast=not preview_only or bool(self.session.get('local')),duration=duration,segment_seconds=self.session['segment_seconds'],publish=self.session['local'].publish if self.session.get('local') else None))
   if not preview_only:
    self.prepare_cast(self.session)
    self.log('Cast-profiel: go2rtc MP4 zonder HLS-startbuffer.' if self.session.get('local') else f"Cast-profiel: {self.castmode.get()}; {self.session['segment_seconds']} s per segment; {self.session['buffer_segments']} segmenten startbuffer.")
   self.log('Wachten op echte Eufy-videoframes...')
  except Exception as e:self.log(e);self.stop()
 def stop(self,reason='Handmatig / afsluiten'):
  s=self.session;self.session=None
  if not s:return
  if self.previewproc:
   try:self.previewproc.terminate()
   except Exception:pass
   self.previewproc=None
  self.previewlabel.configure(image=self.blank,text='Geen videobeeld',compound='center');self.source.configure(text='BRON: GEEN');self.previewimg=None;self.preview_raw=None;self.media_info.configure(text='Codec: — | Bronresolutie: — | FPS: —')
  with self.previewlock:self.previewframe=None
  if s['ff']:s['ff'].terminate()
  if not s['test']:
   try:self.send({'cmd':'stop'})
   except Exception:pass
  for c in dict.fromkeys([s['cast']]+s.get('extras',[])):
   try:
    if isinstance(c,dlna.Renderer):c.stop_url(s['url'].rsplit('/',1)[0]+'/doorbell.ts' if c.format=='ts' else s['url'])
    elif c and c.media_controller.status.content_id==s['url']:c.media_controller.stop()
   except Exception:pass
  if s.get('local'):s['local'].close()
  if s.get('warm_dir'):shutil.rmtree(s['warm_dir'],ignore_errors=True)
  if not self.closed:self.r.after(2000,self.update_warm)
  shutil.rmtree(s['folder'],ignore_errors=True);self.r.after(2000,lambda folder=s['folder']:shutil.rmtree(folder,ignore_errors=True));self.log('Stream gestopt: '+reason)
 def poll(self):
  if self.closed:return
  while not self.q.empty():
   m=self.q.get();t=m.get('type')
   if t=='goresult':
    self.go_busy=False;self.go_ok=m['ok'];self.go_status.set('go2rtc: Gereed' if self.go_ok else 'go2rtc: installatie mislukt');self.log(m['message']);self.r.after_idle(self.update_warm)
   elif t=='lan':
    self.lan_busy=False;self.lan_rows=m['rows'];self.lan_notes=m['notes'];self.render_lan();self.log(f"LAN: {len(self.lan_rows)} apparaten. "+' '.join(self.lan_notes))
   elif t=='device':
    key=m['name']+' ('+m['sn'][-6:]+')';self.devices[key]=m['sn'];self.dev['values']=list(self.devices);self.log('Apparaat gevonden: '+key)
   elif t=='casterror':self.cast_busy=False;self.log('Cast zoeken mislukt: '+m['message'])
   elif t=='casts':
    self.cast_busy=False
    if self.browser:self.browser.stop_discovery()
    self.browser=m['browser'];self.castmap={**{n:c for n,c in self.castmap.items() if isinstance(c,dlna.Renderer)},**{c.name:c for c in m['casts'] if getattr(c.cast_info,'cast_type',None) not in ('audio','group')}};self.log('Cast-schermen gevonden: '+', '.join(self.castmap));
    for c in self.castmap.values():
     try:
      ip=ipaddress.IPv4Address(c.cast_info.host)
      if ip.is_private:self.known_hosts.add(str(ip))
     except ValueError:pass
    self.save_preferences();self.update_target_summary()
    self.render_screens()
   elif t=='dlna':
    self.castmap={**{n:c for n,c in self.castmap.items() if not isinstance(c,dlna.Renderer)},**{c.name:c for c in m['devices']}};self.log('DLNA-schermen: '+(', '.join(c.name for c in m['devices']) or 'geen'));self.render_screens()
   elif t=='tfa':
    code=simpledialog.askstring('Eufy','Verificatiecode uit e-mail:');
    if code:self.send(dict(cmd='verify',code=code))
   elif t=='captcha':
    self.log('Eufy vraagt CAPTCHA.');
    try:
     win=tk.Toplevel(self.r);win.title('Eufy CAPTCHA'); data=m['image'].split(',')[-1];win.img=tk.PhotoImage(data=data);ttk.Label(win,image=win.img).pack();v=tk.StringVar();ttk.Entry(win,textvariable=v).pack();ttk.Button(win,text='Verstuur',command=lambda:(self.send(dict(cmd='captcha',code=v.get())),win.destroy())).pack()
    except Exception:self.log('CAPTCHA-formaat niet ondersteund; sluit de app en probeer later opnieuw.')
   elif t=='ring':
    self.handle_ring(m)
   elif t=='route':
    if not self.session or self.session['id']!=m.get('id'):continue
    self.route_status.set('P2P: '+m.get('route','Onbekend')+' '+m.get('host',''));self.log('P2P-route: '+m.get('route','Onbekend')+' '+m.get('host',''))
   elif t=='metadata':
    if self.session and self.session['id']==m.get('id'):
     self.log(f"Performance: camera-metadata na {time.monotonic()-self.session.get('camera_request',self.session['start']):.2f} s sinds camera-opdracht.")
     self.session['source_size']=(m.get('width'),m.get('height'))
     self.media_info.configure(text=f"Codec: {m.get('codec','?')} | Bronresolutie: {m.get('width','?')} × {m.get('height','?')} | Bron-FPS: {m.get('fps','?')}")
   elif t=='streamerror':
    if self.session and self.session['id']==m.get('id'):self.log('Eufy streamstart mislukt: '+m['message']);self.stop('Eufy streamstart mislukt')
   elif t=='ended':
    if self.session and self.session['id']==m.get('id'):self.stop('HomeBase meldde einde P2P-stream')
   elif t=='targetresult':
    s=self.session
    if s and s['id']==m['id']:
     s['results'][m['name']]=m['ok'];self.log(m['name']+(': PLAYING bevestigd' if m['ok'] else ': Cast mislukt: '+m.get('message','')))
     if m['ok']:s.setdefault('cast_playing',time.monotonic());s.setdefault('shown',time.monotonic())
     elif len(s['results'])==len(s['targets']) and not any(s['results'].values()):self.stop('Geen enkel scherm kon afspelen')
   elif t=='castsent':
    if self.session and self.session['id']==m['id']:
     self.log('Cast-opdracht verzonden; wachten op PLAYING.')
     if self.session['test']:self.previewlabel.configure(text='Testvideo wordt naar de Nest Hub gestuurd')
   elif t=='castplaying':
    if self.session and self.session['id']==m['id']:
     self.session['cast_playing']=time.monotonic();self.session.setdefault('shown',time.monotonic());self.log('Nest Hub bevestigt PLAYING.')
   elif t=='castfailed':
    if self.session and self.session['id']==m['id']:
     self.log(m['message'])
     if self.session.get('preview'):self.session['cast']=None;self.session['sent']=False;self.session.pop('cast_start',None);self.session['shown']=time.monotonic()
     else:self.stop()
   else:self.log(m.get('message',{'connected':'Eufy cloud verbonden','push':'Push verbonden – test aanbellen','pushclose':'Push verbroken – automatisch aanbellen mogelijk niet beschikbaar; livebeeld blijft actief','disconnected':'Eufy verbinding gesloten'}.get(t,t)))
  s=self.session
  if s:
   now=time.monotonic()
   with self.previewlock:
    frame=self.previewframe;self.previewframe=None
   if frame and frame[0]==s['id'] and frame[1]==('test' if s['test'] else 'camera'):
    if s['preview']:
     self.preview_raw=frame[2];self.draw_preview()
    else:self.previewlabel.configure(image=self.blank,text='CAST → '+', '.join(name for name,c in s['targets']),compound='center')
    if 'shown' not in s:self.log(f'Eerste echte cameraframe ontvangen na {now-s["start"]:.1f} s; '+('Windows-weergave' if s['preview'] else 'Cast-uitvoer naar '+s['target']));s['shown']=now
    s['lastframe']=now
    if now-s.get('last_ui',0)>1:
     self.source.configure(text=('BRON: TESTVIDEO (geen camera)' if s['test'] else 'BRON: EUFY CAMERA — '+s['camera'])+' | LIVE');s['last_ui']=now
   if s['cast'] is not None and not s['sent']:
    s.setdefault('cast_start',now)
    playlist=s['folder']/'live.m3u8'
    try:
     lines=playlist.read_text().splitlines()
     entries=[x.strip() for x in lines if x.strip() and not x.startswith('#')]
     durations=[float(x.split(':',1)[1].split(',')[0]) for x in lines if x.startswith('#EXTINF:')]
     n=s['buffer_segments'];ready=len(entries)>=n and len(durations)>=n and sum(durations[-n:])>=s['segment_seconds']*n-0.25 and all((s['folder']/x).is_file() and (s['folder']/x).stat().st_size>0 for x in entries[-n:])
    except (OSError,UnicodeError,ValueError):ready=False
    if s.get('local'):
     if now-s.get('local_check',0)>1:
      s['local_check']=now;s['local_ready']=s['local'].ready()
     ready=s.get('local_ready',False);self.buffer_status.set('go2rtc: '+('RTSP-bron gereed' if ready else 'wacht op RTSP-bron'))
    if ready and not s['test'] and 'lastframe' in s and now-s['lastframe']<3:
     s['sent']=True;s['extras']=[c for name,c in s['targets'][1:]];s['results']={};self.log(('Cast: go2rtc-bron gereed; experimentele MP4 zonder HLS-segmenten' if s.get('local') else f'Cast: {n} complete HLS-segmenten ({sum(durations[-n:]):.1f} s)')+'; doelen: '+', '.join(name for name,c in s['targets']))
     def cast_work(name,c,s=s):
      try:
       from urllib.request import urlopen
       if not s.get('local'):
        with urlopen(s['url'],timeout=5) as response:
         if b'#EXTM3U' not in response.read():raise RuntimeError('Ongeldige HLS-playlist')
       c.wait(timeout=10)
       if self.session is not s:return
       if isinstance(c,dlna.Renderer) and not s.get('local'):raise RuntimeError('DLNA vereist go2rtc MP4 voor deze test')
       mc=c.media_controller;url=s['url']
       if isinstance(c,dlna.Renderer):
        if c.format=='ts':url=url.rsplit('/',1)[0]+'/doorbell.ts'
        mc.play_media(url,'video/mp2t' if c.format=='ts' else 'video/mp4',log=lambda msg:self.q.put(dict(type='log',message=name+': '+msg)),active=lambda:self.session is s)
       else:mc.play_media(s['url'],'video/mp4' if s.get('local') else 'application/vnd.apple.mpegurl',stream_type='LIVE',title='Eufy Nest Bridge')
       self.q.put(dict(type='log',message='Cast-opdracht naar '+name))
       deadline=time.monotonic()+(30 if isinstance(c,dlna.Renderer) else 25);previous=None
       while self.session is s and time.monotonic()<deadline:
        st=mc.status;state=st.player_state;matching=st.content_id==url
        if (state,matching)!=previous:
         previous=(state,matching);self.q.put(dict(type='log',message=f'{name}: {state}; juiste stream: {matching}'))
        if matching and state=='PLAYING':
         self.q.put(dict(type='targetresult',id=s['id'],name=name,ok=True));self.q.put(dict(type='log',message=f'{name}: eerste PLAYING na {time.monotonic()-s["start"]:.1f} s sinds camerasessie gestart.'));return
        if matching and state=='IDLE' and getattr(st,'idle_reason',None)=='ERROR':raise RuntimeError('Mediafout')
        time.sleep(0.5)
       if self.session is s:raise RuntimeError('Geen PLAYING binnen wachttijd')
      except Exception as e:self.q.put(dict(type='targetresult',id=s['id'],name=name,ok=False,message=str(e)))
     for name,c in s['targets']:threading.Thread(target=cast_work,args=(name,c),daemon=True).start()
    elif now-s['cast_start']>40:
     self.log('Cast: geen gereedstaande videobron binnen 40 seconden.');s['cast']=None;s.pop('cast_start',None);s['shown']=now
     if not s['preview']:self.stop('Cast starttimeout')
   if s.get('cast') and not s.get('local') and now-s.get('hls_poll',0)>3:
    s['hls_poll']=now
    try:
     lines=(s['folder']/'live.m3u8').read_text().splitlines()
     seq=int(next(x.split(':',1)[1] for x in lines if x.startswith('#EXT-X-MEDIA-SEQUENCE:')))
     ds=[float(x.split(':',1)[1].split(',')[0]) for x in lines if x.startswith('#EXTINF:')]
     edge=seq+len(ds)
     prev=s.get('hls_measure')
     self.buffer_status.set(f'HLS: playlist {sum(ds):.0f}s · {len(ds)} segmenten')
     if prev and edge>prev[0]:
      self.log(f'HLS: laatste segment {ds[-1]:.2f}s; {edge-prev[0]} nieuwe segmenten in {now-prev[1]:.1f}s; playlist {sum(ds):.1f}s.')
     if not prev or edge!=prev[0]:s['hls_measure']=(edge,now)
    except (OSError,ValueError,StopIteration,IndexError):pass
   if s.get('cast_playing') and s.get('cast') and now-s.get('status_poll',0)>1:
    s['status_poll']=now
    for name,c in s['targets']:
     if not s.get('results',{}).get(name):continue
     status=c.media_controller.status;current=(status.player_state,status.content_id==(s['url'].rsplit('/',1)[0]+'/doorbell.ts' if isinstance(c,dlna.Renderer) and c.format=='ts' else s.get('url')));states=s.setdefault('last_cast_statuses',{})
     if current!=states.get(name):
      states[name]=current;self.log(f'{name} tijdens livebeeld: {current[0]}; juiste stream: {current[1]}')
      if current==('BUFFERING',True):
       s['rebuffer_count']=s.get('rebuffer_count',0)+1;self.log(f'Bufferonderbrekingen totaal: {s["rebuffer_count"]}')
       if self.adaptive.get() and not s.get('local') and s['rebuffer_count']==2 and self.castmode.get()!='Stabiel (15 s)':
        self.castmode.set('Stabiel (15 s)');self.log('Herbuffering vastgesteld: volgende sessie gebruikt stabiele 15 s modus; huidige stream blijft intact.')
   if s.get('lastframe') and now-s['lastframe']>12:
    self.log('Geen nieuwe videoframes gedurende 12 seconden; stream gestopt.');self.stop('Geen nieuwe frames')
   elif ('shown' not in s and now-s['start']>35) or ('shown' in s and s['cast'] is None and now-s['shown']>s['duration']) or ('cast_playing' in s and now-s['cast_playing']>s['duration']):self.log('Geen beeld binnen 35 seconden.' if 'shown' not in s else 'Weergaveduur verstreken.');self.stop('Starttimeout of weergaveduur')
  self.r.after(70,self.poll)
 def close(self):
  self.save_now();self.closed=True;self.stop();self.discard_warm()
  if self.proc:
   try:self.send({'cmd':'quit'});self.proc.wait(timeout=5)
   except Exception:self.proc.terminate()
  if self.server:self.server.shutdown();self.server.server_close()
  if self.browser:self.browser.stop_discovery()
  self.tmp.cleanup();self.r.destroy()
if __name__=='__main__':
 r=tk.Tk();App(r);r.mainloop()
