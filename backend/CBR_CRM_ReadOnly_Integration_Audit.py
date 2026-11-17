"""CBR CRM read-only data-integrity audit.
Run from backend: python manage.py shell < CBR_CRM_ReadOnly_Integration_Audit.py
Never creates, updates, or deletes records. Uses active DB (not a test DB).
"""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from django.apps import apps
from django.utils import timezone

EXPECTED = {'projects':['Project','ProjectTask'], 'crews':['Crew','CrewMember','CrewAssignment','CrewTimeEntry'], 'materials':['Material','Supplier','PurchaseOrder','PurchaseItem','StockMovement'], 'billing':['Invoice','Payment'], 'analytics':[]}
findings=[]
checked=defaultdict(int)

def issue(code, details):
    findings.append((code, str(details)))

def model(app,name):
    try: return apps.get_model(app,name)
    except LookupError: issue('MISSING_MODEL', f'{app}.{name}'); return None

for app, names in EXPECTED.items():
    try: apps.get_app_config(app)
    except LookupError: issue('MISSING_APP', app)
    for name in names: model(app,name)

Project=model('projects','Project'); Task=model('projects','ProjectTask'); Crew=model('crews','Crew'); CrewMember=model('crews','CrewMember'); Assignment=model('crews','CrewAssignment'); TimeEntry=model('crews','CrewTimeEntry')
Material=model('materials','Material'); Supplier=model('materials','Supplier'); PO=model('materials','PurchaseOrder'); PurchaseItem=model('materials','PurchaseItem'); Movement=model('materials','StockMovement'); Invoice=model('billing','Invoice'); Payment=model('billing','Payment')

if all([Project,Task,Crew,CrewMember,Assignment,TimeEntry,Material,Supplier,PO,PurchaseItem,Movement,Invoice,Payment]):
    print('CBR CRM READ-ONLY INTEGRATION AUDIT |', timezone.localtime().isoformat(timespec='seconds'))
    print('Database records are inspected only. Nothing is changed.\n')
    for p in Project.objects.select_related('customer','property').iterator():
        checked['projects']+=1
        if p.customer.organization_id != p.organization_id: issue('PROJECT_CUSTOMER_TENANT',p.pk)
        if p.property.customer_id != p.customer_id: issue('PROJECT_PROPERTY_CUSTOMER',p.pk)
        if p.status=='completed' and Task.objects.filter(project=p).exclude(status='completed').exists(): issue('COMPLETED_PROJECT_OPEN_TASK',p.pk)
    for c in Crew.objects.iterator(): checked['crews']+=1
    for cm in CrewMember.objects.select_related('crew','membership').iterator():
        checked['crew_memberships']+=1
        if cm.crew.organization_id != cm.membership.organization_id: issue('CREW_MEMBER_TENANT',cm.pk)
    for a in Assignment.objects.select_related('crew','project').iterator():
        checked['assignments']+=1
        if a.crew.organization_id != a.project.organization_id: issue('CREW_ASSIGNMENT_TENANT',a.pk)
        if a.end_at <= a.start_at: issue('CREW_ASSIGNMENT_TIME',a.pk)
    for t in TimeEntry.objects.select_related('crew','project','membership').iterator():
        checked['time_entries']+=1
        if len({t.crew.organization_id,t.project.organization_id,t.membership.organization_id}) != 1: issue('TIME_ENTRY_TENANT',t.pk)
        if t.end_at <= t.start_at: issue('TIME_ENTRY_TIME',t.pk)
    for m in Material.objects.select_related('supplier').iterator():
        checked['materials']+=1
        if m.supplier_id and m.supplier.organization_id != m.organization_id: issue('MATERIAL_SUPPLIER_TENANT',m.pk)
        ledger=sum((row.quantity for row in Movement.objects.filter(material=m).only('quantity')),Decimal('0'))
        if abs(ledger-m.qty_on_hand)>Decimal('0.001'): issue('STOCK_LEDGER_MISMATCH',f'{m.sku}: on_hand={m.qty_on_hand}, ledger={ledger}')
        if m.track_inventory and not m.allow_backorders and m.qty_on_hand<0: issue('NEGATIVE_STOCK',m.sku)
    for sm in Movement.objects.select_related('material','project').iterator():
        checked['stock_movements']+=1
        if sm.material.organization_id != sm.organization_id: issue('STOCK_MOVEMENT_TENANT',sm.pk)
        if sm.project_id and sm.project.organization_id != sm.organization_id: issue('STOCK_PROJECT_TENANT',sm.pk)
    for order in PO.objects.select_related('supplier','project').iterator():
        checked['purchase_orders']+=1
        if order.supplier.organization_id != order.organization_id: issue('PO_SUPPLIER_TENANT',order.pk)
        if order.project_id and order.project.organization_id != order.organization_id: issue('PO_PROJECT_TENANT',order.pk)
    for item in PurchaseItem.objects.select_related('order','material').iterator():
        checked['purchase_items']+=1
        if item.material.organization_id != item.order.organization_id: issue('PO_ITEM_TENANT',item.pk)
        if item.received_qty < 0 or item.received_qty > item.quantity: issue('PO_RECEIPT_QUANTITY',item.pk)
    receivables_by_org=defaultdict(lambda:Decimal('0'))
    billed_by_org=defaultdict(lambda:Decimal('0'))
    for inv in Invoice.objects.select_related('customer','property','project').iterator():
        checked['invoices']+=1
        if len({inv.organization_id,inv.customer.organization_id,inv.project.organization_id})!=1: issue('INVOICE_TENANT',inv.pk)
        if inv.project.customer_id != inv.customer_id: issue('INVOICE_PROJECT_CUSTOMER',inv.pk)
        if inv.project.property_id != inv.property_id: issue('INVOICE_PROJECT_PROPERTY',inv.pk)
        if inv.status=='issued':
            paid=sum((row.amount for row in Payment.objects.filter(invoice=inv,reversed_at__isnull=True).only('amount')),Decimal('0'))
            if paid>inv.total: issue('INVOICE_OVERPAID',f'{inv.number}: paid={paid}, total={inv.total}')
            if inv.total<0: issue('INVOICE_NEGATIVE_TOTAL',inv.number)
            receivables_by_org[str(inv.organization_id)]+=max(inv.total-paid,Decimal('0'))
            billed_by_org[str(inv.organization_id)]+=inv.total
    for pay in Payment.objects.select_related('invoice').iterator():
        checked['payments']+=1
        if pay.organization_id!=pay.invoice.organization_id: issue('PAYMENT_TENANT',pay.pk)
        if pay.amount<=0: issue('PAYMENT_NONPOSITIVE',pay.pk)
        if pay.invoice.status!='issued' and pay.reversed_at is None: issue('ACTIVE_PAYMENT_ON_NONISSUED',pay.pk)
    print('COUNTS:',', '.join(f'{k}={v}' for k,v in sorted(checked.items())))
    print('RECEIVABLES BY ORGANIZATION (issued invoices, excluding reversed payments):')
    for org, value in receivables_by_org.items(): print('  ',org, '$'+format(value,'.2f'),'| Billed:', '$'+format(billed_by_org[org],'.2f'))
    print('\nFINDINGS:',len(findings))
    if not findings: print('No data-integrity issues detected by these checks. End-to-end browser/security testing still required.')
    for code, details in findings[:100]: print('  [REVIEW]',code,details)
    if len(findings)>100: print('... additional findings omitted:',len(findings)-100)
    print('\nThis audit does not certify accounting completeness, API authorization, UI routing, deployment security or live external integrations.')
else:
    print('One or more required models unavailable. Verify installed apps and source versions before running this audit.')
