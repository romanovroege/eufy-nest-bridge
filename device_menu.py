"""Group alternate routes for one physical display; keep route names compatible."""
def base_name(name):
    for suffix in (' [DLNA TS]', ' [DLNA]'):
        if name.endswith(suffix): return name[:-len(suffix)]
    return name

def protocol(name):
    return 'DLNA TS' if name.endswith(' [DLNA TS]') else 'DLNA' if name.endswith(' [DLNA]') else 'Google Cast'

def group_routes(castmap, selected, preferences):
    groups={}; name_hosts={}
    for name, device in castmap.items():
        host=str(getattr(device.cast_info,'host','') or '')
        key=host or 'name:'+base_name(name)
        groups.setdefault(key,[]).append(name)
        name_hosts.setdefault(base_name(name),set()).add(key)
    for name in set(selected)|set(preferences.values()):
        if name in castmap: continue
        keys=name_hosts.get(base_name(name),set())
        key=next(iter(keys)) if len(keys)==1 else 'name:'+base_name(name)
        groups.setdefault(key,[]).append(name)
    return {key:sorted(set(names),key=lambda n:(protocol(n)!='Google Cast',protocol(n),n)) for key,names in groups.items()}

def preferred_route(names, selected, preferences, key):
    chosen=[n for n in names if n in selected]
    for n in (*([preferences.get(key)] if preferences.get(key) in chosen else []), *chosen, preferences.get(key), *preferences.values()):
        if n in names: return n
    return next((n for n in names if protocol(n)=='DLNA TS'),names[0])
