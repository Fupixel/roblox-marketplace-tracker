import json, os, time, datetime, urllib.request, urllib.parse, urllib.error
from pathlib import Path
STATE=Path('state.json')
CONTROL=Path('tracker_control.json')
VERSION='1.1.0'
RELEASE='2026-11-29T00:00:00Z'
class RateLimited(RuntimeError):
    def __init__(self, seconds):
        self.seconds=seconds
        super().__init__('Roblox HTTP 429')
API='https://catalog.roblox.com/v2/search/items/details'

def request(url, payload=None):
    data=None if payload is None else json.dumps(payload).encode()
    for attempt in range(5):
        try:
            req=urllib.request.Request(url,data=data,headers={'User-Agent':'Fupixel-Marketplace-Tracker/1.1.0','Content-Type':'application/json','Accept-Language':'es-ES,es;q=0.9'})
            with urllib.request.urlopen(req,timeout=25) as r:
                body=r.read(); return json.loads(body) if body else None
        except urllib.error.HTTPError as e:
            if e.code == 429 and urllib.parse.urlsplit(url).hostname == 'catalog.roblox.com':
                try: seconds=float(e.headers.get('Retry-After',1800))
                except ValueError: seconds=1800
                raise RateLimited(max(1800,seconds)) from None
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

def scan(pages=1, include_offsale=False):
    found={}; cursor=None; seen=set()
    for _ in range(pages):
        params={'Taxonomy':'tZsUsd2BqGViQrJ9Vs3Wah','CreatorTargetId':1,'CreatorType':'User','SalesTypeFilter':1,'SortType':3,'Limit':30}
        if include_offsale:
            params.pop('SalesTypeFilter',None)
            params['IncludeNotForSale']='true'
        if cursor: params['Cursor']=cursor
        result=request(API+'?'+urllib.parse.urlencode(params))
        for x in result['data']:
            if str(x.get('creatorTargetId'))!='1' or x.get('creatorType') not in ('User',1): continue
            if x.get('itemType') not in ('Asset','Bundle'): continue
            found[f"{x['itemType']}:{x['id']}"]=normalize(x)
        cursor=result.get('nextPageCursor')
        if not cursor: return found
        if cursor in seen: raise RuntimeError('Cursor repetido')
        seen.add(cursor)
        if _+1<pages: time.sleep(5)
    print(f'Límite de páginas alcanzado; cobertura parcial: {len(found)} artículos.', flush=True)
    return found

def normalize(x):
    status=str(x.get('priceStatus') or '').lower()
    p=(x.get('discountInformation') or {}).get('originalPrice',x.get('price'))
    resale=x.get('lowestResalePrice')
    if not isinstance(resale,int) or resale<=0 or x.get('hasResellers') is False: resale=None
    limited=sorted(set(x.get('itemRestrictions') or []) & {'Limited','LimitedUnique'})
    if status in ('free','gratis'): p=0
    available=False if status in ('offsale','noresellers','fuera de venta','no está a la venta','sin revendedores') else True if status in ('free','gratis') or isinstance(p,int) or isinstance(resale,int) else None
    if limited and x.get('unitsAvailableForConsumption')==0 and x.get('hasResellers') is False: available=False
    discount=x.get('discountInformation') or {}
    plus=any(d.get('discountCampaign')=='RobloxPlusSubscription' for d in discount.get('discounts',[]))
    return {'name':x.get('name','Artículo'),'description':x.get('description') or '', 'price':p,'resale':resale,'available':available,'limited':limited,'plus_price':x.get('price') if plus else None,'created':x.get('itemCreatedUtc'),'quantity':x.get('totalQuantity'),'stock':x.get('unitsAvailableForConsumption'),'category':', '.join(t.get('taxonomyName','') for t in x.get('taxonomy',[]))}

def events(old,new):
    if old is None:
        return ['Nuevo artículo oficial'] + (['Gratis'] if new['available'] and new['price']==0 else []) + ([' / '.join(new['limited'])] if new['limited'] else [])
    out=[]
    if new['available'] is True and old['available'] is False: out.append('De nuevo disponible')
    if new['available'] and new['price']==0 and (old['price']!=0 or not old['available']): out.append('Ahora gratis')
    if new['limited'] and new['limited']!=old['limited']: out.append(' / '.join(new['limited']))
    for key,label in [('price','Precio oficial'),('resale','Reventa mínima'),('plus_price','Precio Roblox Plus')]:
        if isinstance(old.get(key),int) and isinstance(new.get(key),int) and old[key]!=new[key]:
            out.append(f'{label}: {old[key]} → {new[key]} Robux')
            if old[key]>0 and new[key]<old[key]:     out.append(f'Descuento {label.lower()}: {(old[key]-new[key])/old[key]:.1%}')
    return out

def save(state, path=STATE):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(state,ensure_ascii=False,sort_keys=True,indent=1),encoding='utf-8'); tmp.replace(path)

def send(webhook,key,item,labels):
    kind,id_=key.split(':'); path='bundles' if kind=='Bundle' else 'catalog'
    embed={'title':item['name'][:256],'url':f'https://www.roblox.com/{path}/{id_}','description':('\n'.join(labels)+'\n\n'+item['description'])[:4096],'color':0x57F287 if item['price']==0 else 0xEAB308 if item['limited'] else 0x5865F2,'fields':[{'name':'Precio oficial','value':str(item['price'])+' Robux' if item['price'] is not None else 'No indicado','inline':True},{'name':'Creador','value':'Roblox','inline':True},{'name':'Reventa mínima','value':str(item['resale'])+' Robux' if item['resale'] is not None else 'No indicada','inline':True}], 'footer':{'text':'Fupixel • Marketplace Tracker 1.1.0'},'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    for label,value in [('Roblox Plus',item.get('plus_price')),('Categoría',item.get('category')),('Unidades de edición',item.get('quantity')),('Creación UTC',item.get('created')),('Tipo', ' / '.join(item['limited']))]:
        if value not in (None,'',0): embed['fields'].append({'name':label,'value':str(value)[:1024],'inline':True})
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
        request(hook,{'content':'✅ Fupixel Marketplace Tracker 1.1.0: webhook conectado.','allowed_mentions':{'parse':[]}}); return
    state=json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}
    control=json.loads(CONTROL.read_text(encoding='utf-8')) if CONTROL.exists() else {'pages':1,'successes':0,'runs':0,'cooldown_until':0}
    if os.getenv('TEST_ARTICLE')=='true':
        key='Asset:122679841619004' if 'Asset:122679841619004' in state else next(iter(state),None)
        if key is None: raise RuntimeError('No hay artículos registrados para la prueba')
        send(hook,key,state[key],['🧪 PRUEBA DE NOTIFICACIÓN — artículo real guardado, no es una novedad'])
        print('Prueba de artículo enviada. Estado intacto.'); return
    if time.time()<control.get('cooldown_until',0):
        print('Pausa de seguridad vigente; no se consulta Roblox.'); return
    pages=max(1,min(5,int(control['pages'])))
    broad=control['runs']%6==5
    try:
        current=scan(pages,include_offsale=broad)
    except RateLimited as exc:
        control.update(pages=max(1,pages-1),successes=0,cooldown_until=time.time()+exc.seconds)
        save(control,CONTROL)
        print(f'Límite HTTP 429: pausa de {exc.seconds:.0f}s; catálogo intacto.',flush=True)
        raise
    if not current: raise RuntimeError('Catálogo vacío; no se modifica el estado')
    initial=not state
    for key,item in current.items():
        old=state.get(key)
        # During expansion, previously unseen historical entries are baselined.
        # Creation date is not proof of the first date on sale.
        fresh=bool(item.get('created') and item['created']>=RELEASE)
        labels=events(old,item) if not initial and (old is not None or fresh) else []
        if labels:
            send(hook,key,item,labels)
            state[key]=item; save(state); time.sleep(.5)
        else: state[key]=item
    save(state)
    control['runs']+=1
    control['successes']+=1
    if control['successes']>=12 and pages<5:
        control['pages']=pages+1; control['successes']=0
    save(control,CONTROL)
    print(f'Consultados: {len(current)}; registrados: {len(state)}; próxima cobertura: {control["pages"]} páginas; consulta amplia: {broad}')

if __name__=='__main__': main()
