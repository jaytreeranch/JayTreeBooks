$ErrorActionPreference='Stop';$ProgressPreference='SilentlyContinue'
$base='https://jaytree-mystery-vault-qa.jaytreebooks.workers.dev'
$f=Join-Path $PSScriptRoot 'deliver.py'
$lock=[Threading.Mutex]::new($false,'Local\JayTreeVaultR26Acceptance');$held=$false
try{
 $held=$lock.WaitOne(0);if(!$held){throw 'Another test active'}
 $key=python -B $f token-local
 if($LASTEXITCODE -ne 0 -or $key -notmatch '^[0-9a-f]{64}$'){throw 'Local token unavailable'}
 $headers=@{Authorization=('Bearer '+$key)}
 function Call($path,$body=@{},$expected=200){
  try{$r=Invoke-RestMethod -Uri ($base+$path) -Method POST -Headers $headers -ContentType 'application/json' -Body (ConvertTo-Json -InputObject $body -Depth 6 -Compress) -TimeoutSec 20
   if($expected -ne 200){throw 'Expected denial'};return $r
  }catch{if($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq $expected){return $null};throw "Request failed $path expected=$expected"}
 }
 function Check($ok,$msg){if(!$ok){throw "QC $msg"}}
 function With($s,$data=@{}){$b=@{session=$s.session;csrf=$s.csrf};foreach($k in $data.Keys){$b[$k]=$data[$k]};return $b}
 function Deliver($expected){
  $claim=Call '/accept/claim';$j=$claim.job;Check ($j.kind -eq $expected) 'claim kind'
  $out=(ConvertTo-Json -InputObject $j -Depth 6 -Compress)|python -B $f send
  $r=$out|ConvertFrom-Json
  if($LASTEXITCODE -ne 0 -or $r.state -ne 'sent'){$null=Call '/accept/settle' @{id=$j.id;state='uncertain'};throw 'Delivery failed'}
  $s=Call '/accept/settle' @{id=$j.id;state='sent';receipt=$r.receipt};Check ($s.state -eq 'sent') 'settlement'
  return $r
 }
 $health=Invoke-RestMethod ($base+'/health') -TimeoutSec 15;Check ($health.version -eq 'R26' -and !$health.open) 'closed gate'
 $existing=Call '/accept/reconcile';Check (@($existing.jobs).Count -eq 0) 'no previous in-flight jobs'
 $s=Call '/accept/session';$other=Call '/accept/session'
 $null=Call '/accept/entry' (With $other @{email='invalid@example.invalid';marketingConsent=$false}) 409
 $null=Call '/accept/spin' (With $s) 409
 $entry=Call '/accept/entry' (With $s @{email='jaytreebooks@gmail.com';marketingConsent=$false})
 Check ($entry.state -eq 'pending' -and !$entry.PSObject.Properties['proof']) 'no client proof'
 $null=Call '/accept/entry' (With $other @{email='jaytreebooks@gmail.com';marketingConsent=$true}) 409
 'PASS entry, optional consent, duplicate rate and spin-before-confirm denial'
 $mail=Deliver 'confirmation';Check ($mail.inbox_verified -and $mail.proof -match '^[0-9a-f]{64}$') 'real inbox proof'
 $null=Call '/accept/confirm' (With $other @{proof=$mail.proof}) 409
 $null=Call '/accept/confirm' (With $s @{proof=('0'*64)}) 409
 $confirm=Call '/accept/confirm' (With $s @{proof=$mail.proof});Check ($confirm.state -eq 'confirmed') 'actual proof'
 $null=Call '/accept/confirm' (With $s @{proof=$mail.proof}) 409
 'PASS authenticated SMTP confirmation email, inbox readback, wrong/session-bound/replayed proof denial'
 $award=Call '/accept/spin' (With $s);Check ($award.outcome -eq 'story' -and $award.recorded -and $award.delivery -eq 'pending') 'recorded'
 $a=Call '/accept/spin' (With $s);Check ($a.outcome -eq 'story' -and $a.recorded) 'idempotent award'
 $reward=Deliver 'reward';Check ($reward.inbox_verified -and $reward.hashes_verified) 'received assets'
 $a=Call '/accept/spin' (With $s);Check ($a.delivery -eq 'sent') 'cloud receipt'
 $end=Call '/accept/claim';Check (!$end.job) 'queue drained'
 'PASS real reward delivery, attachment SHA-256, cloud receipt, replay and empty queue'
 'R26 internal customer-style acceptance PASS; public gate remains closed'
}finally{if($held){$lock.ReleaseMutex()};$lock.Dispose()}
