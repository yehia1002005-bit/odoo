"""Render and validate all thirteen actual Arabic reports on isolated fixtures."""
import argparse
import json
from pathlib import Path
from bs4 import BeautifulSoup
from PyPDF2 import PdfReader
import requests

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--settings',type=Path,required=True)
parser.add_argument('--url',required=True)
parser.add_argument('--output-dir',type=Path,required=True)
args=parser.parse_args();settings=json.loads(args.settings.read_text())
assert settings.get('demo_only') and settings['database'].startswith(('equipment_acceptance','eq_accept'))
actor=settings['actors']['reporter'];session=requests.Session();base=args.url.rstrip('/')
auth=session.post(base+'/web/session/authenticate',json={'jsonrpc':'2.0','method':'call','params':{
 'db':settings['database'],'login':actor['login'],'password':actor['password']}},timeout=30).json()
assert auth.get('result',{}).get('uid')==actor['id']
args.output_dir.mkdir(parents=True,exist_ok=True);results=[]
for fixture in settings['reports']:
 report=fixture['report'];source=str(fixture['id'])
 html=session.get(base+'/report/html/'+report+'/'+source,timeout=60);html.raise_for_status()
 soup=BeautifulSoup(html.text,'html.parser');page=soup.select_one('.page');assert page is not None,report
 text=page.get_text(' ',strip=True);assert 'rtl' in html.text and any('\u0600'<=ch<='\u06ff' for ch in text),report
 detail_rows = None
 if fixture['model']=='equipment.operation.inspection':
  def read(model, identifiers, fields):
   value=session.post(base+'/web/dataset/call_kw/'+model+'/read',json={'jsonrpc':'2.0','method':'call','params':{
    'model':model,'method':'read','args':[identifiers,fields],'kwargs':{'context':{'lang':'ar_001','allowed_company_ids':[settings['ids']['company']]}}}},timeout=30).json()
   assert 'error' not in value,value.get('error')
   return value['result']
  line_ids=read('equipment.operation.inspection',[fixture['id']],['line_ids'])[0]['line_ids']
  lines=read('equipment.operation.inspection.line',line_ids,['name','critical','result','note'])
  section=page.select_one('section');assert section and section.select_one('h3').get_text(strip=True)=='نتائج بنود الفحص'
  rows=section.select('tbody tr');assert len(rows)==len(lines)
  for row,line in zip(rows,lines):
   columns=row.select('td');assert columns[0].get_text(strip=True)==line['name']
   assert columns[1].get_text(strip=True)==('نعم' if line['critical'] else 'لا')
  detail_rows=len(rows)
 response=session.get(base+'/report/pdf/'+report+'/'+source,timeout=90)
 assert response.ok and response.content.startswith(b'%PDF-'),(report,response.status_code)
 path=args.output_dir/(report.rsplit('.',1)[-1]+'.pdf');path.write_bytes(response.content)
 pages=len(PdfReader(str(path)).pages);assert pages>0
 title=page.select_one('h2,h1,h3')
 results.append({'report':report,'model':fixture['model'],'title':title.get_text(' ',strip=True) if title else text[:80],
                 'pages':pages,'bytes':len(response.content),'detail_rows_verified':detail_rows,'result':'PASS'})
 print(report,'PASS',pages,flush=True)
assert len(results)==13
(args.output_dir/'pdf-check.json').write_text(json.dumps({'reports':results,'count':len(results),
 'scope':'Isolated operational/financial fixtures; visual review and customer acceptance are separate'},ensure_ascii=False,indent=2)+'\n')
