"""Inventory operations are serialized on material/PO row locks and cannot silently overspend stock."""
from decimal import Decimal
from django.db import transaction
from rest_framework.exceptions import ValidationError
from .models import Material,PurchaseOrder,StockMovement,ProcurementEvent
from apps.projects.models import ProjectMaterial

D=Decimal

def event(org,user,action,detail=''):
    ProcurementEvent.objects.create(organization=org,actor=user,action=action,detail=str(detail)[:300])

@transaction.atomic
def change_stock(org,user,material_id,quantity,movement_type,reference='',project=None,order_item=None,notes=''):
    obj=Material.objects.select_for_update().get(pk=material_id,organization=org)
    quantity=D(str(quantity))
    if not quantity:raise ValidationError({'quantity':'Quantity cannot be zero.'})
    if not obj.track_inventory:raise ValidationError({'material':'Inventory tracking is disabled for this material.'})
    if obj.qty_on_hand+quantity<0 and not obj.allow_backorders:
        raise ValidationError({'quantity':f'Insufficient stock for {obj.name}. Available {obj.qty_on_hand} {obj.unit}; requested {abs(quantity)}.'})
    obj.qty_on_hand+=quantity
    obj.save(update_fields=['qty_on_hand','updated_at'])
    movement=StockMovement.objects.create(organization=org,material=obj,movement_type=movement_type,quantity=quantity,unit_cost_snapshot=obj.unit_cost,order_item=order_item,project=project,reference=reference,notes=notes,actor=user)
    event(org,user,'stock.'+movement_type,f'{obj.sku}: {quantity:+} {obj.unit}')
    return movement

@transaction.atomic
def transition(org,user,order_id,target):
    order=PurchaseOrder.objects.select_for_update().get(pk=order_id,organization=org)
    allowed={'draft':{'submitted','cancelled'},'submitted':{'approved','draft','cancelled'},'approved':{'ordered','cancelled'},'ordered':{'cancelled'},'part_received':set(),'received':set(),'cancelled':set()}
    if target not in allowed[order.status]:raise ValidationError({'status':f'Cannot change purchase order from {order.get_status_display()} to {target}.'})
    if target in ('submitted','approved','ordered') and not order.items.exists():raise ValidationError({'items':'A purchase order requires at least one item.'})
    if target in ('submitted','approved','ordered') and not order.supplier.active:raise ValidationError({'supplier':'Supplier is inactive. Choose an active supplier before proceeding.'})
    if target=='submitted':
        subtotal=sum((i.quantity*i.unit_price*(1-i.discount_percent/100)*(1+i.tax_percent/100) for i in order.items.all()),D('0'))
        total=subtotal-order.discount+order.shipping
        if total<order.supplier.min_order:raise ValidationError({'supplier':f'Supplier minimum order is {order.supplier.min_order}; current order total is {total:.2f}.'})
    order.status=target
    if target=='approved':order.approved_by=user
    order.save(update_fields=['status','approved_by','updated_at'])
    event(org,user,'order.'+target,order.number)
    return order

@transaction.atomic
def receive(org,user,order_id,lines,reference=''):
    order=PurchaseOrder.objects.select_for_update().get(pk=order_id,organization=org)
    if order.status not in ('ordered','part_received'):raise ValidationError({'status':'Only ordered or partially received POs can receive stock.'})
    if not isinstance(lines,list) or not lines:raise ValidationError({'items':'Specify at least one received item.'})
    seen=set()
    for item in lines:
        try: key=str(item['id']);qty=D(str(item['quantity']))
        except (KeyError,ValueError,TypeError):raise ValidationError({'items':'Each line needs item id and numeric quantity.'})
        if key in seen:raise ValidationError({'items':'Duplicate receipt item.'})
        seen.add(key)
        if qty<=0:raise ValidationError({'quantity':'Received quantity must be positive.'})
        from .models import PurchaseItem
        po_item=PurchaseItem.objects.select_for_update().filter(order=order,pk=key).first()
        if not po_item:raise ValidationError({'items':'Receipt item is not on this purchase order.'})
        if qty>po_item.quantity-po_item.received_qty:raise ValidationError({'quantity':f'Receipt for {po_item.material.name} exceeds remaining ordered quantity.'})
        change_stock(org,user,po_item.material_id,qty,'receipt',reference or order.number,order_item=po_item,notes='Purchase order receipt')
        po_item.received_qty+=qty;po_item.save(update_fields=['received_qty'])
    order.status='received' if all(x.received_qty>=x.quantity for x in order.items.all()) else 'part_received'
    order.save(update_fields=['status','updated_at'])
    event(org,user,'order.receipt',f'{order.number}: {order.status}')
    return order

@transaction.atomic
def use_for_project(org,user,material_id,project,quantity,notes=''):
    qty=D(str(quantity))
    if qty<=0:raise ValidationError({'quantity':'Usage must be positive.'})
    material=Material.objects.get(pk=material_id,organization=org)
    if project.organization_id!=org.id:raise ValidationError({'project':'Project belongs to a different workspace.'})
    movement=change_stock(org,user,material_id,-qty,'project_usage',project=project,reference=f'PRJ-{str(project.id)[:6].upper()}',notes=notes)
    # Use the existing Module 10 material table, without booking an additional ProjectExpense.
    record=ProjectMaterial.objects.filter(project=project,name=material.name,unit=material.unit,unit_price=material.unit_cost,status='delivered').first()
    if record:
        record.quantity+=qty;record.save(update_fields=['quantity'])
    else:
        ProjectMaterial.objects.create(project=project,name=material.name,quantity=qty,unit=material.unit,unit_price=material.unit_cost,status='delivered',notes=f'Issued from inventory {material.sku}')
    return movement
