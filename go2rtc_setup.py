"""Install the official go2rtc release for Windows; no account data involved."""
import hashlib, json, os, platform, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
API = 'https://api.github.com/repos/AlexxIT/go2rtc/releases/latest'
MAX = 80 * 1024 * 1024

def asset_name():
    arch = os.environ.get('PROCESSOR_ARCHITEW6432') or os.environ.get('PROCESSOR_ARCHITECTURE') or platform.machine()
    return {'AMD64':'go2rtc_win64.zip','X86_64':'go2rtc_win64.zip','ARM64':'go2rtc_win_arm64.zip','AARCH64':'go2rtc_win_arm64.zip','X86':'go2rtc_win32.zip','I386':'go2rtc_win32.zip','I686':'go2rtc_win32.zip'}[arch.upper()]

def find_exe(root=ROOT):
    for p in (root/'go2rtc.exe',root/'go2rtc'):
        if p.is_file(): return str(p.resolve())
    return shutil.which('go2rtc')

def version(exe):
    r=subprocess.run([exe,'-version'],capture_output=True,text=True,errors='replace',timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode: raise RuntimeError('go2rtc -version mislukt')
    return (r.stdout+' '+r.stderr).strip().replace('\n',' ')[:180] or 'versiecontrole geslaagd'

def request(url):
    return urlopen(Request(url,headers={'User-Agent':'EufyNestBridge/0.20','Accept':'application/vnd.github+json' if url==API else 'application/octet-stream'}),timeout=30)

def extract_exe(archive,dest):
    with zipfile.ZipFile(archive) as z:
        entries=[i for i in z.infolist() if i.filename.replace('\\','/').rsplit('/',1)[-1].lower()=='go2rtc.exe' and not i.is_dir()]
        if len(entries)!=1 or not 0<entries[0].file_size<=MAX: raise RuntimeError('Onverwachte ZIP-inhoud')
        with z.open(entries[0]) as src, open(dest,'wb') as out: shutil.copyfileobj(src,out)
        with open(dest,'rb') as f:
            if f.read(2)!=b'MZ': raise RuntimeError('Geen geldig Windows EXE-bestand')

def install(root=ROOT, repair=False, log=print):
    if os.name!='nt': raise RuntimeError('Automatische installatie is bedoeld voor Windows')
    exe=find_exe(root)
    if exe and not repair:
        try: return 'go2rtc gereed: '+version(exe)
        except Exception: log('Bestaande go2rtc werkt niet; herstel wordt gestart.')
    name=asset_name();log('Officiële go2rtc-release opzoeken: '+name)
    with request(API) as r: release=json.load(r)
    asset=next((a for a in release['assets'] if a['name']==name),None)
    if not asset: raise RuntimeError('Windows-release ontbreekt op GitHub')
    url=asset['browser_download_url'];digest=asset.get('digest') or ''
    if not url.startswith('https://github.com/AlexxIT/go2rtc/releases/download/') or not re.fullmatch(r'sha256:[0-9a-fA-F]{64}',digest): raise RuntimeError('Officiële download of SHA256 ontbreekt; installatie afgebroken')
    with tempfile.TemporaryDirectory(dir=root) as td:
        tmp=Path(td); archive=tmp/'release.zip'; binary=tmp/'go2rtc.exe'; h=hashlib.sha256(); size=0
        log('go2rtc downloaden en SHA256 controleren...')
        with request(url) as r, archive.open('wb') as out:
            while chunk:=r.read(65536):
                size+=len(chunk)
                if size>MAX: raise RuntimeError('Download te groot')
                h.update(chunk);out.write(chunk)
        if h.hexdigest().lower()!=digest[7:].lower(): raise RuntimeError('SHA256 komt niet overeen; download geweigerd')
        extract_exe(archive,binary)
        result=version(str(binary)); os.replace(binary,root/'go2rtc.exe')
    return 'go2rtc gereed: '+result

if __name__=='__main__':
    try: print(install(repair='--repair' in sys.argv))
    except Exception as e: print('go2rtc installatie mislukt: '+str(e));sys.exit(1)
