# البيانات التجريبية — 19.0.1.5.1

من **إدارة وتشغيل المعدات ← الإعدادات ← البيانات التجريبية** اختر **إنشاء البيانات التجريبية**.
تتطلب الآلية صلاحية مدير النظام ومدير تشغيل المعدات معًا. تُنشأ شركة مستقلة باسم
«تجريبي»؛ لا تُغيّر الشركة الافتراضية للمستخدم ولا سجلات الشركات القائمة. يضيف Odoo
الشركة الجديدة إلى الشركات المسموح بها لمنشئها وفق آليته الأصلية.

تتضمن المساحة:

- ست معدات: رافعة شوكية، رافعة متحركة، حفار، شيول، مولّد، وشاحنة قلاب.
- ثلاث مواقع: ساحة مركزية، موقع مشروع، وورشة، وست فئات وستة عدادات.
- أربعة طلبات تشغيل مستقبلية وحركتي نقل، جميعها مسودات.
- ست خطط طاقة تشغيلية يومية غير معتمدة عند تثبيت وحدة لوحة القيادة.
- قائمة فحص وفحص مسودة ومورّد واتفاقية ضمان مسودة عند تثبيت وحدة الفحص والسلامة.

تفتح الأزرار سجلات المساحة نفسها، وتقيّد لوحة القيادة بشركتها. تبقى مؤشرات الساعات
والإنتاجية والربحية مرتبطة بالسجلات المعتمدة الفعلية؛ لا تُنشأ ساعات تشغيل أو اعتمادات
أو فواتير أو حركات مخزون افتراضية. لا تُنشأ حسابات مستخدمين أو كلمات مرور تجريبية.
لإكمال دورة التشغيل، أضف المشغل والمؤهلات في الشركة التجريبية، وحدّد صلاحيات فريق
التدريب، ثم اتبع إجراءات الطلب والاعتماد والتخصيص والتشغيل المعتادة. يتطلب الاعتماد
المستقل مستخدمًا آخر مخولًا للشركة التجريبية.

الضغط المتكرر يعيد فتح المساحة نفسها ولا يكرر البيانات. **أرشفة المساحة التجريبية**
تؤرشف الشركة التجريبية فقط وتحفظ بياناتها وتعديلاتها وسجلها؛ **استعادة المساحة التجريبية**
تعيد إتاحتها دون توليد نسخ جديدة. لا تحذف الآلية مستندات معتمدة ولا تتجاوز ضوابط
السلامة أو التدقيق. يمنع Odoo أرشفة شركة أصبحت الشركة الافتراضية لمستخدم نشط حتى
تُصحح إعداداته وفق الصلاحيات المعتادة.

اختر الشركة التجريبية وحدها عند الاستعراض، ولا تختَرها مع شركات التشغيل الفعلي عند
إعداد تقارير مجمّعة. هذه بيانات تدريب، وليست معاملات تجارية أو مصدرًا لقيم محاسبية.

# Technical notes

Core implements `equipment.operation.demo.workspace` with a protected owner/company
identity and generated-record map. Creation is explicit and transactional, serialized
on the requesting user's existing lock revision, and idempotent per owner. There are
no manual commits, arbitrary model selectors, elevated writes or approval bypasses.
Native company creation grants its creator company access. Dashboard and inspection
addons extend a private population hook; installing core alone does not require them.
Archival and restore use native company controls and preserve all records. Workspace
registry deletion is blocked; ordinary managers cannot invoke the factory. No data
is generated automatically on installation or module upgrade. Existing Odoo XML demo
data is retained separately for standard demo-enabled installations.
