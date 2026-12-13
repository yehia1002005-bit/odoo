import json,requests
from pathlib import Path
from bs4 import BeautifulSoup
from PyPDF2 import PdfReader
r=Path('/workspace/odoo-runtime');out=r/'equipment-evidence17/reports';out.mkdir(parents=True,exist_ok=True);credentials=json.loads((r/'credentials.json').read_text());records=json.loads((r/'report-fixtures17.json').read_text());base='http://127.0.0.1:8077';s=requests.Session()
a=s.post(base+'/web/session/authenticate',json={'jsonrpc':'2.0','method':'call','params':{'db':'equipment_clean17','login':'admin','password':credentials['admin_password']}},timeout=30).json();assert a.get('result',{}).get('uid'),a
results=[]
for row in records:
 report=row['report'];h=s.get(f'{base}/report/html/{report}/{row["id"]}',timeout=60);h.raise_for_status();soup=BeautifulSoup(h.text,'html.parser');page=soup.select_one('.page');assert page is not None,report
 text=page.get_text(' ',strip=True);assert any('\u0600'<=ch<='\u06ff' for ch in text),report
 assert 'rtl' in h.text,report
 response=s.get(f'{base}/report/pdf/{report}/{row["id"]}',timeout=90);assert response.ok and response.content.startswith(b'%PDF-'),(report,response.status_code,response.text[:300] if not response.ok else '')
 name=report.rsplit('.',1)[-1];path=out/(name+'.pdf');path.write_bytes(response.content);pages=len(PdfReader(str(path)).pages);assert pages>0
 title=page.select_one('h2,h1,h3');results.append({'report':report,'model':row['model'],'arabic_title':title.get_text(' ',strip=True) if title else text[:80],'pages':pages,'bytes':len(response.content),'result':'PASS'});print(report,'PASS',pages,flush=True)
(out/'pdf-check.json').write_text(json.dumps({'database':'equipment_clean17','count':len(results),'fixtures':'isolated draft/approved request records; no posted finance or invented operating hours','reports':results},ensure_ascii=False,indent=2)+'\n')
assert len(results)==13
