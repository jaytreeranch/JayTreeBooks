"""Create a one-way encrypted inventory for the dedicated private cloud dispatcher."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from delivery import STORY, require
from private_adapter import free_stock


def seal(owner, target):
    def encode(data):
        return base64.b64encode(data).decode('ascii')

    def integer(n):
        return base64.urlsafe_b64encode(n.to_bytes((n.bit_length()+7)//8, 'big')).decode('ascii').rstrip('=')

    require(target['kty']=='RSA' and target['alg']=='RSA-OAEP-256' and target['e']=='AQAB')
    numbers=rsa.RSAPublicNumbers(65537,int.from_bytes(base64.urlsafe_b64decode(target['n']+'==='),'big'))
    require(numbers.n.bit_length()==3072)
    wrapping=numbers.public_key()
    info=owner.load_private_key().private_numbers()
    jwk=dict(kty='RSA',alg='RSA-OAEP-256',key_ops=['decrypt'],ext=False,n=integer(info.public_numbers.n),
             e=integer(info.public_numbers.e),d=integer(info.d),p=integer(info.p),q=integer(info.q),
             dp=integer(info.dmp1),dq=integer(info.dmq1),qi=integer(info.iqmp))
    gift=owner.story.read_bytes()
    require(hashlib.sha256(gift).hexdigest()==STORY)
    inventory=free_stock(json.loads(owner.manifest.read_text(encoding='utf-8-sig')),owner.stock_root)
    items=[]
    for name,row in sorted(inventory.items()):
        data=(owner.stock_root/(name+'.dpapi')).read_bytes()
        require(hashlib.sha256(data).hexdigest()==row['journal_hash'])
        code=owner.unprotect(bytes.fromhex(data.decode('utf-8-sig').strip())).decode('utf-16-le')
        require(3<=len(code)<=80 and code.isascii() and all(c.isalnum() or c in '_-' for c in code))
        items.append(dict(id=name,hash=row['journal_hash'],code=code))
    require(len(set(r['code'] for r in items))==10)
    raw=json.dumps(dict(jwk=jwk,stock=items,gift=encode(gift)),separators=(',',':')).encode()
    key=AESGCM.generate_key(bit_length=256)
    iv=os.urandom(12)
    data=AESGCM(key).encrypt(iv,raw,b'JayTree-MV-20261213')
    require(AESGCM(key).decrypt(iv,data,b'JayTree-MV-20261213')==raw)
    wrapped=wrapping.encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
    return json.dumps(dict(wrap=encode(wrapped),iv=encode(iv),data=encode(data)),separators=(',',':'))


if __name__=='__main__':
    from owner_runtime import Owner
    target=Path(sys.argv[1])
    data=seal(Owner(),json.loads((target/'wrap-public.json').read_text(encoding='utf-8-sig')))
    with (target/'inventory.sealed').open('xb') as out:
        out.write(data.encode())
    print('Sealed inventory',len(data),hashlib.sha256(data.encode()).hexdigest())
