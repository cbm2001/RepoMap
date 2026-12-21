from pathlib import Path
import sys, json, math, statistics, random, collections, subprocess, hashlib, io, tokenize

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from extract import extract_chunks, read_source
from search import RepositorySearch
from evaluate import consolidated_judgments
OUT=ROOT/'output/pdf/RepoMap_Final_Report_LaTeX/evidence'
def js(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def jl(p):return [json.loads(s) for s in (ROOT/p).read_text(encoding='utf-8').splitlines() if s.strip()]
checks=[]
def check(name,value):
    assert value,name
    checks.append(name)
report={}
manifest=js('config/repositories.json')['repositories']
corpora={}; corpus_report={}; totallines=0; totalfiles=0
for repo in manifest:
    name=repo['name']; chunks=jl(f'data/chunks/{name}.jsonl');stats=js(f'data/chunks/{name}.stats.json')
    check(name+' chunk count',len(chunks)==stats['chunks'])
    check(name+' unique chunk IDs',len({c['chunk_id'] for c in chunks})==len(chunks))
    byfile=collections.defaultdict(list)
    for c in chunks:byfile[c['file_path']].append(c)
    lines=0
    checkout=ROOT/repo['checkout_path']
    source_root=checkout/repo['source_directory']
    paths=[p for p in sorted(source_root.rglob('*.py')) if not any(part in repo['exclude'] for part in p.relative_to(source_root).parts)]
    for source_path in paths:
        file=source_path.relative_to(checkout).as_posix()
        stored=byfile.get(file,[])
        source=read_source(source_path)
        lines+=len(source.splitlines(keepends=True))
        rebuilt=extract_chunks(source,name,repo['commit'],file)
        check(name+' extraction '+file,rebuilt==stored)
        check(name+' deterministic extraction '+file,rebuilt==extract_chunks(source,name,repo['commit'],file))
    check(name+' source file/line totals',len(paths)==stats['python_files_parsed'] and lines==stats['source_lines_in_parsed_files'])
    check(name+' no parse failures',stats['files_failed']==0 and not (ROOT/f'data/chunks/{name}.errors.jsonl').read_bytes())
    head=subprocess.check_output(['git','-C',str(ROOT/repo['checkout_path']),'rev-parse','HEAD'],text=True).strip()
    check(name+' pinned checkout HEAD',head==repo['commit'])
    corpus_report[name]={'files':len(paths),'lines':lines,'chunks':len(chunks)}
    totalfiles+=len(paths);totallines+=lines
    corpora[name]={c['chunk_id']:c for c in chunks}
check('corpus grand totals',totalfiles==135 and totallines==60406 and sum(map(len,corpora.values()))==2767)
report['corpus']=corpus_report

labels=jl('data/annotation/consolidated.expanded_v4.jsonl')
live=consolidated_judgments(ROOT/'data/annotation/pools/expanded_v4')
grades={(x['query_id'],x['chunk_id']):x['grade'] for x in labels}
check('live consolidated labels match saved export',{(x['query_id'],x['chunk_id']):(x['grade'],x['grade_source'],x['reason']) for x in live}=={(x['query_id'],x['chunk_id']):(x['grade'],x['grade_source'],x['reason']) for x in labels})
check('no duplicate or unjudged labels',len(grades)==len(labels)==2217 and all(g is not None for g in grades.values()))
sources=collections.Counter(x['grade_source'] for x in labels)
check('annotation provenance counts',sources=={'ai_generated':1969,'human_review':228,'human_audit':20})
distribution=collections.Counter(grades.values())
check('grade distribution',distribution=={0:1287,1:531,2:219,3:96,4:84})
check('399 relevant pairs',sum(g>=2 for g in grades.values())==399)
report['grades']=dict(distribution);report['label_sources']=dict(sources)
tasks=jl('data/annotation/pools/expanded_v4/candidates.jsonl')
pools=collections.defaultdict(dict)
for t in tasks:
    pools[t['query_id']][t['chunk_id']]=grades[(t['query_id'],t['chunk_id'])]
check('expanded pool range',(min(map(len,pools.values())),max(map(len,pools.values())))==(50,62))
old={(r['query_id'],r['chunk_id']) for r in jl('data/annotation/pools/reduced_v3/candidates.jsonl')}
check('original pool retained and exactly 217 added',old<=set(grades) and len(set(grades)-old)==217)
questions={q['query_id']:q for q in js('config/evaluation_questions.json')['questions']}
active={k:questions[k] for k in pools}
check('question bank and active subset',len(questions)==50 and len(active)==40)
check('bank split',collections.Counter(q['split'] for q in questions.values())=={'test':40,'development':10})
check('active split',collections.Counter(q['split'] for q in active.values())=={'test':30,'development':10})
report['active_by_repo_split']={n:dict(collections.Counter(q['split'] for q in active.values() if q['repository']==n)) for n in corpora}
report['active_types']=dict(collections.Counter(q['question_type'] for q in active.values()))
check('question type counts',report['active_types']=={'where_feature_is_implemented':20,'how_behavior_works':15,'specific_function_or_error':5})
report['excluded_questions']=sorted(set(questions)-set(active))

runs=jl('data/runs/four_methods.all.jsonl')
check('160 unique rankings',len(runs)==160 and len({(r['query_id'],r['method']) for r in runs})==160)
rows=[];queries_by_name={};methods=['random','bm25','semantic','hybrid'];windows={}
searchers={n:RepositorySearch(n) for n in corpora}
for run in runs:
    qid=run['query_id'];repo=run['repository'];q=questions[qid]
    ids=[r['chunk_id'] for r in run['results']]
    check('ranking identity '+qid+' '+run['method'],len(ids)==len(set(ids))==10 and repo==q['repository'] and run['question']==q['question'] and run['commit']==q['commit'])
    for r in run['results']:
        canonical=corpora[repo][r['chunk_id']]
        check('canonical result '+qid+' '+run['method']+' '+str(r['rank']),all(r[k]==v for k,v in canonical.items()))
    if run['method'] in ['bm25','random']:
        current=searchers[repo].search(q['question'],10,run['method'])
        check('reproduced baseline ranking '+qid+' '+run['method'],ids==[r['chunk_id'] for r in current['results']])
    else:
        check('semantic configuration '+qid+' '+run['method'],run['embedding_provenance']['configuration']==js('config/retrieval.json'))
        windows[repo]=run['source_windows']
    gs=[grades[(qid,k)] for k in ids]
    pool=list(pools[qid].values())
    dcg=lambda gg:sum((2**g-1)/math.log2(i+2) for i,g in enumerate(gg[:10]))
    ideal=dcg(sorted(pool,reverse=True))
    hits=[i for i,g in enumerate(gs,1) if g>=2]
    row={'query_id':qid,'method':run['method'],'split':q['split'],'repository':repo,
         'ndcg':dcg(gs)/ideal,'mrr':1/hits[0] if hits else 0,'recall':sum(g>=2 for g in gs)/sum(g>=2 for g in pool)}
    rows.append(row)
check('5341 semantic windows',sum(windows.values())==5341)
report['semantic_windows']=windows
for split in ['test','development','all']:
    saved=js(f'data/runs/four_methods.{split}.metrics.json')
    rr=[r for r in rows if split=='all' or r['split']==split]
    bykey={(r['query_id'],r['method']):r for r in rr}
    check('per-query count '+split,len(saved['per_query'])==len(bykey))
    for s in saved['per_query']:
        r=bykey[(s['query_id'],s['method'])]
        check('independent metrics '+split+' '+r['query_id']+' '+r['method'],all(math.isclose(r[k],s[k],abs_tol=1e-12) for k in ['ndcg','mrr','recall']))
    for method in methods:
        group=[r for r in rr if r['method']==method]
        for metric in ['ndcg','mrr','recall']:
            values=[r[metric] for r in group]
            obj=saved['overall']['all'][method][metric]
            check('mean '+split+' '+method+' '+metric,math.isclose(statistics.mean(values),obj['mean'],abs_tol=1e-12))
            if split=='test':
                rng=random.Random(42)
                means=sorted(statistics.mean(rng.choices(values,k=len(values))) for _ in range(10000))
                ci=[means[250],means[9749]]
                check('bootstrap '+method+' '+metric,all(math.isclose(a,b,abs_tol=1e-12) for a,b in zip(ci,obj['ci95'])))
    if split=='test':report['verified_test_means']=saved['overall']['all']

cases={('flask-01','Flask.make_response'):{'bm25':5,'semantic':8,'hybrid':3},('click-09','BadParameter'):{'bm25':1,'hybrid':9},('fastapi-07','FastAPI.openapi'):{'bm25':1,'semantic':5,'hybrid':1}}
for (qid,name),expected in cases.items():
    for method,rank in expected.items():
        run=next(r for r in runs if r['query_id']==qid and r['method']==method)
        check('case rank '+qid+' '+method,run['results'][rank-1]['qualified_name']==name)
fastapi=next(c for c in corpora['fastapi'].values() if c['qualified_name']=='FastAPI.openapi')
check('FastAPI line range',(fastapi['start_line'],fastapi['end_line'])==(1085,1118))
check('FastAPI cache evidence','routes_version' in fastapi['source'] and 'get_openapi(' in fastapi['source'] and 'self.openapi_schema' in fastapi['source'])
report['fastapi_source']=fastapi['source']
report['check_count']=len(checks);report['checks']=checks
report['scope_note']='Independent scoring from saved rankings, live consolidation, source re-extraction, baseline replay. No semantic model inference rerun; configurations and saved provenance inspected.'
(OUT/'report_audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['checks','fastapi_source','verified_test_means']},indent=2))
