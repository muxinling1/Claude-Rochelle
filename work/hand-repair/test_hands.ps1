param([switch]$Probes)
$ErrorActionPreference = 'Stop'
$review = $PSScriptRoot
$project = (Get-Item -LiteralPath $review).Parent.Parent.FullName
$install = 'D:\steam\steamapps\common\Left 4 Dead 2'
$content = Join-Path $install 'left4dead2'
$list = Join-Path $content 'addonlist.txt'
$log = Join-Path $content 'console.log'
$trialVpk = Join-Path $content 'addons\Claude_Rochelle_hand_qa.vpk'
$scriptFolder = Join-Path $content 'scripts\vscripts'
$fixture = Join-Path $scriptFolder 'claude_hand_camera.nut'
$photos = Join-Path $review 'preview'
$port = 49379
if (Get-Process -Name left4dead2 -ErrorAction SilentlyContinue) { throw 'The game already has a running instance.' }
if ((Test-Path -LiteralPath $trialVpk) -or (Test-Path -LiteralPath $fixture)) { throw 'Test fixture already exists.' }
$createdFolder = !(Test-Path -LiteralPath $scriptFolder)
$original = [IO.File]::ReadAllBytes($list)
$isolated = [regex]::Replace([Text.Encoding]::Latin1.GetString($original), '(?mi)^([\t ]*"[^"]+[.]vpk"[\t ]+")1(")', '${1}0$2')
New-Item -ItemType Directory -Path $photos -Force | Out-Null

function Wait-ForMarker([long]$offset, [string]$marker, [int]$retries) {
    for ($i = 0; $i -lt $retries; $i++) {
        $f = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite')
        try {
            $f.Position = $offset
            $r = [IO.StreamReader]::new($f)
            try { $text = $r.ReadToEnd() } finally { $r.Dispose() }
        } finally { $f.Dispose() }
        if ($text.Contains($marker)) { return $text }
        Start-Sleep -Milliseconds 350
    }
    throw "Game log marker missing: $marker"
}

try {
    if ($createdFolder) { New-Item -ItemType Directory -Path $scriptFolder -Force | Out-Null }
    Copy-Item -LiteralPath (Join-Path $review 'claude_hand_camera.nut') -Destination $fixture
    $passes = @(
        @{ name = 'before'; input = Join-Path $project 'dist\Claude_Rochelle_neck_tweak.vpk'; weapons = @('rifle') },
        @{ name = 'after'; input = Join-Path $review 'Claude_Rochelle_proportion_preview.vpk'; weapons = @('rifle', 'pistol', 'fireaxe') }
    )
    if ($Probes) {
        foreach ($pass in $passes) {
            $pass.input = Join-Path $review "probe-$($pass.name)\Claude_Rochelle_proportion_preview.vpk"
        }
    }
    foreach ($pass in $passes) {
        [IO.File]::WriteAllText($list, $isolated, [Text.Encoding]::Latin1)
        Copy-Item -LiteralPath $pass.input -Destination $trialVpk -Force
        $offset = (Get-Item -LiteralPath $log).Length
        $password = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
        $launch = "-novid -nojoy -windowed -w 1280 -h 720 -condebug -noworkshop -ip 127.0.0.1 -netconport $port -netconpassword $password +sv_lan 1 +map c1m1_hotel singleplayer"
        $game = Start-Process -FilePath (Join-Path $install 'left4dead2.exe') -WorkingDirectory $install -ArgumentList $launch -PassThru
        $client = $null
        try {
            $null = Wait-ForMarker $offset 'Initiating Reserved Wanderers' 105
            Start-Sleep -Milliseconds 1500
            $client = [Net.Sockets.TcpClient]::new('127.0.0.1', $port)
            $writer = [IO.StreamWriter]::new($client.GetStream(), [Text.Encoding]::ASCII)
            $writer.AutoFlush = $true
            $writer.WriteLine("PASS $password")
            $writer.WriteLine('echo CLAUDE_GRIP_READY')
            $null = Wait-ForMarker $offset 'CLAUDE_GRIP_READY' 24
            $writer.WriteLine('sv_cheats 1; ent_fire @director FinishIntro; ent_fire point_viewcontrol_survivor Disable; director_stop; nb_stop 1; sb_takecontrol Rochelle')
            Start-Sleep -Milliseconds 1100
            $writer.WriteLine('setpos 575 5770 2850; setang 0 0 0; thirdperson; hidehud 4; hideconsole')
            foreach ($weapon in $pass.weapons) {
                $slot = if ($weapon -eq 'rifle') { 'slot1' } else { 'slot2' }
                $writer.WriteLine("ent_fire claude_hand_camera Disable; give $weapon; $slot")
                Start-Sleep -Milliseconds 1600
                $writer.WriteLine('script_execute claude_hand_camera')
                Start-Sleep -Milliseconds 400
                $writer.WriteLine('ent_fire claude_hand_camera Enable')
                Start-Sleep -Milliseconds 900
                $shot = 'claude_grip_' + $pass.name + '_' + $weapon + '_' + [Guid]::NewGuid().ToString('N').Substring(0, 7)
                $writer.WriteLine("jpeg $shot 96")
                $gameLog = Wait-ForMarker $offset "screenshots/$shot.jpg" 24
                if ($Probes) {
                    $measurements = $gameLog -split '\r?\n' | Where-Object { $_ -like 'CLAUDE_GRIP_LENGTH*' } | Select-Object -Last 2
                    if ($measurements.Count -ne 2) { throw 'Expected two finger attachment measurements' }
                    $measurements | ForEach-Object { "$($pass.name) $weapon $_" }
                }
                Copy-Item -LiteralPath (Join-Path $content "screenshots\$shot.jpg") -Destination (Join-Path $photos "$($pass.name)-$weapon.jpg") -Force
                "$($pass.name) $weapon screenshot saved"
            }
            $writer.WriteLine('quit')
        } finally {
            if ($client) { $client.Dispose() }
            if (!$game.WaitForExit(3500)) {
                Stop-Process -Id $game.Id
                $null = $game.WaitForExit(3000)
            }
        }
    }
} finally {
    [IO.File]::WriteAllBytes($list, $original)
    if (Test-Path -LiteralPath $trialVpk) { Remove-Item -LiteralPath $trialVpk }
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture }
    if ($createdFolder -and (Test-Path -LiteralPath $scriptFolder) -and !(Get-ChildItem -LiteralPath $scriptFolder -Force | Select-Object -First 1)) {
        Remove-Item -LiteralPath $scriptFolder
    }
    if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($original)) -ne (Get-FileHash -LiteralPath $list).Hash) {
        throw 'Add-on list did not restore exactly.'
    }
    'Original add-on list restored.'
}
