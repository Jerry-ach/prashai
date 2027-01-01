import os, sqlite3, secrets, hmac
from flask import Flask, request, session, jsonify, send_from_directory
app=Flask(__name__)
app.secret_key=os.environ['SECRET_KEY']
app.config.update(SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',PERMANENT_SESSION_LIFETIME=2592000,MAX_CONTENT_LENGTH=8*1024*1024)
password=os.environ['CHAT_PASSWORD']
def db():
    c=sqlite3.connect(os.getenv('DB_PATH','chat.db'))
    c.execute('CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, sender TEXT, body TEXT, photo INTEGER)')
    return c
@app.get('/')
def home(): return send_from_directory('.', 'index.html')
@app.post('/login')
def login():
    if not hmac.compare_digest(str(request.json.get('password','')).encode(),password.encode()):
        session.clear()
        return jsonify(ok=False),401
    session['uid']=session.get('uid') or secrets.token_hex(16)
    session.permanent=True
    return jsonify(ok=True)
@app.get('/me')
def me(): return jsonify(ok=bool(session.get('uid')))
@app.post('/logout')
def logout():
    session.clear()
    return jsonify(ok=True)
@app.route('/messages',methods=['GET','POST'])
def messages():
    uid=session.get('uid')
    if not uid: return jsonify(ok=False),401
    with db() as c:
        if request.method=='POST':
            body=str(request.json.get('body',''))
            photo=bool(request.json.get('photo'))
            if not body or (photo and not body.startswith(('data:image/jpeg;base64,','data:image/png;base64,','data:image/webp;base64,'))) or (not photo and len(body)>4000): return jsonify(ok=False),400
            c.execute('INSERT INTO messages(sender,body,photo) VALUES(?,?,?)',(uid,body,int(photo)))
        return jsonify([dict(id=i,mine=s==uid,body='' if p else b,photo=bool(p)) for i,s,b,p in c.execute('SELECT id,sender,body,photo FROM messages ORDER BY id DESC LIMIT 200').fetchall()[::-1]])
@app.post('/view/<int:i>')
def view(i):
    uid=session.get('uid')
    if not uid: return jsonify(ok=False),401
    with db() as c:
        row=c.execute('DELETE FROM messages WHERE id=? AND photo=1 AND sender!=? RETURNING body',(i,uid)).fetchone()
        return jsonify(body=row[0]) if row else (jsonify(ok=False),404)
@app.post('/clear')
def clear():
    if not session.get('uid'): return jsonify(ok=False),401
    with db() as c: c.execute('DELETE FROM messages')
    return jsonify(ok=True)
@app.after_request
def headers(r):
    r.headers['Cache-Control']='no-store'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    return r
