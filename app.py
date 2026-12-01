import streamlit as st
import json, os, hashlib, hmac, secrets
from datetime import date, timedelta, datetime
from pathlib import Path

ROOT=Path(__file__).parent
TEMPLATES=json.loads((ROOT/'tasks.json').read_text())
st.set_page_config(page_title='Toppel Career Fair | Planner',page_icon='✳',layout='wide',initial_sidebar_state='collapsed')
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
:root { --ink:#292d28; --muted:#777b70; --line:#e8e8e1; --sage:#e8eee4; --green:#315d47; --orange:#e87532; --cream:#faf9f5; }
html, body, [class*="css"], [data-testid="stAppViewContainer"] {font-family:'DM Sans',sans-serif;}
.stApp, [data-testid="stAppViewContainer"] {background:#faf9f5;color:#292d28;}
.block-container {max-width:1190px;padding-top:2rem;padding-bottom:5rem;}
h1,h2,h3 {font-family:'Manrope',sans-serif!important;color:#292d28!important;letter-spacing:-.045em!important;}
h1 {font-size:2.3rem!important;font-weight:800!important;}
h2 {font-size:1.55rem!important;font-weight:750!important;}
h3 {font-size:1.18rem!important;font-weight:750!important;}
p, label, [data-testid="stCaptionContainer"] {color:#4c514a;}
[data-testid="stSidebar"] {background:#f0f1e9!important;border-right:1px solid #e0e4d8;}
[data-testid="stSidebar"] * {font-family:'DM Sans',sans-serif;}
[data-testid="stMetric"] {background:#fff;border:1px solid #e8e8e1;border-radius:17px;padding:18px 20px;box-shadow:0 2px 12px rgba(40,50,35,.025);}
[data-testid="stMetricLabel"] {color:#7b8076;font-size:.84rem;}
[data-testid="stMetricValue"] {color:#c45b24;font-family:'Manrope',sans-serif;font-weight:800;letter-spacing:-.04em;}
[data-testid="stProgress"] > div {background:#e6e9df;border-radius:20px;height:9px;}
[data-testid="stProgress"] > div > div {background:#e87532;border-radius:20px;}
.stButton button {border-radius:11px!important;border-color:#e0e2d9!important;font-weight:650!important;}
.stButton button[kind="primary"],button[kind="primary"] {background:#d96a2d!important;border-color:#d96a2d!important;color:white!important;}
.stButton button[kind="primary"]:hover {background:#b95321!important;}
[data-testid="stCheckbox"] {padding:6px 0;}
[data-testid="stCheckbox"] label {font-size:.94rem;}
[data-testid="stCheckbox"] input:checked + div {background:#315d47!important;}
[data-baseweb="select"] > div, [data-testid="stDateInput"] input, [data-testid="stTextInput"] input {border-radius:11px!important;background:white!important;}
[data-testid="stVerticalBlockBorderWrapper"] > div {border-radius:18px!important;border-color:#e8e8e1!important;background:white;}
hr {border-color:#e8e8e1!important;}
.brand-eyebrow {text-transform:uppercase;letter-spacing:.23em;font-size:.68rem;font-weight:800;color:#c45b24;margin-bottom:.4rem;}
.brand-title {font-family:'Manrope',sans-serif;font-size:2.5rem;letter-spacing:-.07em;font-weight:800;line-height:1.2;color:#283c2f;margin:0 0 .25rem;}
.brand-sub {font-size:.92rem;color:#777b70;margin-bottom:1.4rem;}
.pill {display:inline-block;padding:6px 12px;border:1px solid #dfe5da;border-radius:99px;background:#f0f3ed;color:#41614c;font-size:.75rem;font-weight:700;letter-spacing:.025em;}
.section-kicker {font-size:.74rem;letter-spacing:.16em;text-transform:uppercase;font-weight:800;color:#c45b24;margin-top:1.2rem;}
.section-head {font-family:'Manrope',sans-serif;font-size:1.2rem;font-weight:800;letter-spacing:-.04em;color:#2f3e32;}
.task-note {font-size:.82rem;color:#777b70;}
/* Warm orange highlights keep the calm Notion × Rhode aesthetic. */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] a:hover {color:#d96a2d!important;}
[data-testid="stTabs"] button[aria-selected="true"] {color:#c45b24!important;border-bottom-color:#e87532!important;}
[data-testid="stCheckbox"] input:checked + div {background:#e87532!important;}
[data-testid="stAlert"] {border-radius:14px!important;}
.brand-title::after {content:"";display:block;width:54px;height:4px;background:#e87532;border-radius:9px;margin-top:12px;}
</style>""", unsafe_allow_html=True)


# Hosted free tier: shared Supabase PostgreSQL via its IPv4-compatible pooler.
# The app never uses local SQLite in production.
import psycopg
from psycopg.rows import dict_row
DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
if not DATABASE_URL:
 try: DATABASE_URL = st.secrets.get('DATABASE_URL', '')
 except Exception: pass
if not DATABASE_URL:
 st.error('Database not configured. Add DATABASE_URL from your Supabase connection pooler to Streamlit secrets.')
 st.stop()

class Database:
 def __init__(self):
  self.conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=15, prepare_threshold=None)
 def __enter__(self):return self
 def __exit__(self,typ,value,tb):
  try:
   if typ is None:self.conn.commit()
   else:self.conn.rollback()
  finally:self.conn.close()
 def execute(self,sql,params=()):
  sql=sql.replace('?', '%s')
  if sql.lstrip().upper().startswith('INSERT INTO EVENTS('):sql=sql.rstrip().rstrip(';')+' RETURNING id'
  cur=self.conn.execute(sql,params)
  if 'RETURNING id' in sql:self.lastrowid=cur.fetchone()['id']
  return cur
 def executescript(self,sql):
  for statement in sql.split(';'):
   if statement.strip():self.conn.execute(statement)

def connect():return Database()

def pw_hash(p,salt=None):
 salt=salt or secrets.token_hex(16)
 return salt+':'+hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),250000).hex()

def verify(p,stored):
 try:return hmac.compare_digest(pw_hash(p,stored.split(':')[0]),stored)
 except:return False

def init():
 with connect() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id BIGSERIAL PRIMARY KEY,username TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL,email TEXT DEFAULT '');
  CREATE TABLE IF NOT EXISTS events(id BIGSERIAL PRIMARY KEY,name TEXT NOT NULL,event_date TEXT NOT NULL,semester TEXT NOT NULL,created_by BIGINT);
  CREATE TABLE IF NOT EXISTS tasks(id BIGSERIAL PRIMARY KEY,event_id BIGINT NOT NULL REFERENCES events(id),phase TEXT NOT NULL,title TEXT NOT NULL,start_date TEXT NOT NULL,end_date TEXT NOT NULL,done INTEGER DEFAULT 0,completed_at TEXT,notes TEXT DEFAULT '',assigned_to BIGINT REFERENCES users(id),status TEXT NOT NULL DEFAULT 'Not Started');
  CREATE TABLE IF NOT EXISTS sent_notifications(task_id BIGINT NOT NULL,recipient TEXT NOT NULL,reminder_date TEXT NOT NULL,PRIMARY KEY(task_id,recipient,reminder_date));
  CREATE TABLE IF NOT EXISTS activity(id BIGSERIAL PRIMARY KEY,task_id BIGINT NOT NULL,event_id BIGINT NOT NULL,actor_id BIGINT,action TEXT NOT NULL,detail TEXT DEFAULT '',created_at TEXT NOT NULL);''' )
  return c.execute('SELECT COUNT(*) AS n FROM users').fetchone()['n']==0

first=init()
SETUP_CODE=os.environ.get('SETUP_CODE','').strip()
if not SETUP_CODE:
 try: SETUP_CODE=st.secrets.get('SETUP_CODE','').strip()
 except Exception: pass
st.markdown("""<div class="brand-eyebrow">✳  TOPPEL CAREER FAIR  /  UNIVERSITY OF MIAMI</div><div class="brand-title">Toppel Career Fair.</div><div class="brand-sub">A thoughtful space to plan, track, and bring every fair to life. <span class="pill">THE U · EVENT STUDIO</span></div>""", unsafe_allow_html=True)
if first:
 st.info('First-time setup: create the administrator account. This is the only way to initialize the app.')
 with st.form('setup'):
  u=st.text_input('Admin username');p=st.text_input('Admin password (at least 12 characters)',type='password');e=st.text_input('Admin email (optional)');setup_code=st.text_input('Private setup code',type='password')
  if st.form_submit_button('Create admin account'):
   if not SETUP_CODE or not hmac.compare_digest(setup_code,SETUP_CODE):st.error('Incorrect setup code. Set SETUP_CODE in your hosting environment before first use.')
   elif not u.strip() or len(p)<12:st.error('Enter a username and a password with at least 12 characters.')
   else:
    with connect() as c:c.execute('INSERT INTO users(username,password,role,email) VALUES(?,?,?,?)',(u.strip(),pw_hash(p),'admin',e.strip()))
    st.success('Account created. Sign in below.');st.rerun()
 st.stop()

if 'user_id' not in st.session_state:
 with st.form('login'):
  username=st.text_input('Username');password=st.text_input('Password',type='password')
  if st.form_submit_button('Sign in'):
   with connect() as c:user=c.execute('SELECT * FROM users WHERE username=?',(username.strip(),)).fetchone()
   if user and verify(password,user['password']):
    st.session_state.user_id=user['id'];st.rerun()
   else:st.error('Incorrect username or password.')
 st.stop()
with connect() as c:user=c.execute('SELECT * FROM users WHERE id=?',(st.session_state.user_id,)).fetchone()
if not user:
 st.session_state.clear();st.rerun()
role=user['role'];can_edit=role in ('admin','manager')

def audit(c,task_id,event_id,action,detail=''):
 c.execute('INSERT INTO activity(task_id,event_id,actor_id,action,detail,created_at) VALUES(?,?,?,?,?,?)',(task_id,event_id,user['id'],action,detail,datetime.now().isoformat(timespec='seconds')))

def task_state(t):
 return 'Completed' if t['done'] else (t['status'] or 'Not Started')

with st.sidebar:
 st.markdown('### ✳ The Fair Edit')
 st.caption(f"{user['username']} · {role.title()}")
 if st.button('Sign out'):
  st.session_state.clear();st.rerun()
 page=st.radio('Navigation',['Dashboard','Create event','Manage users'] if role=='admin' else ['Dashboard'])

if page=='Manage users':
 st.subheader('Team access')
 with connect() as c:users=c.execute('SELECT id,username,role,email FROM users ORDER BY id').fetchall()
 st.dataframe([dict(x) for x in users],hide_index=True,use_container_width=True)
 with st.form('new_user'):
  un=st.text_input('Username');pw=st.text_input('Temporary password (12+ characters)',type='password');ur=st.selectbox('Role',['manager','viewer','admin']);em=st.text_input('Email (optional)')
  if st.form_submit_button('Add user'):
   if not un.strip() or len(pw)<12:st.error('Username and a 12+ character password required.')
   else:
    try:
     with connect() as c:c.execute('INSERT INTO users(username,password,role,email) VALUES(?,?,?,?)',(un.strip(),pw_hash(pw),ur,em.strip()))
     st.success('User created. Share their credentials privately.');st.rerun()
    except psycopg.errors.UniqueViolation:st.error('Username already exists.')
 st.subheader('Reset password or change access')
 choices={f"{x['username']} ({x['role']})":x for x in users}
 choice=st.selectbox('Choose account',list(choices));target=choices[choice]
 with st.form('update_user'):
  new_role=st.selectbox('Role',['admin','manager','viewer'],index=['admin','manager','viewer'].index(target['role']))
  new_email=st.text_input('Email',value=target['email'] or '')
  new_password=st.text_input('New password (leave blank to keep existing)',type='password')
  if st.form_submit_button('Save account'):
   if target['id']==user['id'] and new_role!='admin':st.error('You cannot remove your own admin access.')
   elif new_password and len(new_password)<12:st.error('New password must have 12+ characters.')
   else:
    with connect() as c:
     c.execute('UPDATE users SET role=?,email=? WHERE id=?',(new_role,new_email.strip(),target['id']))
     if new_password:c.execute('UPDATE users SET password=? WHERE id=?',(pw_hash(new_password),target['id']))
    st.success('Account updated.');st.rerun()
 st.stop()

if page=='Create event':
 st.subheader('Create a new career fair')
 with st.form('event'):
  name=st.text_input('Career fair name',placeholder='Fall Career Expo')
  event_date=st.date_input('Event date',value=date.today()+timedelta(days=120))
  semester=st.selectbox('Planning template',['Fall','Spring'])
  if st.form_submit_button('Generate 90-task checklist',type='primary'):
   if not name.strip():st.error('Enter an event name.')
   else:
    with connect() as c:
     cur=c.execute('INSERT INTO events(name,event_date,semester,created_by) VALUES(?,?,?,?)',(name.strip(),event_date.isoformat(),semester,user['id']))
     event_id=cur.lastrowid
     for t in TEMPLATES:
      start=t[semester.lower()+'_start'];end=t[semester.lower()+'_end']
      c.execute('INSERT INTO tasks(event_id,phase,title,start_date,end_date) VALUES(?,?,?,?,?)',(event_id,t['phase'],t['title'],(event_date+timedelta(days=start)).isoformat(),(event_date+timedelta(days=end)).isoformat()))
    st.success(f'Event created with {len(TEMPLATES)} tasks! Open Dashboard to manage it.')
 st.stop()

with connect() as c:events=c.execute('SELECT * FROM events ORDER BY event_date DESC').fetchall()
if not events:
 st.info('No events yet. Ask the admin to create the first career fair.');st.stop()
event_labels={f"{e['name']} — {e['event_date']} ({e['semester']})":e for e in events}
chosen=st.selectbox('Select career fair',list(event_labels))
event=event_labels[chosen]
with connect() as c:
 tasks=c.execute('SELECT * FROM tasks WHERE event_id=? ORDER BY id',(event['id'],)).fetchall()
 staff=c.execute("SELECT id,username,email FROM users WHERE role IN ('admin','manager') ORDER BY username").fetchall()
 staff_names={u['id']:u['username'] for u in staff}
 staff_options={'Unassigned':None,**{u['username']:u['id'] for u in staff}}
completed=sum(t['done'] for t in tasks);total=len(tasks)
overdue=sum(not t['done'] and t['end_date']<date.today().isoformat() for t in tasks)
due_today=sum(not t['done'] and t['end_date']==date.today().isoformat() for t in tasks)
a,b,c,d=st.columns(4)
a.metric('Completed',f'{completed}/{total}');b.metric('Progress',f'{completed/total:.0%}' if total else '0%');c.metric('Overdue',overdue);d.metric('Due today',due_today)
st.progress(completed/total if total else 0)
st.caption(f"{event['name']} · {event['semester']} template · Event date: {event['event_date']}")

# Export dated tasks as a standard calendar file. Import it into a dedicated Google Calendar.
def ics_escape(value):
 return str(value).replace('\\','\\\\').replace(';','\\;').replace(',','\\,').replace('\n','\\n')
def calendar_file(event,tasks):
 lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Toppel Career Fair//Planning//EN','CALSCALE:GREGORIAN','METHOD:PUBLISH']
 for t in tasks:
  end_exclusive=(date.fromisoformat(t['end_date'])+timedelta(days=1)).strftime('%Y%m%d')
  lines+=['BEGIN:VEVENT',f"UID:toppel-{event['id']}-{t['id']}@careerfair",f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",f"DTSTART;VALUE=DATE:{t['start_date'].replace('-','')}",f"DTEND;VALUE=DATE:{end_exclusive}",f"SUMMARY:{ics_escape(t['title'])}",f"DESCRIPTION:{ics_escape(event['name']+' | '+t['phase'])}",'END:VEVENT']
 lines+=['BEGIN:VEVENT',f"UID:toppel-event-{event['id']}@careerfair",f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",f"DTSTART;VALUE=DATE:{event['event_date'].replace('-','')}",f"DTEND;VALUE=DATE:{(date.fromisoformat(event['event_date'])+timedelta(days=1)).strftime('%Y%m%d')}",f"SUMMARY:{ics_escape(event['name']+' — Career Fair')}",'END:VEVENT','END:VCALENDAR']
 return '\r\n'.join(lines)+'\r\n'
st.download_button('📅 Export deadlines for Google Calendar (.ics)',data=calendar_file(event,tasks),file_name=f"toppel_event_{event['id']}.ics",mime='text/calendar',help='Import this file in Google Calendar Settings → Import & export. Re-export and re-import after deadline changes; it is not live calendar synchronization.')


st.markdown('<div class="section-kicker">LEADERSHIP OVERVIEW</div>',unsafe_allow_html=True)
st.subheader('Executive dashboard')
blocked=sum(task_state(t)=='Blocked' for t in tasks)
upcoming=sorted([t for t in tasks if not t['done'] and date.today().isoformat()<=t['end_date']<=(date.today()+timedelta(days=7)).isoformat()],key=lambda t:t['end_date'])
mc1,mc2,mc3=st.columns(3)
mc1.metric('Due within 7 days',len(upcoming));mc2.metric('Blocked',blocked);mc3.metric('Unassigned',sum(t['assigned_to'] is None for t in tasks))
if upcoming:
 st.markdown('**Upcoming deadlines**')
 st.dataframe([{'Due':t['end_date'],'Task':t['title'],'Owner':staff_names.get(t['assigned_to'],'Unassigned'),'Status':task_state(t)} for t in upcoming[:15]],hide_index=True,use_container_width=True)
else:st.caption('No incomplete tasks due in the next 7 days.')
if overdue:
 st.markdown('**Overdue tasks**')
 st.dataframe([{'Due':t['end_date'],'Task':t['title'],'Owner':staff_names.get(t['assigned_to'],'Unassigned'),'Status':task_state(t)} for t in tasks if not t['done'] and t['end_date']<date.today().isoformat()],hide_index=True,use_container_width=True)


st.markdown('<div class="section-kicker">THE BIG PICTURE</div>',unsafe_allow_html=True)
st.subheader('Progress by planning phase')
phases=list(dict.fromkeys(t['phase'] for t in tasks))
for phase in phases:
 group=[t for t in tasks if t['phase']==phase]
 done=sum(t['done'] for t in group)
 st.write(f'**{phase}** — {done}/{len(group)} completed')
 st.progress(done/len(group))

st.markdown('<div class="section-kicker">YOUR WORKSPACE</div>',unsafe_allow_html=True)
st.subheader('The checklist')
st.caption('Select a section, tick off what’s done, and keep everything moving. Navigation lives in the ☰ menu.')
filter_option=st.selectbox('Show tasks',['All','Incomplete','Completed','Overdue','Due today'])
phase_choice=st.selectbox('Planning section',['All sections']+phases)

@st.dialog('Edit task dates and notes')
def edit_task(task_id):
 with connect() as c:
  task=c.execute('SELECT * FROM tasks WHERE id=? AND event_id=?',(task_id,event['id'])).fetchone()
 if not task:
  st.error('Task not found.');return
 st.markdown(f"**{task['title']}**")
 with st.form(f'edit_dialog_{task_id}'):
  current_owner=staff_names.get(task['assigned_to'],'Unassigned')
  owner=st.selectbox('Assigned to',list(staff_options),index=list(staff_options).index(current_owner) if current_owner in staff_options else 0)
  statuses=['Not Started','In Progress','Blocked','Completed']
  current_status=task_state(task)
  status=st.selectbox('Task status',statuses,index=statuses.index(current_status) if current_status in statuses else 0)
  start=st.date_input('Start',date.fromisoformat(task['start_date']))
  end=st.date_input('End',date.fromisoformat(task['end_date']))
  notes=st.text_area('Notes',value=task['notes'] or '')
  if st.form_submit_button('Save changes',type='primary'):
   if end<start:st.error('End date must be on or after start date.')
   else:
    with connect() as c:
     c.execute('UPDATE tasks SET start_date=?,end_date=?,notes=?,assigned_to=?,status=?,done=?,completed_at=? WHERE id=? AND event_id=?',(start.isoformat(),end.isoformat(),notes,staff_options[owner],status,int(status=='Completed'),datetime.now().isoformat(timespec='seconds') if status=='Completed' else None,task_id,event['id']))
     audit(c,task_id,event['id'],'Task edited',f'Owner: {owner}; status: {status}; due: {end.isoformat()}')
    st.rerun()

for phase in phases:
 if phase_choice!='All sections' and phase_choice!=phase:continue
 group=[t for t in tasks if t['phase']==phase]
 if filter_option=='Incomplete':group=[t for t in group if not t['done']]
 elif filter_option=='Completed':group=[t for t in group if t['done']]
 elif filter_option=='Overdue':group=[t for t in group if not t['done'] and t['end_date']<date.today().isoformat()]
 elif filter_option=='Due today':group=[t for t in group if not t['done'] and t['end_date']==date.today().isoformat()]
 if not group:continue
 st.markdown(f'<div class="section-head">{phase}</div>',unsafe_allow_html=True)
 st.caption(f'{sum(x["done"] for x in group)} of {len(group)} shown tasks complete')
 for t in group:
  cols=st.columns([4.3,1.4,1.4,1.4,0.5],vertical_alignment='center')
  checked=cols[0].checkbox(t['title'],value=bool(t['done']),key=f"task_{t['id']}",disabled=not can_edit)
  if can_edit and checked!=bool(t['done']):
   with connect() as c:
    c.execute('UPDATE tasks SET done=?,status=?,completed_at=? WHERE id=? AND event_id=?',(int(checked),'Completed' if checked else 'Not Started',datetime.now().isoformat(timespec='seconds') if checked else None,t['id'],event['id']))
    audit(c,t['id'],event['id'],'Completed' if checked else 'Reopened')
   st.rerun()
  cols[1].caption('START · '+t['start_date'])
  cols[2].caption('DUE · '+t['end_date'])
  cols[3].caption('OWNER · '+staff_names.get(t['assigned_to'],'Unassigned')+'\n'+task_state(t))
  if can_edit:
   if cols[4].button('⋯',key=f"edit_button_{t['id']}",help='Edit dates / notes'):
    edit_task(t['id'])
  if t['notes']:st.caption('✎ '+t['notes'])
 st.divider()

if role=='admin':
 with st.expander('Change event date and recalculate incomplete tasks'):
  st.warning('This will reset dates for incomplete tasks using the selected semester template. Completed tasks keep their dates.')
  new_date=st.date_input('New event date',date.fromisoformat(event['event_date']),key='new_event_date')
  if st.button('Update event date and incomplete-task deadlines'):
   with connect() as c:
    c.execute('UPDATE events SET event_date=? WHERE id=?',(new_date.isoformat(),event['id']))
    for t,template in zip(tasks,TEMPLATES):
     if not t['done']:
      s=new_date+timedelta(days=template[event['semester'].lower()+'_start'])
      e=new_date+timedelta(days=template[event['semester'].lower()+'_end'])
      c.execute('UPDATE tasks SET start_date=?,end_date=? WHERE id=?',(s.isoformat(),e.isoformat(),t['id']))
   st.rerun()


st.markdown('<div class="section-kicker">ACCOUNTABILITY</div>',unsafe_allow_html=True)
st.subheader('Recent task activity')
with connect() as c:
 history=c.execute("""SELECT a.created_at,a.action,a.detail,t.title,u.username FROM activity a JOIN tasks t ON t.id=a.task_id LEFT JOIN users u ON u.id=a.actor_id WHERE a.event_id=? ORDER BY a.id DESC LIMIT 30""",(event['id'],)).fetchall()
if history:
 st.dataframe([{'When':r['created_at'],'Who':r['username'] or 'Unknown','Task':r['title'],'Action':r['action'],'Details':r['detail']} for r in history],hide_index=True,use_container_width=True)
else:st.caption('Task changes will appear here as your team works.')
