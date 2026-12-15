param([ValidateRange(1,2)][int]$MaxJobs=2)
$ErrorActionPreference='Stop';$ProgressPreference='SilentlyContinue'
$base='https://jaytree-mystery-vault-qa.jaytreebooks.workers.dev'
$lock=[Threading.Mutex]::new($false,'Local\JayTreeMysteryVaultR25Dispatcher')
$owned=$false;$ptr=[IntPtr]::Zero
try{
 try{$owned=$lock.WaitOne(0)}catch [Threading.AbandonedMutexException]{$owned=$true}
 if(!$owned){throw 'Existing dispatcher active'}
 $f=Join-Path $env:LOCALAPPDATA 'JayTree\MysteryVault\R25Dispatch\token.dpapi'
 $s=(Get-Content $f -Raw).Trim()|ConvertTo-SecureString
 $ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
 $headers=@{Authorization=('Bearer '+[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr))}
 function Call($path,$body){
  Invoke-RestMethod -Uri ($base+$path) -Method POST -Headers $headers -ContentType 'application/json' -Body (ConvertTo-Json -InputObject $body -Depth 6 -Compress) -TimeoutSec 20
 }
 function Deliver($job,$mode){
  if(!$job.id -or $job.state -ne 'sending'){throw 'Claim invalid'}
  $raw=(ConvertTo-Json -InputObject $job -Compress -Depth 6)|python -B (Join-Path $PSScriptRoot 'deliver.py') $mode
  if($LASTEXITCODE -ne 0){$r=@{id=$job.id;state='uncertain';receipt=$null}}else{$r=$raw|ConvertFrom-Json}
  if($r.id -ne $job.id -or $r.state -notin @('sent','uncertain')){throw 'Local receipt mismatch'}
  $settle=Call '/dispatch/settle' @{id=$r.id;state=$r.state;receipt=$r.receipt}
  if($settle.state -ne $r.state){throw 'Cloud receipt mismatch'}
  [pscustomobject]@{tier=$job.tier;mode=$mode;state=$r.state;inboxVerified=($r.state -eq 'sent');cloudSettled=$true}|ConvertTo-Json -Compress
 }
 $health=Invoke-RestMethod -Uri ($base+'/health') -TimeoutSec 15
 if($health.version -ne 'R25' -or $health.open -ne $false){throw 'Release gate mismatch'}
 $prior=Call '/dispatch/reconcile' @{}
 foreach($j in $prior.jobs){Deliver $j 'reconcile'}
 for($n=0;$n -lt $MaxJobs;$n++){
  $r=Call '/dispatch/claim' @{}
  if(!$r.job){break}
  Deliver $r.job 'send'
 }
 $check=Call '/dispatch/reconcile' @{}
 if(@($check.jobs).Count -ne 0){throw 'Unreconciled sending state'}
 [pscustomobject]@{boundedCycleComplete=$true;unreconciled=0;publicRelease=$false}|ConvertTo-Json -Compress
}finally{
 if($ptr -ne [IntPtr]::Zero){[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)}
 if($owned){$lock.ReleaseMutex()};$lock.Dispose()
}
