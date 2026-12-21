from pathlib import Path
import json, collections, shutil, subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'output/pdf/RepoMap_Final_Report_LaTeX'
for folder in ['figures', 'tables', 'evidence']:
    (OUT / folder).mkdir(exist_ok=True)
def read(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))
test = read('data/runs/four_methods.test.metrics.json')
metrics = test['overall']['all']
labels = [json.loads(s) for s in (ROOT/'data/annotation/consolidated.expanded_v4.jsonl').read_text(encoding='utf-8').splitlines() if s.strip()]
print('Label keys:', list(labels[0]))
grades = collections.Counter(x['grade'] for x in labels)
assert grades == {0:1287,1:531,2:219,3:96,4:84}, grades
assert len(labels)==2217
counts={}
types=collections.Counter()
for name in ['flask','requests','httpx','click','fastapi']:
    stats=read(f'data/chunks/{name}.stats.json')
    counts[name]=stats
    types.update(stats['chunks_by_type'])
assert sum(s['chunks'] for s in counts.values())==2767
assert sum(s['source_lines_in_parsed_files'] for s in counts.values())==60406
print('Chunk types:', dict(types))
assert dict(types)=={'class':401,'function':648,'method':1362,'module':235,'async_function':36,'async_method':85}
names=['random','bm25','semantic','hybrid']
labels_n=['Random','BM25','Semantic','Hybrid']
best={key:max(metrics[n][key]['mean'] for n in names) for key in ['ndcg','mrr','recall']}
rows=[r'\begin{tabular}{lccc}\toprule',r'Method & nDCG@10 & MRR@10 & Recall@10\\\midrule']
for name,label in zip(names,labels_n):
    cols=[]
    for key in ['ndcg','mrr','recall']:
        obj=metrics[name][key]
        mean=f"{obj['mean']:.3f}"
        if obj['mean']==best[key]: mean=r'\textbf{'+mean+'}'
        cols.append(mean+f" [{obj['ci95'][0]:.3f}, {obj['ci95'][1]:.3f}]")
    rows.append(label+' & '+' & '.join(cols)+r'\\')
rows.extend([r'\bottomrule',r'\end{tabular}'])
(OUT/'tables/test_results.tex').write_text('\n'.join(rows),encoding='utf-8')

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
fig,ax=plt.subplots(figsize=(7.6,3.3),layout='constrained')
means=[metrics[n]['ndcg']['mean'] for n in names]
lo=[means[i]-metrics[n]['ndcg']['ci95'][0] for i,n in enumerate(names)]
hi=[metrics[n]['ndcg']['ci95'][1]-means[i] for i,n in enumerate(names)]
bars=ax.bar(labels_n,means,color=['#a1aab5','#446c98','#268f9e','#16324f'],width=.57,zorder=3)
ax.errorbar(range(4),means,yerr=[lo,hi],fmt='none',ecolor='#26364a',capsize=5,lw=1.3,zorder=4)
for i,b in enumerate(bars): ax.text(b.get_x()+b.get_width()/2,means[i]+hi[i]+.018,f'{means[i]:.3f}',ha='center',fontsize=11,fontweight='bold')
ax.set_ylim(0,.73);ax.set_ylabel('nDCG@10');ax.set_xlabel('Retrieval method')
ax.set_yticks([0,.2,.4,.6]);ax.grid(axis='y',alpha=.18,zorder=0)
fig.savefig(OUT/'figures/test_ndcg.pdf');fig.savefig(OUT/'figures/test_ndcg.png',dpi=180);plt.close(fig)

fig,ax=plt.subplots(figsize=(9,4.1));ax.set_xlim(0,10);ax.set_ylim(0,5);ax.axis('off')
def box(x,y,w,h,text,color='#edf3f8'):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.06,rounding_size=0.07',facecolor=color,edgecolor='#44627d',lw=1))
    ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=9.4,color='#16324f',linespacing=1.35)
def arrow(a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=11,color='#44627d',lw=1.1))
box(.1,3.75,2.3,.85,'5 pinned repositories\nSource text + AST')
box(3.0,3.75,2.7,.85,'2,767 original chunks\nPaths, names, line ranges')
box(6.4,3.75,3.45,.85,'BM25 index + semantic windows\n5,341 cached window vectors')
arrow((2.47,4.17),(2.94,4.17));arrow((5.77,4.17),(6.34,4.17))
box(.1,2.0,2.3,.85,'Library + question\nSearch within one library')
box(3,1.8,2.7,1.25,'Random | BM25 | Semantic\nHybrid = RRF(BM25, semantic)\nReturn top 10 chunk IDs')
box(6.4,2,3.45,.85,'Evidence interface\nExcerpts + commit-pinned citations')
arrow((2.47,2.42),(2.94,2.42));arrow((5.77,2.42),(6.34,2.42));arrow((8.12,3.69),(4.36,3.12));arrow((4.35,3.69),(4.35,3.12))
box(.1,.2,4.35,.88,'Shared relevance pool: 2,217 pairs\nOriginal pool + new top-10 pairs; grades 0-4','#e7f2f1')
box(5.2,.2,4.65,.88,'Offline evaluation: 10 development / 30 test\nnDCG@10 | MRR@10 | Pool-limited Recall@10','#e7f2f1')
arrow((4.35,1.74),(2.3,1.14));arrow((4.52,.64),(5.14,.64))
fig.subplots_adjust(left=.01,right=.99,bottom=.01,top=.99)
fig.savefig(OUT/'figures/pipeline.pdf');fig.savefig(OUT/'figures/pipeline.png',dpi=180);plt.close(fig)

sources=['config/repositories.json','config/retrieval.json','config/label_policy.json','data/runs/four_methods.test.metrics.json','data/runs/four_methods.development.metrics.json','data/runs/four_methods.coverage.json']
for source in sources: shutil.copyfile(ROOT/source,OUT/'evidence'/Path(source).name)
snapshot={'repo_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'grades':dict(grades),'corpus':counts,'chunk_types':dict(types),'judgment_pairs':len(labels),'label_sources':test['label_sources'],'test_questions':30,'development_questions':10,'test_metrics':metrics}
(OUT/'evidence/report_evidence.json').write_text(json.dumps(snapshot,indent=2)+'\n',encoding='utf-8')
print('Assets created:',OUT)
