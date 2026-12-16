"""Reproducible isolated acceptance fixtures. Credentials are private and never printed.

Uses native workflow actors; generic test accounting is not customer tax acceptance.
"""
from pathlib import Path
import sys,json,secrets,os,argparse
from datetime import timedelta
from freezegun import freeze_time
import odoo
from odoo import api,Command,SUPERUSER_ID,fields
from odoo.modules.registry import Registry
from odoo.tools import config
parser=argparse.ArgumentParser(description='Seed a complete isolated operational/financial acceptance scenario; never production.')
parser.add_argument('--reference-profile',action='store_true',help='Exercise the company reference catalog, employee requirement and native pre-operation inspection')
parser.add_argument('--settings-out',type=Path,required=True)
parser.add_argument('--output-dir',type=Path,required=True)
args,odoo_args=parser.parse_known_args()
config.parse_config(odoo_args);odoo.modules.module.initialize_sys_path()
database=config['db_name'][0]
assert database.startswith(('equipment_acceptance','eq_accept')) and database!='equipment_operations'
args.output_dir.mkdir(parents=True,exist_ok=True)

with Registry(database).cursor() as cr:
 e=api.Environment(cr,SUPERUSER_ID,{})
 assert not e['equipment.operation.location'].search_count([('code','=','ACCEPT18')]), 'Use a fresh disposable acceptance database'
 e['res.lang']._activate_lang('ar_001');e['ir.module.module'].search([('state','=','installed')])._update_translations(filter_lang=['ar_001'],overwrite=True)
 e=e(context={'lang':'ar_001'})
 company=e.company;company.country_id=e.ref('base.us')
 e['account.chart.template'].try_loading('generic_coa',company,install_demo=False)
 if args.reference_profile:
  from configure_master_data import MasterDataSetup
  reference_summary=MasterDataSetup(e,company).run()
 def actor(key,groups):
  password=secrets.token_urlsafe(28);u=e['res.users'].create({'name':'اختبار قبول · '+key,'login':'accept18-'+key,'password':password,'lang':'ar_001','company_id':company.id,'company_ids':[Command.set(company.ids)],'group_ids':[Command.set([e.ref(g).id for g in groups])]});actors[key]={'id':u.id,'login':u.login,'password':password};return u
 actors={}
 requester=actor('requester',['equipment_operations_management.group_requester'])
 operator=actor('operator',['equipment_operations_management.group_operator'])
 dispatcher=actor('dispatcher',['equipment_operations_management.group_dispatcher'])
 supervisor=actor('supervisor',['equipment_operations_management.group_supervisor'])
 manager=actor('manager',['equipment_operations_management.group_manager'])
 fuel_officer=actor('fuel',['equipment_operations_fuel.group_fuel_officer'])
 commercial=actor('commercial',['equipment_operations_commercial.group_commercial','account.group_account_invoice'])
 accountant=actor('accountant',['equipment_operations_account.group_cfo'])
 outsider=actor('outsider',['equipment_operations_management.group_requester'])
 if args.reference_profile:
  safety=actor('safety',['equipment_operations_inspection.group_safety'])
  employee=e['hr.employee'].create({'name':'مشغل قبول معزول','user_id':operator.id,'company_id':company.id})
 site=e['equipment.operation.location'].create({'name':'ساحة قبول معزولة','code':'ACCEPT18'})
 other_site=e['equipment.operation.location'].create({'name':'موقع محظور للاختبار','code':'ACCEPT18-HIDDEN'})
 e['res.users'].browse([u['id'] for u in actors.values()]).write({'equipment_location_ids':[Command.set(site.ids)]})
 if args.reference_profile:
  category=e.ref('__import__.equipment_setup_c'+str(company.id)+'_category_forklift')
  operation=e.ref('__import__.equipment_setup_c'+str(company.id)+'_operation_loading')
 else:
  category=e['maintenance.equipment.category'].create({'name':'رافعات القبول'})
  operation=e['equipment.operation.type'].create({'name':'تحميل تجريبي معتمد','qualification_required':True})
 asset=e['maintenance.equipment'].create({'name':'رافعة اختبار القبول','operation_code':'ACCEPT18-EQ','operation_enabled':True,'operation_location_id':site.id,'category_id':category.id})
 hidden=e['maintenance.equipment'].create({'name':'معدة موقع محظور','operation_code':'ACCEPT18-HIDDEN','operation_enabled':True,'operation_location_id':other_site.id,'category_id':category.id})
 other_company=e['res.company'].create({'name':'شركة محظورة للاختبار'})
 foreign_site=e['equipment.operation.location'].create({'name':'موقع شركة أخرى','code':'ACCEPT18-FOREIGN','company_id':other_company.id})
 foreign_category=e['maintenance.equipment.category'].create({'name':'تصنيف شركة أخرى','company_id':other_company.id})
 foreign=e['maintenance.equipment'].create({'name':'معدة شركة أخرى','operation_code':'ACCEPT18-FOREIGN','company_id':other_company.id,'operation_enabled':True,'operation_location_id':foreign_site.id,'category_id':foreign_category.id})
 now=fields.Datetime.now().replace(microsecond=0);start=now-timedelta(hours=3);finish=start+timedelta(hours=2)
 e['equipment.operation.operator.qualification'].create({'operator_id':operator.id,'category_id':category.id,'certificate':'ACCEPTANCE-ONLY','valid_from':(now-timedelta(days=1)).date(),'valid_until':(now+timedelta(days=30)).date()})
 if not args.reference_profile:
  for sequence,group in [(10,'equipment_operations_management.group_supervisor'),(20,'equipment_operations_management.group_manager')]:
   e['equipment.operation.approval.rule'].create({'name':'مستوى اعتماد اختبار '+str(sequence),'sequence':sequence,'group_id':e.ref(group).id,'location_id':site.id})
 customer=e['res.partner'].create({'name':'عميل اختبار قبول معزول','invoice_sending_method':'manual'})
 request=e['equipment.operation.request'].with_user(requester).create({'location_id':site.id,'operation_type_id':operation.id,'category_id':category.id,'purpose':'دورة قبول معزولة من الطلب إلى الفاتورة','planned_start':start,'planned_end':finish+timedelta(hours=1),'target_quantity':10,'uom_id':e.ref('uom.product_uom_unit').id,'customer_id':customer.id})
 stages=[request.state];request.action_submit();stages.append(request.state)
 request.with_user(supervisor).action_approve();assert request.state=='submitted'
 request.with_user(manager).action_approve();stages.append(request.state)
 first=request.with_user(dispatcher).action_create_order();assert first==request.with_user(dispatcher).action_create_order();order=e['equipment.operation.order'].browse(first['res_id']);stages.append(request.state)
 assignment=e['equipment.operation.assignment'].with_user(dispatcher).create({'order_id':order.id,'equipment_id':asset.id,'operator_id':operator.id,'operation_employee_id':employee.id if args.reference_profile else False,'planned_start':start,'planned_end':finish+timedelta(hours=1)})
 order.with_user(dispatcher).action_schedule();stages.append(request.state)
 with freeze_time(start):
  if args.reference_profile:
   pre_template=e.ref('__import__.equipment_setup_c'+str(company.id)+'_inspection_forklift')
   pre_inspection=e['equipment.operation.inspection'].with_user(operator).create({'equipment_id':asset.id,'location_id':site.id,'template_id':pre_template.id})
   pre_inspection.line_ids.write({'result':'pass'})
   pre_inspection.action_submit();pre_inspection.with_user(safety).action_approve();assert pre_inspection.state=='approved'
  order.with_user(supervisor).action_start();stages.append(request.state)
  log=e['equipment.operation.log'].with_user(operator).create({'assignment_id':assignment.id})
  log.action_start()
 fuel=(e.ref('__import__.equipment_setup_c'+str(company.id)+'_product_diesel') if args.reference_profile else
       e['product.product'].create({'name':'وقود اختبار القبول','type':'consu','is_storable':True}))
 category.write({'standard_fuel_product_id':fuel.id,'standard_fuel_rate':2,'fuel_variance_threshold':10})
 wh=e['stock.warehouse'].search([('company_id','=',company.id)],limit=1)
 tank=e['stock.location'].create({'name':'خزان قبول معزول','usage':'internal','company_id':company.id})
 e['stock.quant']._update_available_quantity(fuel,wh.lot_stock_id,100)
 authorization=e['equipment.operation.fuel.request'].with_user(fuel_officer).create({'location_id':site.id,'order_id':order.id,'equipment_id':asset.id,'product_id':fuel.id,'quantity':8,'picking_type_id':wh.int_type_id.id,'source_location_id':wh.lot_stock_id.id,'destination_location_id':tank.id})
 authorization.action_submit();authorization.with_user(supervisor).action_approve();transfer=authorization.action_create_transfer();assert transfer==authorization.action_create_transfer()
 picking=e['stock.picking'].browse(transfer['res_id']).with_user(fuel_officer);picking.action_assign();picking.move_ids.write({'quantity':8,'picked':True});picking.button_validate();assert picking.state=='done'
 with freeze_time(finish):
  log.write({'completed_quantity':10});log.action_finish();log.action_submit()
 log.with_user(supervisor).action_approve();assert log.operating_hours==2
 measured=e['equipment.operation.fuel.log'].with_user(operator).create({'location_id':site.id,'operation_log_id':log.id,'product_id':fuel.id,'measured_quantity':4,'evidence_reference':'ACCEPT18-MEASURE'})
 measured.with_user(supervisor).action_approve()
 order.with_user(supervisor).action_complete();stages.append(request.state)
 order.with_user(supervisor).action_close();request.with_user(supervisor).action_close();stages.append(request.state)
 income=e['account.account'].search([('company_ids','in',company.ids),('account_type','=','income')],limit=1)
 service=e['product.product'].create({'name':'خدمة رافعة اختبار القبول','type':'service','invoice_policy':'order','uom_id':e.ref('uom.product_uom_hour').id,'list_price':100,'taxes_id':[Command.clear()],'property_account_income_id':income.id})
 log.with_user(commercial).write({'service_product_id':service.id,'billing_basis':'operating'})
 sale_action=log.with_user(commercial).action_prepare_sale();assert sale_action==log.with_user(commercial).action_prepare_sale();sale=e['sale.order'].browse(sale_action['res_id']).with_user(commercial);sale.action_confirm()
 invoices=[]
 for _ in range(2):
  wizard=e['equipment.operation.billing.wizard'].with_user(commercial).create({'log_id':log.id,'quantity':1});result=wizard.action_invoice();assert result==wizard.action_invoice();invoice=e['account.move'].browse(result['res_id']);invoice.with_user(accountant).action_post();invoices.append(invoice.id)
 expense_account=e['account.account'].search([('company_ids','in',company.ids),('account_type','=','expense')],limit=1)
 counterpart=e['account.account'].search([('company_ids','in',company.ids),('account_type','=','asset_current')],limit=1)
 journal=e['account.journal'].search([('company_id','=',company.id),('type','=','general')],limit=1)
 expense=e['account.move'].with_user(accountant).create({'journal_id':journal.id,'line_ids':[Command.create({'name':'تكلفة تشغيل اختبار','account_id':expense_account.id,'debit':100}),Command.create({'name':'مقابل اختبار','account_id':counterpart.id,'credit':100})]});expense.action_post();source=expense.line_ids.filtered(lambda line:line.debit)
 count=e['account.move'].search_count([])
 cost=e['equipment.operation.cost'].with_user(accountant).create({'equipment_id':asset.id,'order_id':order.id,'location_id':site.id,'basis':'actual','source_line_id':source.id,'allocation_ratio':1});cost.action_approve();assert e['account.move'].search_count([])==count
 dashboard=e['equipment.operation.dashboard'].with_user(accountant).create({'company_id':company.id,'equipment_id':asset.id,'date_from':now.date()-timedelta(days=1),'date_to':now.date()})
 assert dashboard.posted_external_revenue==200 and dashboard.allocated_posted_cost==100 and dashboard.allocated_result==100
 attachment=e['ir.attachment'].create({'name':'سجل قبول خاص','raw':b'Acceptance18 private operator evidence','res_model':log._name,'res_id':log.id})
 all_ids={'company':company.id,'site':site.id,'equipment':asset.id,'hidden_equipment':hidden.id,'foreign_equipment':foreign.id,'foreign_company':other_company.id,'request':request.id,'order':order.id,'log':log.id,'fuel_request':authorization.id,'measurement':measured.id,'sale':sale.id,'invoices':invoices,'cost':cost.id,'dashboard':dashboard.id,'attachment':attachment.id}
 # Additional planning and denial fixtures use ordinary workflow actions.
 future=now+timedelta(days=2);future_end=future+timedelta(hours=2)
 values={'location_id':site.id,'operation_type_id':operation.id,'category_id':category.id,
         'purpose':'اختبار استقلال الاعتماد','planned_start':future,'planned_end':future_end,
         'uom_id':request.uom_id.id}
 own=e['equipment.operation.request'].with_user(supervisor).create(values);own.action_submit()
 planned=e['equipment.operation.request'].with_user(requester).create(dict(values,purpose='عرض مرحلة مخصص'))
 planned.action_submit();planned.with_user(supervisor).action_approve();planned.with_user(manager).action_approve()
 released=e['equipment.operation.order'].browse(planned.with_user(dispatcher).action_create_order()['res_id'])
 e['equipment.operation.assignment'].with_user(dispatcher).create({'order_id':released.id,'equipment_id':asset.id,
     'operator_id':operator.id,'operation_employee_id':employee.id if args.reference_profile else False,'planned_start':future,'planned_end':future_end})
 released.with_user(dispatcher).action_schedule();assert planned.state=='assigned'
 all_ids.update(self_approval_request=own.id,assigned_request=planned.id,assigned_order=released.id)
 reporter=actor('reporter',['equipment_operations_management.group_application_admin'])
 if args.reference_profile:
  inspection=pre_inspection
 else:
  template=e['equipment.operation.inspection.template'].create({'name':'فحص تقارير القبول','category_id':category.id,
      'line_ids':[Command.create({'name':'الفحص البصري'})]})
  inspection=e['equipment.operation.inspection'].create({'equipment_id':asset.id,'location_id':site.id,'template_id':template.id})
 downtime=e['equipment.operation.downtime'].create({'equipment_id':asset.id,'location_id':site.id})
 transfer_doc=e['equipment.operation.transfer'].create({'equipment_id':asset.id,'location_id':site.id,'destination_id':other_site.id})
 report_dashboard=e['equipment.operation.dashboard'].with_user(reporter).create({'company_id':company.id,
     'equipment_id':asset.id,'date_from':now.date()-timedelta(days=1),'date_to':now.date()})
 base_url='http://127.0.0.1:'+str(config['http_port'])
 for key in ('report.url','web.base.url'):e['ir.config_parameter'].set_param(key,base_url)
 e['ir.config_parameter'].set_param('web.base.url.freeze','True')
 report_records={asset._name:asset.id,request._name:request.id,order._name:order.id,log._name:log.id,
     authorization._name:authorization.id,measured._name:measured.id,cost._name:cost.id,
     inspection._name:inspection.id,downtime._name:downtime.id,transfer_doc._name:transfer_doc.id,
     report_dashboard._name:report_dashboard.id}
 report_fixtures=[{'report':report.report_name,'model':report.model,'id':report_records[report.model]}
     for report in e['ir.actions.report'].search([('report_name','like','equipment_operations_%')])]
 assert len(report_fixtures)==13
 settings={'demo_only':True,'database':database,'actors':actors,'ids':all_ids,
           'request_reference':request.name,'reports':report_fixtures,
           'financial_scope':{'company_id':company.id,'equipment_id':asset.id,'date_from':(now.date()-timedelta(days=1)).isoformat(),'date_to':now.date().isoformat()},
           'expected_financials':{'posted_external_revenue':200,'allocated_posted_cost':100,'allocated_result':100},
           'actions':{key:e.ref(xmlid).id for key,xmlid in {
               'request':'equipment_operations_management.action_requests',
               'finance':'equipment_operations_account.action_dashboard_finance',
               'fuel':'equipment_operations_fuel.action_dashboard_fuel',
               'billing':'equipment_operations_commercial.action_billing_workspace'}.items()}}

 p=args.settings_out;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(settings,ensure_ascii=False,indent=2)+'\n');os.chmod(p,0o600)
 result={'request_stages':stages,'request':'closed','order':'closed','log':'approved','operating_hours':2,'completed_quantity':10,'fuel_issued':authorization.issued_quantity,'fuel_measured':measured.measured_quantity,'posted_invoices':len(invoices),'external_revenue':dashboard.posted_external_revenue,'allocated_posted_cost':dashboard.allocated_posted_cost,'allocated_result':dashboard.allocated_result,'duplicate_quote_invoice_and_stock_actions':'reused source records','cost_allocation_created_journals':0,'independent_approval_users':2,'scope':'isolated generic chart and synthetic operation; not customer accounting/tax acceptance'}
 result['reference_profile_exercised']=args.reference_profile
 if args.reference_profile:
  result.update(reference_records=reference_summary['created_total'],employee_operator_link_verified=bool(assignment.operation_employee_id),preoperation_inspection='approved')
 (args.output_dir/'end-to-end.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');cr.commit();print(json.dumps(result,ensure_ascii=False))
