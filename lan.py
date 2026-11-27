"""Read-only Windows IPv4 neighbour discovery. No authentication or camera commands."""
import subprocess, json, ipaddress, socket, concurrent.futures, re
PS = r'''$ErrorActionPreference='Stop'; $a=@(Get-NetIPConfiguration | Where-Object {$_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up'} | ForEach-Object {$c=$_; $_.IPv4Address | ForEach-Object {[pscustomobject]@{ip=$_.IPAddress; prefix=$_.PrefixLength; idx=$c.InterfaceIndex; gateway=$c.IPv4DefaultGateway.NextHop}}}); $n=@(Get-NetNeighbor -AddressFamily IPv4 | Select-Object IPAddress,LinkLayerAddress,InterfaceIndex,State); @{adapters=$a;neighbors=$n}|ConvertTo-Json -Depth 5 -Compress'''
def snapshot():
 p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',PS],capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if p.returncode: raise RuntimeError('Windows netwerkgegevens niet beschikbaar: '+p.stderr.strip())
 return json.loads(p.stdout)
def ping(ip):
 try: subprocess.run(['ping.exe','-n','1','-w','350',str(ip)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 except (OSError,subprocess.TimeoutExpired): pass

def candidates(data):
 nets={}
 for a in data['adapters']:
  ip=ipaddress.IPv4Address(a['ip']); net=ipaddress.IPv4Network(f"{ip}/{a['prefix']}",strict=False)
  if ip.is_private and not ip.is_loopback and not ip.is_link_local: nets.setdefault(a['idx'],[]).append((net,ip,a['gateway']))
 out={}
 for n in data['neighbors']:
  try: ip=ipaddress.IPv4Address(n['IPAddress'])
  except ValueError: continue
  mac=n.get('LinkLayerAddress') or ''
  if not re.fullmatch(r'(?:[0-9A-Fa-f]{2}[-:]){5}[0-9A-Fa-f]{2}',mac) or int(mac.replace('-','').replace(':',''),16)==0 or int(mac[:2],16)&1: continue
  if str(n.get('State')) in ('0','1','Unreachable','Incomplete'): continue
  for net,own,gw in nets.get(n['InterfaceIndex'],[]):
   if ip in net and ip not in (own,net.network_address,net.broadcast_address) and str(ip)!=gw: out[str(ip)]=mac
 return out

from pathlib import Path
from functools import lru_cache
PREFIXES={'8C8580','0417B6','102CB1','2C8D48','90BFD9','F49D8A','E8EECC','AC122F','007F1D','7CE913'}
@lru_cache(maxsize=1)
def database():
 try: return json.loads(Path(__file__).with_name('oui.json').read_text(encoding='utf-8'))
 except (OSError, ValueError): return {}
def manufacturer(mac):
 m=re.sub(r'[^0-9A-Fa-f]','',mac).upper()
 if len(m)!=12:return 'Onbekend'
 if int(m[:2],16)&2:return 'Lokaal / prive MAC'
 db=database()
 return next((db[m[:n]] for n in (9,7,6) if m[:n] in db),'Onbekende fabrikant')
def hint_for(mac,name=''):
 vendor=manufacturer(mac)
 prefix=re.sub(r'[^0-9A-Fa-f]','',mac).upper()[:6]
 if re.search(r'eufy|homebase|anker',name,re.I) or prefix in PREFIXES or re.search(r'Smart Innovation|Fantasia Trading|Anker Innovations',vendor,re.I):
  return 'Mogelijk Eufy | '+vendor
 return vendor
def probe(ip,mac):
 try: name=socket.gethostbyaddr(ip)[0]
 except OSError: name=''
 try:
  with socket.create_connection((ip,554),timeout=.45): rtsp='TCP 554 open (geen stream bevestigd)'
 except OSError: rtsp='TCP 554 niet bereikbaar'
 hint=hint_for(mac,name)
 return (ip,mac,name or '-',hint,rtsp)

def scan(active=False):
 data=snapshot(); notes=[]
 if active:
  hosts=set()
  for a in data['adapters']:
   ip=ipaddress.IPv4Address(a['ip']); net=ipaddress.IPv4Network(f"{ip}/{a['prefix']}",strict=False)
   if not ip.is_private or ip.is_loopback or ip.is_link_local: continue
   if net.num_addresses>256: net=ipaddress.IPv4Network(f'{ip}/24',strict=False); notes.append('Groot subnet: alleen eigen /24 getest.')
   hosts.update(str(h) for h in net.hosts() if h!=ip)
  if len(hosts)>512: notes.append('Scan beperkt tot 512 adressen.')
  with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool: list(pool.map(ping,sorted(hosts)[:512]))
  data=snapshot()
 entries=candidates(data)
 # Default startup is passive: no reverse DNS or port probes.
 if active:
  with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool: rows=list(pool.map(lambda p:probe(*p),entries.items()))
 else: rows=[(ip,mac,'-',hint_for(mac),'Niet getest') for ip,mac in entries.items()]
 return sorted(rows,key=lambda x:(not x[3].startswith('Mogelijk'),ipaddress.IPv4Address(x[0]))),notes


def manual(ip):
 ip=ipaddress.IPv4Address(ip)
 data=snapshot()
 if not any(ip in ipaddress.IPv4Network(f"{a['ip']}/{a['prefix']}",strict=False) and ip.is_private and not ip.is_loopback and ip not in (ipaddress.IPv4Address(a['ip']),ipaddress.IPv4Network(f"{a['ip']}/{a['prefix']}",strict=False).broadcast_address,ipaddress.IPv4Network(f"{a['ip']}/{a['prefix']}",strict=False).network_address) for a in data['adapters']): raise ValueError('IP moet in eigen lokale subnet liggen')
 ping(ip); mac=candidates(snapshot()).get(str(ip))
 if not mac: return [],['Geen MAC gevonden voor '+str(ip)]
 return [probe(str(ip),mac)],['Handmatige controle']
