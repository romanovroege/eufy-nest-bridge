import json, os, tempfile, ctypes, hashlib, base64
from pathlib import Path
PATH=Path(os.getenv('LOCALAPPDATA', str(Path.home())))/'EufyNestBridge'/'settings.json'
SERVICE='EufyNestBridge'
ENTROPY=b'EufyNestBridge:credential:v1'
def load():
    try:
        data=json.loads(PATH.read_text(encoding='utf-8'))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError): return {}
def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        tmp=Path(f.name); json.dump(data,f,ensure_ascii=False,indent=2)
    try: os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)
def save(data): atomic(PATH,data)
def credential_path(user):
    return PATH.parent/'credentials'/ (hashlib.sha256(user.strip().casefold().encode()).hexdigest()+'.json')
def dpapi(data, decrypt=False):
    if os.name!='nt': raise RuntimeError('DPAPI is alleen beschikbaar op Windows')
    from ctypes import wintypes
    class Blob(ctypes.Structure):
        _fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]
    def blob(b):
        buf=(ctypes.c_ubyte*len(b)).from_buffer_copy(b)
        return Blob(len(b),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte))),buf
    source,buf=blob(data); entropy,ebuf=blob(ENTROPY); out=Blob()
    crypt=ctypes.WinDLL('crypt32',use_last_error=True); kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    fn=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p if decrypt else wintypes.LPCWSTR,ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    if not fn(ctypes.byref(source),None if decrypt else SERVICE,ctypes.byref(entropy),None,None,1,ctypes.byref(out)):
        raise ctypes.WinError(ctypes.get_last_error())
    try: return ctypes.string_at(out.pbData,out.cbData)
    finally:
        if out.pbData:
            ctypes.memset(out.pbData,0,out.cbData);kernel.LocalFree(ctypes.cast(out.pbData,ctypes.c_void_p))
def set_password(user,password):
    if not user.strip() or not password: raise ValueError('Leeg account of wachtwoord')
    p=credential_path(user); encrypted=dpapi(password.encode('utf-8'))
    atomic(p,{'version':1,'ciphertext':base64.b64encode(encrypted).decode('ascii')})
    if get_password(user)!=password: raise RuntimeError('Controle wachtwoordopslag mislukt')
def get_password(user):
    p=credential_path(user)
    if p.exists():
        d=json.loads(p.read_text(encoding='utf-8'))
        if d.get('version')!=1: raise ValueError('Onbekende kluisversie')
        return dpapi(base64.b64decode(d['ciphertext'],validate=True),True).decode('utf-8')
    # Eenmalige migratie van oude Windows-kluis, indien beschikbaar.
    if os.name=='nt':
        try:
            from keyring.backends.Windows import WinVaultKeyring
            v=WinVaultKeyring(); old=v.get_password(SERVICE,user)
        except Exception: return None
        if old:
            set_password(user,old)
            try:v.delete_password(SERVICE,user)
            except Exception:pass
            return old
    return None
def forget(user):
    credential_path(user).unlink(missing_ok=True)
    if os.name=='nt':
        try:
            from keyring.backends.Windows import WinVaultKeyring
            v=WinVaultKeyring()
            if v.get_password(SERVICE,user) is not None:v.delete_password(SERVICE,user)
        except Exception:pass
