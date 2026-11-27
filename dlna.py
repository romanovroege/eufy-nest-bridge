"""Local SSDP discovery and UPnP AVTransport control. No external endpoints."""
import ipaddress, socket, time, threading
from types import SimpleNamespace
from urllib.parse import urlsplit, urljoin
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=build_opener(ProxyHandler({}),NoRedirect())

def local_url(url, host):
    p=urlsplit(url); ip=ipaddress.ip_address(p.hostname or '')
    if p.scheme!='http' or p.username or p.password or str(ip)!=host or not ip.is_private or ip.is_loopback or ip.is_unspecified:
        raise ValueError('Geen lokaal UPnP-adres op dezelfde host')
    return url

def xml_read(url,host,data=None,headers=None,timeout=3):
    req=Request(local_url(url,host),data=data,headers=headers or {})
    with opener.open(req,timeout=timeout) as r: return ET.fromstring(r.read(1024*1024))

def fields(root): return {e.tag.rsplit('}',1)[-1]:e.text or '' for e in root.iter()}

class Renderer:
    def __init__(self,name,host,control,service,format='mp4'):
        self.format=format;self.name=name+(' [DLNA]' if format=='mp4' else ' [DLNA TS]'); self.cast_info=SimpleNamespace(host=host,model_name='DLNA / UPnP',cast_type='video'); self.control=control; self.service=service; self.media_controller=self; self.status=SimpleNamespace(player_state='IDLE',content_id=None,idle_reason=None); self.generation=0; self.lock=threading.Lock()
    def soap(self,action,timeout=5,**kw):
        body=('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:'+action+' xmlns:u="'+self.service+'">'+''.join('<'+k+'>'+escape(str(v))+'</'+k+'>' for k,v in kw.items())+'</u:'+action+'></s:Body></s:Envelope>').encode()
        try:return fields(xml_read(self.control,self.cast_info.host,body,{'Content-Type':'text/xml; charset="utf-8"','SOAPAction':'"'+self.service+'#'+action+'"'},timeout=timeout))
        except HTTPError as e:
            try: d=fields(ET.fromstring(e.read(65536))); detail=d.get('errorCode','')+' '+d.get('errorDescription','')
            except Exception:detail=str(e.code)
            raise RuntimeError(action+': '+detail) from None
    def wait(self,timeout=10): self.soap('GetTransportInfo',InstanceID=0)
    def play_media(self,url,mime,**kw):
        log=kw.get("log",lambda msg:None)
        active=kw.get("active",lambda:True)
        with self.lock:
            self.generation+=1; gen=self.generation
            self.status=SimpleNamespace(player_state='BUFFERING',content_id=url,idle_reason=None)
            metadata='<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"><item id="1" parentID="0" restricted="1"><dc:title>Eufy deurbel</dc:title><upnp:class>object.item.videoItem</upnp:class><res protocolInfo="http-get:*:'+mime+':*">'+escape(url)+'</res></item></DIDL-Lite>'
            try:
                log('DLNA SetAVTransportURI: start (30 s timeout)')
                self.soap('SetAVTransportURI',timeout=30,InstanceID=0,CurrentURI=url,CurrentURIMetaData=metadata)
                log('DLNA SetAVTransportURI: bevestigd')
            except TimeoutError:
                log('DLNA SetAVTransportURI: antwoordtimeout; status controleren')
                if not active() or self.generation!=gen:return
                if self.soap('GetMediaInfo',timeout=5,InstanceID=0).get('CurrentURI')!=url:raise RuntimeError('DLNA URI niet bevestigd na timeout')
            if self.generation!=gen or not active():return
            try:
                log('DLNA Play: start (30 s timeout)')
                self.soap('Play',timeout=30,InstanceID=0,Speed=1)
                log('DLNA Play: bevestigd')
            except TimeoutError:
                log('DLNA Play: antwoordtimeout; afspeelstatus afwachten')
            if self.generation!=gen or not active():return
        threading.Thread(target=self.monitor,args=(gen,url),daemon=True).start()
    def monitor(self,gen,url):
        while self.generation==gen:
            try:
                state=self.soap('GetTransportInfo',InstanceID=0).get('CurrentTransportState','UNKNOWN')
                current=self.soap('GetMediaInfo',InstanceID=0).get('CurrentURI','')
                if self.generation!=gen:return
                self.status=SimpleNamespace(player_state={'TRANSITIONING':'BUFFERING','STOPPED':'IDLE','NO_MEDIA_PRESENT':'IDLE','PAUSED_PLAYBACK':'PAUSED'}.get(state,state),content_id=current,idle_reason=None)
            except Exception:pass
            time.sleep(1)
    def stop(self):
        self.stop_url(self.status.content_id)
    def stop_url(self,url):
        self.generation+=1
        def work():
            with self.lock:
                try:
                    if url and self.soap('GetMediaInfo',InstanceID=0).get('CurrentURI')==url:self.soap('Stop',InstanceID=0)
                except Exception:pass
        threading.Thread(target=work,daemon=True).start()

def discover(timeout=4):
    locations={}; out=[]
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.settimeout(.35);s.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,2)
        for st in ('urn:schemas-upnp-org:device:MediaRenderer:1','urn:schemas-upnp-org:service:AVTransport:1'):
            packet=f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {st}\r\n\r\n'.encode();s.sendto(packet,('239.255.255.250',1900))
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            try:data,addr=s.recvfrom(65535)
            except socket.timeout:continue
            for line in data.decode(errors='replace').splitlines():
                if line.lower().startswith('location:'):
                    url=line.split(':',1)[1].strip()
                    try:locations[local_url(url,addr[0])]=addr[0]
                    except ValueError:pass
    seen=set()
    for url,host in locations.items():
        try:
            root=xml_read(url,host)
            for dev in root.findall('.//{*}device'):
                if 'MediaRenderer' not in (dev.findtext('{*}deviceType') or ''):continue
                for svc in dev.findall('{*}serviceList/{*}service'):
                    service=svc.findtext('{*}serviceType') or ''
                    if not service.startswith('urn:schemas-upnp-org:service:AVTransport:'):continue
                    control=local_url(urljoin(url,svc.findtext('{*}controlURL') or ''),host)
                    if control in seen:continue
                    seen.add(control);out.extend(Renderer(dev.findtext('{*}friendlyName') or host,host,control,service,fmt) for fmt in ('mp4','ts'))
        except Exception:continue
    return out
