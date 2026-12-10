import os, sqlite3, secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

app=Flask(__name__)
app.config['SECRET_KEY']=os.environ.get('SECRET_KEY',secrets.token_hex(32))
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
DB=os.path.join(os.path.dirname(__file__),'bloodfinder.db')
GROUPS=['A+','A-','B+','B-','AB+','AB-','O+','O-']
COMPAT={'A+':['A+','A-','O+','O-'],'A-':['A-','O-'],'B+':['B+','B-','O+','O-'],'B-':['B-','O-'],'AB+':GROUPS,'AB-':['AB-','A-','B-','O-'],'O+':['O+','O-'],'O-':['O-']}

def db():
 if 'db' not in g:
  g.db=sqlite3.connect(DB);g.db.row_factory=sqlite3.Row
 return g.db
@app.teardown_appcontext
def close(e):
 d=g.pop('db',None)
 if d:d.close()
def init_db():
 with app.app_context():
  db().executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,phone TEXT NOT NULL,city TEXT NOT NULL,blood_group TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'recipient',available INTEGER NOT NULL DEFAULT 0,last_donation TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,patient TEXT NOT NULL,blood_group TEXT NOT NULL,units INTEGER NOT NULL,city TEXT NOT NULL,hospital TEXT NOT NULL,contact TEXT NOT NULL,urgency TEXT NOT NULL,notes TEXT,status TEXT NOT NULL DEFAULT 'Open',created_at TEXT DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES users(id));CREATE TABLE IF NOT EXISTS responses(id INTEGER PRIMARY KEY,request_id INTEGER NOT NULL,donor_id INTEGER NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP,UNIQUE(request_id,donor_id));''');db().commit()
def login_required(fn):
 @wraps(fn)
 def wrapper(*a,**kw):
  if not session.get('uid'):flash('Please log in to continue.','warning');return redirect(url_for('login'))
  return fn(*a,**kw)
 return wrapper
@app.before_request
def csrf():
 if 'csrf' not in session:session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and request.form.get('csrf')!=session['csrf']:
  return 'Invalid security token. Refresh and retry.',400
@app.context_processor
def globals_():
 user=db().execute('SELECT * FROM users WHERE id=?',(session['uid'],)).fetchone() if session.get('uid') else None
 return dict(me=user,groups=GROUPS,csrf=session['csrf'])
@app.route('/')
def index():
 stats={'donors':db().execute("SELECT count(*) FROM users WHERE role='donor' AND available=1").fetchone()[0],'requests':db().execute("SELECT count(*) FROM requests WHERE status='Open'").fetchone()[0]}
 return render_template('index.html',stats=stats)
@app.route('/register',methods=['GET','POST'])
def register():
 if request.method=='POST':
  f=request.form;name=f.get('name','').strip();email=f.get('email','').lower().strip();pwd=f.get('password','');phone=f.get('phone','').strip();city=f.get('city','').strip();group=f.get('blood_group');role=f.get('role')
  if not all([name,email,phone,city]) or '@' not in email or len(pwd)<8 or group not in GROUPS or role not in ('donor','recipient'):
   flash('Enter valid details and a password of at least 8 characters.','danger')
  else:
   try:
    cur=db().execute('INSERT INTO users(name,email,password,phone,city,blood_group,role,available) VALUES(?,?,?,?,?,?,?,?)',(name,email,generate_password_hash(pwd),phone,city,group,role,int(role=='donor' and f.get('available')=='on')));db().commit();session.clear();session['uid']=cur.lastrowid;flash('Welcome! Your account is ready.','success');return redirect(url_for('dashboard'))
   except sqlite3.IntegrityError:flash('Email is already registered.','danger')
 return render_template('register.html')
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  u=db().execute('SELECT * FROM users WHERE email=?',(request.form.get('email','').lower().strip(),)).fetchone()
  if u and check_password_hash(u['password'],request.form.get('password','')):
   session.clear();session['uid']=u['id'];flash('Welcome back!','success');return redirect(url_for('dashboard'))
  flash('Invalid email or password.','danger')
 return render_template('login.html')
@app.route('/logout',methods=['POST'])
@login_required
def logout():session.clear();return redirect(url_for('index'))
@app.route('/dashboard')
@login_required
def dashboard():
 uid=session['uid'];mine=db().execute('SELECT * FROM requests WHERE user_id=? ORDER BY id DESC',(uid,)).fetchall();recent=db().execute("SELECT r.*,u.name as requester FROM requests r JOIN users u ON r.user_id=u.id WHERE r.status='Open' ORDER BY CASE r.urgency WHEN 'Critical' THEN 0 WHEN 'Urgent' THEN 1 ELSE 2 END,r.id DESC LIMIT 8").fetchall();responses=db().execute('SELECT count(*) FROM responses WHERE donor_id=?',(uid,)).fetchone()[0]
 return render_template('dashboard.html',mine=mine,recent=recent,responses=responses)
@app.route('/donors')
@login_required
def donors():
 group=request.args.get('group','');city=request.args.get('city','').strip();compatible=request.args.get('compatible')=='1';sql="SELECT id,name,city,blood_group,available,last_donation FROM users WHERE role='donor' AND available=1";params=[]
 if group in GROUPS:
  if compatible:sql+=' AND blood_group IN ('+','.join('?'*len(COMPAT[group]))+')';params+=COMPAT[group]
  else:sql+=' AND blood_group=?';params.append(group)
 if city:sql+=' AND city LIKE ?';params.append('%'+city+'%')
 sql+=' ORDER BY city,name';items=db().execute(sql,params).fetchall()
 return render_template('donors.html',items=items,selected=group,city=city,compatible=compatible)
@app.route('/requests')
@login_required
def requests_page():
 group=request.args.get('group','');city=request.args.get('city','').strip();sql="SELECT r.*,u.name as requester FROM requests r JOIN users u ON u.id=r.user_id WHERE r.status='Open'";p=[]
 if group in GROUPS:sql+=' AND r.blood_group=?';p.append(group)
 if city:sql+=' AND r.city LIKE ?';p.append('%'+city+'%')
 sql+=' ORDER BY CASE r.urgency WHEN \'Critical\' THEN 0 WHEN \'Urgent\' THEN 1 ELSE 2 END,r.id DESC'
 return render_template('requests.html',items=db().execute(sql,p).fetchall(),selected=group,city=city)
@app.route('/requests/new',methods=['GET','POST'])
@login_required
def new_request():
 if request.method=='POST':
  f=request.form;group=f.get('blood_group');urgency=f.get('urgency');units=f.get('units','')
  if group not in GROUPS or urgency not in ('Normal','Urgent','Critical') or not units.isdigit() or not 1<=int(units)<=30 or any(not f.get(k,'').strip() for k in ('patient','city','hospital','contact')):flash('Please complete all required fields.','danger')
  else:
   db().execute('INSERT INTO requests(user_id,patient,blood_group,units,city,hospital,contact,urgency,notes) VALUES(?,?,?,?,?,?,?,?,?)',(session['uid'],f['patient'].strip(),group,int(units),f['city'].strip(),f['hospital'].strip(),f['contact'].strip(),urgency,f.get('notes','').strip()));db().commit();flash('Request published successfully.','success');return redirect(url_for('dashboard'))
 return render_template('new_request.html')
@app.route('/requests/<int:rid>')
@login_required
def request_detail(rid):
 item=db().execute('SELECT r.*,u.name requester FROM requests r JOIN users u ON r.user_id=u.id WHERE r.id=?',(rid,)).fetchone()
 if not item:return 'Not found',404
 responded=db().execute('SELECT 1 FROM responses WHERE request_id=? AND donor_id=?',(rid,session['uid'])).fetchone()
 responders=db().execute('SELECT u.name,u.blood_group,u.city,u.phone FROM responses x JOIN users u ON u.id=x.donor_id WHERE x.request_id=?',(rid,)).fetchall() if item['user_id']==session['uid'] else []
 return render_template('detail.html',item=item,responded=responded,responders=responders)
@app.route('/requests/<int:rid>/respond',methods=['POST'])
@login_required
def respond(rid):
 item=db().execute('SELECT * FROM requests WHERE id=?',(rid,)).fetchone();user=db().execute('SELECT * FROM users WHERE id=?',(session['uid'],)).fetchone()
 if not item or item['status']!='Open':return 'Unavailable',404
 if item['user_id']==user['id'] or user['role']!='donor' or not user['available']:flash('Only available donors can respond to others’ requests.','warning')
 else:
  db().execute('INSERT OR IGNORE INTO responses(request_id,donor_id) VALUES(?,?)',(rid,user['id']));db().commit();flash('Your interest was shared with the requester. They can see your contact information.','success')
 return redirect(url_for('request_detail',rid=rid))
@app.route('/requests/<int:rid>/close',methods=['POST'])
@login_required
def close_request(rid):
 db().execute("UPDATE requests SET status='Closed' WHERE id=? AND user_id=?",(rid,session['uid']));db().commit();flash('Request closed.','success');return redirect(url_for('dashboard'))
@app.route('/profile',methods=['GET','POST'])
@login_required
def profile():
 if request.method=='POST':
  f=request.form
  if f.get('blood_group') not in GROUPS or f.get('role') not in ('donor','recipient') or any(not f.get(k,'').strip() for k in ('name','city','phone')):flash('Please provide valid profile information.','danger')
  else:
   db().execute('UPDATE users SET name=?,phone=?,city=?,blood_group=?,role=?,available=?,last_donation=? WHERE id=?',(f['name'].strip(),f['phone'].strip(),f['city'].strip(),f['blood_group'],f['role'],int(f['role']=='donor' and f.get('available')=='on'),f.get('last_donation') or None,session['uid']));db().commit();flash('Profile updated.','success');return redirect(url_for('profile'))
 return render_template('profile.html')
@app.route('/health')
def health():return jsonify(status='ok')
init_db()
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
