from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,re
for rate,count in [('10',14),('15',13),('20',13),('25',14)]:
 with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
  url=Path('merch.html').resolve().as_uri()+'?vault='+rate
  dom=subprocess.check_output([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless','--no-first-run','--disable-background-networking','--user-data-dir='+tmp,'--dump-dom',url],stderr=subprocess.DEVNULL).decode()
  cards=re.findall('<article [^>]*class="merch-card"[^>]*>',dom)
  shown=[x for x in cards if 'hidden' not in x]
  print(rate,len(shown),flush=True)
  assert len(shown)==count and ('Mystery Vault |' in dom)==(rate!='25')
  assert any('Hoodie' in x for x in shown)==(count==14)
