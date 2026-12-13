from pathlib import Path
import sys,json,configparser,os
sys.path.insert(0,'/workspace/odoo19')
import odoo
from odoo import api,SUPERUSER_ID,Command
from odoo.modules.registry import Registry
from odoo.tools import config
r=Path('/workspace/odoo-runtime');cfg=configparser.ConfigParser();cfg.read(r/'equipment-clean17.conf');cfg['options']['dbfilter']='^equipment_clean17$';cfg['options']['logfile']=str(r/'logs/reports17-server.log')
with (r/'equipment-reports17.conf').open('w') as f:cfg.write(f)
os.chmod(r/'equipment-reports17.conf',0o600)
config.parse_config(['-c',str(r/'equipment-reports17.conf')]);odoo.modules.module.initialize_sys_path()
with Registry('equipment_clean17').cursor() as cr:
 e=api.Environment(cr,SUPERUSER_ID,{})
 e['res.lang']._activate_lang('ar_001')
 e['ir.module.module'].search([('state','=','installed')])._update_translations(filter_lang=['ar_001'],overwrite=True)
 admin=e.ref('base.user_admin');admin.write({'password':json.loads((r/'credentials.json').read_text())['admin_password'],'lang':'ar_001','group_ids':[Command.link(e.ref('equipment_operations_management.group_application_admin').id)]})
 site=e['equipment.operation.location'].create({'name':'موقع اختبار التقارير المعزول','code':'PDF17'})
 dest=e['equipment.operation.location'].create({'name':'موقع استلام تجريبي','code':'PDF17-DEST'})
 cat=e['maintenance.equipment.category'].create({'name':'معدات اختبار الطباعة'})
 typ=e['equipment.operation.type'].create({'name':'عملية اختبار التقارير','qualification_required':False})
 asset=e['maintenance.equipment'].create({'name':'رافعة شوكية تجريبية للطباعة','operation_enabled':True,'operation_code':'PDF17-EQ','operation_location_id':site.id,'category_id':cat.id})
 user=e['res.users'].create({'name':'مشغّل اختبار معزول','login':'pdf17-operator','company_id':e.company.id,'company_ids':[Command.set(e.company.ids)],'group_ids':[Command.link(e.ref('equipment_operations_management.group_operator').id)]})
 req=e['equipment.operation.request'].create({'requester_id':user.id,'location_id':site.id,'category_id':cat.id,'operation_type_id':typ.id,'purpose':'اختبار إنتاج التقارير العربية من مستندات فعلية معزولة','planned_start':'2027-02-01 08:00:00','planned_end':'2027-02-01 10:00:00','uom_id':e.ref('uom.product_uom_unit').id});req.action_submit();req.action_approve()
 order=e['equipment.operation.order'].browse(req.action_create_order()['res_id'])
 assignment=e['equipment.operation.assignment'].create({'order_id':order.id,'equipment_id':asset.id,'operator_id':user.id,'planned_start':order.planned_start,'planned_end':order.planned_end})
 log=e['equipment.operation.log'].create({'assignment_id':assignment.id,'location_id':site.id,'note':'مسودة اختبار طباعة، دون ادعاء ساعات تشغيل معتمدة'})
 transfer=e['equipment.operation.transfer'].create({'equipment_id':asset.id,'location_id':site.id,'destination_id':dest.id})
 template=e['equipment.operation.inspection.template'].create({'name':'قائمة فحص الطباعة','category_id':cat.id,'line_ids':[Command.create({'name':'الفحص البصري العام'})]})
 inspection=e['equipment.operation.inspection'].create({'equipment_id':asset.id,'location_id':site.id,'template_id':template.id})
 downtime=e['equipment.operation.downtime'].create({'equipment_id':asset.id,'location_id':site.id})
 product=e['product.product'].create({'name':'وقود تجريبي للطباعة','type':'consu'})
 wh=e['stock.warehouse'].search([('company_id','=',e.company.id)],limit=1)
 consumption=e['stock.location'].create({'name':'استهلاك اختبار الوقود','usage':'production','company_id':e.company.id})
 fuel=e['equipment.operation.fuel.request'].create({'location_id':site.id,'order_id':order.id,'equipment_id':asset.id,'product_id':product.id,'quantity':10,'picking_type_id':wh.int_type_id.id,'source_location_id':wh.lot_stock_id.id,'destination_location_id':consumption.id})
 measurement=e['equipment.operation.fuel.log'].create({'location_id':site.id,'operation_log_id':log.id,'product_id':product.id,'measured_quantity':1,'evidence_reference':'PDF17-MEASURE'})
 cost=e['equipment.operation.cost'].create({'location_id':site.id,'equipment_id':asset.id,'order_id':order.id,'estimated_amount':100})
 dash=e['equipment.operation.dashboard'].create({'company_id':e.company.id})
 ids={asset._name:asset.id,req._name:req.id,order._name:order.id,log._name:log.id,transfer._name:transfer.id,inspection._name:inspection.id,downtime._name:downtime.id,fuel._name:fuel.id,measurement._name:measurement.id,cost._name:cost.id,dash._name:dash.id}
 reports=e['ir.actions.report'].search([('report_name','like','equipment_operations_%')]);assert len(reports)==13,len(reports)
 records=[{'report':report.report_name,'model':report.model,'id':ids[report.model]} for report in reports]
 for key in ['report.url','web.base.url']:e['ir.config_parameter'].set_param(key,'http://127.0.0.1:8077')
 e['ir.config_parameter'].set_param('web.base.url.freeze','True');cr.commit()
 (r/'report-fixtures17.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n');print('Prepared 13 report fixtures in isolated equipment_clean17; no accounting postings.')
