"""Branded, multipage A4 contract PDF. Includes every contract item and every term."""
from io import BytesIO
from pathlib import Path
import re
from xml.sax.saxutils import escape
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, Image, PageBreak

NAVY = colors.HexColor('#10264C')
RED = colors.HexColor('#CA1333')
BLUE = colors.HexColor('#176BE7')
MUTED = colors.HexColor('#627894')
PALE = colors.HexColor('#F1F6FD')
BORDER = colors.HexColor('#DCE5F1')

def dollars(x):
    n=float(x or 0)
    return f'${n:,.2f}' if n>=0 else f'-${abs(n):,.2f}'

def paragraphs(text):
    parts = [p.strip() for p in str(text or '').split('\n') if p.strip()]
    return parts or ['Not specified.']

def render_contract_pdf(obj):
    output=BytesIO()
    doc=SimpleDocTemplate(output,pagesize=A4,rightMargin=40,leftMargin=40,topMargin=34,bottomMargin=36,
                          title=f'CBR Roofing Contract CON-{str(obj.id)[:6].upper()}')
    base=getSampleStyleSheet()
    styles={
      'heading':ParagraphStyle('CBRHeading',parent=base['Heading1'],fontName='Helvetica-Bold',fontSize=17,leading=21,textColor=NAVY,spaceAfter=6),
      'section':ParagraphStyle('CBRSection',parent=base['Heading2'],fontName='Helvetica-Bold',fontSize=10,leading=13,textColor=NAVY,spaceBefore=8,spaceAfter=3),
      'body':ParagraphStyle('CBRBody',parent=base['Normal'],fontName='Helvetica',fontSize=8.8,leading=11.7,spaceAfter=3,textColor=NAVY),
      'small':ParagraphStyle('CBRSmall',parent=base['Normal'],fontSize=8,leading=11,textColor=MUTED),
      'cell':ParagraphStyle('CBRCell',parent=base['Normal'],fontSize=7.8,leading=10,textColor=NAVY),
      'white':ParagraphStyle('CBRWhite',parent=base['Normal'],fontName='Helvetica-Bold',fontSize=8,leading=11,textColor=colors.white),
    }
    P=lambda value,kind='body':Paragraph(escape(str(value or '')).replace('\n','<br/>'),styles[kind])

    def formatted_line(value):
        """Render a small, safe subset of Markdown used in contract text.

        User text is HTML-escaped first. Only <b> and <i> tags produced by
        the renderer are then inserted; arbitrary HTML is never accepted.
        """
        line = str(value).strip()
        line = re.sub(r'^#{1,6}\s+', '', line)
        prefix = ''
        if re.match(r'^[-*]\s+', line):
            line = re.sub(r'^[-*]\s+', '', line)
            prefix = '&#8226;  '
        elif re.match(r'^\d+[.)]\s+', line):
            match = re.match(r'^(\d+[.)])\s+', line)
            prefix = escape(match.group(1)) + '  '
            line = line[match.end():]
        parts = re.split(r'(\*\*[^*\n]+\*\*|(?<!\*)\*[^*\n]+\*(?!\*))', line)
        out = []
        for part in parts:
            if part.startswith('**') and part.endswith('**') and len(part)>4:
                out.append('<b>' + escape(part[2:-2]) + '</b>')
            elif part.startswith('*') and part.endswith('*') and len(part)>2:
                out.append('<i>' + escape(part[1:-1]) + '</i>')
            else:
                out.append(escape(part))
        return prefix + ''.join(out)

    def contract_text(value):
        lines = paragraphs(value)
        if lines == ['Not specified.']:
            return [P('Not specified.')]
        return [Paragraph(formatted_line(line),styles['body']) for line in lines]

    story=[]
    logo=Path(settings.BASE_DIR).parent/'frontend'/'public'/'brand'/'cbr-logo.png'
    header_left=[]
    if logo.exists():
        try:
            header_left.append(Image(str(logo),width=80,height=50,kind='proportional'))
        except Exception:
            pass
    header_left.append(P('CBR CONSTRUCTION & RESTORATION','small'))
    hdr=Table([[header_left,[P('ROOFING CONTRACT','heading'),P(f'CON-{str(obj.id)[:6].upper()}  |  {obj.status.title()}','small'),P(f'Contract date: {obj.contract_date}  |  Valid until: {obj.valid_until}','small')]]],colWidths=[265,250])
    hdr.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LINEBELOW',(0,0),(-1,-1),2,RED),('BOTTOMPADDING',(0,0),(-1,-1),12)]))
    story += [hdr,Spacer(1,12)]
    # Reuse one private gallery photograph when available. Do not expose storage URLs.
    property_content=[P(obj.property_address_snapshot)]
    try:
        gallery=getattr(obj.property,'gallery_photos',None)
        latest=gallery.order_by('-created_at').first() if gallery is not None else None
        if latest and latest.image:
            latest.image.open('rb')
            raw=latest.image.read()
            latest.image.close()
            if raw:
                photo=Image(BytesIO(raw),width=115,height=74,kind='proportional')
                property_content.append(Spacer(1,5));property_content.append(photo)
    except Exception:
        pass  # Property image is optional, not a contract-data failure.
    customer=Table([
      [P('CUSTOMER','small'),P('PROJECT PROPERTY','small')],
      [P(obj.customer_name_snapshot),property_content],
      [P(obj.customer_email_snapshot,'small'),P(f'Scheduled: {obj.start_date or "TBD"} to {obj.end_date or "TBD"}','small')]
    ], colWidths=[250,265])
    customer.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('BOX',(0,0),(-1,-1),0.6,BORDER),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    story += [customer,Spacer(1,8),P('1. Scope of Work','section')]
    story.extend(contract_text(obj.scope_of_work))
    story.append(P('2. Materials and Services','section'))
    rows=[[P(x,'white') for x in ('Description','Qty','Unit','Unit price','Total')]]
    for item in obj.items.all():
        rows.append([P(item.description,'cell'),P(item.quantity,'cell'),P(item.unit,'cell'),P(dollars(item.unit_price),'cell'),P(dollars(item.line_total),'cell')])
    if len(rows)==1: rows.append([P('No separate line items recorded','cell'),'','','',''])
    tbl=Table(rows,colWidths=[225,55,57,85,93],repeatRows=1,hAlign='LEFT')
    tbl.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,-1),(-1,-1),0.6,BORDER)]))
    story += [tbl,Spacer(1,8)]
    if obj.estimate_id:
        breakdown=[('Materials',obj.material_total),('Labor',obj.labor_cost),('Equipment / disposal',obj.equipment_cost),('Permit fees',obj.permit_fees),('Subcontractor',obj.subcontractor_cost),('Subtotal',obj.subtotal),('Discount',-obj.discount_amount),('Tax',obj.tax_amount)]
        breakdown_table=Table([[P(label,'small'),P(dollars(value),'small')] for label,value in breakdown],colWidths=[365,150])
        breakdown_table.setStyle(TableStyle([('LINEBELOW',(0,-1),(-1,-1),0.8,BORDER),('VALIGN',(0,0),(-1,-1),'TOP'),('ALIGN',(1,0),(1,-1),'RIGHT'),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]))
        story.append(breakdown_table)
    totals=Table([[P('Total contract value'),P(dollars(obj.amount))],[P(f'Deposit ({obj.deposit_percent}%)'),P(dollars(obj.deposit_amount))]],colWidths=[365,150])
    totals.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('LINEABOVE',(0,0),(-1,0),1,BLUE),('ALIGN',(1,0),(1,-1),'RIGHT'),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8)]))
    story.append(totals)
    for index,(title,value) in enumerate([
      ('3. Payment Schedule and Methods',obj.payment_terms),
      ('4. Warranties',obj.warranty_terms),
      ('5. Terms and Conditions',obj.terms_and_conditions),
    ]):
        story.append(P(title,'section'))
        story.extend(contract_text(value))
        if index==0: story.append(P(f'Payment method: {obj.payment_method}'))
    signed_table=Table([
      [P('CUSTOMER SIGNATURE','small'),P('CONTRACTOR SIGNATURE','small')],
      [P(obj.customer_signer_name or 'Not signed'),P(obj.contractor_signer_name or 'Not signed')],
      [P(f'Date: {obj.customer_signed_at or "—"}','small'),P(f'Date: {obj.contractor_signed_at or "—"}','small')],
    ],colWidths=[250,265])
    signed_table.setStyle(TableStyle([('BOX',(0,0),(-1,-1),0.7,BORDER),('INNERGRID',(0,0),(-1,-1),0.3,BORDER),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9)]))
    execution=[]
    if str(obj.notes or '').strip():
        execution.append(P('6. Additional Notes','section'))
        execution.extend(contract_text(obj.notes))
    execution.append(P('7. Signatures' if str(obj.notes or '').strip() else '6. Signatures','section'))
    execution.extend([signed_table,P('Typed signatures via private link are recorded with timestamps; identity is not independently verified.','small')])
    story.append(KeepTogether(execution))
    def footer(canvas, document):
        canvas.saveState()
        if document.page > 1:
            canvas.setFont('Helvetica-Bold', 8)
            canvas.setFillColor(NAVY)
            canvas.drawString(40, A4[1]-26, 'CBR CONSTRUCTION & RESTORATION — CONTRACT CONTINUATION')
            canvas.drawRightString(A4[0]-40, A4[1]-26, f'CON-{str(obj.id)[:6].upper()}')
            canvas.setStrokeColor(RED)
            canvas.line(40,A4[1]-30,A4[0]-40,A4[1]-30)
        canvas.setStrokeColor(BORDER)
        canvas.line(40,34,A4[0]-40,34)
        canvas.setFont('Helvetica',7.2); canvas.setFillColor(MUTED)
        canvas.drawString(40,23,'CBR Construction & Restoration  |  Private contract document')
        canvas.drawRightString(A4[0]-40,23,f'Page {document.page}')
        canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    output.seek(0)
    return output
