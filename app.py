import os, sqlite3, json, hmac, hashlib, time, secrets, logging, urllib.request, urllib.error
from urllib.parse import parse_qsl
from functools import wraps
from flask import Flask, request, jsonify, render_template, session, redirect, flash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.getenv('DB_PATH', os.path.join(BASE, 'frostzen.db'))
TOKEN = os.getenv('BOT_TOKEN', '').strip()
PASS = os.getenv('ADMIN_PASSWORD', '').strip()
API_SECRET = os.getenv('API_SHARED_SECRET', '').strip()
app = Flask(__name__)
app.secret_key = os.getenv('SESSION_SECRET') or secrets.token_hex(32)
app.logger.setLevel(logging.INFO)

def con():
    folder = os.path.dirname(DB)
    if folder:
        os.makedirs(folder, exist_ok=True)
    c = sqlite3.connect(DB, timeout=20)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with con() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            uid INTEGER PRIMARY KEY, username TEXT, name TEXT, did TEXT UNIQUE,
            label TEXT, first_seen INTEGER, last_seen INTEGER, menu_sent_at INTEGER)''')
        c.execute('''CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, did TEXT,
            event TEXT, details TEXT, ts INTEGER)''')
        # Safe migration for databases created by an earlier ZIP version.
        cols = {row['name'] for row in c.execute('PRAGMA table_info(users)').fetchall()}
        if 'menu_sent_at' not in cols:
            c.execute('ALTER TABLE users ADD COLUMN menu_sent_at INTEGER')
        c.execute('CREATE INDEX IF NOT EXISTS idx_events_uid ON events(uid)')
init_db()

def log_event(c, uid, did, event, details=''):
    c.execute('INSERT INTO events(uid,did,event,details,ts) VALUES(?,?,?,?,?)',
              (uid, did, event, str(details)[:500], int(time.time())))

def send_verified_menu(uid):
    """Send the rewards keyboard to the Telegram user after successful web verification."""
    if not TOKEN:
        return False, 'BOT_TOKEN is not configured'
    payload = {
        'chat_id': uid,
        'text': (
            '🎉 WELCOME TO FROSTZEN REWARDS BOT!\n\n'
            '🔐 Device verified successfully!\n'
            '💰 Complete tasks and earn rewards.\n\n'
            '👇 Select an option below.'
        ),
        'reply_markup': {
            'keyboard': [
                [{'text': '👤 Account'}, {'text': '👥 Referral'}],
                [{'text': '🎁 Gift Code'}, {'text': '📺 Watch Ads & Earn'}],
                [{'text': '📊 Statistics'}, {'text': '💰 My Balance'}],
                [{'text': '💸 Withdraw'}]
            ],
            'resize_keyboard': True,
            'is_persistent': True
        }
    }
    req = urllib.request.Request(
        f'https://api.telegram.org/bot{TOKEN}/sendMessage',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'}, method='POST'
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            result = json.loads(response.read().decode('utf-8'))
        return bool(result.get('ok')), result.get('description', '')
    except Exception as exc:
        app.logger.exception('Telegram menu delivery failed for uid=%s', uid)
        return False, str(exc)[:200]

def send_blocked_notice(uid, reason):
    """Notify the Telegram account that attempted to use an already-bound device."""
    if not TOKEN:
        return False
    payload = {
        'chat_id': uid,
        'text': '🚫 SAME DEVICE DETECTED\n\nYou are blocked because this device is already linked to another Telegram account.\n\nContact the administrator if you think this is a mistake.'
    }
    req = urllib.request.Request(
        f'https://api.telegram.org/bot{TOKEN}/sendMessage',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'}, method='POST'
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return bool(json.loads(response.read().decode('utf-8')).get('ok'))
    except Exception:
        app.logger.exception('Blocked notice delivery failed for uid=%s reason=%s', uid, reason)
        return False

def telegram_user(raw):
    if not TOKEN:
        raise ValueError('Server setup missing BOT_TOKEN environment variable.')
    p = dict(parse_qsl(raw or '', keep_blank_values=True))
    got = p.pop('hash', None)
    if not got:
        raise ValueError('Telegram initData missing. Open this page from the bot.')
    try:
        age = int(p.get('auth_date', '0'))
    except ValueError:
        raise ValueError('Invalid Telegram auth date.')
    if not age or time.time() - age > 86400 or age > time.time() + 60:
        raise ValueError('Telegram session expired. Reopen the Web App.')
    check = '\n'.join(f'{k}={v}' for k, v in sorted(p.items()))
    key = hmac.new(b'WebAppData', TOKEN.encode(), hashlib.sha256).digest()
    expected = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, got):
        raise ValueError('Telegram signature invalid. Reopen from the official bot button.')
    try:
        user = json.loads(p.get('user', '{}'))
    except json.JSONDecodeError:
        raise ValueError('Telegram user data invalid.')
    if not user.get('id'):
        raise ValueError('Telegram user ID unavailable.')
    return user

@app.after_request
def security_headers(resp):
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['X-Frame-Options'] = 'SAMEORIGIN'
    resp.headers['Referrer-Policy'] = 'no-referrer'
    resp.headers['Cache-Control'] = 'no-store'
    return resp

@app.get('/')
def home():
    return render_template('index.html')

@app.post('/api/verify')
def verify():
    try:
        data = request.get_json(silent=True) or {}
        user = telegram_user(data.get('initData', ''))
        uid = int(user['id'])
        did = str(data.get('deviceId', ''))
        if len(did) < 24 or len(did) > 128:
            return jsonify(ok=False, message='Browser ID missing. Reload this page.'), 400
        now = int(time.time())
        label = str(data.get('deviceLabel', 'Unknown'))[:100]
        with con() as c:
            c.execute('BEGIN IMMEDIATE')
            account = c.execute('SELECT * FROM users WHERE uid=?', (uid,)).fetchone()
            browser = c.execute('SELECT * FROM users WHERE did=?', (did,)).fetchone()
            if account and account['did'] != did:
                log_event(c, uid, did, 'BLOCKED_NEW_BROWSER', 'Account already bound to another browser')
                c.commit()
                send_blocked_notice(uid, 'account already bound to another browser')
                return jsonify(ok=False, blocked=True, message='🚫 SAME DEVICE / NEW DEVICE POLICY: You are blocked. This Telegram account is already linked to another device. Contact admin.'), 403
            if browser and browser['uid'] != uid:
                log_event(c, uid, did, 'BLOCKED_SECOND_ACCOUNT', 'Browser already linked to another Telegram account')
                c.commit()
                send_blocked_notice(uid, 'browser already linked to another Telegram account')
                return jsonify(ok=False, blocked=True, message='🚫 SAME DEVICE DETECTED — YOU ARE BLOCKED. This device is already linked to another Telegram account.'), 403
            if not account:
                c.execute('INSERT INTO users(uid,username,name,did,label,first_seen,last_seen) VALUES(?,?,?,?,?,?,?)',
                          (uid, user.get('username', ''), user.get('first_name', ''), did, label, now, now))
                log_event(c, uid, did, 'VERIFICATION_SUCCESS', 'First device binding created')
            else:
                c.execute('UPDATE users SET username=?,name=?,label=?,last_seen=? WHERE uid=?',
                          (user.get('username', ''), user.get('first_name', ''), label, now, uid))
                log_event(c, uid, did, 'VERIFICATION_SUCCESS_AGAIN', 'Existing device binding confirmed')
            c.commit()
        # Send the menu only once, on the first successful device binding.
        with con() as c:
            state = c.execute('SELECT menu_sent_at FROM users WHERE uid=?', (uid,)).fetchone()
        menu_sent = bool(state and state['menu_sent_at'])
        delivery_error = ''
        if not menu_sent:
            menu_sent, delivery_error = send_verified_menu(uid)
            if menu_sent:
                with con() as c:
                    c.execute('UPDATE users SET menu_sent_at=? WHERE uid=? AND menu_sent_at IS NULL', (int(time.time()), uid))
                    log_event(c, uid, did, 'BOT_MENU_SENT', 'First verification menu delivered by Telegram Bot API')
            else:
                with con() as c:
                    log_event(c, uid, did, 'BOT_MENU_SEND_FAILED', delivery_error)
        else:
            with con() as c:
                log_event(c, uid, did, 'BOT_MENU_SKIPPED_DUPLICATE', 'Menu already delivered previously')
        app.logger.info('Verification success uid=%s menu_sent=%s', uid, menu_sent)
        return jsonify(ok=True, verified=True, menu_sent=menu_sent, menu_already_sent=bool(state and state['menu_sent_at']), telegram_id=uid,
                       message=('VERIFICATION SUCCESSFUL! Your FrostZen bot menu has been sent.' if menu_sent and not (state and state['menu_sent_at']) else
                                'Device already verified. Main menu was sent earlier.' if menu_sent else
                                'Device verified, but the bot menu could not be sent. Check BOT_TOKEN and Render logs.'))
    except ValueError as exc:
        app.logger.warning('Verification rejected: %s', exc)
        return jsonify(ok=False, message=str(exc)), 400
    except Exception:
        app.logger.exception('Unexpected verification error')
        return jsonify(ok=False, message='Server error. Check Render logs and try again.'), 500

@app.get('/api/tbc/status')
def tbc_status():
    if not API_SECRET:
        return jsonify(ok=False, error='API_SHARED_SECRET is not configured'), 503
    supplied = request.headers.get('Authorization', '')
    if not hmac.compare_digest(supplied, 'Bearer ' + API_SECRET):
        return jsonify(ok=False, error='Unauthorized'), 401
    raw_uid = request.args.get('user_id', '')
    if not raw_uid.isdigit():
        return jsonify(ok=False, error='Invalid user_id'), 400
    uid = int(raw_uid)
    with con() as c:
        row = c.execute('SELECT uid,username,name,label,first_seen,last_seen FROM users WHERE uid=?', (uid,)).fetchone()
        if row:
            log_event(c, uid, None, 'TBC_STATUS_CHECK', 'TBC bot checked verification status')
    return jsonify(ok=True, verified=bool(row), menu_sent=bool(row and row['menu_sent_at']), user=dict(row) if row else None)

@app.get('/health')
def health():
    return jsonify(status='ok', bot_token_configured=bool(TOKEN), api_secret_configured=bool(API_SECRET))

def admin_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not session.get('admin'):
            return redirect('/admin/login')
        return f(*args, **kwargs)
    return wrapped

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if PASS and hmac.compare_digest(request.form.get('password', ''), PASS):
            session['admin'] = True
            return redirect('/admin')
        flash('Wrong password or ADMIN_PASSWORD missing.')
    return render_template('login.html')

@app.get('/admin/logout')
def admin_logout():
    session.clear()
    return redirect('/admin/login')

@app.get('/admin')
@admin_required
def dashboard():
    with con() as c:
        users = c.execute('SELECT * FROM users ORDER BY last_seen DESC').fetchall()
        events = c.execute('SELECT * FROM events ORDER BY id DESC LIMIT 250').fetchall()
    return render_template('admin.html', users=users, events=events)

@app.post('/admin/reset/<int:uid>')
@admin_required
def reset_binding(uid):
    with con() as c:
        row = c.execute('SELECT did FROM users WHERE uid=?', (uid,)).fetchone()
        if row:
            log_event(c, uid, row['did'], 'ADMIN_RESET', 'Admin removed device binding')
            c.execute('DELETE FROM users WHERE uid=?', (uid,))
    flash('Device binding reset.')
    return redirect('/admin')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', '8080')))
