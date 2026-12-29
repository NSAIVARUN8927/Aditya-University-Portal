from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
from datetime import datetime, date
from pathlib import Path
import sqlite3, uuid, os, io
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
from reportlab.lib.units import mm
import qrcode

BASE = Path(__file__).resolve().parent
DB = BASE / 'university.db'
UPLOADS = BASE / 'uploads'
UPLOADS.mkdir(exist_ok=True)
ALLOWED = {'pdf'}
app = Flask(__name__)
app.secret_key = os.environ.get('APP_SECRET', 'CHANGE-THIS-DEMO-SECRET-BEFORE-DEPLOYMENT')
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024

CERTS = {
 'Student': ['Bonafide Certificate','Study Certificate','Course Completion Certificate','Conduct Certificate','Transfer Certificate','Character Certificate','Medium of Instruction Certificate','No Objection Certificate','Migration Certificate'],
 'Employee': ['No Objection Certificate','Service Certificate','Experience Certificate','Employment Certificate','Salary Certificate','Relieving Certificate','Conduct Certificate','Service Certificate for Government Job Applications','Service Certificate for PhD Admissions and Applications']
}

CERTIFICATE_BODIES = {
 'Bonafide Certificate': 'This is to certify that <b>{name}</b>, bearing Roll Number <b>{identifier}</b>, is a bonafide student of this university in the Department of <b>{department}</b>, pursuing <b>{course}</b> during the academic year {year}. This certificate is issued on the request of the student for the purpose stated below.',
 'Study Certificate': 'This is to certify that <b>{name}</b> (Roll Number: <b>{identifier}</b>) is/was studying <b>{course}</b> in the Department of <b>{department}</b> during the academic year {year}. This certificate is issued for the purpose stated below.',
 'Course Completion Certificate': 'This is to certify that <b>{name}</b> (Roll Number: <b>{identifier}</b>) has completed the prescribed academic requirements of <b>{course}</b> in the Department of <b>{department}</b>, subject to the university records. This certificate is issued for the purpose stated below.',
 'Conduct Certificate': 'This is to certify that, as per the records available with the university, the conduct of <b>{name}</b> (ID: <b>{identifier}</b>), Department of <b>{department}</b>, during the period of study/service has been recorded as satisfactory. This certificate is issued for the purpose stated below.',
 'Transfer Certificate': 'This is to certify that <b>{name}</b> (Roll Number: <b>{identifier}</b>) was enrolled in <b>{course}</b>, Department of <b>{department}</b>. This transfer certificate is prepared based on the university records and the approved application.',
 'Character Certificate': 'This is to certify that the character particulars of <b>{name}</b> (ID: <b>{identifier}</b>) have been reviewed with reference to the records maintained by the university. This certificate is issued for the purpose stated below.',
 'Medium of Instruction Certificate': 'This is to certify that the medium of instruction for the programme <b>{course}</b> pursued by <b>{name}</b> (ID: <b>{identifier}</b>) in the Department of <b>{department}</b> is as recorded in the approved academic programme records. This certificate is issued for the purpose stated below.',
 'No Objection Certificate': 'This is to certify that the university has no objection to <b>{name}</b> (ID: <b>{identifier}</b>) for the purpose described below, subject to applicable university rules and the conditions recorded by the competent authority.',
 'Migration Certificate': 'This is to certify that <b>{name}</b> (Roll Number: <b>{identifier}</b>) was enrolled in <b>{course}</b>, Department of <b>{department}</b>. This migration certificate is issued based on the university records and approval of the competent authority.',
 'Service Certificate': 'This is to certify that <b>{name}</b> (Employee ID: <b>{identifier}</b>) has served as <b>{designation}</b> in the Department of <b>{department}</b> from the date of joining recorded in the university records. This certificate is issued for the purpose stated below.',
 'Experience Certificate': 'This is to certify that <b>{name}</b> (Employee ID: <b>{identifier}</b>) has worked as <b>{designation}</b> in the Department of <b>{department}</b>. The employment period and particulars are subject to verification against official service records. This certificate is issued for the purpose stated below.',
 'Employment Certificate': 'This is to certify that <b>{name}</b> (Employee ID: <b>{identifier}</b>) is employed by the university as <b>{designation}</b> in the Department of <b>{department}</b>, as per the employment records available on the date of issue.',
 'Salary Certificate': 'This is to certify that <b>{name}</b> (Employee ID: <b>{identifier}</b>) is employed as <b>{designation}</b> in the Department of <b>{department}</b>. Salary particulars, if required, must be inserted and verified by the authorized payroll office before official issue.',
 'Relieving Certificate': 'This is to certify that <b>{name}</b> (Employee ID: <b>{identifier}</b>) has been relieved from the duties of <b>{designation}</b> in the Department of <b>{department}</b>, subject to the effective relieving date confirmed in the official service records.',
 'Service Certificate for Government Job Applications': 'This is to certify that <b>{name}</b> (Employee ID: <b>{identifier}</b>) has served as <b>{designation}</b> in the Department of <b>{department}</b>. This service certificate is prepared for submission with a government job application, subject to verification of the service particulars by the competent authority.',
 'Service Certificate for PhD Admissions and Applications': 'This is to certify that <b>{name}</b> (Employee ID: <b>{identifier}</b>) has served as <b>{designation}</b> in the Department of <b>{department}</b>. This certificate is prepared for PhD admission/application purposes, subject to verification of service particulars by the competent authority.'
}

def generate_certificate_pdf(application, applicant, verification, public_base_url):
    """Create a type-specific DEMO draft PDF. Official issue still requires authorized review/signature."""
    filename = secure_filename(application['application_id'] + '_AUTO_DRAFT.pdf')
    path = UPLOADS / filename
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('CertTitle', parent=styles['Title'], fontName='Helvetica-Bold', fontSize=19, leading=24, textColor=colors.HexColor('#102a43'), alignment=TA_CENTER, spaceAfter=8)
    body_style = ParagraphStyle('CertBody', parent=styles['BodyText'], fontName='Times-Roman', fontSize=12, leading=21, alignment=TA_JUSTIFY, spaceAfter=12)
    small_style = ParagraphStyle('SmallCenter', parent=styles['Normal'], fontSize=8, leading=11, alignment=TA_CENTER, textColor=colors.HexColor('#526477'))
    department = db()
    d = department.execute('SELECT name FROM departments WHERE id=?', (applicant['department_id'],)).fetchone() if applicant['department_id'] else None
    department.close()
    dept_name = d['name'] if d else 'University Administration'
    role = application['applicant_role']
    identifier = applicant['roll_number'] if role == 'Student' else applicant['employee_id']
    course = applicant['course'] or '—'
    year = applicant['year'] or '—'
    designation = applicant['designation'] or 'Employee'
    context = {'name': escape(applicant['name'] or '—'), 'identifier': escape(identifier or '—'), 'department': escape(dept_name), 'course': escape(course), 'year': escape(year), 'designation': escape(designation)}
    body = CERTIFICATE_BODIES.get(application['certificate_type'], 'This is to certify that <b>{name}</b> (ID: <b>{identifier}</b>) is associated with the Department of <b>{department}</b> as recorded by the university.').format(**context)
    purpose = (application['reason'] or '').strip()
    story = [Spacer(1, 8*mm), Paragraph('ADITYA UNIVERSITY', title_style), Paragraph('UNIVERSITY MANAGEMENT SYSTEM · DEMONSTRATION CERTIFICATE', small_style), Spacer(1, 4*mm)]
    rule = Table([['']], colWidths=[170*mm], rowHeights=[1.4*mm]); rule.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#d5a83b'))])); story += [rule, Spacer(1, 12*mm), Paragraph(application['certificate_type'].upper(), title_style), Spacer(1, 8*mm)]
    story += [Paragraph('To Whom It May Concern', ParagraphStyle('Salutation', parent=body_style, alignment=TA_CENTER, fontName='Times-Bold', fontSize=13)), Spacer(1, 5*mm), Paragraph(body, body_style)]
    if purpose:
        story.append(Paragraph('<b>Purpose of issue:</b> ' + purpose.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;'), body_style))
    if application['remarks']:
        story.append(Paragraph('<b>Applicant remarks:</b> ' + application['remarks'].replace('&','&amp;').replace('<','&lt;').replace('>','&gt;'), body_style))
    story += [Spacer(1, 8*mm), Paragraph('This document is an automatically prepared demonstration draft. Personal, academic, employment, financial and service particulars must be verified by the competent university office before official issuance.', small_style), Spacer(1, 8*mm)]
    details = [['Application ID', application['application_id'], 'Issue Date', date.today().isoformat()], ['Verification No.', verification, 'Required Date', application['required_date'] or '—']]
    table = Table(details, colWidths=[32*mm, 55*mm, 28*mm, 55*mm])
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(0,-1),colors.HexColor('#edf2f7')),('BACKGROUND',(2,0),(2,-1),colors.HexColor('#edf2f7')),('TEXTCOLOR',(0,0),(-1,-1),colors.HexColor('#102a43')),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#cbd5e0')),('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('PADDING',(0,0),(-1,-1),7)])); story += [table, Spacer(1, 18*mm)]
    qr = qrcode.QRCode(box_size=3,border=1); qr.add_data(public_base_url.rstrip('/') + url_for('verify', code=verification)); qr.make(fit=True); qr_img = qr.make_image(fill_color='#102a43', back_color='white')
    bio = io.BytesIO(); qr_img.save(bio, format='PNG'); bio.seek(0)
    qr_flow = Image(bio, width=25*mm, height=25*mm)
    sign = Table([[qr_flow, Paragraph('<b>Authorized Signatory</b><br/><br/>Name / Designation: __________________<br/><br/>Signature &amp; Official Seal: __________________', styles['Normal'])]], colWidths=[40*mm, 130*mm])
    sign.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('BOX',(0,0),(-1,-1),.5,colors.HexColor('#cbd5e0')),('PADDING',(0,0),(-1,-1),8)])); story += [sign, Spacer(1, 5*mm), Paragraph('DEMO / NOT OFFICIAL · Valid only after authorized verification, signature and issuance by the university.', ParagraphStyle('WatermarkNote', parent=small_style, textColor=colors.HexColor('#b42318'), fontName='Helvetica-Bold'))]
    def footer(canvas, doc):
        canvas.saveState(); canvas.setStrokeColor(colors.HexColor('#d5a83b')); canvas.setLineWidth(1); canvas.rect(12*mm,12*mm,A4[0]-24*mm,A4[1]-24*mm); canvas.setFont('Helvetica',7); canvas.setFillColor(colors.HexColor('#718096')); canvas.drawCentredString(A4[0]/2,7*mm,'AUTO-GENERATED DEMO TEMPLATE · NOT AN OFFICIAL UNIVERSITY CERTIFICATE'); canvas.restoreState()
    SimpleDocTemplate(str(path), pagesize=A4, rightMargin=22*mm, leftMargin=22*mm, topMargin=22*mm, bottomMargin=20*mm).build(story, onFirstPage=footer, onLaterPages=footer)
    return filename

def db():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row; return con

def init_db():
    c=db(); c.executescript('''
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS departments(id INTEGER PRIMARY KEY,name TEXT UNIQUE,code TEXT,hod_id INTEGER);
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,password TEXT,role TEXT,name TEXT,department_id INTEGER,roll_number TEXT,employee_id TEXT,course TEXT,year TEXT,section TEXT,email TEXT,mobile TEXT,designation TEXT,joined TEXT,active INTEGER DEFAULT 1,FOREIGN KEY(department_id) REFERENCES departments(id));
    CREATE TABLE IF NOT EXISTS subjects(id INTEGER PRIMARY KEY,name TEXT,code TEXT,department_id INTEGER,semester TEXT);
    CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY,student_id INTEGER,subject_id INTEGER,faculty_id INTEGER,day TEXT,status TEXT);
    CREATE TABLE IF NOT EXISTS marks(id INTEGER PRIMARY KEY,student_id INTEGER,subject_id INTEGER,faculty_id INTEGER,exam TEXT,obtained REAL,maximum REAL);
    CREATE TABLE IF NOT EXISTS timetable(id INTEGER PRIMARY KEY,department_id INTEGER,subject_id INTEGER,faculty_id INTEGER,section TEXT,day TEXT,start TEXT,end TEXT,room TEXT);
    CREATE TABLE IF NOT EXISTS fees(id INTEGER PRIMARY KEY,student_id INTEGER,total REAL,paid REAL,payment_date TEXT,method TEXT,transaction_id TEXT);
    CREATE TABLE IF NOT EXISTS leaves(id INTEGER PRIMARY KEY,employee_id INTEGER,kind TEXT,start_date TEXT,end_date TEXT,reason TEXT,status TEXT DEFAULT 'Pending HOD Approval',remarks TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY,application_id TEXT UNIQUE,applicant_id INTEGER,applicant_role TEXT,department_id INTEGER,certificate_type TEXT,reason TEXT,required_date TEXT,remarks TEXT,created TEXT,status TEXT,hod_remarks TEXT,hod_by INTEGER,hod_at TEXT,office_remarks TEXT,expected_date TEXT,issue_date TEXT,verification TEXT,file_name TEXT,downloaded_at TEXT);
    CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,recipient_id INTEGER,title TEXT,message TEXT,created TEXT,is_read INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,user_id INTEGER,action TEXT,application_id TEXT,old_status TEXT,new_status TEXT,created TEXT);
    ''')
    if c.execute('SELECT COUNT(*) n FROM users').fetchone()['n']==0:
        c.execute("INSERT INTO departments(name,code) VALUES('Computer Science and Engineering','CSE'),('Electronics and Communication Engineering','ECE'),('Information Technology','IT')")
        depts=c.execute('SELECT * FROM departments').fetchall()
        samples=[('admin','admin123','Admin','System Administrator',None),('student01','student123','Student','Aarav Kumar',depts[0]['id']),('student02','student123','Student','Meera Rao',depts[1]['id']),('prof01','prof123','Professor','Dr. Priya Sharma',depts[0]['id']),('prof02','prof123','Professor','Mr. Rahul Das',depts[1]['id']),('hodcse','hod123','HOD','Dr. S. Reddy',depts[0]['id']),('hodece','hod123','HOD','Dr. K. Rao',depts[1]['id']),('hodit','hod123','HOD','Dr. M. Kumar',depts[2]['id']),('office01','office123','Office','Certificate Office',None)]
        for username,pw,role,name,did in samples:
            c.execute('INSERT INTO users(username,password,role,name,department_id,roll_number,employee_id,course,year,section,email,mobile,designation,joined) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(username,generate_password_hash(pw),role,name,did,username.upper() if role=='Student' else None,username.upper() if role!='Student' else None,'B.Tech CSE' if role=='Student' else None,'2' if role=='Student' else None,'A' if role=='Student' else None,username+'@demo.adityauniversity.edu','9000000000','Assistant Professor' if role=='Professor' else role,'2022-07-01' if role!='Student' else None))
        for d in depts:
            hod=c.execute("SELECT id FROM users WHERE role='HOD' AND department_id=?",(d['id'],)).fetchone()
            if hod: c.execute('UPDATE departments SET hod_id=? WHERE id=?',(hod['id'],d['id']))
        for d in depts:
            for i,(nm,code) in enumerate([('Programming in Python','CS201'),('Database Management Systems','CS202')]):
                c.execute('INSERT INTO subjects(name,code,department_id,semester) VALUES(?,?,?,?)',(nm,code+str(d['id']),d['id'],'III'))
        students=c.execute("SELECT * FROM users WHERE role='Student'").fetchall(); subjects=c.execute('SELECT * FROM subjects').fetchall(); profs=c.execute("SELECT * FROM users WHERE role='Professor'").fetchall()
        for s in students:
            for sub in [x for x in subjects if x['department_id']==s['department_id']]:
                for day,status in [('2026-12-01','Present'),('2026-12-02','Present'),('2026-12-03','Absent')]: c.execute('INSERT INTO attendance(student_id,subject_id,faculty_id,day,status) VALUES(?,?,?,?,?)',(s['id'],sub['id'],profs[0]['id'],day,status))
                c.execute('INSERT INTO marks(student_id,subject_id,faculty_id,exam,obtained,maximum) VALUES(?,?,?,?,?,?)',(s['id'],sub['id'],profs[0]['id'],'Internal',24,30))
            c.execute('INSERT INTO fees(student_id,total,paid,payment_date,method,transaction_id) VALUES(?,?,?,?,?,?)',(s['id'],95000,60000,'2026-08-01','Demo','DEMO-TXN-'+str(s['id'])))
    c.commit(); c.close()

init_db()

def current():
    if 'uid' not in session: return None
    c=db(); u=c.execute('SELECT * FROM users WHERE id=? AND active=1',(session['uid'],)).fetchone(); c.close(); return u

def login_required(fn):
    @wraps(fn)
    def inner(*a,**kw):
        if not current(): return redirect(url_for('login'))
        return fn(*a,**kw)
    return inner

def roles(*allowed):
    def deco(fn):
        @wraps(fn)
        def inner(*a,**kw):
            u=current()
            if not u: return redirect(url_for('login'))
            if u['role'] not in allowed: abort(403)
            return fn(*a,**kw)
        return inner
    return deco

def notify(uid,title,message):
    c=db(); c.execute('INSERT INTO notifications(recipient_id,title,message,created) VALUES(?,?,?,?)',(uid,title,message,datetime.now().isoformat(timespec='seconds'))); c.commit(); c.close()

def audit(uid,action,app_id,old,new):
    c=db(); c.execute('INSERT INTO audit(user_id,action,application_id,old_status,new_status,created) VALUES(?,?,?,?,?,?)',(uid,action,app_id,old,new,datetime.now().isoformat(timespec='seconds'))); c.commit(); c.close()

@app.context_processor
def inject(): return {'me':current(),'now':datetime.now()}

@app.route('/')
def index(): return redirect(url_for('dashboard') if current() else url_for('login'))

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        username=request.form.get('username','').strip(); password=request.form.get('password',''); selected=request.form.get('role')
        c=db(); u=c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone(); c.close()
        if u and u['active'] and u['role']==selected and check_password_hash(u['password'],password):
            session.clear(); session['uid']=u['id']; return redirect(url_for('dashboard'))
        flash('Invalid credentials or incorrect portal selected.','error')
    return render_template('login.html')

@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    u=current(); c=db(); data={}
    if u['role']=='Student':
        data['apps']=c.execute('SELECT * FROM applications WHERE applicant_id=? ORDER BY id DESC',(u['id'],)).fetchall()
        data['attendance']=c.execute('SELECT COUNT(*) total,SUM(CASE WHEN status="Present" THEN 1 ELSE 0 END) present FROM attendance WHERE student_id=?',(u['id'],)).fetchone()
        data['marks']=c.execute('SELECT m.*,s.name subject FROM marks m JOIN subjects s ON s.id=m.subject_id WHERE student_id=?',(u['id'],)).fetchall()
        data['fee']=c.execute('SELECT * FROM fees WHERE student_id=?',(u['id'],)).fetchone()
    elif u['role']=='Professor':
        data['subjects']=c.execute('SELECT * FROM subjects WHERE department_id=?',(u['department_id'],)).fetchall(); data['leaves']=c.execute('SELECT * FROM leaves WHERE employee_id=? ORDER BY id DESC',(u['id'],)).fetchall(); data['apps']=c.execute('SELECT * FROM applications WHERE applicant_id=? ORDER BY id DESC',(u['id'],)).fetchall()
    elif u['role']=='HOD':
        data['apps']=c.execute("SELECT a.*,u.name applicant FROM applications a JOIN users u ON u.id=a.applicant_id WHERE a.department_id=? ORDER BY a.id DESC",(u['department_id'],)).fetchall(); data['leaves']=c.execute("SELECT l.*,u.name applicant FROM leaves l JOIN users u ON u.id=l.employee_id WHERE u.department_id=? ORDER BY l.id DESC",(u['department_id'],)).fetchall(); data['students']=c.execute("SELECT COUNT(*) n FROM users WHERE role='Student' AND department_id=?",(u['department_id'],)).fetchone()['n']
    elif u['role']=='Office': data['apps']=c.execute("SELECT a.*,u.name applicant FROM applications a JOIN users u ON u.id=a.applicant_id WHERE a.status IN ('HOD Approved','Under Certificate Office Processing','Ready for Download','Downloaded') ORDER BY a.id DESC").fetchall()
    elif u['role']=='Admin': data['users']=c.execute('SELECT * FROM users ORDER BY role,name').fetchall(); data['apps']=c.execute('SELECT * FROM applications ORDER BY id DESC').fetchall()
    data['notifications']=c.execute('SELECT * FROM notifications WHERE recipient_id=? ORDER BY id DESC LIMIT 8',(u['id'],)).fetchall(); c.close()
    return render_template('dashboard.html',data=data,certs=CERTS)

@app.route('/apply',methods=['GET','POST'])
@roles('Student','Professor')
def apply():
    u=current(); role='Student' if u['role']=='Student' else 'Employee'
    if request.method=='POST':
        typ=request.form['certificate_type']; reason=request.form['reason'].strip(); required=request.form['required_date']; remarks=request.form.get('remarks','').strip()
        if typ not in CERTS[role] or not reason or not required: flash('Complete all required fields.','error'); return redirect(url_for('apply'))
        appid='AU-'+datetime.now().strftime('%Y%m%d')+'-'+uuid.uuid4().hex[:6].upper()
        c=db(); c.execute('INSERT INTO applications(application_id,applicant_id,applicant_role,department_id,certificate_type,reason,required_date,remarks,created,status) VALUES(?,?,?,?,?,?,?,?,?,?)',(appid,u['id'],role,u['department_id'],typ,reason,required,remarks,datetime.now().isoformat(timespec='seconds'),'Pending HOD Approval')); hod=c.execute("SELECT hod_id FROM departments WHERE id=?",(u['department_id'],)).fetchone(); c.commit(); c.close()
        if hod and hod['hod_id']: notify(hod['hod_id'],'New certificate application',f'{appid} requires your review.')
        notify(u['id'],'Application submitted',f'Your application {appid} was submitted for HOD approval.')
        flash('Application submitted. ID: '+appid,'success'); return redirect(url_for('dashboard'))
    return render_template('apply.html',types=CERTS[role])

@app.route('/application/<int:aid>/decision',methods=['POST'])
@roles('HOD')
def hod_decision(aid):
    u=current(); decision=request.form.get('decision'); remarks=request.form.get('remarks','').strip(); c=db(); a=c.execute('SELECT * FROM applications WHERE id=? AND department_id=?',(aid,u['department_id'])).fetchone()
    if not a or a['status']!='Pending HOD Approval': c.close(); abort(404)
    if decision=='reject' and not remarks: c.close(); flash('Rejection remarks are required.','error'); return redirect(url_for('dashboard'))
    status='HOD Approved' if decision=='approve' else 'HOD Rejected'; stamp=datetime.now().isoformat(timespec='seconds')
    c.execute('UPDATE applications SET status=?,hod_remarks=?,hod_by=?,hod_at=? WHERE id=?',(status,remarks,u['id'],stamp,aid)); c.commit(); c.close(); audit(u['id'],'HOD decision',a['application_id'],a['status'],status); notify(a['applicant_id'],'Certificate application '+status,f'{a["application_id"]}: {remarks or "Approved and forwarded to Certificate Office."}')
    if decision=='approve':
        c=db(); office=c.execute("SELECT id FROM users WHERE role='Office' AND active=1").fetchall(); c.close()
        for x in office: notify(x['id'],'New HOD-approved application',a['application_id']+' is ready for processing.')
    flash('Application '+status+'.','success'); return redirect(url_for('dashboard'))

@app.route('/application/<int:aid>/process',methods=['POST'])
@roles('Office')
def office_process(aid):
    c=db(); a=c.execute('SELECT * FROM applications WHERE id=? AND status IN ("HOD Approved","Under Certificate Office Processing")',(aid,)).fetchone()
    if not a: c.close(); abort(404)
    issue=request.form.get('issue_date',''); expected=request.form.get('expected_date',''); remarks=request.form.get('office_remarks','').strip(); action=request.form.get('action')
    applicant=c.execute('SELECT * FROM users WHERE id=?',(a['applicant_id'],)).fetchone()
    if not applicant: c.close(); abort(404)
    verification=a['verification'] or ('AU-VER-'+uuid.uuid4().hex[:10].upper())
    # A generated PDF is the normal workflow. Upload is retained only as an optional exception.
    file=request.files.get('certificate'); filename=a['file_name']
    if file and file.filename:
        if '.' not in file.filename or file.filename.rsplit('.',1)[1].lower() not in ALLOWED:
            c.close(); flash('Only PDF files are allowed.','error'); return redirect(url_for('dashboard'))
        filename=secure_filename(a['application_id']+'_MANUAL_'+file.filename); file.save(UPLOADS/filename)
    if action in ('preview','regenerate'):
        filename=generate_certificate_pdf(a,applicant,verification,request.url_root)
        status='Under Certificate Office Processing'
        c.execute('UPDATE applications SET status=?,file_name=?,verification=?,office_remarks=?,expected_date=? WHERE id=?',(status,filename,verification,remarks,expected,aid))
        c.commit(); c.close(); audit(current()['id'],'Generate certificate draft',a['application_id'],a['status'],status)
        flash('Certificate draft generated. Preview it and verify every detail before issuing.','success')
        return redirect(url_for('preview_certificate',aid=aid))
    if action=='ready':
        if not filename or not (UPLOADS/filename).is_file():
            filename=generate_certificate_pdf(a,applicant,verification,request.url_root)
        status='Ready for Download'
    else:
        status='Under Certificate Office Processing'
    c.execute('UPDATE applications SET status=?,file_name=?,office_remarks=?,expected_date=?,issue_date=?,verification=? WHERE id=?',(status,filename,remarks,expected,issue or (date.today().isoformat() if action=='ready' else None),verification,aid)); c.commit(); c.close()
    audit(current()['id'],'Certificate office update',a['application_id'],a['status'],status)
    notify(a['applicant_id'],'Certificate update',f'{a["application_id"]}: {status}.')
    flash('Certificate issued and made available for download.' if status=='Ready for Download' else 'Application processing updated.','success')
    return redirect(url_for('dashboard'))

@app.route('/certificate/<int:aid>/preview')
@roles('Office','Admin')
def preview_certificate(aid):
    c=db(); a=c.execute('SELECT * FROM applications WHERE id=?',(aid,)).fetchone(); c.close()
    if not a or not a['file_name'] or not (UPLOADS/a['file_name']).is_file(): abort(404)
    if a['status'] not in ('HOD Approved','Under Certificate Office Processing'): abort(403)
    return send_from_directory(UPLOADS,a['file_name'],as_attachment=False,mimetype='application/pdf')

@app.route('/certificate/<int:aid>/download')
@login_required
def download(aid):
    u=current(); c=db(); a=c.execute('SELECT * FROM applications WHERE id=?',(aid,)).fetchone()
    if not a or a['status'] not in ('Ready for Download','Downloaded') or not a['file_name']: c.close(); abort(404)
    if u['role'] not in ('Office','Admin') and a['applicant_id']!=u['id']: c.close(); abort(403)
    c.execute('UPDATE applications SET status="Downloaded",downloaded_at=? WHERE id=?',(datetime.now().isoformat(timespec='seconds'),aid)); c.commit(); c.close(); audit(u['id'],'Certificate downloaded',a['application_id'],a['status'],'Downloaded')
    return send_from_directory(UPLOADS,a['file_name'],as_attachment=True)

@app.route('/verify')
@app.route('/verify/<code>')
def verify(code=None):
    result=None
    if code:
        c=db(); result=c.execute('SELECT a.certificate_type,a.issue_date,a.verification,u.name applicant FROM applications a JOIN users u ON u.id=a.applicant_id WHERE a.verification=? AND a.status IN ("Ready for Download","Downloaded")',(code,)).fetchone(); c.close()
    return render_template('verify.html',result=result,code=code)

@app.route('/leave',methods=['POST'])
@roles('Professor')
def leave_apply():
    u=current(); c=db(); c.execute('INSERT INTO leaves(employee_id,kind,start_date,end_date,reason,created) VALUES(?,?,?,?,?,?)',(u['id'],request.form['kind'],request.form['start_date'],request.form['end_date'],request.form['reason'],datetime.now().isoformat(timespec='seconds'))); h=c.execute('SELECT hod_id FROM departments WHERE id=?',(u['department_id'],)).fetchone(); c.commit(); c.close()
    if h and h['hod_id']: notify(h['hod_id'],'New leave application',u['name']+' submitted a leave request.')
    flash('Leave request submitted.','success'); return redirect(url_for('dashboard'))

@app.route('/leave/<int:lid>/decision',methods=['POST'])
@roles('HOD')
def leave_decision(lid):
    u=current(); c=db(); row=c.execute('SELECT l.*,e.department_id FROM leaves l JOIN users e ON e.id=l.employee_id WHERE l.id=?',(lid,)).fetchone()
    if not row or row['department_id']!=u['department_id']: c.close(); abort(404)
    status='Approved' if request.form.get('decision')=='approve' else 'Rejected'; remarks=request.form.get('remarks','').strip(); c.execute('UPDATE leaves SET status=?,remarks=? WHERE id=?',(status,remarks,lid)); c.commit(); c.close(); notify(row['employee_id'],'Leave '+status,remarks or 'Your leave request was '+status.lower()+'.'); flash('Leave '+status+'.','success'); return redirect(url_for('dashboard'))

@app.route('/notifications/read/<int:nid>',methods=['POST'])
@login_required
def read_notification(nid):
    c=db(); c.execute('UPDATE notifications SET is_read=1 WHERE id=? AND recipient_id=?',(nid,current()['id'])); c.commit(); c.close(); return redirect(url_for('dashboard'))

@app.route('/admin/user',methods=['POST'])
@roles('Admin')
def create_user():
    role=request.form['role']; username=request.form['username'].strip(); password=request.form['password']; name=request.form['name'].strip(); did=request.form.get('department_id') or None
    if role not in ('Student','Professor','HOD','Office') or len(password)<8: flash('Choose a valid role and password of at least 8 characters.','error'); return redirect(url_for('dashboard'))
    c=db()
    try: c.execute('INSERT INTO users(username,password,role,name,department_id,roll_number,employee_id,email) VALUES(?,?,?,?,?,?,?,?)',(username,generate_password_hash(password),role,name,did,username if role=='Student' else None,username if role!='Student' else None,request.form.get('email',''))); c.commit(); flash('Account created.','success')
    except sqlite3.IntegrityError: flash('Username already exists.','error')
    c.close(); return redirect(url_for('dashboard'))


# ---------------- Student academic self-service modules ----------------
def student_page_data(module):
    u=current(); c=db(); data={'module':module}
    dept=c.execute('SELECT name FROM departments WHERE id=?',(u['department_id'],)).fetchone() if u['department_id'] else None
    data['department']=dept['name'] if dept else '—'
    if module=='attendance':
        data['rows']=c.execute("""SELECT s.code,s.name,COUNT(a.id) total,
          SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) attended
          FROM subjects s LEFT JOIN attendance a ON a.subject_id=s.id AND a.student_id=?
          WHERE s.department_id=? GROUP BY s.id ORDER BY s.code""",(u['id'],u['department_id'])).fetchall()
        data['total']=sum(r['total'] or 0 for r in data['rows']); data['present']=sum(r['attended'] or 0 for r in data['rows'])
    elif module=='marks':
        data['rows']=c.execute("""SELECT s.code,s.name,m.exam,m.obtained,m.maximum,
          ROUND(100.0*m.obtained/NULLIF(m.maximum,0),1) percentage
          FROM marks m JOIN subjects s ON s.id=m.subject_id WHERE m.student_id=? ORDER BY s.code,m.exam""",(u['id'],)).fetchall()
    elif module=='timetable':
        data['rows']=c.execute("""SELECT t.*,s.name subject,s.code,f.name faculty FROM timetable t
          JOIN subjects s ON s.id=t.subject_id LEFT JOIN users f ON f.id=t.faculty_id
          WHERE t.department_id=? AND (t.section IS NULL OR t.section='' OR t.section=?)
          ORDER BY CASE t.day WHEN 'Monday' THEN 1 WHEN 'Tuesday' THEN 2 WHEN 'Wednesday' THEN 3 WHEN 'Thursday' THEN 4 WHEN 'Friday' THEN 5 WHEN 'Saturday' THEN 6 ELSE 7 END,t.start""",(u['department_id'],u['section'] or '')).fetchall()
    elif module=='fees': data['rows']=c.execute('SELECT * FROM fees WHERE student_id=? ORDER BY id DESC',(u['id'],)).fetchall()
    elif module=='receipts': data['rows']=c.execute('SELECT * FROM fees WHERE student_id=? AND paid>0 ORDER BY payment_date DESC,id DESC',(u['id'],)).fetchall()
    elif module=='certificates': data['rows']=c.execute('SELECT * FROM applications WHERE applicant_id=? ORDER BY id DESC',(u['id'],)).fetchall()
    elif module=='profile': data['profile']=u
    c.close(); return data

@app.route('/student/<module>',methods=['GET','POST'])
@roles('Student')
def student_module(module):
    allowed={'attendance','marks','profile','timetable','fees','receipts','certificates'}
    if module not in allowed: abort(404)
    if module=='profile' and request.method=='POST':
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip(); mobile=request.form.get('mobile','').strip()
        if not name or not email: flash('Name and email are required.','error')
        else:
            c=db(); c.execute('UPDATE users SET name=?,email=?,mobile=? WHERE id=?',(name,email,mobile,current()['id'])); c.commit(); c.close(); flash('Profile updated successfully.','success')
        return redirect(url_for('student_module',module='profile'))
    return render_template('student_module.html',data=student_page_data(module),certs=CERTS)

@app.errorhandler(403)
def forbidden(e): return render_template('error.html',code=403,message='You do not have permission to access this page.'),403
@app.errorhandler(404)
def missing(e): return render_template('error.html',code=404,message='The requested record or page was not found.'),404

if __name__=='__main__': app.run(host='127.0.0.1',port=5000,debug=True)
