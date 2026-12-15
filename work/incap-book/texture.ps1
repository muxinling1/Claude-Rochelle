$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$src=[Drawing.Bitmap]::new((Join-Path $PSScriptRoot 'Claude_Book_Source.png'))
$fmt=[Drawing.Imaging.PixelFormat]::Format32bppArgb
function Read-Pixels($image){
 $rect=[Drawing.Rectangle]::new(0,0,$image.Width,$image.Height)
 $lock=$image.LockBits($rect,[Drawing.Imaging.ImageLockMode]::ReadOnly,$fmt)
 try{$data=[byte[]]::new($lock.Stride*$image.Height);[Runtime.InteropServices.Marshal]::Copy($lock.Scan0,$data,0,$data.Length);return ,$data}finally{$image.UnlockBits($lock)}
}
$bytes=Read-Pixels $src
$cols=[int[]]::new($src.Width);$rows=[int[]]::new($src.Height)
for($y=0;$y -lt $src.Height;$y++){
 for($x=0;$x -lt $src.Width;$x++){
  if($bytes[4*($y*$src.Width+$x)+3] -gt 20){$cols[$x]++;$rows[$y]++}
 }
}
$xs=@(0..($src.Width-1)|Where-Object {$cols[$_] -ge 3});$ys=@(0..($src.Height-1)|Where-Object {$rows[$_] -ge 3})
$l=[math]::Max(0,$xs[0]-3);$t=[math]::Max(0,$ys[0]-3)
$w=[math]::Min($src.Width,$xs[-1]+4)-$l;$h=[math]::Min($src.Height,$ys[-1]+4)-$t
$width=[int][math]::Round(56*$w/$h);$left=[int][math]::Floor((256-$width)/2)
"Source $l $t $w $h -> $left 4 $width 56"
$canvas=[Drawing.Bitmap]::new(256,128,$fmt)
$g=[Drawing.Graphics]::FromImage($canvas)
$g.Clear([Drawing.Color]::Transparent)
$g.CompositingMode=[Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
$g.DrawImage($src,[Drawing.Rectangle]::new($left,4,$width,56),$l,$t,$w,$h,[Drawing.GraphicsUnit]::Pixel)
$g.Dispose();$src.Dispose()
$canvas.Save((Join-Path $PSScriptRoot 'Claude_Incap_Book.png'),[Drawing.Imaging.ImageFormat]::Png)
$bgra=Read-Pixels $canvas
$canvas.Dispose()
$header=[byte[]]::new(80)
function Set-Field($pos,$value){[BitConverter]::GetBytes($value).CopyTo($header,$pos)}
Set-Field 0 ([int]0x00465456)
Set-Field 4 ([int]7)
Set-Field 8 ([int]2)
Set-Field 12 ([int]80)
Set-Field 16 ([uint16]256)
Set-Field 18 ([uint16]128)
Set-Field 20 ([int]0x230c)
Set-Field 24 ([uint16]1)
Set-Field 48 ([single]1)
Set-Field 52 ([int]12)
$header[56]=1
Set-Field 57 ([int]13)
Set-Field 63 ([uint16]1)
$folder=Join-Path $PSScriptRoot 'addon/materials/vgui'
$null=New-Item -ItemType Directory -Path $folder -Force
[IO.File]::WriteAllBytes((Join-Path $folder 's_panel_producer_incap.vtf'),[byte[]]($header+$bgra))
