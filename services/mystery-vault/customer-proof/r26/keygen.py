import os,json,hashlib,secrets,sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
import base64
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'R22_GmailTransport_20261214'))
from gmail_transport import dpapi
d=Path(os.environ['LOCALAPPDATA'])/'JayTree'/'MysteryVault'/'R26Proof'
d.mkdir(parents=True,exist_ok=True)
assert not (d/'rsa.dpapi').exists() and not (d/'token.dpapi').exists()
k=rsa.generate_private_key(public_exponent=65537,key_size=4096)
raw=k.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
(d/'rsa.dpapi').write_bytes(dpapi(raw,True))
t=secrets.token_hex(32);(d/'token.dpapi').write_bytes(dpapi(t.encode(),True))
def b64(n):return base64.urlsafe_b64encode(n.to_bytes((n.bit_length()+7)//8,'big')).decode().rstrip('=')
p=k.public_key().public_numbers()
print(json.dumps({'publicKey':{'kty':'RSA','n':b64(p.n),'e':b64(p.e),'alg':'RSA-OAEP-256','ext':True,'key_ops':['encrypt']},'authHash':hashlib.sha256(t.encode()).hexdigest()}))
