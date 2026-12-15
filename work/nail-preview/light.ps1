param([switch]$Baseline,[ValidateSet('tumtara','c1m2_streets')][string]$Map='tumtara',[string]$Run='trial')
$ErrorActionPreference='Stop'
$project=(Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$game='D:\steam\steamapps\common\Left 4 Dead 2'
$content=Join-Path $game 'left4dead2'
$list=Join-Path $content 'addonlist.txt'
$fixture=Join-Path $content 'scripts\vscripts\claude_tc5b5_qa.nut'
$installed=Join-Path $content 'addons\Claude_TC5B5_qa.vpk'
$console=Join-Path $content 'console.log'
$shots=Join-Path $PSScriptRoot "$Run-$Map"
$dir=Split-Path -Parent $fixture
$made=!(Test-Path -LiteralPath $dir)
if ((Get-Process left4dead2 -ErrorAction SilentlyContinue) -or (Test-Path -LiteralPath $fixture) -or (Test-Path -LiteralPath $installed)) {throw 'A game or test fixture is already active.'}
$files=@{}
foreach($f in @($list,(Join-Path $content 'cfg/config.cfg'))){
 if(Test-Path -LiteralPath $f){$files[$f]=[IO.File]::ReadAllBytes($f)}
}
$encoded=[Text.Encoding]::Latin1.GetString($files[$list])
$isolated=[regex]::Replace($encoded,'(?mi)^([\t ]*"[^"]+[.]vpk"[\t ]+")1(")','${1}0${2}')
$mapLink=Get-ChildItem -LiteralPath (Join-Path $content 'addons') -File | Where-Object { $_.LinkTarget -match 'Ultimate Mod Testing and Reviewing Area - Main Files' } | Select-Object -First 1
if($Map -eq 'tumtara'){
 if(!$mapLink){throw 'Missing TUMTaRA'}
 $isolated=[regex]::Replace($isolated,'(?mi)^([\t ]*"'+[regex]::Escape($mapLink.Name)+'"[\t ]+")0(")','${1}1${2}')
}
$variants=[ordered]@{}
if($Baseline){$variants['original']=Join-Path $project 'work/forearm-twist/Claude_Rochelle_Twist.vpk'}
else{$variants['material']=Join-Path $PSScriptRoot 'Claude_Rochelle_Rose_Pearl.vpk'}
$created=[Collections.Generic.List[string]]::new()
$port=49410
$nonce=[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
function Mark([long]$offset,[string]$key,[int]$seconds=14){
 $deadline=[datetime]::UtcNow.AddSeconds($seconds)
 do{
   if(Test-Path -LiteralPath $console){
     $stream=[IO.File]::Open($console,'Open','Read','ReadWrite')
     try {
       $stream.Position=$offset
       $reader=[IO.StreamReader]::new($stream)
       try {$text=$reader.ReadToEnd()}finally{$reader.Dispose()}
     }finally{$stream.Dispose()}
     if($text.Contains($key)){return $text}
   }
   Start-Sleep -Milliseconds 45
 }while([datetime]::UtcNow -lt $deadline)
 throw "Missing game marker: $key"
}
function Snap([string]$tag){
 $offset=(Get-Item -LiteralPath $console).Length
 $key='claude_tc5b5_'+[guid]::NewGuid().ToString('N').Substring(0,9)
 $f=Join-Path $content "screenshots/$key.jpg"
 $created.Add($f)
 $writer.WriteLine("jpeg $key 98")
 $null=Mark $offset "screenshots/$key.jpg" 8
 Copy-Item -LiteralPath $f -Destination (Join-Path $shots "$stage-$tag.jpg") -Force
}
function Read-State([string]$tag){
 $offset=(Get-Item -LiteralPath $console).Length
 $writer.WriteLine('script ClaudeTCState("'+$tag+'")')
 $msg=Mark $offset "CLAUDE_TC5B5 $tag " 4
 ($msg -split '\r?\n' | Where-Object {$_ -like "CLAUDE_TC5B5 $tag *"} | Select-Object -Last 1)
}
$code=@"
::ClaudeTCState <- function(tag) {
 local p=GetListenServerHost();local w=p.GetActiveWeapon();
 if(w==null){printl("CLAUDE_TC5B5 "+tag+" none");return;}
 local view=NetProps.GetPropEntityArray(p,"m_hViewModel",0);
 local mdl=view==null?"unknown":view.GetModelName();
 local v=p.GetVelocity();local o=p.GetOrigin();
 printl(format("CLAUDE_TC5B5 %s %d %s %s %d %s %s %d %d %d %d",tag,NetProps.GetPropInt(p,"m_survivorCharacter"),p.GetModelName(),w.GetClassname(),w.Clip1(),w.GetModelName(),mdl,v.Length2D().tointeger(),o.x.tointeger(),o.y.tointeger(),o.z.tointeger()));
};
::ClaudeTCSelect <- function() {
 local p=GetListenServerHost();
 NetProps.SetPropInt(p,"m_survivorCharacter",1);
 p.SetModel("models/survivors/survivor_producer.mdl");
};
"@
if(!(Get-Process -Name steam -ErrorAction SilentlyContinue)){
 Start-Process -FilePath 'D:/steam/steam.exe' -ArgumentList '-silent' -WindowStyle Hidden
 Start-Sleep -Seconds 6
}
try {
 if($made){New-Item -ItemType Directory -Path $dir -Force | Out-Null}
 New-Item -ItemType Directory -Path $shots -Force | Out-Null
 [IO.File]::WriteAllText($fixture,$code,[Text.Encoding]::ASCII)
 foreach($stage in $variants.Keys){
   [IO.File]::WriteAllText($list,$isolated,[Text.Encoding]::Latin1)
   Copy-Item -LiteralPath $variants[$stage] -Destination $installed -Force
   "$stage VPK SHA256 $((Get-FileHash -LiteralPath $installed).Hash)"
   $offset=if(Test-Path -LiteralPath $console){(Get-Item -LiteralPath $console).Length}else{0L}
   $launch="-novid -nojoy -insecure -windowed -w 1280 -h 720 -condebug -noworkshop -ip 127.0.0.1 -netconport $port -netconpassword $nonce +sv_lan 1 +map $Map singleplayer"
   $process=Start-Process -FilePath (Join-Path $game 'left4dead2.exe') -WorkingDirectory $game -ArgumentList $launch -PassThru -WindowStyle Hidden
   $connection=$null
   try{
     $null=Mark $offset 'Receiving uncompressed update from server' 48
     Start-Sleep -Milliseconds 2100
     for($attempt=0;$attempt -lt 10 -and !$connection;$attempt++){
       try{$connection=[Net.Sockets.TcpClient]::new('127.0.0.1',$port)}catch{Start-Sleep -Milliseconds 450}
     }
     if(!$connection){throw 'Local console unavailable'}
     $writer=[IO.StreamWriter]::new($connection.GetStream(),[Text.Encoding]::ASCII)
     $writer.AutoFlush=$true
     $writer.WriteLine("PASS $nonce")
     $writer.WriteLine('echo CLAUDE_TC_READY')
     $null=Mark $offset 'CLAUDE_TC_READY' 9
     if($Map -eq 'c1m1_hotel'){$null=Mark $offset 'Initiating Reserved Wanderers' 32}
     Start-Sleep -Milliseconds 1800
     $writer.WriteLine('sv_cheats 1; ent_fire @director FinishIntro; ent_fire point_viewcontrol_survivor Disable')
     Start-Sleep -Milliseconds 850
     $writer.WriteLine('sb_takecontrol Rochelle')
     Start-Sleep -Milliseconds 2000
     $writer.WriteLine('director_stop; nb_stop 1; sv_infinite_ammo 0; setang 7 180 0; firstperson; r_drawviewmodel 1; cl_viewmodelfovsurvivor 72; cc_subtitles 0; closecaption 0; hidehud 4; hideconsole; mat_fullbright 0; god 1; script_execute claude_tc5b5_qa')
     if($Map -eq 'c1m1_hotel'){$writer.WriteLine('setpos 600 5800 2850; setang 7 165 0; mat_fullbright 0')}
     Start-Sleep -Milliseconds 750
     $writer.WriteLine('script ClaudeTCSelect()')
     Start-Sleep -Milliseconds 350
     if($Map -eq 'tumtara'){
       $writer.WriteLine('setpos 1460 -315 -55; setang 7 180 0; cl_viewmodelfovsurvivor 60')
       Start-Sleep -Milliseconds 400
       $writer.WriteLine('give handinspector; slot2; use weapon_melee')
       Start-Sleep -Milliseconds 1780
       $state=Read-State 'hands'
       $state
       if($state -notmatch ' 1 models/survivors/survivor_producer.mdl weapon_melee .*v_Hand_Inspect'){throw 'Hand inspector not loaded'}
       Snap 'spread'
       $writer.WriteLine('cl_viewmodelfovsurvivor 43')
       Start-Sleep -Milliseconds 250
       Snap 'nails'
       $writer.WriteLine('cl_viewmodelfovsurvivor 60')
       $writer.WriteLine('+attack')
       Start-Sleep -Milliseconds 230
       $writer.WriteLine('-attack')
       Start-Sleep -Milliseconds 900
       Snap 'open'
       foreach($angle in @(180,0,90)){
         $writer.WriteLine("setang 7 $angle 0; cl_viewmodelfovsurvivor 60")
         Start-Sleep -Milliseconds 930
         Snap "hands-$angle"
       }
       $writer.WriteLine('give first_aid_kit; slot4; use weapon_first_aid_kit')
       Start-Sleep -Milliseconds 2000
       Snap 'medkit'
       $writer.WriteLine('give adrenaline; slot5; use weapon_adrenaline')
       Start-Sleep -Milliseconds 2000
       Snap 'adrenaline'
     } else {
       $writer.WriteLine('setpos 2614 5109 448; setang 15 0 0; give first_aid_kit; slot4; use weapon_first_aid_kit; cl_viewmodelfovsurvivor 57')
       Start-Sleep -Milliseconds 2200
       $state=Read-State 'indoors'
       $state
       if($state -notmatch ' 1 models/survivors/survivor_producer.mdl weapon_first_aid_kit '){throw 'Medical kit not equipped'}
       $writer.WriteLine('setang 15 0 0')
       Start-Sleep -Milliseconds 500
       Snap 'indoor'
       $writer.WriteLine('impulse 100')
       Start-Sleep -Milliseconds 900
       Snap 'flashlight'
     }
     $writer.WriteLine('quit')
   } finally {
     if($connection){$connection.Dispose()}
     if(!$process.WaitForExit(3900)){Stop-Process -Id $process.Id; $null=$process.WaitForExit(3200)}
   }
 }
} finally {
 foreach($path in $files.Keys){[IO.File]::WriteAllBytes($path,$files[$path])}
 foreach($path in @($installed,$fixture)+$created.ToArray()){if(Test-Path -LiteralPath $path){Remove-Item -LiteralPath $path -Force}}
 if($made -and (Test-Path -LiteralPath $dir) -and !(Get-ChildItem -LiteralPath $dir -Force | Select-Object -First 1)){
    [IO.Directory]::Delete($dir,$false)
 }
 foreach($path in $files.Keys){
   if((Get-FileHash -LiteralPath $path).Hash -ne [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($files[$path]))){throw "Restoration failed $path"}
 }
 'Original game configuration restored.'
}















