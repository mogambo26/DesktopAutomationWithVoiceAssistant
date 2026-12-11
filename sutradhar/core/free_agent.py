"""Free-only cloud planning; execution remains inside the existing approved skill registry."""
from __future__ import annotations
import json, os, urllib.request, logging, math

OPENROUTER_DEFAULT = 'nvidia/nemotron-3.5-super-vl:free'
log = logging.getLogger(__name__)

def _post(url, key, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        'Authorization': 'Bearer '+key, 'Content-Type':'application/json', 'User-Agent':'Sutradhar/1.0'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def validate(obj, catalog):
    if not isinstance(obj, dict) or set(obj) != {'steps'} or not isinstance(obj['steps'], list) or len(obj['steps']) > 6:
        return None
    for step in obj['steps']:
        if not isinstance(step,dict) or set(step) != {'intent','slots'}: return None
        name, slots = step['intent'],step['slots']
        if not isinstance(name,str) or name not in catalog or not isinstance(slots,dict) or not set(slots)<=set(catalog[name]): return None
        if any(type(v) not in (str,int,float) or (isinstance(v,str) and len(v)>4000) or (isinstance(v,float) and not math.isfinite(v)) for v in slots.values()): return None
    return obj['steps']

def plan(text, catalog, *, memory_summary=''):
    # No screenshots, message history, stored contacts or local memory sent by default.
    msgs=[{'role':'system','content':'Plan Windows actions using only the provided catalog. Return a submit_plan call with at most six steps. Do not invent recipients or message bodies. Compose/draft must never send. If a recipient or body is missing use a prompt skill. For conversation or unsupported tasks return empty steps. Catalog: '+json.dumps(catalog,ensure_ascii=False)}, {'role':'user','content':text}]
    if memory_summary and os.getenv('SUTRADHAR_SHARE_AI_CONTEXT')=='1':
        msgs[0]['content']+='\nOptional local context: '+memory_summary[:3000]
    tool={'type':'function','function':{'name':'submit_plan','description':'Propose validated desktop actions, not execute them','parameters':{'type':'object','properties':{'steps':{'type':'array','maxItems':6,'items':{'type':'object','properties':{'intent':{'type':'string','enum':list(catalog)},'slots':{'type':'object'}},'required':['intent','slots'],'additionalProperties':False}}},'required':['steps'],'additionalProperties':False}}}
    routes=[]
    key=os.getenv('OPENROUTER_API_KEY','').strip()
    if key:
        model=os.getenv('SUTRADHAR_OPENROUTER_MODEL',OPENROUTER_DEFAULT).strip()
        if not (model.endswith(':free') or model=='openrouter/free'): model=OPENROUTER_DEFAULT
        routes.append(('https://openrouter.ai/api/v1/chat/completions',key,model,True))
    groq=os.getenv('GROQ_API_KEY','').strip()
    if groq: routes.append(('https://api.groq.com/openai/v1/chat/completions',groq,'openai/gpt-oss-120b',False))
    if key and routes[0][2]!='openrouter/free': routes.append(('https://openrouter.ai/api/v1/chat/completions',key,'openrouter/free',True))
    for url, key, model, router in routes:
        try:
            body={'model':model,'messages':msgs,'tools':[tool],'tool_choice':'required','max_tokens':1200}
            if router: body['provider']={'require_parameters':True}
            if model==OPENROUTER_DEFAULT: body['reasoning']={'enabled':True}
            response=_post(url,key,body)
            msg=response['choices'][0]['message']
            calls=msg.get('tool_calls') or []
            if len(calls)!=1 or calls[0]['function']['name']!='submit_plan': continue
            steps=validate(json.loads(calls[0]['function']['arguments']),catalog)
            if steps is not None: return steps
        except Exception as exc:
            log.info('Free planner %s unavailable: %s',model,type(exc).__name__)
    return None
