param([switch]$Custom,[switch]$Original,[switch]$Baseline,[string]$Filter='.*',[string]$Map='tumtara',[switch]$Pilot,[string]$Run='review')
$ErrorActionPreference='Stop'
$project=(Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$game='D:\steam\steamapps\common\Left 4 Dead 2'
$content=Join-Path $game 'left4dead2'
$list=Join-Path $content 'addonlist.txt'
$fixture=Join-Path $content 'scripts\vscripts\claude_tc5b5_qa.nut'
$installed=Join-Path $content 'addons\Claude_TC5B5_qa.vpk'
$console=Join-Path $content 'console.log'
$flavor=if($Custom){'custom'}else{'stock'}
$shots=Join-Path $PSScriptRoot "all-gear/$Run-$flavor"
$dir=Split-Path -Parent $fixture
$made=!(Test-Path -LiteralPath $dir)
if ((Get-Process left4dead2 -ErrorAction SilentlyContinue) -or (Test-Path -LiteralPath $fixture) -or (Test-Path -LiteralPath $installed)) {throw 'A game or test fixture is already active.'}
$files=@{}
foreach($f in @($list,(Join-Path $content 'cfg/config.cfg'))){
 if(Test-Path -LiteralPath $f){$files[$f]=[IO.File]::ReadAllBytes($f)}
}
$encoded=[Text.Encoding]::Latin1.GetString($files[$list])
$isolated=[regex]::Replace($encoded,'(?mi)^([\t ]*"[^"]+[.]vpk"[\t ]+")1(")','${1}0${2}')
$enabled='7c'
if($Custom) {
 $enabled='14|1a|28|29|2a|3c|3d|3e|3f|40|41|42|43|44|45|46|47|48|4a|4b|4c|4d|4e|4f|50|51|52|53|54|55|56|57|58|59|5a|5b|5c|5d|5e|7c'
}
$isolated=[regex]::Replace($isolated,'(?mi)^([\t ]*"fireaxe_link_(?:'+$enabled+')[.]vpk"[\t ]+")0(")','${1}1${2}')
$fileName=if($Baseline){'../forearm-twist/Claude_Rochelle_Twist.vpk'}else{'Claude_Rochelle_Rose_Pearl.vpk'}
$variants=[ordered]@{trial=Join-Path $PSScriptRoot $fileName}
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
 $writer.WriteLine("jpeg $key 91")
 $null=Mark $offset "screenshots/$key.jpg" 8
 Copy-Item -LiteralPath $f -Destination (Join-Path $shots "$stage-$tag.jpg") -Force
}
function Read-State([string]$tag){
 $offset=(Get-Item -LiteralPath $console).Length
 $writer.WriteLine('script ClaudeTCState("'+$tag+'")')
 $msg=Mark $offset "CLAUDE_TC5B5 $tag " 9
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
::ClaudeOrigin <- null;
::ClaudeHome <- function() {
 local p=GetListenServerHost();
 if(ClaudeOrigin==null){::ClaudeOrigin=p.GetOrigin();}
 p.SetOrigin(ClaudeOrigin);p.SetVelocity(Vector(0,0,0));
};
::ClaudeTCForce <- function(button,enable) {
 local p=GetListenServerHost();local mask=NetProps.GetPropInt(p,"m_afButtonForced");
 NetProps.SetPropInt(p,"m_afButtonForced",enable?mask|button:mask&~button);
};
::ClaudeTCSelect <- function() {
 local p=GetListenServerHost();
 NetProps.SetPropInt(p,"m_survivorCharacter",1);
 p.SetModel("models/survivors/survivor_producer.mdl");
};
"@
try {
 if($made){New-Item -ItemType Directory -Path $dir -Force | Out-Null}
 New-Item -ItemType Directory -Path $shots -Force | Out-Null
 [IO.File]::WriteAllText($fixture,$code,[Text.Encoding]::ASCII)
 foreach($stage in $variants.Keys){
   [IO.File]::WriteAllText($list,$isolated,[Text.Encoding]::Latin1)
   if(!$Original){Copy-Item -LiteralPath $variants[$stage] -Destination $installed -Force
   "$stage VPK SHA256 $((Get-FileHash -LiteralPath $installed).Hash)"
   }
   $offset=if(Test-Path -LiteralPath $console){(Get-Item -LiteralPath $console).Length}else{0L}
   $launch="-novid -nojoy -insecure -windowed -w 1280 -h 720 -condebug -noworkshop -ip 127.0.0.1 -netconport $port -netconpassword $nonce +sv_lan 1 +map $Map singleplayer"
   $process=Start-Process -FilePath (Join-Path $game 'left4dead2.exe') -WorkingDirectory $game -ArgumentList $launch -PassThru -WindowStyle Hidden
   $connection=$null
   try{
     $null=Mark $offset 'Receiving uncompressed update from server' 48
     Start-Sleep -Milliseconds 1100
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
     Start-Sleep -Milliseconds 5300
     $writer.WriteLine('sv_cheats 1; ent_fire @director FinishIntro; ent_fire point_viewcontrol_survivor Disable')
     Start-Sleep -Milliseconds 850
     $writer.WriteLine('sb_takecontrol Rochelle')
     Start-Sleep -Milliseconds 2000
     $writer.WriteLine('director_stop; nb_stop 1; sv_infinite_ammo 0; setang 7 180 0; firstperson; r_drawviewmodel 1; cl_viewmodelfovsurvivor 72; cc_subtitles 0; closecaption 0; hidehud 4; hideconsole; mat_fullbright 0; god 1; script_execute claude_tc5b5_qa')
     if($Map -eq 'c1m1_hotel'){$writer.WriteLine('setpos 600 5800 2850; setang 7 165 0; mat_fullbright 0')}
     Start-Sleep -Milliseconds 750
     Start-Sleep -Milliseconds 1300
     $writer.WriteLine('script ClaudeTCSelect()')
     Start-Sleep -Milliseconds 350
     $writer.WriteLine('setpos 1540 -290 -55; setang 7 180 0')
     $offset=(Get-Item -LiteralPath $console).Length
     $writer.WriteLine('bind v; find l4n_lookat; echo INSPECT_BIND_CHECK')
     $binding=Mark $offset 'INSPECT_BIND_CHECK'
     $binding -split '\r?\n' | Where-Object {$_ -match 'l4n_lookat' -and $_ -notmatch 'password|PASS '}
     $guns='pistol dual_pistol pistol_magnum smg smg_silenced smg_mp5 pumpshotgun shotgun_chrome autoshotgun shotgun_spas rifle rifle_ak47 rifle_desert rifle_sg552 hunting_rifle sniper_military sniper_scout sniper_awp rifle_m60 grenade_launcher'.Split(' ')
     $melee='fireaxe electric_guitar knife tonfa machete crowbar katana baseball_bat cricket_bat frying_pan golfclub pitchfork shovel chainsaw'.Split(' ')
     $utility='adrenaline pain_pills first_aid_kit defibrillator upgradepack_incendiary upgradepack_explosive molotov pipe_bomb vomitjar'.Split(' ')
     $carry='gnome cola_bottles gascan propanetank oxygentank fireworkcrate'.Split(' ')
     $names=$guns+$utility+$melee+$carry+@('handinspector')
     if($Pilot){$names='fireaxe electric_guitar smg_silenced adrenaline gascan knife rifle_desert sniper_scout handinspector ammo_pack'.Split(' ')}
     foreach($name in $names){
       if($name -notmatch $Filter){continue}
       $item=if($name -eq 'dual_pistol'){'pistol'}else{$name}
       $class=if(($name -in $melee -and $name -ne 'chainsaw') -or $name -in @('riotshield','handinspector')){'melee'}else{$item}
       $slot=if($name -in $carry){'slot5'}elseif($name -in $melee -or $item -in @('pistol','pistol_magnum','riotshield','handinspector')){'slot2'}elseif($name -in $guns){'slot1'}elseif($name -in @('adrenaline','pain_pills')){'slot5'}elseif($name -in @('molotov','pipe_bomb','vomitjar')){'slot3'}else{'slot4'}
       try{
         $writer.WriteLine('-forward; -attack; -reload; setpos 1540 -290 -55; setang 7 180 0')
         if ($name -in $carry) {
           $writer.WriteLine("give smg; slot1; use weapon_smg")
           Start-Sleep -Milliseconds 1550
         }
         if ($name -eq 'pistol'){$writer.WriteLine('give pistol_magnum');Start-Sleep -Milliseconds 180}

         if ($name -eq 'dual_pistol') {
           $writer.WriteLine("give pistol_magnum; slot2")
           Start-Sleep -Milliseconds 650
           $writer.WriteLine("give pistol; slot2")
           Start-Sleep -Milliseconds 950
         }
         $writer.WriteLine("give $item")
         Start-Sleep -Milliseconds 140
         if($name -notin $carry){$writer.WriteLine("$slot; use weapon_$class")}
         if($name -in @('electric_guitar','chainsaw','rifle_m60','grenade_launcher','sniper_awp','rifle_ak47')){Start-Sleep -Milliseconds 1050}
         Start-Sleep -Milliseconds 1630
         $state=Read-State "$name-hold"
         if ($name -eq 'dual_pistol' -and $state -notmatch 'v_dual_pistola[.]mdl') {
           $writer.WriteLine("give pistol; slot2")
           Start-Sleep -Milliseconds 1900
           $state=Read-State "$name-hold"
         }
         if ($name -eq 'adrenaline' -and $state -notmatch 'weapon_adrenaline ') {
           $writer.WriteLine("give adrenaline; slot5; use weapon_adrenaline")
           Start-Sleep -Milliseconds 1900
           $state=Read-State "$name-hold"
         }
         $state
         if($state -notmatch " 1 models/survivors/survivor_producer.mdl weapon_$class "){ "FAIL $name wrong item";continue }
         if($class -eq 'melee') {
           $meshID=switch($name){'baseball_bat'{'bat'} 'knife'{'knife_t'} 'handinspector'{'hand_inspect'} default{$name}}
           if ($state -notmatch "v_$meshID[.]mdl"){ "FAIL $name incorrect melee model"; continue }
         }
         if($item -eq 'pistol' -and (($name -eq 'dual_pistol') -ne ($state -match 'v_dual_pistola[.]mdl'))) { "FAIL $name wrong pistol count"; continue }
         Snap "$name-hold"
         if($true){
           $writer.WriteLine('+l4n_lookat')
           Start-Sleep -Milliseconds 125
           Snap "$name-extend"
           Start-Sleep -Milliseconds 340
           Snap "$name-loop"
           Start-Sleep -Milliseconds 410
           Snap "$name-middle"
           $writer.WriteLine('+forward')
           Start-Sleep -Milliseconds 230
           Snap "$name-walkinspect"
           $writer.WriteLine('-forward')
           $writer.WriteLine('-l4n_lookat')
           Start-Sleep -Milliseconds 490
           Snap "$name-return"
           if($name -in @('smg','rifle','pistol_magnum','fireaxe','electric_guitar')){
             foreach($variant in @('tap','double','doublehold')){
               Start-Sleep -Milliseconds 1100
               $writer.WriteLine('+l4n_lookat');Start-Sleep -Milliseconds 55
               $writer.WriteLine('-l4n_lookat')
               if($variant -ne 'tap'){
                 Start-Sleep -Milliseconds 80
                 $writer.WriteLine('+l4n_lookat');Start-Sleep -Milliseconds 70
                 if($variant -eq 'double'){$writer.WriteLine('-l4n_lookat')}
               }
               Start-Sleep -Milliseconds 400
               Snap "$name-$variant"
               $writer.WriteLine('-l4n_lookat')
             }
           }
         }
         $writer.WriteLine('+forward')
         Start-Sleep -Milliseconds 300
         $move=Read-State "$name-move"
         $move
         if([int](($move -split ' ')[-4]) -lt 20) { "STILL $name" }
         Snap "$name-move"
         Start-Sleep -Milliseconds 150
         Snap "$name-stride"
         if ($name -in @("electric_guitar","smg","smg_silenced","rifle_desert","rifle_sg552","sniper_scout","shotgun_chrome","tonfa","knife","fireaxe","pistol_magnum","adrenaline","machete","autoshotgun")) {
           for($n=1;$n -le 6;$n++){Snap "$name-step$n"}
         }
         $writer.WriteLine('-forward; setpos 1540 -290 -55')
         if ($name -eq 'rifle' -and $Run -eq 'verified') {
           foreach($upgrade in 'LASER_SIGHT','INCENDIARY_AMMO','EXPLOSIVE_AMMO'){
             $writer.WriteLine("upgrade_add $upgrade")
             Start-Sleep -Milliseconds 250
             $writer.WriteLine('script printl("GEAR_UPGRADE "+NetProps.GetPropInt(GetListenServerHost().GetActiveWeapon(),"m_upgradeBitVec"))')
             $move=Read-State "$upgrade-equipped"
             $move
             Snap "$upgrade-equipped"
           }
         }
         if ($name -in $guns -and $name -ne 'rifle_m60') {
           $clip=[int](($state -split ' ')[5])
           $writer.WriteLine("script GetListenServerHost().GetActiveWeapon().SetClip1("+[Math]::Max(0,($clip-2))+")")
           Start-Sleep -Milliseconds 250
           Read-State "$name-low"
           $writer.WriteLine('+reload; script ClaudeTCForce(8192,true)')
           Start-Sleep -Milliseconds 480
           Snap "$name-early"
           Start-Sleep -Milliseconds 390
           Snap "$name-reload"
           $writer.WriteLine('-reload; script ClaudeTCForce(8192,false)')
           for($z=0;$z -lt 9;$z++){
             Start-Sleep -Milliseconds 350
             $post=Read-State "$name-restored"
             if([int](($post -split ' ')[5]) -ge $clip){break}
           }
           $post
         }
         if($name -in $carry) {
           $writer.WriteLine('slot1; use weapon_smg')
           Start-Sleep -Milliseconds 230
         }
         if($name -in $melee) {
           $writer.WriteLine('+attack; script ClaudeTCForce(1,true)')
           Start-Sleep -Milliseconds 170
           Snap "$name-swing"
           $writer.WriteLine('-attack; script ClaudeTCForce(1,false)')
           Start-Sleep -Milliseconds 300
           Snap "$name-recover"
         }
       } catch { "FAIL $name $($_.Exception.Message)" }
       finally { $writer.WriteLine('-l4n_lookat; -forward; -attack; -reload; script ClaudeTCForce(1,false)')
         $writer.WriteLine('script ClaudeTCForce(8192,false)') }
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


























