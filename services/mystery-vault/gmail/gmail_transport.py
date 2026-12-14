"""Bounded internal SMTP canary. No customer sending or production activation."""
from pathlib import Path
from email.parser import BytesParser
from email.policy import SMTP
import os,sys,re,json,ssl,smtplib,hashlib,sqlite3,datetime,ctypes
from ctypes import wintypes
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'R13_ReaderDelivery_20261213'))
from reader_delivery import qa_message,TIERS,CATALOG,QA_RECIPIENT,ASSETS
HOME=Path(os.environ['LOCALAPPDATA'])/'JayTree'/'MysteryVault'/'SMTP'
PINNED_HOST='smtp.gmail.com'
class Blob(ctypes.Structure):
    _fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]
def dpapi(data,protect):
    buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
    source=Blob(len(data),buf);out=Blob()
    crypt=ctypes.WinDLL('crypt32',use_last_error=True)
    fn=crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    fn.restype=wintypes.BOOL
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    if not fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(out)):raise OSError('DPAPI_FAILURE')
    try:return ctypes.string_at(out.pbData,out.cbData)
    finally:
        ctypes.memset(out.pbData,0,out.cbData)
        free=ctypes.WinDLL('kernel32').LocalFree;free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p;free(out.pbData)
def open_smtp():
    c=smtplib.SMTP_SSL(PINNED_HOST,465,timeout=20,context=ssl.create_default_context())
    code,_=c.ehlo()
    if code!=250 or not c.has_extn('auth'):
        c.close();raise RuntimeError('SMTP_HANDSHAKE')
    return c
def enroll(password,home=HOME,connector=open_smtp,protect=lambda b:dpapi(b,True)):
    password=password.replace(' ','').strip()
    if not re.fullmatch(r'[A-Za-z0-9]{16}',password):raise ValueError('APP_PASSWORD_FORMAT')
    home.mkdir(parents=True,exist_ok=True)
    dest=home/'gmail-app-password.dpapi'
    if dest.exists():raise RuntimeError('EXISTING_CREDENTIAL_PRESERVED')
    with connector() as c:
        code,_=c.login(QA_RECIPIENT,password)
        if code!=235:raise RuntimeError('AUTH_FAILED')
    encrypted=protect(password.encode('ascii'))
    with dest.open('xb') as f:f.write(encrypted)
    return {'smtp_authenticated':True,'credential_protected':True,'mail_sent':False}
def verify_mime(raw,tier):
    # Some Python versions preserve header-folding whitespace in Subject.
    m=BytesParser(policy=SMTP).parsebytes(raw)
    names=['The_Last_Checkout.pdf','The_Last_Checkout.epub']+(['The_Last_Checkout_Bonus_Dossier.pdf'] if tier=='dossier' else [])
    at=list(m.iter_attachments())
    if [a.get_filename() for a in at]!=names:raise ValueError('ATTACHMENT_SET')
    for a in at:
        if hashlib.sha256(a.get_payload(decode=True)).hexdigest()!=ASSETS[a.get_filename()][1]:raise ValueError('ATTACHMENT_HASH')
    if str(m['To'])!=QA_RECIPIENT or not str(m['Subject']).strip().startswith('[INTERNAL QA ONLY]'):raise ValueError('QA_GUARD')
    return {'sha256':hashlib.sha256(raw).hexdigest()}
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def send_qa(tier,run,*,home=HOME,connector=open_smtp,unprotect=lambda b:dpapi(b,False)):
    if tier not in TIERS or not re.fullmatch(r'[A-Za-z0-9-]{1,30}',run):raise ValueError('QA_JOB')
    kw={'product':'GejHn','code':'TEST-NOT-REDEEMABLE-'+tier.upper()} if TIERS[tier] else {}
    raw=qa_message(tier,run=run,**kw);receipt=verify_mime(raw,tier)
    m=BytesParser(policy=SMTP).parsebytes(raw);mid=str(m['Message-ID'])
    if str(m['To'])!=QA_RECIPIENT:raise ValueError('RECIPIENT')
    home.mkdir(parents=True,exist_ok=True)
    secret=unprotect((home/'gmail-app-password.dpapi').read_bytes()).decode('ascii')
    conn=sqlite3.connect(home/'internal-qa-mail.sqlite',timeout=10)
    try:
        conn.execute('CREATE TABLE IF NOT EXISTS send_intent (message_id TEXT PRIMARY KEY, tier TEXT NOT NULL, state TEXT NOT NULL, utc TEXT NOT NULL, sha256 TEXT NOT NULL)')
        conn.commit()
        # Authenticate before the irreversible DATA attempt.
        with connector() as smtp:
            code,_=smtp.login(QA_RECIPIENT,secret)
            if code!=235:raise RuntimeError('AUTH_FAILED')
            try:
                conn.execute('INSERT INTO send_intent VALUES(?,?,?,?,?)',(mid,tier,'sending',utc(),receipt['sha256']))
                conn.commit()
            except sqlite3.IntegrityError:raise RuntimeError('EXISTING_SEND_INTENT_RECONCILE')
            try:
                refused=smtp.sendmail(QA_RECIPIENT,[QA_RECIPIENT],raw)
                if refused:raise RuntimeError('SMTP_REFUSAL')
            except Exception:
                conn.execute("UPDATE send_intent SET state='uncertain' WHERE message_id=?",(mid,));conn.commit()
                raise RuntimeError('SMTP_UNCERTAIN_DO_NOT_RETRY') from None
            conn.execute("UPDATE send_intent SET state='smtp_accepted' WHERE message_id=?",(mid,));conn.commit()
        return {'tier':tier,'smtp_accepted':True,'message_id':mid,'attachment_hashes_verified':True,'inbox_verified':False,'public_release':False}
    finally:conn.close()
def main():
    import tkinter as tk
    from tkinter import messagebox
    win=tk.Tk();win.title('JayTree Vault - Gmail authentication');win.geometry('590x310')
    tk.Label(win,text='JayTree Mystery Vault - private email setup',font=('Segoe UI',15,'bold')).pack(pady=12)
    tk.Label(win,text='Use a dedicated 16-character Google app password for jaytreebooks@gmail.com.\nDo not paste your normal account password or any secret into ChatGPT.',wraplength=540,justify='left').pack(pady=8)
    v=tk.StringVar();e=tk.Entry(win,textvariable=v,show='*',width=35);e.pack(pady=8)
    status=tk.StringVar(value='Credential stays encrypted under this Windows account.')
    tk.Label(win,textvariable=status,wraplength=540,justify='left').pack(pady=8)
    def submit():
        pw=v.get();v.set('');button.configure(state='disabled');status.set('Testing authenticated Gmail TLS connection...');win.update_idletasks()
        try:
            enroll(pw);status.set('Gmail authentication verified. Credential saved locally with Windows DPAPI.');messagebox.showinfo('JayTree','Authentication passed. Tell the chat that enrollment is complete. No email was sent.')
        except Exception as err:
            status.set('Enrollment not completed: '+type(err).__name__+'. Existing credentials are preserved.')
            button.configure(state='normal')
        finally:pw=None
    button=tk.Button(win,text='Verify and securely save',command=submit);button.pack(pady=5)
    tk.Button(win,text='Close',command=win.destroy).pack()
    win.mainloop()
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--send-qa':
        print(json.dumps(send_qa(sys.argv[2],'R22-20261214')))
    elif len(sys.argv)==1:main()
    else:raise SystemExit('Unsupported invocation')
