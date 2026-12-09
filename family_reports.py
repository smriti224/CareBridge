"""Resident-scoped read-only family access, and explicit report downloads."""
import io, os, re, calendar, secrets
from datetime import date,timedelta
from pathlib import Path
import app as a
import operations as ops

def migrate(c):
    c.execute('''CREATE TABLE IF NOT EXISTS family_access(username TEXT REFERENCES users(username), resident_id INTEGER REFERENCES residents(id), granted_by TEXT NOT NULL, granted_at TEXT NOT NULL, reason TEXT NOT NULL, PRIMARY KEY(username,resident_id))''')

def seed(c):
    salt=secrets.token_hex(16)
    c.execute('INSERT INTO users(username,name,role,salt,password) VALUES(?,?,?,?,?)',('family','Demo family member','family',salt,a.pw_hash('Demo@123',salt)))
    c.execute('INSERT INTO family_access VALUES(?,?,?,?,?)',('family',1,'System',a.now(),'Fictional demonstration only'))

def scope(c,u):
    return [r['resident_id'] for r in a.rows(c,'SELECT resident_id FROM family_access WHERE username=? ORDER BY resident_id',(u['username'],))]

def action(c,u,b):
    a.require(u['role']=='admin','Administrator required'); username=a.field(b,'username',40).lower(); rid=a.integer(b,'resident_id',1,10**9)
    a.require(a.one(c,"SELECT username FROM users WHERE username=? AND role='family'",(username,)), 'Select a family account')
    a.require(a.one(c,'SELECT id FROM residents WHERE id=?',(rid,)), 'Resident not found')
    reason=a.field(b,'reason',500)
    if b.get('grant') is True:
        a.require(b.get('consent') is True,'Confirm documented authorization to share resident reports')
        c.execute('INSERT INTO family_access VALUES(?,?,?,?,?) ON CONFLICT(username,resident_id) DO UPDATE SET granted_by=excluded.granted_by,granted_at=excluded.granted_at,reason=excluded.reason',(username,rid,u['username'],a.now(),reason))
    else:
        c.execute('DELETE FROM family_access WHERE username=? AND resident_id=?',(username,rid))
    a.audit(c,u['username'],'Family access granted' if b.get('grant') is True else 'Family access revoked',f'{username} · resident {rid} · {reason}')
    return {'message':'Family access updated'}

def family_state(c,u):
    ids=scope(c,u); payload={'today':a.today(),'now':a.now(),'mode':'pilot' if ops.pilot(c) else 'demo','must_change':False,'residents':[],'doses':[],'summaries':[]}
    if not ids: return payload
    placeholders=','.join('?' for _ in ids); a.catchup(c)
    payload['residents']=a.rows(c,f'SELECT id,name,room FROM residents WHERE id IN ({placeholders}) ORDER BY name',ids)
    ds=a.dose_rows(c,f'p.resident_id IN ({placeholders}) AND d.day=?',(*ids,a.today()))
    payload['doses']=[{**{k:d[k] for k in ('resident_id','resident','medicine','strength','units','day','at','status')},'overdue':a.overdue(d)} for d in ds]
    payload['summaries']=[{k:s[k] for k in ('id','name','room','counts','adherence')} for s in a.summaries(c) if s['id'] in ids]
    return payload

def report_data(c,u,q):
    role=u['role']; a.require(role in ('admin','doctor','family'),'Export not allowed')
    resident=q.get('resident',['all'])[0]; start=date.fromisoformat(q.get('from',[(date.fromisoformat(a.today())-timedelta(days=6)).isoformat()])[0]); end=date.fromisoformat(q.get('to',[a.today()])[0]); a.require(start<=end<=date.fromisoformat(a.today()) and (end-start).days<=365,'Choose up to 366 calendar days ending today or earlier')
    if resident=='all': a.require(role!='family','Family reports require an authorized individual resident'); ids=[r['id'] for r in a.rows(c,'SELECT id FROM residents')]
    else:
        rid=int(resident); a.require(role!='family' or rid in scope(c,u),'Resident report not authorized'); a.require(a.one(c,'SELECT id FROM residents WHERE id=?',(rid,)),'Resident not found'); ids=[rid]
    a.catchup(c); rs=[]; ds=[]
    if ids:
        # One resident predicate is used for every table; never export notes, staff, contacts or internal risk scores to family.
        if resident=='all': rs=a.rows(c,'SELECT id,name,room FROM residents ORDER BY name'); ds=a.dose_rows(c,'d.day BETWEEN ? AND ?',(str(start),str(end)))
        else: rs=a.rows(c,'SELECT id,name,room FROM residents WHERE id=?',ids); ds=a.dose_rows(c,'p.resident_id=? AND d.day BETWEEN ? AND ?',(ids[0],str(start),str(end)))
    a.require(len(ds)<=100000,'Too many records; reduce the date range')
    counts={r['id']:{k:0 for k in ('Given','Missed','Refused','Overdue','Pending','Cancelled')} for r in rs}
    detail=[]
    for d in ds:
        status='Overdue' if a.overdue(d) else d['status']; counts[d['resident_id']][status]+=1
        detail.append([d[k] for k in ('resident','room','day','at','medicine','strength','units')]+[status]+([d['staff'],d['recorded'],d['note']] if role!='family' else []))
    summary=[[r['name'],r['room'],*counts[r['id']].values()] for r in rs]
    return {'start':str(start),'end':str(end),'generated':a.now(),'mode':'pilot' if ops.pilot(c) else 'demo','scope':'All residents' if resident=='all' else 'Individual resident','summary':summary,'detail':detail,'detail_headers':['Resident','Room','Date (IST)','Time (IST)','Medicine','Strength','Units','Status']+(['Recorded by','Recorded at','Note'] if role!='family' else []),'summary_headers':['Resident','Room','Given','Missed','Refused','Overdue','Pending','Cancelled']}

def xlsx(data):
    import xlsxwriter
    out=io.BytesIO(); wb=xlsxwriter.Workbook(out,{'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False}); title=wb.add_format({'bold':True,'font_size':18,'font_color':'#096D62'}); meta=wb.add_format({'font_color':'#53696C','text_wrap':True}); header=wb.add_format({'bold':True,'bg_color':'#096D62','font_color':'white','text_wrap':True}); cell=wb.add_format({'valign':'top','text_wrap':True}); alt=wb.add_format({'valign':'top','text_wrap':True,'bg_color':'#EFF7F4'}); num=wb.add_format({'valign':'top','num_format':'0'})
    for name,key in [('Summary','summary'),('Medication records','detail')]:
        ws=wb.add_worksheet(name); h=data[key+'_headers']; ws.merge_range(0,0,0,len(h)-1,'CareBridge | '+name,title); ws.merge_range(1,0,1,len(h)-1,f"{data['scope']} · {data['start']} to {data['end']} · IST · {data['mode'].upper()}",meta); ws.merge_range(2,0,2,len(h)-1,'Overdue = pending documentation, not a confirmed missed dose. Confidential.',meta); ws.set_row(2,30); ws.set_row(4,30); ws.write_row(4,0,h,header)
        for i,line in enumerate(data[key],5):
            for j,v in enumerate(line):
                if isinstance(v,int): ws.write_number(i,j,v,num)
                else: ws.write_string(i,j,str(v or ''),alt if i%2==0 else cell)
        ws.set_column(0,0,24); ws.set_column(1,1,12); ws.set_column(2,len(h)-1,15)
        if key=='detail': ws.set_column(4,4,26); ws.set_column(5,5,16); ws.set_column(8,len(h)-1,30) if len(h)>8 else None
        ws.freeze_panes(5,2); ws.autofilter(4,0,4+len(data[key]),len(h)-1); ws.hide_gridlines(2); ws.set_landscape(); ws.fit_to_pages(1,0)
    wb.close(); return out.getvalue()

def pdf(data):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4,landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from xml.sax.saxutils import escape
    # System-installed font only; no font files redistributed. For Indian scripts use a suitable installed TrueType font and shaping support.
    configured=os.getenv('CAREBRIDGE_PDF_FONT'); paths=[configured] if configured else [r'C:\Windows\Fonts\arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
    font='Helvetica'; coverage=None
    for path in paths:
        if path and Path(path).is_file():
            font='CBReport'; pdfmetrics.registerFont(TTFont(font,path)); coverage=pdfmetrics.getFont(font).face.charToGlyph; break
    def clean(v):
        s=str(v if v is not None else ''); s=''.join(ch if ch in '\n\t' or ord(ch)>=32 else ' ' for ch in s)
        # Do not silently produce missing glyphs. Excel preserves the complete Unicode record.
        if any((ord(ch) not in coverage if coverage is not None else ord(ch)>255) for ch in s if ch not in '\n\t'): raise ValueError('PDF font does not cover the recorded text. Download Excel or configure CAREBRIDGE_PDF_FONT with a suitable Unicode font.')
        if re.search(r'[\u0600-\u08ff\u0900-\u0dff]',s): raise ValueError('PDF complex-script shaping is not enabled. Download Excel to preserve Indian-script text accurately.')
        return escape(s).replace('\n','<br/>')
    out=io.BytesIO(); doc=SimpleDocTemplate(out,pagesize=landscape(A4),rightMargin=32,leftMargin=32,topMargin=35,bottomMargin=38); title=ParagraphStyle('CBTitle',fontName=font,fontSize=21,leading=25,textColor=colors.HexColor('#096d62')); normal=ParagraphStyle('CBNormal',fontName=font,fontSize=9,leading=13,textColor=colors.HexColor('#203a3d')); small=ParagraphStyle('CBCell',fontName=font,fontSize=8,leading=11,splitLongWords=True); white=ParagraphStyle('CBHead',parent=small,textColor=colors.white)
    story=[Paragraph('CareBridge | Medication report',title),Spacer(1,8),Paragraph(clean(f"{data['scope']} | {data['start']} to {data['end']} (IST) | {data['mode'].upper()}"),normal),Paragraph(clean('Overdue = pending documentation, not a confirmed missed dose. Confidential.'),normal),Spacer(1,12)]
    def tab(key,widths):
        vals=[[Paragraph(clean(x),white) for x in data[key+'_headers']]]+[[Paragraph(clean(x),small) for x in row] for row in data[key]]; t=Table(vals,colWidths=widths,repeatRows=1,splitByRow=1,splitInRow=1); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#096d62')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#eff7f4')]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),.5,colors.HexColor('#096d62'))]));return t
    story+=[Paragraph('Resident summary',normal),Spacer(1,5),tab('summary',[170,75,80,80,80,80,80,80]),Spacer(1,16),Paragraph('Medication administration records',normal),Spacer(1,5),tab('detail',[115,52,67,45,125,65,40,65,65,65,70] if len(data['detail_headers'])>8 else [150,70,90,65,155,100,50,85])]
    def footer(canvas,doc):
        canvas.setFont(font,8); canvas.setFillColor(colors.HexColor('#53696c')); canvas.drawString(32,20,'Confidential | Generated '+data['generated']);canvas.drawRightString(landscape(A4)[0]-32,20,'Page '+str(doc.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer);return out.getvalue()

def printable(data):
    """Browser-printable Unicode fallback; same server-side authorization as downloads."""
    from html import escape
    def table(key):
        return '<table><thead><tr>'+''.join('<th>'+escape(x)+'</th>' for x in data[key+'_headers'])+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(x or '') if not isinstance(x,int) else str(x))+'</td>' for x in line)+'</tr>' for line in data[key])+'</tbody></table>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>CareBridge medication report</title><style>body{font:13px/1.45 system-ui,sans-serif;margin:32px;color:#183137}h1{color:#096d62}table{border-collapse:collapse;width:100%;margin:12px 0 24px;table-layout:fixed}th{background:#e1f0e9;text-align:left}th,td{border:1px solid #d6e3e0;padding:6px;overflow-wrap:anywhere;vertical-align:top}td{white-space:pre-wrap}thead{display:table-header-group}tr{break-inside:avoid}@page{size:A4 landscape;margin:12mm}@media print{body{margin:0;font-size:10px}.screen{display:none}}</style></head><body><p class="screen">Use your browser menu → Print → Save as PDF. Review the rendered text before sharing.</p><h1>CareBridge | Medication report</h1><p>'+escape(f"{data['scope']} · {data['start']} to {data['end']} (IST) · {data['mode'].upper()} · Generated {data['generated']}")+'</p><p>Confidential. Overdue means pending documentation, not a confirmed missed dose.</p><h2>Resident summary</h2>'+table('summary')+'<h2>Medication administration records</h2>'+table('detail')+'</body></html>').encode('utf-8')
