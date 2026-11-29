import json, os, time, urllib.request, urllib.parse, urllib.error
from pathlib import Path
STATE=Path('state.json')
API='https://catalog.roblox.com/v2/search/items/details'

def request(url, payload=None):
    data=None if payload is None else json.dumps(payload).encode()
    for attempt in range(5):
        try:
            req=urllib.request.Request(url,data=data,headers={'User-Agent':'Fupixel-Marketplace-Tracker/1.0','Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=25) as r:
                body=r.read(); return json.loads(body) if body else None
        except urllib.error.HTTPError as e:
            if e.code == 429 and urllib.parse.urlsplit(url).hostname == 'catalog.roblox.com':
                raise RuntimeError('Roblox HTTP 429: consulta detenida para respetar el límite; estado intacto.') from None
            if e.code not in (429,500,502,503,504) or attempt==4: raise RuntimeError(f'HTTP {e.code}') from None
            try: delay=float(e.headers.get('Retry-After',15 * 2**attempt if e.code == 429 else 2**attempt))
            except ValueError: delay=15 * 2**attempt if e.code == 429 else 2**attempt
            delay=max(15,delay) if e.code==429 else delay
            if delay>240: raise RuntimeError('Servidor solicita una espera prolongada; se reintentará en otra ejecución') from None
            print(f'HTTP {e.code}: reintento en {delay:.0f}s',flush=True)
            time.sleep(delay)
        except (OSError,ValueError):
            if attempt==4: raise RuntimeError('Error de conexión o respuesta JSON') from None
            time.sleep(2**attempt)

def scan():
    found={}; cursor=None; seen=set()
    for _ in range(int(os.getenv('MAX_PAGES','1'))):
        params={'Taxonomy':'tZsUsd2BqGViQrJ9Vs3Wah','CreatorTargetId':1,'CreatorType':'User','SalesTypeFilter':1,'SortType':3,'Limit':30}
        if cursor: params['Cursor']=cursor
        result=request(API+'?'+urllib.parse.urlencode(params))
        for x in result['data']:
            if str(x.get('creatorTargetId'))!='1' or x.get('creatorType') not in ('User',1): continue
            if x.get('itemType') not in ('Asset','Bundle'): continue
            found[f"{x['itemType']}:{x['id']}"]=normalize(x)
        cursor=result.get('nextPageCursor')
        if not cursor: return found
        if cursor in seen: raise RuntimeError('Cursor repetido')
        seen.add(cursor); time.sleep(5)
    print(f'Límite de páginas alcanzado; cobertura parcial: {len(found)} artículos.', flush=True)
    return found

def normalize(x):
    status=str(x.get('priceStatus') or '').lower()
    p=(x.get('discountInformation') or {}).get('originalPrice',x.get('price'))
    resale=x.get('lowestResalePrice')
    if not isinstance(resale,int) or resale<=0 or x.get('hasResellers') is False: resale=None
    limited=sorted(set(x.get('itemRestrictions') or []) & {'Limited','LimitedUnique'})
    if status in ('free','gratis'): p=0
    available=False if status in ('offsale','noresellers') else True if status in ('free','gratis') or isinstance(p,int) or isinstance(resale,int) else None
    if limited and x.get('unitsAvailableForConsumption')==0 and x.get('hasResellers') is False: available=False
    return {'name':x.get('name','Artículo'),'description':x.get('description') or '', 'price':p,'resale':resale,'available':available,'limited':limited}

def events(old,new):
    if old is None:
        return ['Nuevo artículo oficial'] + (['Gratis'] if new['available'] and new['price']==0 else []) + ([' / '.join(new['limited'])] if new['limited'] else [])
    out=[]
    if new['available'] is True and old['available'] is False: out.append('De nuevo disponible')
    if new['available'] and new['price']==0 and (old['price']!=0 or not old['available']): out.append('Ahora gratis')
    if new['limited'] and new['limited']!=old['limited']: out.append(' / '.join(new['limited']))
    for key,label in [('price','Precio oficial'),('resale','Reventa mínima')]:
        if isinstance(old[key],int) and isinstance(new[key],int) and old[key]!=new[key]: out.append(f'{label}: {old[key]} → {new[key]} Robux')
    return out

def save(state):
    tmp=STATE.with_suffix('.tmp'); tmp.write_text(json.dumps(state,ensure_ascii=False,sort_keys=True,indent=1),encoding='utf-8'); tmp.replace(STATE)

def send(webhook,key,item,labels):
    kind,id_=key.split(':'); path='bundles' if kind=='Bundle' else 'catalog'
    embed={'title':item['name'][:256],'url':f'https://www.roblox.com/{path}/{id_}','description':('\n'.join(labels)+'\n\n'+item['description'])[:4096],'color':0x57F287 if item['price']==0 else 0x5865F2,'fields':[{'name':'Precio oficial','value':str(item['price'])+' Robux' if item['price'] is not None else 'No indicado','inline':True},{'name':'Creador','value':'Roblox','inline':True},{'name':'Reventa mínima','value':str(item['resale'])+' Robux' if item['resale'] is not None else 'No indicada','inline':True}], 'footer':{'text':'Fupixel • Marketplace Tracker 1.0'},'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    try:
        endpoint='bundles/thumbnails?bundleIds=' if kind=='Bundle' else 'assets?assetIds='
        pic=request('https://thumbnails.roblox.com/v1/'+endpoint+id_+'&size=150x150&format=Png&isCircular=false')['data'][0].get('imageUrl')
        if pic: embed['thumbnail']={'url':pic}
    except (RuntimeError,KeyError,IndexError,TypeError): pass
    request(webhook,{'username':'Roblox Marketplace Tracker','allowed_mentions':{'parse':[]},'embeds':[embed]})

def main():
    hook=os.environ.get('DISCORD_WEBHOOK_URL','')
    if not hook.startswith('https://discord.com/api/webhooks/'): raise SystemExit('Configura el secreto DISCORD_WEBHOOK_URL')
    if os.getenv('TEST_ONLY')=='true':
        request(hook,{'content':'✅ Fupixel Marketplace Tracker 1.0: webhook conectado.','allowed_mentions':{'parse':[]}}); return
    current=scan()
    if not current: raise RuntimeError('Catálogo vacío; no se modifica el estado')
    if not STATE.exists():
        save(current); print(f'Base inicial: {len(current)} artículos, sin avisos antiguos.'); return
    state=json.loads(STATE.read_text(encoding='utf-8'))
    for key,item in current.items():
        labels=events(state.get(key),item)
        if labels:
            send(hook,key,item,labels)
            state[key]=item; save(state); time.sleep(.5)
        else: state[key]=item
    save(state); print(f'Consultados: {len(current)}; registrados: {len(state)}')

if __name__=='__main__': main()
