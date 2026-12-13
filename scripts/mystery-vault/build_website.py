"""Build real website-facing UI from owner-approved R9A. No provider or public release."""
from pathlib import Path
import re,hashlib,json
R=Path(__file__).resolve().parent
old=R.parent/'R9A_MotionFix_20261213'/'MysteryVault-R9A-PrivateReview.html'
s=old.read_text(encoding='utf-8-sig')
s=re.sub(r'<script>.*?</script>','<script src="mystery-vault.js" defer></script>',s,flags=re.S)
s=s.replace('<title>','<meta name="robots" content="noindex,nofollow"><title>',1)
s=s.replace('PRIVATE PREVIEW &middot; No real entry, email, coupon or prize. Proposed odds shown.','The vault is currently closed while reward delivery is verified.')
s=s.replace('<div class="notice">','<div class="notice" id="serviceStatus" role="status">',1)
s=s.replace('Unlock the Mystery Vault. Every eligible entry receives a mystery download, with a chance to win a full audiobook.','Unlock the Mystery Vault. Every eligible entry receives the complete short mystery The Last Checkout in PDF and EPUB, plus a chance at an additional reward.')
s=s.replace('<label for="outcome">Private test outcome</label><select id="outcome"><option value="random">Random demonstration (weighted)</option></select><button id="spin" type="button">SPIN THE VAULT - 7.6 SECONDS</button>', '''<form id="entry" hidden><label for="email">Your email address</label><input id="email" type="email" autocomplete="email" required maxlength="254"><label class="sound"><input id="consent" type="checkbox"> Send me JayTree Case Files newsletters (optional)</label><button id="request" type="submit">REQUEST ENTRY</button></form><button id="spin" type="button" disabled>VAULT CLOSED</button>''')
s=s.replace('Full animation enabled for this private review.','Choose full animation or instant reveal.')
s=s.replace('A mystery download for every eligible entry. Additional rewards:','The complete short story for every eligible entry. Chances of each outcome:')
s=s.replace('Private preview only.','The vault is not accepting entries yet.')
s=s.replace('Actual rewards must be assigned by a verified server and delivered by email. Free alternative entry, eligibility, consent and official rules remain release gates.','No purchase required. Newsletter consent is optional. One entry per eligible reader. Full terms must be available before entries open.')
s=s.replace('<a href="../R7_AudioAndFulfillment/MysteryVault-V5-R7-PrivateReview.html">Original cinematic vault puzzle (private)</a>','<a href="case-files.html">Explore JayTree Case Files</a> � <a href="privacy.html">Privacy</a> � <a href="home-v2.html">JayTree Books</a>')
s=s.replace('</style>','[hidden]{display:none!important}#entry{display:grid;gap:10px}#email{width:100%;min-width:0;padding:12px;background:#10181c;color:#f4e8ce;border:1px solid #b39462;border-radius:5px}#serviceStatus{overflow-wrap:anywhere}a:focus-visible,button:focus-visible,input:focus-visible{outline:2px solid #f2cd7d;outline-offset:3px}</style>')
assert 'id="outcome"' not in s and 'Math.random' not in s and 'id="entry"' in s and 'id="serviceStatus"' in s
(R/'mystery-vault.html').write_text(s,encoding='utf-8')
print(json.dumps({'html_sha256':hashlib.sha256(s.encode()).hexdigest(),'source':old.name,'release_authorized':False}))
