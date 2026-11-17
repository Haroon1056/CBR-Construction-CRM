"""Branded single-page A4 estimate PDF. Refuses to omit financial lines silently."""
from __future__ import annotations

import io
from pathlib import Path
from xml.sax.saxutils import escape
from decimal import Decimal
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle, Image, Spacer
from reportlab.pdfgen.canvas import Canvas

NAVY = colors.HexColor('#102449')
RED = colors.HexColor('#C8102E')
BLUE = colors.HexColor('#126AE5')
MUTED = colors.HexColor('#627793')
LINE = colors.HexColor('#DCE5F1')
PALE = colors.HexColor('#F3F7FD')
GREEN = colors.HexColor('#0E9357')


def _money(v):
    return '${:,.2f}'.format(Decimal(str(v or 0)))


def _text(v):
    return escape(str(v if v is not None else ''))


def _address(obj):
    prop = obj.property.source_lead or obj.property
    values = [getattr(prop, 'property_street', None) or getattr(prop, 'street', ''),
              getattr(prop, 'property_city', None) or getattr(prop, 'city', ''),
              getattr(prop, 'property_state', None) or getattr(prop, 'state', ''),
              getattr(prop, 'property_zip', None) or getattr(prop, 'postal_code', '')]
    return ', '.join(str(x) for x in values if x)


def _customer(obj):
    person = obj.customer.lead or obj.customer
    return ' '.join(filter(None, [getattr(person, 'first_name', ''), getattr(person, 'last_name', '')]))


def _build_story(obj, font_size):
    f = font_size
    small = ParagraphStyle('small', fontName='Helvetica', fontSize=f, leading=f*1.35, textColor=NAVY)
    bold = ParagraphStyle('bold', parent=small, fontName='Helvetica-Bold')
    muted = ParagraphStyle('muted', parent=small, textColor=MUTED)
    white = ParagraphStyle('white', parent=bold, textColor=colors.white)
    heading = ParagraphStyle('heading', parent=bold, fontSize=f+2, leading=(f+2)*1.2)
    total = ParagraphStyle('total', parent=bold, fontSize=f+4, leading=(f+4)*1.1, textColor=BLUE)
    p = lambda value, style=small: Paragraph(_text(value).replace('\n', '<br/>'), style)
    gap = Spacer(1, 7 if f>=8 else 4)
    W = A4[0]-44
    logo_path = Path(settings.BASE_DIR).parent / 'frontend' / 'public' / 'brand' / 'cbr-logo.png'
    brand = []
    if logo_path.is_file():
        try:
            brand.append(Image(str(logo_path), width=65, height=44, kind='proportional'))
        except Exception:
            pass
    brand.extend([p('CBR CONSTRUCTION & RESTORATION', bold), p('Professional Roofing Proposal', muted)])
    ident = [p('ROOFING ESTIMATE', heading), p(f'EST-{str(obj.id)[:8].upper()}', bold), p(f'Date: {obj.estimate_date}    Valid until: {obj.expiry_date}', muted)]
    header = Table([[brand, ident]], colWidths=[W*.52, W*.48], hAlign='LEFT')
    header.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LINEBELOW',(0,0),(-1,-1),2.5,RED),('BOTTOMPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),3)]))
    rows=[]
    rows.append(header)
    rows.append(gap)
    contacts=Table([[p('CUSTOMER',bold),p('PROPERTY',bold),p('ESTIMATE')],
                    [p(_customer(obj)),p(_address(obj)),p(f'Status: {str(obj.status).title()}')]],
                   colWidths=[W*.27,W*.46,W*.27])
    contacts.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E9F1FC')),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,-1),(-1,-1),.7,LINE),('LEFTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    rows.extend([contacts,gap,p('PROJECT SUMMARY', heading),p(obj.project_summary or 'Roofing services and materials listed below.'),gap])
    if obj.inspection_id:
        rows.extend([p(f'Linked inspection: INS-{str(obj.inspection_id)[:6].upper()}',muted),gap])
    rows.append(p('DETAILED COST BREAKDOWN',heading))
    table_data=[[p('Description',white),p('Qty',white),p('Unit',white),p('Unit Price',white),p('Total',white)]]
    for item in obj.items.all():
        table_data.append([p(item.description),p(item.quantity),p(item.unit),p(_money(item.unit_price)),p(_money(item.line_total),bold)])
    if len(table_data)==1:
        table_data.append([p('No line items'),p(''),p(''),p(''),p('')])
    item_table=Table(table_data,colWidths=[W*.43,W*.12,W*.13,W*.15,W*.17],hAlign='LEFT',repeatRows=1)
    item_table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,-1),(-1,-1),.7,LINE),('TOPPADDING',(0,0),(-1,-1),4 if f>=8 else 3),('BOTTOMPADDING',(0,0),(-1,-1),4 if f>=8 else 3),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),5)]))
    rows.extend([item_table,gap])
    money_rows = [('Materials',obj.material_total),('Labor',obj.labor_cost),('Equipment / Disposal',obj.equipment_cost),('Permit Fees',obj.permit_fees),('Subcontractor',obj.subcontractor_cost),('Subtotal',obj.subtotal),('Discount',-obj.discount_amount),('Tax',obj.tax_amount)]
    totals = [[p(label,muted),p(_money(value),bold)] for label,value in money_rows]
    totals.append([p('ESTIMATED TOTAL',bold),p(_money(obj.total),total)])
    totals_table=Table(totals,colWidths=[W*.25,W*.19],hAlign='RIGHT')
    totals_table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LINEBELOW',(0,0),(-1,-2),.5,LINE),('BACKGROUND',(0,-1),(-1,-1),colors.HexColor('#E9F2FF')),('LINEABOVE',(0,-1),(-1,-1),1.5,BLUE),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]))
    textsections=[p('PAYMENT TERMS',heading),p(obj.payment_terms or 'Not specified'),gap,p('CUSTOMER NOTES',heading),p(obj.notes or 'None')]
    left=Table([[textsections]], colWidths=[W*.55], hAlign='LEFT')
    left.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('TOPPADDING',(0,0),(-1,-1),0)]))
    closing=Table([[left,totals_table]],colWidths=[W*.55,W*.45],hAlign='LEFT')
    closing.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0)]))
    rows.append(closing)
    return rows


def render_estimate_pdf(obj):
    """Returns a one-page A4 PDF for estimates that fit; never drops a line item."""
    W,H=A4
    page_margin=22
    max_height=H-66
    selected=None
    for f in (9.2,8.6,8.0,7.4,6.8,6.3):
        story=_build_story(obj,f)
        required=0
        for element in story:
            _,h=element.wrap(W-2*page_margin, max_height)
            required += h
        if required<=max_height:
            selected=(story,f)
            break
    if selected is None:
        raise ValueError('This estimate is too long for a readable one-page A4 PDF. Use fewer items or a multi-page proposal.')
    buffer=io.BytesIO()
    c=Canvas(buffer,pagesize=A4,pageCompression=1)
    c.setTitle(f'CBR Roofing Estimate EST-{str(obj.id)[:8].upper()}')
    cursor=H-24
    for element in selected[0]:
        _,h=element.wrap(W-2*page_margin,max_height)
        cursor-=h
        element.drawOn(c,page_margin,cursor)
    c.setStrokeColor(LINE)
    c.line(page_margin,30,W-page_margin,30)
    c.setFillColor(MUTED)
    c.setFont('Helvetica',7)
    c.drawString(page_margin,18,'CBR Construction & Restoration  |  Confidential roofing estimate')
    c.drawRightString(W-page_margin,18,'Page 1 of 1')
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer
