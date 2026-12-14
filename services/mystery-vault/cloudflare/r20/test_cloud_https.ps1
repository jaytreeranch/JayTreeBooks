param([ValidateSet('first','second','exhaustion')][string]$Phase='first')
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$base='https://jaytree-mystery-vault-qa.jaytreebooks.workers.dev'
$d=Join-Path $env:LOCALAPPDATA 'JayTree\MysteryVault\R20QA\token.dpapi'
$ss=(Get-Content $d -Raw).Trim()|ConvertTo-SecureString
$ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($ss)
try {
$headers=@{Authorization=('Bearer '+[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr))}
$run=[guid]::NewGuid().ToString('N').Substring(0,12)
function Call($path,$body=$null,[int]$expected=200,[bool]$auth=$true) {
 $args=@{Uri=($base+$path);TimeoutSec=15;ErrorAction='Stop'}
 if($auth){$args.Headers=$headers}
 if($null -ne $body){$args.Method='POST';$args.ContentType='application/json';$args.Body=ConvertTo-Json -InputObject $body -Compress -Depth 5}
 try{$r=Invoke-RestMethod @args;if($expected -ne 200){throw "Expected rejection $path"};return $r}catch{
  if($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq $expected){return $null}
  $status=if($_.Exception.Response){[int]$_.Exception.Response.StatusCode}else{0};throw "HTTP failure $path status=$status expected=$expected"
 }
}
function Assert($ok,$label){if(!$ok){throw "Assertion failed $label"}}
function With($s,$fields){$b=@{session=$s.session;csrf=$s.csrf};foreach($k in $fields.Keys){$b[$k]=$fields[$k]};return $b}
function Confirm($label){
 $s=Call '/qa/session' @{};$b=With $s @{email="$run-$label@example.invalid";consent=$false}
 $a=Call '/qa/entry' $b;Assert ($a.state -eq 'pending') 'pending'
 $null=Call '/qa/spin' (With $s @{}) 409
 $c=Call '/qa/confirm' (With $s @{proof=$a.fixtureProof});Assert ($c.state -eq 'confirmed') 'confirmed'
 $null=Call '/qa/confirm' (With $s @{proof=$a.fixtureProof}) 409
 return $s
}
function Test-Tier($tier,$draw){
 $s=Confirm $tier
 if($tier -eq 'audiobook'){
   Add-Type -AssemblyName System.Net.Http
   $client=New-Object Net.Http.HttpClient
   try{
     $client.DefaultRequestHeaders.Authorization=[Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer',$headers.Authorization.Substring(7))
     $tasks=@();for($i=0;$i -lt 12;$i++){$body=ConvertTo-Json -InputObject (With $s @{fixtureDraw=$draw}) -Compress;$content=[Net.Http.StringContent]::new($body,[Text.Encoding]::UTF8,'application/json');$tasks+= $client.PostAsync($base+'/qa/spin',$content)}
     $results=@(foreach($task in $tasks){$res=$task.GetAwaiter().GetResult();Assert ($res.IsSuccessStatusCode) 'concurrent response';$v=$res.Content.ReadAsStringAsync().GetAwaiter().GetResult()|ConvertFrom-Json;Assert ($v.outcome -eq 'audiobook' -and $v.recorded) 'same outcome';$v})
     Assert ($results.Count -eq 12) 'concurrent count';$a=$results[0]
   }finally{$client.Dispose()}
 }else{$a=Call '/qa/spin' (With $s @{fixtureDraw=$draw})}
 Assert ($a.outcome -eq $tier -and $a.storyIncluded -and $a.recorded) 'outcome'
 Assert (!$a.PSObject.Properties['code']) 'no coupon leak'
 $replay=Call '/qa/spin' (With $s @{fixtureDraw=0});Assert ($replay.outcome -eq $tier) 'replay'
 $j=Call '/qa/claim' (With $s @{});Assert ($j.reward.tier -eq $tier -and $j.reward.story_hash -eq 'eb956562cd2347b2112077582a1bdaf3c0b07c32f1733913fad21e9a5db31e9f') 'asset'
 Assert ([bool]$j.reward.dossier_hash -eq ($tier -eq 'dossier')) 'dossier'
 if($tier -in @('story','dossier')){Assert (!$j.reward.code) 'no coupon'}else{Assert ($j.reward.code -like 'TEST-NOT-REDEEMABLE-*') 'fixture coupon'}
 $null=Call '/qa/claim' (With $s @{}) 409
 if($tier -eq 'dossier'){$null=Call '/qa/settle' (With $s @{state='uncertain'});$null=Call '/qa/claim' (With $s @{}) 409;$a=Call '/qa/spin' (With $s @{});Assert ($a.delivery -eq 'pending') 'uncertain no resend'}else{$null=Call '/qa/settle' (With $s @{state='sent';receipt="fixture-r20-$tier"});$a=Call '/qa/spin' (With $s @{});Assert ($a.delivery -eq 'sent') 'receipt'}
 "PASS $tier atomic award/outbox/replay"+$(if($tier -eq 'audiobook'){' (12 competing requests)'})
}
if($Phase -eq 'first'){
 $h=Call '/health' $null 200 $false;Assert ($h.version -eq 'R20' -and !$h.open -and $h.databaseReady) 'health'
 $null=Call '/api/mystery-vault/spin' @{} 405 $false
 $null=Call '/qa/session' @{} 404 $false
 'PASS public HOLD and unauthorized QA denial'
 $s=Call '/qa/session' @{};$null=Call '/qa/entry' (With $s @{email='not-fixture@example.test';consent=$false}) 409
 'PASS fixture-only address guard'
 Test-Tier 'story' 0;Test-Tier 'ten' 25;Test-Tier 'fifteen' 55;Test-Tier 'twenty' 75
}elseif($Phase -eq 'second'){
 Test-Tier 'twentyfive' 87;Test-Tier 'dossier' 94;Test-Tier 'audiobook' 98
}else{
 foreach($label in @('extra1','extra2')){$s=Confirm $label;$a=Call '/qa/spin' (With $s @{fixtureDraw=98});Assert ($a.outcome -eq 'audiobook') 'last stock'}
 $s=Confirm 'stock-depleted';$null=Call '/qa/spin' (With $s @{fixtureDraw=0}) 409
 'PASS all-tier exhaustion closure without reroll'
}
}finally{[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)}
