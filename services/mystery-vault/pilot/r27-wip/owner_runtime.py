"""Owner-session Vault dispatcher. Never print message bodies, credentials or recipients."""
from contextlib import contextmanager
from pathlib import Path
import json, msvcrt, os, smtplib, ssl, sys, threading, time
import win32crypt
from cryptography.hazmat.primitives.serialization import load_der_private_key
from runtime_host import run

base = Path(os.environ['LOCALAPPDATA']) / 'JayTree' / 'MysteryVault'
root = base / 'Production44'


class Owner:
    journal = root / 'receipts.sqlite'
    story = root / 'gift.zip'
    manifest = root / 'inventory.json'
    stock_root = base / 'R26PilotInventory'
    sender = 'jaytreebooks@gmail.com'
    checked_until = 0

    @contextmanager
    def exclusive_lease(self):
        with (root / 'delivery.lock').open('a+b') as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            yield

    @staticmethod
    def unprotect(data):
        return win32crypt.CryptUnprotectData(data, None, None, None, 1)[1]

    def load_private_key(self):
        return load_der_private_key(self.unprotect((root / 'private.dpapi').read_bytes()), None)

    def password(self):
        return self.unprotect((base / 'SMTP' / 'gmail-app-password.dpapi').read_bytes()).decode('ascii')

    def dispatch_token(self):
        return self.unprotect((root / 'dispatch.dpapi').read_bytes()).decode('ascii')

    def transport_ready(self):
        if time.monotonic() >= self.checked_until:
            with smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=12, context=ssl.create_default_context()) as mail:
                if mail.login(self.sender, self.password())[0] != 235:
                    return False
            self.checked_until = time.monotonic() + 900
        return True


class Stop:
    def __init__(self, once):
        self.once = once
        self.signal = threading.Event()

    def is_set(self):
        return self.signal.is_set() or (root / 'pause').exists()

    def wait(self, seconds):
        self.signal.wait(seconds)

    def report(self, state):
        path = root / 'status.tmp'
        path.write_text(json.dumps(dict(state=state, timestamp=int(time.time()))))
        path.replace(root / 'status.json')
        if self.once:
            print(state)
            self.signal.set()


if __name__ == '__main__':
    if sys.argv[1:] not in (['--once'], ['--serve']):
        raise SystemExit(2)
    stop = Stop(sys.argv[1] == '--once')
    run(Owner(), stop, stop.report)
