"""Private go2rtc process. Only the token-protected bridge exposes video to LAN."""
import socket, subprocess, time, shutil, json
from pathlib import Path
from go2rtc_setup import find_exe
from urllib.request import urlopen

def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); return s.getsockname()[1]

class LocalStream:
    def __init__(self, root, folder):
        exe=find_exe(root)
        if not exe: raise RuntimeError('go2rtc ontbreekt of is niet beschikbaar. Gebruik Go2rtc herstellen in het dashboard.')
        self.api=free_port(); self.rtsp=free_port(); self.rtc=free_port()
        while len({self.api,self.rtsp,self.rtc})<3: self.rtc=free_port(); self.rtsp=free_port()
        config=folder/'go2rtc.yaml'
        config.write_text(json.dumps({'api':{'listen':f'127.0.0.1:{self.api}'},'rtsp':{'listen':f'127.0.0.1:{self.rtsp}'},'webrtc':{'listen':f'127.0.0.1:{self.rtc}','ice_servers':[], 'candidates':[f'127.0.0.1:{self.rtc}']},'streams':{'doorbell':[]}},indent=2))
        self.log=open(folder/'go2rtc.log','wb')
        try: self.proc=subprocess.Popen([exe,'-config',str(config)],cwd=str(folder),stdout=self.log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except Exception: self.log.close(); raise
        try:
            deadline=time.monotonic()+4
            while time.monotonic()<deadline:
                if self.proc.poll() is not None: raise RuntimeError('go2rtc is afgesloten; controleer go2rtc.log.')
                try:
                    with urlopen(self.base+'/api/streams',timeout=.4) as r: r.read()
                    return
                except OSError: time.sleep(.15)
            raise RuntimeError('go2rtc starttimeout')
        except Exception: self.close(); raise
    @property
    def base(self): return f'http://127.0.0.1:{self.api}'
    @property
    def publish(self): return f'rtsp://127.0.0.1:{self.rtsp}/doorbell'
    def ready(self):
        try:
            with urlopen(self.base+'/api/streams',timeout=.4) as r: d=json.load(r)
            return any(p.get('medias') for p in (d.get('doorbell') or {}).get('producers',[]))
        except Exception: return False
    def close(self):
        try:
            self.proc.terminate(); self.proc.wait(timeout=2)
        except Exception:
            try: self.proc.kill(); self.proc.wait(timeout=2)
            except Exception: pass
        self.log.close()
