"""Transactional billing operations. Never trust client totals or payment balances."""
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .models import Invoice, InvoiceItem, Payment, BillingEvent

CENT = Decimal('0.01')
def cents(value):
    try: result = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation,TypeError,ValueError): raise ValidationError('Enter a valid currency amount.')
    if not result.is_finite(): raise ValidationError('Currency amount must be finite.')
    return result

def positive_money(value,field='amount'):
    v=cents(value)
    if v<=0: raise ValidationError({field:'Must be greater than zero.'})
    if v>=Decimal('1000000000000'):raise ValidationError({field:'Amount exceeds supported limit.'})
    return v

def percentage(value,field):
    try: v=Decimal(str(value))
    except (InvalidOperation,ValueError,TypeError): raise ValidationError({field:'Enter a valid percentage.'})
    if not v.is_finite() or not 0<=v<=100:raise ValidationError({field:'Must be between 0 and 100.'})
    return v

def totals(lines,discount):
    if not lines:raise ValidationError({'items':'Add at least one invoice item.'})
    if len(lines)>120:raise ValidationError({'items':'Maximum 120 line items.'})
    subtotal=Decimal('0'); taxes=Decimal('0'); built=[]
    for pos,raw in enumerate(lines):
        description=str(raw.get('description','')).strip()
        if not description or len(description)>250:raise ValidationError({'items':f'Item {pos+1}: description required (max 250 chars).'})
        try: qty=Decimal(str(raw.get('quantity','0')))
        except (InvalidOperation,TypeError,ValueError):raise ValidationError({'items':f'Item {pos+1}: invalid quantity.'})
        if not qty.is_finite() or not 0<qty<=10000000 or qty.as_tuple().exponent < -2:raise ValidationError({'items':f'Item {pos+1}: quantity must be positive with at most two decimals.'})
        price=cents(raw.get('unit_price','0'))
        if price<0:raise ValidationError({'items':f'Item {pos+1}: unit price cannot be negative.'})
        dp=percentage(raw.get('discount_percent',0),'discount_percent')
        tp=percentage(raw.get('tax_percent',0),'tax_percent')
        base=(qty*price).quantize(CENT,rounding=ROUND_HALF_UP)
        net=(base*(100-dp)/100).quantize(CENT,rounding=ROUND_HALF_UP)
        tax=(net*tp/100).quantize(CENT,rounding=ROUND_HALF_UP)
        subtotal+=net;taxes+=tax
        built.append(dict(description=description,category=str(raw.get('category','labor'))[:40],unit=str(raw.get('unit','each'))[:40],quantity=qty,unit_price=price,discount_percent=dp,tax_percent=tp,line_total=net+tax,sort_order=pos))
    deduction=cents(discount)
    if deduction<0 or deduction>subtotal:raise ValidationError({'discount':'Invoice discount cannot exceed the pre-tax line subtotal.'})
    final=subtotal+taxes-deduction
    if final<=0:raise ValidationError({'items':'Invoice total must exceed zero.'})
    if final>=Decimal('1000000000000'):raise ValidationError({'items':'Invoice exceeds supported amount.'})
    return built,subtotal,taxes,final

def paid_amount(invoice):
    return Payment.objects.filter(invoice=invoice,reversed_at__isnull=True).aggregate(s=Sum('amount'))['s'] or Decimal('0.00')

def financials(invoice,now=None):
    paid=paid_amount(invoice)
    balance=max(Decimal('0'),invoice.total-paid)
    today=now or date.today()
    if invoice.status=='void':status='void'
    elif invoice.status=='draft':status='draft'
    elif balance==0:status='paid'
    elif invoice.due_date<today:status='overdue'
    elif paid>0:status='partial'
    else:status='pending'
    return {'paid':paid,'balance':balance,'display_status':status}

def event(invoice,user,action,detail=''):
    BillingEvent.objects.create(invoice=invoice,actor=user,action=action,detail=detail[:300])

@transaction.atomic
def save_invoice(org,user,data,invoice=None):
    from accounts.models import Organization
    from apps.customers.models import Customer,CustomerProperty
    from apps.projects.models import Project
    from apps.estimates.models import Estimate
    from apps.contracts.models import Contract
    if invoice and invoice.status!='draft':raise ValidationError({'status':'Only Draft invoices may be edited.'})
    project=Project.objects.select_related('customer','property','contract').filter(organization=org,pk=data.get('project')).first()
    if not project:raise ValidationError({'project':'Select a project in your workspace.'})
    customer=project.customer;property_=project.property
    cid=data.get('customer')
    if cid and str(customer.pk)!=str(cid):raise ValidationError({'customer':'Customer must match the selected project.'})
    estimate=None;contract=None
    if data.get('estimate'):
        estimate=Estimate.objects.filter(organization=org,customer=customer,property=property_,pk=data['estimate']).first()
        if not estimate or estimate.status!='approved':raise ValidationError({'estimate':'Select an approved estimate for this project/customer.'})
    if data.get('contract'):
        contract=Contract.objects.filter(organization=org,customer=customer,property=property_,pk=data['contract']).first()
        if not contract or contract.status!='signed':raise ValidationError({'contract':'Select a signed contract for this project/customer.'})
        if project.contract_id and contract.pk!=project.contract_id:raise ValidationError({'contract':'Contract must match the project linked contract.'})
    if invoice and invoice.project_id!=project.id:raise ValidationError({'project':'Cannot change the project of an existing invoice.'})
    lines,sub,tax,total=totals(data.get('items',[]),data.get('discount',0))
    try: invoice_date=date.fromisoformat(data.get('invoice_date',''));due=date.fromisoformat(data.get('due_date',''))
    except (ValueError,TypeError):raise ValidationError({'invoice_date':'Provide valid invoice and due dates (YYYY-MM-DD).'})
    if due<invoice_date:raise ValidationError({'due_date':'Due date cannot precede the invoice date.'})
    addr=', '.join(x for x in (property_.street,property_.unit,property_.city,property_.state,property_.postal_code,property_.country) if x)
    fields=dict(customer=customer,property=property_,project=project,estimate=estimate,contract=contract,
        invoice_date=invoice_date,due_date=due,payment_terms=str(data.get('payment_terms','Net 30'))[:100],
        customer_name_snapshot=f'{customer.first_name} {customer.last_name}'.strip(),customer_email_snapshot=customer.email or '',
        billing_address_snapshot=addr,project_title_snapshot=project.title,property_address_snapshot=addr,
        notes=str(data.get('notes',''))[:5000],payment_instructions=str(data.get('payment_instructions',''))[:5000],reference=str(data.get('reference',''))[:90],
        discount=cents(data.get('discount',0)),subtotal=sub,tax_total=tax,total=total)
    if invoice is None:
        Organization.objects.select_for_update().get(pk=org.pk)
        numbers=[int(n[4:]) for n in Invoice.objects.filter(organization=org,number__startswith='INV-').values_list('number',flat=True) if n[4:].isdigit()]
        invoice=Invoice.objects.create(organization=org,number=f'INV-{max(numbers,default=1000)+1}',created_by=user,**fields)
        action='invoice.created'
    else:
        for key,value in fields.items():setattr(invoice,key,value)
        invoice.save();invoice.items.all().delete();action='invoice.updated'
    InvoiceItem.objects.bulk_create([InvoiceItem(invoice=invoice,**row) for row in lines]);event(invoice,user,action)
    return invoice

@transaction.atomic
def change_status(org,user,pk,status):
    obj=Invoice.objects.select_for_update().filter(organization=org,pk=pk).first()
    if not obj:raise ValidationError({'invoice':'Invoice not found.'})
    if status=='issued' and obj.status=='draft':
        # Contract-linked billing cannot exceed its signed contract value.
        if obj.contract_id:
            already=Invoice.objects.filter(organization=org,contract_id=obj.contract_id,status='issued').exclude(pk=obj.pk).aggregate(amount=Sum('total'))['amount'] or Decimal('0')
            if already+obj.total>obj.contract.amount:
                raise ValidationError({'contract':'Invoice would exceed the remaining signed contract amount. Use a smaller milestone amount.'})
        obj.status='issued';obj.issued_at=timezone.now();obj.issued_by=user
    elif status=='void' and obj.status in ('draft','issued'):
        if paid_amount(obj):raise ValidationError({'status':'Reverse all posted payments before voiding an invoice.'})
        obj.status='void';obj.voided_at=timezone.now()
    else:raise ValidationError({'status':f'Cannot change invoice from {obj.status} to {status}.'})
    obj.save();event(obj,user,'invoice.'+status)
    return obj

@transaction.atomic
def post_payment(org,user,invoice_id,amount,payment_date,method,reference='',notes='',idempotency_key=None):
    invoice=Invoice.objects.select_for_update().filter(organization=org,pk=invoice_id).first()
    if not invoice:raise ValidationError({'invoice':'Invoice not found in this workspace.'})
    if invoice.status!='issued':raise ValidationError({'invoice':'Only Issued invoices accept payments.'})
    val=positive_money(amount)
    try: day=date.fromisoformat(str(payment_date))
    except ValueError:raise ValidationError({'payment_date':'Enter a valid YYYY-MM-DD date.'})
    if day>date.today():raise ValidationError({'payment_date':'Cannot record future-dated received payments.'})
    if day<invoice.invoice_date:raise ValidationError({'payment_date':'Payment cannot precede the invoice date.'})
    if method not in ('cash','bank_transfer','check','card','other'):raise ValidationError({'method':'Select a supported payment method.'})
    if idempotency_key:
        exists=Payment.objects.filter(organization=org,idempotency_key=idempotency_key).first()
        if exists:raise ValidationError({'payment':'This payment request has already been recorded.'})
    balance=invoice.total-paid_amount(invoice)
    if val>balance:raise ValidationError({'amount':f'Payment exceeds remaining balance ({balance:.2f}).'})
    payment=Payment.objects.create(organization=org,invoice=invoice,amount=val,payment_date=day,method=method,
        reference=str(reference)[:120],notes=str(notes)[:4000],created_by=user,idempotency_key=idempotency_key or None)
    event(invoice,user,'payment.recorded',f'{val:.2f} via {method}')
    return payment

@transaction.atomic
def reverse_payment(org,user,payment_id,reason):
    payment=Payment.objects.select_related('invoice').filter(organization=org,pk=payment_id).first()
    if not payment:raise ValidationError({'payment':'Payment not found in this workspace.'})
    Invoice.objects.select_for_update().get(pk=payment.invoice_id)
    payment=Payment.objects.select_for_update().get(pk=payment_id)
    if payment.reversed_at:raise ValidationError({'payment':'Payment has already been reversed.'})
    if not reason or len(reason.strip())<5:raise ValidationError({'reason':'Provide a reversal reason (at least 5 characters).'})
    payment.reversed_at=timezone.now();payment.reversed_by=user;payment.reversal_reason=reason.strip()[:300];payment.save()
    event(payment.invoice,user,'payment.reversed',reason)
    return payment
