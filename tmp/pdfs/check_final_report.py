from pathlib import Path
import json, shutil, zipfile, unicodedata
from pypdf import PdfReader
import pypdfium2 as pdfium
from PIL import Image, ImageOps, ImageDraw

ROOT=Path(__file__).resolve().parents[2]
PROJECT=ROOT/'output/pdf/RepoMap_Final_Report_LaTeX'
PDF=PROJECT/'main.pdf'
QA=ROOT/'tmp/pdfs/final_report_review'
QA.mkdir(parents=True,exist_ok=True)
reader=PdfReader(PDF)
texts=[p.extract_text() or '' for p in reader.pages]
alltext=unicodedata.normalize('NFKC','\n'.join(texts))
assert len(reader.pages)>=6
assert 'AI-written' in alltext
assert '1,969' in alltext and '2,217' in alltext and '0.549' in alltext
assert 'What We Would Do Differently or Next' in alltext
assert '(??)' not in alltext and 'Fig. ??' not in alltext
print('PDF pages:',len(reader.pages),'words:',len(alltext.split()))
for i,t in enumerate(texts): print(f'Page {i+1}: {len(t.split())} words; {t[:75].replace(chr(10)," | ")}')
doc=pdfium.PdfDocument(str(PDF))
thumbs=[]
for i,page in enumerate(doc):
    im=page.render(scale=1.15).to_pil().convert('RGB')
    im.save(QA/f'page-{i+1}.png')
    im.thumbnail((480,650))
    canvas=Image.new('RGB',(500,690),'#dce2e8')
    canvas.paste(im,((500-im.width)//2,22))
    ImageDraw.Draw(canvas).text((12,668),f'Page {i+1}',fill='black')
    thumbs.append(canvas)
for start in range(0,len(thumbs),4):
    sheet=Image.new('RGB',(1000,1380),'white')
    for j,im in enumerate(thumbs[start:start+4]):sheet.paste(im,((j%2)*500,(j//2)*690))
    sheet.save(QA/f'contact-{start//4+1}.png')
(QA/'extracted_text.txt').write_text(alltext,encoding='utf-8')
final=ROOT/'output/pdf/RepoMap_Final_Report_Draft.pdf'
shutil.copyfile(PDF,final)
archive=ROOT/'output/pdf/RepoMap_Final_Report_LaTeX.zip'
audit=ROOT/'reports/final_report_audit.md'
if audit.exists(): shutil.copyfile(audit,PROJECT/'evidence/final_report_audit.md')
include=[PROJECT/'main.tex',PROJECT/'references.bib',PROJECT/'README.md']
for folder in ['figures','tables','evidence']:
    include.extend(p for p in (PROJECT/folder).rglob('*') if p.is_file() and p.suffix not in ['.png'])
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for p in include:z.write(p,p.relative_to(PROJECT).as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert 'main.tex' in z.namelist() and 'references.bib' in z.namelist()
print('ZIP files:',len(include),'PDF bytes:',final.stat().st_size,'ZIP bytes:',archive.stat().st_size)
