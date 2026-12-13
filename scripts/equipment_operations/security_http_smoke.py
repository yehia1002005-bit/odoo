"""Authenticated/anonymous security acceptance on explicitly isolated fixtures.

The private settings file is generated outside the repository. Results contain no
passwords or session cookies. This is application verification, not an independent
penetration-test certification.
"""
import argparse
import json
from pathlib import Path
import requests

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--settings',type=Path,required=True)
parser.add_argument('--url',required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();settings=json.loads(args.settings.read_text())
assert settings.get('demo_only') is True and settings['database'].startswith(('eq_accept','equipment_acceptance'))
base=args.url.rstrip('/');ids=settings['ids'];sessions={};results=[]
for role,actor in settings['actors'].items():
 session=requests.Session()
 response=session.post(base+'/web/session/authenticate',json={'jsonrpc':'2.0','method':'call','params':{
     'db':settings['database'],'login':actor['login'],'password':actor['password']}},timeout=30).json()
 assert response.get('result',{}).get('uid')==actor['id'],role
 sessions[role]=session


def rpc(role,model,method,values,kwargs=None,reject=False):
 context={'lang':'ar_001','allowed_company_ids':[ids['company']]}
 options=dict(kwargs or {});context.update(options.pop('context',{}));options['context']=context
 response=sessions[role].post(base+'/web/dataset/call_kw/'+model+'/'+method,json={
     'jsonrpc':'2.0','method':'call','params':{'model':model,'method':method,'args':values,'kwargs':options}},timeout=30)
 value=response.json()
 if reject:
  assert value.get('error'),(role,model,method,'unexpectedly accepted')
  return value['error'].get('data',{}).get('name','error')
 assert 'error' not in value,(role,model,method,value.get('error'))
 return value['result']


def denied(name,role,model,method,values,kwargs=None):
 exception=rpc(role,model,method,values,kwargs,reject=True)
 results.append({'check':name,'result':'PASS','rejection':exception})


# Positive controls prove the sessions/source data work before checking denials.
assert rpc('requester','equipment.operation.request','read',[[ids['request']],['state']])[0]['state']=='closed'
assert rpc('dispatcher','equipment.operation.request','read',[[ids['assigned_request']],['state']])[0]['state']=='assigned'
assert len(rpc('accountant','account.move','read',[ids['invoices'],['state']]))==2
invoice_domain=[('move_type','in',['out_invoice','out_refund'])]
before_invoices=rpc('accountant','account.move','search_count',[invoice_domain])
assert before_invoices==2
results.append({'check':'authorized_source_controls','result':'PASS'})

denied('cross_site_asset','operator','maintenance.equipment','read',[[ids['hidden_equipment']],['name']])
denied('cross_company_asset','operator','maintenance.equipment','read',[[ids['foreign_equipment']],['name']])
denied('forced_company_context','operator','maintenance.equipment','read',[[ids['foreign_equipment']],['name']],
       {'context':{'allowed_company_ids':[ids['company'],ids['foreign_company']]}})
for role in ('requester','operator','outsider','fuel'):
 denied('financial_record_'+role,role,'equipment.operation.cost','read',[[ids['cost']],['actual_amount']])
denied('financial_aggregate','operator','equipment.operation.cost','read_group',[[],['actual_amount:sum'],[]])
denied('commercial_field','operator','equipment.operation.log','read',[[ids['log']],['sale_line_ids']])
denied('context_privilege_injection','operator','equipment.operation.cost','read',[[ids['cost']],['actual_amount']],
       {'context':{'sudo':True,'uid':1}})
denied('approved_log_mutation','operator','equipment.operation.log','write',[[ids['log']],{'completed_quantity':999}])
denied('private_workflow_rpc','operator','equipment.operation.log','_workflow_write',[[ids['log']],{'state':'draft'}])
denied('request_state_injection','requester','equipment.operation.request','write',[[ids['request']],{'state':'approved'}])
denied('self_approval','supervisor','equipment.operation.request','action_approve',[[ids['self_approval_request']]])
denied('fuel_transfer_role','operator','equipment.operation.fuel.request','action_create_transfer',[[ids['fuel_request']]])
denied('derived_consumption_injection','operator','equipment.operation.fuel.log','write',[[ids['measurement']],{'rate':999}])
denied('unrelated_operating_log','outsider','equipment.operation.log','read',[[ids['log']],['completed_quantity']])
wizard=rpc('commercial','equipment.operation.billing.wizard','create',[{'log_id':ids['log'],'quantity':1}])
if isinstance(wizard,list):wizard=wizard[0]
denied('excess_service_invoice','commercial','equipment.operation.billing.wizard','action_invoice',[[wizard]])
assert rpc('accountant','account.move','search_count',[invoice_domain])==before_invoices
assert rpc('operator','equipment.operation.log','read',[[ids['log']],['state','completed_quantity']])[0]=={
    'id':ids['log'],'state':'approved','completed_quantity':10.0}
assert rpc('supervisor','equipment.operation.request','read',[[ids['self_approval_request']],['state']])[0]['state']=='submitted'
results.append({'check':'rejected_actions_preserve_source_records','result':'PASS'})

proof=b'Acceptance18 private operator evidence'
for role,session in [('anonymous',requests.Session()),('outsider',sessions['outsider'])]:
 response=session.get(base+'/web/content/'+str(ids['attachment']),allow_redirects=False,timeout=30)
 assert proof not in response.content and response.status_code in (302,303,400,401,403,404),(role,response.status_code)
 results.append({'check':'private_attachment_'+role,'result':'PASS','status':response.status_code})
response=requests.get(base+'/report/html/equipment_operations_management.operation_request/'+str(ids['request']),
                      allow_redirects=False,timeout=30)
assert settings['request_reference'] not in response.text
assert response.status_code in (302,303,400,401,403,404),response.status_code
results.append({'check':'anonymous_report','result':'PASS','status':response.status_code})
result={'database':settings['database'],'checks':len(results),'results':results,
        'scope':'Isolated HTTP authorization/immutability checks; not independent security certification'}
args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'checks':len(results),'failures':0}))
