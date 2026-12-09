import streamlit as st
import json, os, hashlib, hmac, secrets, calendar
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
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
import logging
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
  self.conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=15, prepare_threshold=None, sslmode="require")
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
  c.execute("ALTER TABLE events ADD COLUMN IF NOT EXISTS handshake TEXT DEFAULT ''")
  c.execute("ALTER TABLE events ADD COLUMN IF NOT EXISTS resources TEXT DEFAULT ''")
  return c.execute('SELECT COUNT(*) AS n FROM users').fetchone()['n']==0

try: first=init()
except psycopg.Error as exc:
 # Never print the connection URI, password, or raw exception to the public app.
 msg = str(exc).lower()
 code = exc.sqlstate or ''
 if code == '28P01' or 'password authentication failed' in msg:
  reason = 'Database authentication failed. Verify the database password and pooler username.'
 elif 'tenant or user not found' in msg:
  reason = 'Pooler project or username not recognized. Copy the connection URI from the correct Supabase project.'
 elif 'network is unreachable' in msg or 'no route to host' in msg:
  reason = 'Database network unreachable. Use the IPv4-compatible shared Session pooler.'
 elif 'could not translate host' in msg or 'name or service not known' in msg:
  reason = 'Database hostname could not be resolved. Verify the pooler hostname.'
 elif 'timeout' in msg or 'timed out' in msg:
  reason = 'Database connection timed out. Check project status and pooler connectivity.'
 elif code == '42501':
  reason = 'Database permissions insufficient to initialize the application schema.'
 elif 'invalid connection option' in msg or 'invalid uri' in msg or 'invalid percent' in msg:
  reason = 'Invalid database connection string. Check URI formatting and URL-encode the password.'
 else:
  reason = 'Database connection or schema initialization failed.'
 logging.getLogger(__name__).error('Toppel database startup: %s; SQLSTATE=%s; type=%s', reason, code or 'none', type(exc).__name__)
 st.error('Shared database unavailable. Please contact the workspace administrator.')
 st.stop()
SETUP_CODE=os.environ.get('SETUP_CODE','').strip()
if not SETUP_CODE:
 try: SETUP_CODE=st.secrets.get('SETUP_CODE','').strip()
 except Exception: pass
st.title('Toppel Career Fair')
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
 st.markdown('### Workspace')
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
  handshake=st.text_input('Handshake event URL')
  if st.form_submit_button('Generate 90-task checklist',type='primary'):
   if not name.strip():st.error('Enter an event name.')
   else:
    with connect() as c:
     cur=c.execute('INSERT INTO events(name,event_date,semester,created_by) VALUES(?,?,?,?)',(name.strip(),event_date.isoformat(),semester,user['id']))
     event_id=c.lastrowid
     c.execute('UPDATE events SET handshake=? WHERE id=?',(handshake.strip(),event_id))
     for t in TEMPLATES:
      start=t[semester.lower()+'_start'];end=t[semester.lower()+'_end']
      c.execute('INSERT INTO tasks(event_id,phase,title,start_date,end_date) VALUES(?,?,?,?,?)',(event_id,t['phase'],t['title'],(event_date+timedelta(days=start)).isoformat(),(event_date+timedelta(days=end)).isoformat()))
    st.success(f'Event created with {len(TEMPLATES)} tasks! Open Dashboard to manage it.')
 st.stop()

with connect() as c:events=c.execute('SELECT * FROM events ORDER BY event_date DESC').fetchall()
if not events:
 st.info('No events yet. Ask the admin to create the first career fair.');st.stop()
event_labels={f"{e['name']} — {e['event_date']} ({e['semester']}) · #{e['id']}":e for e in events}
chosen=st.selectbox('Select career fair',list(event_labels))
event=event_labels[chosen]
with connect() as c:
 tasks=c.execute('SELECT * FROM tasks WHERE event_id=? ORDER BY id',(event['id'],)).fetchall()
 staff=c.execute("SELECT id,username,email FROM users WHERE role IN ('admin','manager') ORDER BY username").fetchall()
 staff_names={u['id']:u['username'] for u in staff}
 staff_options={'Unassigned':None,**{u['username']:u['id'] for u in staff}}
# Employees see only their assignments; executives have read-only access.
if role=='manager': tasks=[t for t in tasks if t['assigned_to']==user['id']]
today=datetime.now(ZoneInfo('America/New_York')).date()
soon=(today+timedelta(days=7)).isoformat()
def urgent(t): return not t['done'] and today.isoformat()<=t['end_date']<=soon
def safe_link(url):
 try: return urlparse(url).scheme=='https' and bool(urlparse(url).hostname)
 except ValueError: return False
st.subheader('Executive dashboard' if role!='manager' else 'My tasks')
a,b=st.columns(2)
a.metric('Completed tasks',f"{sum(bool(t['done']) for t in tasks)} / {len(tasks)}")
with b:
 st.markdown('Due within 7 days')
 st.markdown(f":red[**{sum(urgent(t) for t in tasks)}**]")
st.caption(f"Career fair: {event['event_date']}")
if safe_link(event['handshake'] or ''): st.link_button('Handshake event',event['handshake'])
with st.expander('Calendar',expanded=False):
 month=st.date_input('Choose month (any date)',today,key=f"month_{event['id']}")
 st.markdown(f"**{month.strftime('%B %Y')}**")
 cols=st.columns(7)
 for col,day in zip(cols,['Mon','Tue','Wed','Thu','Fri','Sat','Sun']): col.caption(day)
 for week in calendar.Calendar().monthdayscalendar(month.year,month.month):
  cols=st.columns(7)
  for col,day in zip(cols,week):
   if not day: continue
   d=date(month.year,month.month,day).isoformat(); due=[t for t in tasks if t['end_date']==d]
   label=str(day)+(' · Fair' if d==event['event_date'] else '')+(f' · {len(due)}' if due else '')
   if col.button(label,key=f"cal_{event['id']}_{d}",help='View deadlines'): st.session_state[f"selected_{event['id']}"]=d
 selected=st.session_state.get(f"selected_{event['id']}",month.isoformat())
 st.markdown(f'**{selected}**')
 if selected==event['event_date']: st.write('Career fair')
 due=[t for t in tasks if t['end_date']==selected]
 for t in due:
  st.write(('✓ ' if t['done'] else '')+t['title'])
  if urgent(t): st.markdown(':red[Due within 7 days]')
 if not due and selected!=event['event_date']: st.caption('No deadlines.')
with st.expander('Resource links'):
 for link in (event['resources'] or '').splitlines():
  if safe_link(link.strip()): st.link_button(link.strip(),link.strip())
 if role=='admin':
  with st.form('links'):
   handshake=st.text_input('Handshake URL',event['handshake'] or '')
   resources=st.text_area('Other HTTPS links (one per line)',event['resources'] or '')
   if st.form_submit_button('Save links'):
    if (handshake and not safe_link(handshake)) or any(not safe_link(x.strip()) for x in resources.splitlines() if x.strip()): st.error('Use valid HTTPS links.')
    else:
     with connect() as c: c.execute('UPDATE events SET handshake=?,resources=? WHERE id=?',(handshake,resources,event['id']))
     st.rerun()
if role!='manager':
 with st.expander('Team completion'):
  for uid,name in staff_names.items():
   group=[t for t in tasks if t['assigned_to']==uid]
   st.write(f"{name}: {sum(bool(t['done']) for t in group)} / {len(group)} completed")
  st.caption(f"Unassigned tasks: {sum(t['assigned_to'] is None for t in tasks)}")
st.subheader('Checklist')
filter_option=st.selectbox('Show',['All tasks','Incomplete','Completed','Due within 7 days'])
for phase in dict.fromkeys(t['phase'] for t in tasks):
 group=[t for t in tasks if t['phase']==phase]
 if filter_option=='Incomplete': group=[t for t in group if not t['done']]
 elif filter_option=='Completed': group=[t for t in group if t['done']]
 elif filter_option=='Due within 7 days': group=[t for t in group if urgent(t)]
 if not group: continue
 with st.expander(phase):
  for t in group:
   key=f"task_{t['id']}_{t['done']}"
   checked=st.checkbox(t['title'],value=bool(t['done']),key=key,disabled=not can_edit)
   if can_edit and checked!=bool(t['done']):
    with connect() as c:
     sql='UPDATE tasks SET done=?,status=?,completed_at=? WHERE id=? AND event_id=?'; args=(int(checked),'Completed' if checked else 'Not Started',datetime.now().isoformat(timespec='seconds') if checked else None,t['id'],event['id'])
     if role=='manager': sql+=' AND assigned_to=?'; args+=(user['id'],)
     if c.execute(sql,args).rowcount: audit(c,t['id'],event['id'],'Completed' if checked else 'Reopened')
    st.rerun()
   st.caption(f"Start: {t['start_date']} · Due: {t['end_date']}"+(f" · {staff_names.get(t['assigned_to'],'Unassigned')}" if role!='manager' else ''))
   if urgent(t): st.markdown(':red[Due within 7 days]')
   if t['notes']: st.write(t['notes'])
   if role=='admin':
    with st.popover('Edit task'):
     with st.form(f"edit_{t['id']}"):
      owners=list(staff_options); owner=st.selectbox('Assigned to',owners,index=owners.index(staff_names.get(t['assigned_to'],'Unassigned')))
      start=st.date_input('Start',date.fromisoformat(t['start_date'])); end=st.date_input('Due',date.fromisoformat(t['end_date']))
      notes=st.text_area('Notes',t['notes'] or '')
      if st.form_submit_button('Save task'):
       if end<start: st.error('Due date must follow start date.')
       else:
        with connect() as c:
         c.execute('UPDATE tasks SET assigned_to=?,start_date=?,end_date=?,notes=? WHERE id=? AND event_id=?',(staff_options[owner],start.isoformat(),end.isoformat(),notes,t['id'],event['id']))
         audit(c,t['id'],event['id'],'Task edited')
        st.rerun()
if role=='admin':
 with st.expander('Event settings'):
  new_date=st.date_input('Career fair date',date.fromisoformat(event['event_date']))
  st.caption('Changing the fair date shifts all incomplete tasks by the same number of days, including manually adjusted deadlines. Completed dates stay unchanged.')
  if st.button('Update event and deadlines'):
   with connect() as c:
    old=c.execute('SELECT event_date FROM events WHERE id=? FOR UPDATE',(event['id'],)).fetchone()
    delta=(new_date-date.fromisoformat(old['event_date'])).days
    c.execute('UPDATE events SET event_date=? WHERE id=?',(new_date.isoformat(),event['id']))
    c.execute("UPDATE tasks SET start_date=(start_date::date + ?::integer)::text,end_date=(end_date::date + ?::integer)::text WHERE event_id=? AND done=0",(delta,delta,event['id']))
   st.rerun()
