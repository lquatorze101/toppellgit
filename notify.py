"""Run once daily using Windows Task Scheduler or a server scheduler.
SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM required.
PLANNER_DB optional. Only incomplete tasks, 7 days, 1 day, and due day.
"""
import os, smtplib, ssl, psycopg
from psycopg.rows import dict_row
from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path
DATABASE_URL=os.environ.get('DATABASE_URL','')
if not DATABASE_URL:raise SystemExit('Missing DATABASE_URL')
required=['SMTP_HOST','SMTP_USER','SMTP_PASSWORD','SMTP_FROM']
missing=[x for x in required if not os.getenv(x)]
if missing:raise SystemExit('Missing SMTP environment variables: '+', '.join(missing))
today=date.today()
with psycopg.connect(DATABASE_URL,row_factory=dict_row,prepare_threshold=None) as c:
 for days in (7,1,0):
  target=(today+timedelta(days=days)).isoformat()
  rows=c.execute('''SELECT t.id,t.title,t.end_date,e.name AS event_name,u.email AS recipient
   FROM tasks t JOIN events e ON e.id=t.event_id
   JOIN users u ON u.id=t.assigned_to
   WHERE t.done=0 AND t.end_date=%s AND u.email IS NOT NULL AND TRIM(u.email)!='' ''',(target,)).fetchall()
  for r in rows:
   # Existing sent_notifications schema prevents duplicate emails for a task/person/day.
   if c.execute('SELECT 1 FROM sent_notifications WHERE task_id=%s AND recipient=%s AND reminder_date=%s',(r['id'],r['recipient'],today.isoformat())).fetchone():continue
   subject=('Due today' if days==0 else f'Due in {days} day'+('' if days==1 else 's'))
   msg=EmailMessage();msg['From']=os.environ['SMTP_FROM'];msg['To']=r['recipient']
   msg['Subject']=f'{subject}: {r["title"]} — {r["event_name"]}'
   msg.set_content(f'Event: {r["event_name"]}\nTask: {r["title"]}\nDue: {r["end_date"]}\n\nOpen Toppel Career Fair: '+os.environ.get('APP_URL','(ask your administrator for the private link)'))
   port=int(os.environ.get('SMTP_PORT','465'))
   if port==465:
    with smtplib.SMTP_SSL(os.environ['SMTP_HOST'],port,context=ssl.create_default_context()) as smtp:
     smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']);smtp.send_message(msg)
   else:
    with smtplib.SMTP(os.environ['SMTP_HOST'],port) as smtp:
     smtp.starttls(context=ssl.create_default_context());smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']);smtp.send_message(msg)
   c.execute('INSERT INTO sent_notifications(task_id,recipient,reminder_date) VALUES(%s,%s,%s)',(r['id'],r['recipient'],today.isoformat()))
   c.commit()
   print('Sent',subject,'to',r['recipient'])
