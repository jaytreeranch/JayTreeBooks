param([Parameter(Mandatory=$true)][ValidateSet(15,20,25,100)][int]$Tier)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root=[System.Windows.Automation.AutomationElement]::RootElement;$ch=[System.Windows.Automation.TreeScope]::Children;$ts=[System.Windows.Automation.TreeScope]::Descendants;$c=[System.Windows.Automation.Condition]::TrueCondition
$stock=Join-Path $env:LOCALAPPDATA 'JayTree\MysteryVault\R26PilotInventory'
$prod='Second Draft - Audiobook narrated by Vivian Arlow'
$w=$null
function Unique($r,$name,$type){$x=@($r.FindAll($ts,$c)|Where-Object {$_.Current.Name.Trim() -eq $name -and $_.Current.ControlType.ProgrammaticName -eq $type});if($x.Count -ne 1){throw "Control $name mismatch"};$x[0]}
function Open-Seller{
 $before=@($root.FindAll($ch,$c)|Where-Object {$_.Current.ClassName -eq 'Chrome_WidgetWin_1'}|ForEach-Object{$_.Current.NativeWindowHandle})
 Start-Process 'chrome.exe' -ArgumentList '--new-window','https://payhip.com/dashboard';Start-Sleep 3
 $n=@($root.FindAll($ch,$c)|Where-Object {$_.Current.ClassName -eq 'Chrome_WidgetWin_1' -and $_.Current.NativeWindowHandle -notin $before -and $_.Current.Name -eq 'Dashboard - Payhip - Google Chrome'});if($n.Count -ne 1){throw 'Dashboard mismatch'};$script:w=$n[0]
 (Unique $w 'Marketing' 'ControlType.Hyperlink').GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke();Start-Sleep 2
}
function Close-Seller{if($w){$h=$w.Current.NativeWindowHandle;$w.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern).Close();Start-Sleep -Milliseconds 500;if(@($root.FindAll($ch,$c)|Where-Object {$_.Current.NativeWindowHandle -eq $h}).Count -ne 0){throw 'Task browser closure not verified'};$script:w=$null}}
function Modal{$m=$w.FindFirst($ts,(New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::AutomationIdProperty,'add-coupon-modal')));if(!$m){throw 'Modal missing'};$m}
function Choose($label,$option){$x=Unique (Modal) $label 'ControlType.ComboBox';$x.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand();Start-Sleep -Milliseconds 400;$o=Unique $w $option 'ControlType.TreeItem';$o.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select();Start-Sleep -Milliseconds 400}
function Rows{
 $doc=Unique $w 'Marketing - Payhip' 'ControlType.Document';$a=@($doc.FindAll($ts,$c));$out=@()
 for($i=5;$i -lt $a.Count-5;$i++){
  if($a[$i].Current.ControlType.ProgrammaticName -ne 'ControlType.Text' -or $a[$i+4].Current.Name -ne 'Edit'){continue}
  $pct=$a[$i-5].Current.Name;if($pct -notmatch '^(\d+)% off$'){continue};$num=[int]$Matches[1];$code=$a[$i].Current.Name
  if($code -notmatch '^[A-Za-z0-9_-]{4,64}$'){continue}
  $out+=[pscustomobject]@{code=$code;percent=$num;product=$a[$i-3].Current.Name;use=($a[$i+1].Current.Name -replace '\s','')}
 };return $out
}
try{
 $intent=Join-Path $stock "tier-$Tier-intent.json";if(Test-Path $intent){throw 'Existing batch intent: reconcile before retry'}
 Open-Seller;$old=@(Rows);if($old.Count -lt 23){throw 'Unexpected seller baseline'}
 (Unique $w 'Add Coupon Code' 'ControlType.Hyperlink').GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke();Start-Sleep 1
 Choose 'Total order amount' 'Specific product'
 $combo=@((Modal).FindAll($ts,$c)|Where-Object {$_.Current.ControlType.ProgrammaticName -eq 'ControlType.ComboBox'}|ForEach-Object{$_.Current.Name});if($combo[1] -ne $prod){Choose $combo[1] $prod}
 foreach($name in @('Limit the total number of times this coupon can be used','Bulk create coupons (?)')){$x=Unique (Modal) $name 'ControlType.CheckBox';$t=$x.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern);if($t.Current.ToggleState -eq 'Off'){$t.Toggle()};Start-Sleep -Milliseconds 350}
 for($i=1;$i -le 3;$i++){$ed=@((Modal).FindAll($ts,$c)|Where-Object {$_.Current.ControlType.ProgrammaticName -eq 'ControlType.Edit'});if($ed.Count -ne 4){throw 'Bulk fields mismatch'};$ed[$i].GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue(@('',"$Tier",'1','10')[$i]);Start-Sleep -Milliseconds 300}
 $m=Modal;$all=@($m.FindAll($ts,$c));$combo=@($all|Where-Object {$_.Current.ControlType.ProgrammaticName -eq 'ControlType.ComboBox'}|ForEach-Object{$_.Current.Name});if(($combo -join '|') -ne "Specific product|$prod|Percentage discount"){throw 'Scope mismatch'}
 $ed=@($all|Where-Object {$_.Current.ControlType.ProgrammaticName -eq 'ControlType.Edit'});$actual=@($ed|ForEach-Object{$_.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value});if(($actual[1..3] -join '|') -ne "$Tier|1|10"){throw 'Readback mismatch'}
 foreach($name in @('Limit the total number of times this coupon can be used','Bulk create coupons (?)')){if((Unique $m $name 'ControlType.CheckBox').GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern).Current.ToggleState -ne 'On'){throw 'Toggle mismatch'}}
 [pscustomobject]@{tier=$Tier;count=10;scope=$prod;limit=1;preexistingEncryptedCodes=@($old|ForEach-Object{ConvertFrom-SecureString (ConvertTo-SecureString $_.code -AsPlainText -Force)});state='intent';utc=[DateTime]::UtcNow.ToString('o')}|ConvertTo-Json -Depth 4|Set-Content $intent
 $create=@($all|Where-Object {$_.Current.ControlType.ProgrammaticName -eq 'ControlType.Hyperlink' -and $_.Current.Name -match 'Create Coupon Now'});if($create.Count -ne 1){throw 'Create mismatch'}
 $create[0].GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke();Start-Sleep 3;Close-Seller;Open-Seller
 $new=@(Rows|Where-Object {$_.code -notin @($old|ForEach-Object code)})
 $match=@($new|Where-Object {$_.percent -eq $Tier -and $_.product -eq $prod -and $_.use -eq '0/1'})
 if($new.Count -ne 10 -or $match.Count -ne 10){[pscustomobject]@{tier=$Tier;newRows=$new.Count;matched=$match.Count;state='RECONCILE'}|ConvertTo-Json -Compress;throw 'Bulk receipt mismatch; no retry'}
 $i=0;foreach($row in $match){$i++;$f=Join-Path $stock ("tier-$Tier-"+$i.ToString('000')+'.dpapi');if(Test-Path $f){throw 'Existing stock'};ConvertFrom-SecureString (ConvertTo-SecureString $row.code -AsPlainText -Force)|Set-Content $f}
 [pscustomobject]@{tier=$Tier;verified=10;encrypted=10;state='VERIFIED'}|ConvertTo-Json -Compress
}finally{Close-Seller}
