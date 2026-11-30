"""Strict verdict schema after tolerant extraction. Never fabricate missing scores or repair truncated JSON."""
import json,re
AXES=['grounding','task_compliance','language','dialect','usefulness','flaw_honesty']
SCHEMA={'type':'OBJECT','properties':{'verdict':{'type':'STRING','enum':['pass','fail']},'scores':{'type':'OBJECT','properties':{k:{'type':'INTEGER','minimum':0,'maximum':2} for k in AXES},'required':AXES},'issues':{'type':'ARRAY','items':{'type':'STRING'}}},'required':['verdict','scores','issues']}

def parse(text):
    if not isinstance(text,str):raise ValueError('not text')
    text=text.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789'))
    decoder=json.JSONDecoder();found=None
    for m in re.finditer(r'\{',text):
        try:obj,end=decoder.raw_decode(text[m.start():])
        except ValueError:continue
        if isinstance(obj,dict):found=obj;break
    if found is None:raise ValueError('no complete JSON object')
    if found.get('verdict') not in ('pass','fail'):raise ValueError('invalid verdict')
    sc=found.get('scores')
    if not isinstance(sc,dict) or any(type(sc.get(k)) is not int or sc[k] not in (0,1,2) for k in AXES):raise ValueError('scores missing or invalid')
    if not isinstance(found.get('issues'),list) or any(not isinstance(i,str) for i in found['issues']):raise ValueError('invalid issues')
    return {'verdict':found['verdict'],'scores':{k:sc[k] for k in AXES},'issues':found['issues']}

def evaluate_one(text,task,call,raw_dir,item_id):
    from pathlib import Path
    prompt='Return JSON only with verdict pass|fail, scores for '+','.join(AXES)+' (integer 0..2), issues array. Judge grounding, task, language, dialect, usefulness and honest limitations. No text outside JSON.\nTASK:\n'+task+'\nDRAFT:\n'+text
    Path(raw_dir).mkdir(parents=True,exist_ok=True)
    last=None
    for attempt in range(2):
        result=call(prompt + ('\nYour prior output failed JSON schema validation. Return one complete JSON object only.' if attempt else ''),SCHEMA)
        raw=result.get('text') or ''
        Path(raw_dir,item_id+'-attempt-'+str(attempt+1)+'.txt').write_text(raw,encoding='utf-8')
        try:return {'status':'ok','attempts':attempt+1,'result':parse(raw)}
        except ValueError as e:last=str(e)
    return {'status':'parse_error','attempts':2,'error':last,'raw_prefix':item_id}
