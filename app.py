import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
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
ROOT=Path(__file__).resolve().parent
CAST_MODES={
 "Stabiel (15 s)":(3,5), "Sneller (12 s)":(3,4), "Snel (9 s)":(3,3),
 "Fast (6 s)":(2,3), "Ultra (3 s)":(1,3)
}
def cast_profile(mode):return CAST_MODES.get(mode,CAST_MODES["Stabiel (15 s)"])
class App:
 def __init__(self,r):
  self.r=r; r.title('Eufy Nest Bridge 0.27 – prototype'); r.geometry('1240x900');r.minsize(900,700); self.q=queue.Queue(); self.proc=None; self.devices={}; self.cast=None; self.castmap={}; self.cast_busy=False; self.extra_targets=set(); self.browser=None; self.session=None; self.server=None; self.closed=False; self.previewwin=None; self.previewproc=None; self.previewframe=None; self.previewlock=threading.Lock(); self.previewimg=None
  self.tmp=tempfile.TemporaryDirectory(); self.base=Path(self.tmp.name); self.token=secrets.token_urlsafe(24); self.base.joinpath(self.token).mkdir()
  self.user=tk.StringVar(); self.password=tk.StringVar(); self.device=tk.StringVar(); self.target=tk.StringVar(); self.seconds=tk.StringVar(value='60'); self.auto=tk.BooleanVar(value=False); self.safe=tk.BooleanVar(value=False)
  self.saved=settings.load();self.saved_user=self.saved.get('user','');self.remember=tk.BooleanVar(value=bool(self.saved.get('remember',False)));self.reconnect=tk.BooleanVar(value=bool(self.saved.get('reconnect',False)));self.autosave_job=None;self.known_hosts=set(self.saved.get('known_hosts',[]));self.castmode=tk.StringVar(value=self.saved.get('castmode','Stabiel (15 s)'));self.target_summary=tk.StringVar()
  self.p2pmode=tk.StringVar(value=self.saved.get("p2pmode","Automatisch"));self.route_status=tk.StringVar(value="P2P: nog niet verbonden");self.buffer_status=tk.StringVar(value="HLS: wacht op beeld");self.adaptive=tk.BooleanVar(value=self.saved.get("adaptive",True));self.active_p2p=None;self.transport=tk.StringVar(value=self.saved.get("transport","HLS (bestaande profielen)"))
  self.go_status=tk.StringVar(value="go2rtc: controleren…");self.go_busy=False;self.go_ok=False
  self.apply_theme()
  frame=ttk.Frame(r,padding=14); frame.pack(fill='both',expand=True)
  ttk.Label(frame,text='EUFY  /  NEST BRIDGE',font=('Segoe UI',21,'bold')).pack(anchor='w'); ttk.Label(frame,text='LIVE DASHBOARD   /   Camera · Cast · Netwerk').pack(anchor='w',pady=(0,4))
  for label,var,mask in [('Gedeeld Eufy-account',self.user,''),('Wachtwoord',self.password,'*')]:
   row=ttk.Frame(frame);row.pack(fill='x',pady=3);ttk.Label(row,text=label,width=25).pack(side='left');ttk.Entry(row,textvariable=var,show=mask).pack(side='left',fill='x',expand=True)
  ttk.Checkbutton(frame,text='Ik gebruik een apart, gedeeld Eufy-account',variable=self.safe).pack(anchor='w'); ttk.Button(frame,text='1. Verbind Eufy',command=self.connect).pack(anchor='w',pady=5)
  prefs=ttk.Frame(frame);prefs.pack(fill='x');ttk.Checkbutton(prefs,text='Wachtwoord onthouden (DPAPI)',variable=self.remember).pack(side='left');ttk.Checkbutton(prefs,text='Automatisch Eufy verbinden',variable=self.reconnect).pack(side='left');ttk.Button(prefs,text='Instellingen opslaan',command=self.save_now).pack(side='left');ttk.Button(prefs,text='Wachtwoord vergeten',command=self.forget_password).pack(side='left')
  # Source and destinations are deliberately independent.
  route=ttk.Frame(frame);route.pack(fill='x',pady=6)
  route.columnconfigure(0,weight=1);route.columnconfigure(1,weight=2)
  sourcebox=ttk.LabelFrame(route,text='EUFY  /  Videobron',style='Source.TLabelframe',padding=9);sourcebox.grid(row=0,column=0,sticky='nsew',padx=(0,6))
  ttk.Label(sourcebox,text='Kies één Eufy-camera').pack(anchor='w')
  self.dev=ttk.Combobox(sourcebox,textvariable=self.device,state='readonly');self.dev.pack(fill='x',pady=5);self.dev.set('Selecteer deurbel na verbinden')
  ttk.Label(sourcebox,text='De gekozen deurbel activeert de Cast-route.',wraplength=280).pack(anchor='w')
  dest=ttk.LabelFrame(route,text='CAST  /  Beeldschermen',style='Dest.TLabelframe',padding=9);dest.grid(row=0,column=1,sticky='nsew')
  controls=ttk.Frame(dest);controls.pack(fill='x')
  ttk.Button(controls,text='Opnieuw zoeken',command=self.discover).pack(side='left');ttk.Button(controls,text='TV via IP',command=self.add_cast_ip).pack(side='left',padx=4);ttk.Button(controls,text='Alles',command=lambda:self.set_screen_selection(set(self.castmap)|set(self.selected_names()))).pack(side='left');ttk.Button(controls,text='Geen',command=lambda:self.set_screen_selection(set())).pack(side='left',padx=4)
  sc=ttk.Frame(dest);sc.pack(fill='x',pady=4)
  self.screen_canvas=tk.Canvas(sc,height=105,bg='#182437',highlightthickness=0);self.screen_canvas.pack(side='left',fill='x',expand=True)
  scroll=ttk.Scrollbar(sc,orient='vertical',command=self.screen_canvas.yview);scroll.pack(side='right',fill='y');self.screen_canvas.configure(yscrollcommand=scroll.set)
  self.screen_list=ttk.Frame(self.screen_canvas);self.screen_window=self.screen_canvas.create_window((0,0),window=self.screen_list,anchor='nw')
  self.screen_list.bind('<Configure>',lambda e:self.screen_canvas.configure(scrollregion=self.screen_canvas.bbox('all')));self.screen_canvas.bind('<Configure>',lambda e:self.screen_canvas.itemconfigure(self.screen_window,width=e.width))
  self.screen_vars={};ttk.Label(dest,textvariable=self.target_summary,style='Status.TLabel',wraplength=540).pack(anchor='w')
  row=ttk.Frame(frame);row.pack(fill='x');ttk.Button(row,text='3. Livebeeld op PC (alleen PC)',command=lambda:self.start(False,True)).pack(side='left');ttk.Button(row,text='4. Test livebeeld → CAST',command=self.test_cast_camera).pack(side='left',padx=5);ttk.Button(row,text='Stop beeld',command=self.stop).pack(side='left');ttk.Button(row,text='Simuleer aanbellen → CAST',command=self.test_cast_camera).pack(side='left',padx=5)
  row=ttk.Frame(frame);row.pack(fill='x',pady=8);ttk.Label(row,text='Weergaveduur (sec)').pack(side='left');ttk.Entry(row,textvariable=self.seconds,width=6).pack(side='left',padx=5);self.auto_button=tk.Button(row,command=self.toggle_auto,relief='flat',padx=12,pady=5,font=('Segoe UI',10,'bold'),activeforeground='white');self.auto_button.pack(side='left',padx=4);self.refresh_auto_button();ttk.Label(row,text='  Cast-start:').pack(side='left');ttk.Combobox(row,textvariable=self.castmode,values=tuple(CAST_MODES),state='readonly',width=17).pack(side='left')
  net=ttk.LabelFrame(frame,text='Netwerk & streaming',padding=8);net.pack(fill='x',pady=4)
  nr=ttk.Frame(net);nr.pack(fill='x');ttk.Label(nr,text='P2P-modus').pack(side='left');ttk.Combobox(nr,textvariable=self.p2pmode,values=('Automatisch','Alleen lokaal'),state='readonly',width=16).pack(side='left',padx=8);ttk.Label(nr,text='Wijziging actief na herstart app').pack(side='left');ttk.Checkbutton(nr,text='Bufferadvies automatisch',variable=self.adaptive).pack(side='right')
  tr=ttk.Frame(net);tr.pack(fill='x',pady=4);ttk.Label(tr,text='Streamingroute').pack(side='left');ttk.Combobox(tr,textvariable=self.transport,values=('HLS (bestaande profielen)','go2rtc MP4 (experiment)'),state='readonly',width=28).pack(side='left',padx=8);ttk.Button(tr,text='Open lokale go2rtc-speler',command=self.open_local_player).pack(side='left');
  gr=ttk.Frame(net);gr.pack(fill='x',pady=3);ttk.Label(gr,textvariable=self.go_status).pack(side='left');ttk.Button(gr,text='go2rtc herstellen',command=lambda:self.ensure_go2rtc(True)).pack(side='right')
  nr=ttk.Frame(net);nr.pack(fill='x',pady=(5,0));ttk.Label(nr,textvariable=self.route_status,style='Status.TLabel').pack(side='left');ttk.Label(nr,textvariable=self.buffer_status,style='Status.TLabel').pack(side='right')
  view=ttk.Frame(frame);view.pack(fill='both',expand=True,pady=4)
  display=ttk.LabelFrame(view,text='Live videospeler',padding=5);display.pack(side='left',fill='both')
  logpanel=ttk.LabelFrame(view,text='Activiteitenlog',padding=5);logpanel.pack(side='left',fill='both',expand=True,padx=(8,0))
  self.logbox=tk.Text(logpanel,width=40,height=15,state='disabled',wrap='word',font=('Consolas',9),background='#101827',foreground='#d9e7f5',insertbackground='white',relief='flat',padx=8,pady=8);self.logbox.pack(fill='both',expand=True)
  ttk.Button(logpanel,text='Kopieer activiteitenlog',command=self.copy_log).pack(anchor='e',pady=3)
  self.source=ttk.Label(display,text='BRON: GEEN — selecteer een camera en start Livebeeld op PC',font=('Segoe UI',11,'bold'));self.source.pack(anchor='w')
  self.previewlabel=ttk.Label(display,text='Geen videobeeld',anchor='center');self.previewlabel.pack(fill='x');self.blank=tk.PhotoImage(width=640,height=360);self.blank.put('#18202c',to=(0,0,640,360));self.previewlabel.configure(image=self.blank,compound='center',foreground='white')
  self.media_info=ttk.Label(display,text='Codec: — | Bronresolutie: — | FPS: —');self.media_info.pack(anchor='w')
  ttk.Button(display,text='Volledig scherm (Esc = terug)',command=self.fullscreen).pack(anchor='e');r.bind('<Escape>',lambda e:r.attributes('-fullscreen',False))
  ttk.Button(frame,text='LAN-detectie (zonder Eufy-account)',command=self.lan_window).pack(anchor='w',pady=4)
  self.lan_busy=False; self.lan_rows=[]; self.lan_notes=[]; self.lanwin=None
  panel=ttk.LabelFrame(frame,text='HomeBase 1 / lokale apparaten',padding=8);panel.pack(fill='both',pady=6)
  self.mainstatus=ttk.Label(panel,text='Detectie wordt gestart');self.mainstatus.pack(anchor='w')
  self.mainlist=ttk.Treeview(panel,columns=('ip','mac','name','hint','rtsp'),show='headings',height=3);self.mainlist.pack(fill='x')
  for c,t,w in zip(('ip','mac','name','hint','rtsp'),('IP','MAC','Hostnaam','Fabrikant / herkenning','RTSP'),(105,135,150,230,200)):self.mainlist.heading(c,text=t);self.mainlist.column(c,width=w)
  bar=ttk.Frame(panel);bar.pack(fill='x',pady=4);ttk.Button(bar,text='Opnieuw scannen',command=lambda:self.scan_lan(True)).pack(side='left');ttk.Label(bar,text='  Handmatig IP:').pack(side='left');self.manualip=tk.StringVar();ttk.Entry(bar,textvariable=self.manualip,width=18).pack(side='left');ttk.Button(bar,text='Controleer IP',command=self.manual_lan).pack(side='left');self.mainlist.bind('<<TreeviewSelect>>',self.pick_ip)
  self.restore_settings();self.refresh_auto_button();self.render_screens();r.after(1200,self.ensure_go2rtc);self.log('v0.27: instellingen geladen; automatisch aanbellen '+('aan' if self.auto.get() else 'uit')+'.');r.protocol('WM_DELETE_WINDOW',self.close);r.after(100,self.poll);r.after(500,lambda:self.scan_lan(True));r.after(800,self.discover)
 def apply_theme(self):
  self.r.configure(bg='#101827');self.r.option_add('*Toplevel.background','#101827');self.r.option_add('*Font','{Segoe UI} 10')
  st=ttk.Style(self.r);st.theme_use('clam');st.configure('.',background='#182437',foreground='#e6eef8',font=('Segoe UI',10),bordercolor='#34465f',lightcolor='#34465f',darkcolor='#34465f',troughcolor='#101827',fieldbackground='#101827');st.configure('TFrame',background='#182437');st.configure('TLabel',background='#182437');st.configure('Status.TLabel',foreground='#6ee7d2',font=('Segoe UI',10,'bold'));st.configure('TButton',background='#28486c',foreground='#ffffff',padding=(9,5));st.map('TButton',background=[('active','#36679b'),('pressed','#1f3855')]);st.configure('TCombobox',fieldbackground='#101827',foreground='#e6eef8',arrowcolor='#e6eef8');st.map('TCombobox',fieldbackground=[('readonly','#101827')],foreground=[('readonly','#e6eef8')]);st.configure('TEntry',fieldbackground='#101827',insertcolor='#ffffff');st.configure('TCheckbutton',indicatorbackground='#101827');st.map('TCheckbutton',background=[('active','#22334b')]);st.configure('TLabelframe',background='#182437');st.configure('TLabelframe.Label',background='#182437',foreground='#8bc7ff',font=('Segoe UI',10,'bold'));st.configure('Treeview',background='#101827',fieldbackground='#101827',foreground='#e6eef8',rowheight=24);st.configure('Treeview.Heading',background='#28486c',foreground='#ffffff');st.map('Treeview',background=[('selected','#285b91')]);self.r.option_add('*TCombobox*Listbox.background','#101827');self.r.option_add('*TCombobox*Listbox.foreground','#e6eef8')
  st.configure('Source.TLabelframe.Label',foreground='#f87171');st.configure('Dest.TLabelframe.Label',foreground='#4ade80')
 def restore_settings(self):
  d=self.saved
  for var,key,default in [(self.user,'user',''),(self.device,'device','Selecteer deurbel na verbinden'),(self.target,'target',''),(self.seconds,'seconds','60'),(self.manualip,'manualip','')]:
   var.set(d.get(key) or default)
  self.safe.set(bool(d.get('safe',False)));self.auto.set(bool(d.get('auto',False)));self.extra_targets=set(d.get('extra_targets',[]))
  if self.remember.get() and self.user.get():
   try:self.password.set(settings.get_password(self.user.get()) or '');self.log('Versleuteld wachtwoord geladen.' if self.password.get() else 'Geen opgeslagen wachtwoord gevonden.')
   except Exception:self.log('Windows-kluis niet beschikbaar; vul wachtwoord handmatig in.')
  for var in (self.user,self.device,self.target,self.seconds,self.manualip,self.safe,self.auto,self.remember,self.reconnect,self.castmode,self.p2pmode,self.adaptive,self.transport):var.trace_add('write',self.schedule_save)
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
   d=dict(user=user,device=self.device.get(),target=self.target.get(),seconds=self.seconds.get(),manualip=self.manualip.get(),safe=self.safe.get(),auto=self.auto.get(),remember=self.remember.get(),reconnect=self.reconnect.get(),extra_targets=sorted(self.extra_targets),known_hosts=sorted(self.known_hosts),castmode=self.castmode.get(),p2pmode=self.p2pmode.get(),adaptive=self.adaptive.get(),transport=self.transport.get())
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
  self.r.clipboard_clear();self.r.clipboard_append(self.logbox.get('1.0','end-1c'))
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
  self.logbox.configure(state='normal');self.logbox.insert('end',time.strftime('%H:%M:%S')+'  '+str(s)+'\n');self.logbox.see('end');self.logbox.configure(state='disabled')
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
 def show_preview(self):
  self.previewlabel.configure(image=self.blank,text='Wachten op eerste videoframe...',compound='center')
 def selected_names(self):
  primary=self.target.get();return ([primary] if primary else [])+sorted(self.extra_targets-{primary})
 def update_target_summary(self):
  self.target_summary.set(f'{len(self.selected_names())} geselecteerd: '+(', '.join(self.selected_names()) or 'geen'))
 def add_cast_ip(self):
  raw=simpledialog.askstring('TV toevoegen','Lokaal IPv4-adres van de TV/Chromecast (TV ingeschakeld):',parent=self.r)
  if not raw:return
  try:
   ip=ipaddress.IPv4Address(raw.strip());assert ip.is_private and not (ip.is_loopback or ip.is_unspecified or ip.is_link_local), 'Gebruik een lokaal IP-adres.'
  except (ValueError,AssertionError):messagebox.showwarning('IP','Vul een geldig lokaal IPv4-adres in.');return
  self.known_hosts.add(str(ip));self.save_preferences();self.log('Bekend Cast-IP toegevoegd: '+str(ip));self.discover()
 def render_screens(self):
  selected=set(self.selected_names());self.screen_vars={}
  for widget in self.screen_list.winfo_children():widget.destroy()
  names=sorted(set(self.castmap)|selected,key=str.casefold)
  if not names:ttk.Label(self.screen_list,text='Nog geen schermen gevonden. Zet de TV aan en zoek opnieuw.').pack(anchor='w');return
  for name in names:
   c=self.castmap.get(name)
   row=ttk.Frame(self.screen_list);row.pack(fill='x',pady=1)
   button=tk.Button(row,anchor='w',relief='flat',bd=0,padx=8,pady=4,font=('Segoe UI',10),command=lambda n=name:self.toggle_screen(n))
   button.pack(side='left',fill='x',expand=True);self.screen_vars[name]=button
   ttk.Label(row,text=('Gevonden · '+str(c.cast_info.model_name or '') if c else 'Niet gevonden'),foreground='#86efac' if c else '#a7b3c5').pack(side='right')
  self.refresh_screen_buttons()
 def refresh_screen_buttons(self):
  selected=set(self.selected_names())
  for name,button in self.screen_vars.items():
   active=name in selected
   button.configure(text=('✓  Geselecteerd   ' if active else '□  Selecteren   ')+name,bg='#205c43' if active else '#101827',fg='#ffffff',activebackground='#2c7355',activeforeground='#ffffff')
  self.update_target_summary()
 def toggle_screen(self,name):
  names=set(self.selected_names())
  if name in names:names.remove(name)
  else:names.add(name)
  self.set_screen_selection(names,False)
 def set_screen_selection(self,names,render=True):
  names=set(names);primary=self.target.get()
  if primary not in names:primary=next(iter(sorted(names & set(self.castmap))),next(iter(sorted(names)),''))
  self.extra_targets=names-{primary};self.target.set(primary);self.update_target_summary();self.save_preferences()
  if render:self.render_screens()
  else:self.refresh_screen_buttons()
  self.log('Schermen opgeslagen: '+(', '.join(self.selected_names()) or 'geen'))
 def available_targets(self):
  names=self.selected_names();available=[(n,self.castmap[n]) for n in names if n in self.castmap]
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
 def ensure_go2rtc(self,repair=False):
  if self.go_busy:return
  if repair and self.session:self.log("Stop eerst het livebeeld voordat je go2rtc herstelt.");return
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
    self.session['local']=localstream.LocalStream(ROOT,folder);self.log('go2rtc gestart: API en RTSP alleen op deze pc; experimentele MP4-uitvoer.')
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
  self.previewlabel.configure(image=self.blank,text='Geen videobeeld',compound='center');self.source.configure(text='BRON: GEEN');self.previewimg=None;self.media_info.configure(text='Codec: — | Bronresolutie: — | FPS: —')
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
  shutil.rmtree(s['folder'],ignore_errors=True);self.r.after(2000,lambda folder=s['folder']:shutil.rmtree(folder,ignore_errors=True));self.log('Stream gestopt: '+reason)
 def poll(self):
  if self.closed:return
  while not self.q.empty():
   m=self.q.get();t=m.get('type')
   if t=='goresult':
    self.go_busy=False;self.go_ok=m['ok'];self.go_status.set('go2rtc: Gereed' if self.go_ok else 'go2rtc: installatie mislukt');self.log(m['message'])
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
     self.previewimg=tk.PhotoImage(data=b'P6\n640 360\n255\n'+frame[2],format='PPM');self.previewlabel.configure(image=self.previewimg,text='')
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
  self.save_now();self.closed=True;self.stop()
  if self.proc:
   try:self.send({'cmd':'quit'});self.proc.wait(timeout=5)
   except Exception:self.proc.terminate()
  if self.server:self.server.shutdown();self.server.server_close()
  if self.browser:self.browser.stop_discovery()
  self.tmp.cleanup();self.r.destroy()
if __name__=='__main__':
 r=tk.Tk();App(r);r.mainloop()
