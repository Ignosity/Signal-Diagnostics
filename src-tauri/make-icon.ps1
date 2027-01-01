# Render the publisher's multi-resolution Windows icon and write an ICO directory with PNG entries.
Add-Type -AssemblyName System.Drawing
$sizes=16,20,24,32,40,48,64,128,256
$images=New-Object 'System.Collections.Generic.List[byte[]]'
foreach ($size in $sizes) {
    $bitmap=[Drawing.Bitmap]::new($size,$size)
    $g=[Drawing.Graphics]::FromImage($bitmap)
    $g.SmoothingMode='AntiAlias'
    $g.ScaleTransform($size/32.0,$size/32.0)
    $tile=[Drawing.Drawing2D.GraphicsPath]::new()
    $tile.AddArc(1,1,14,14,180,90)
    $tile.AddArc(17,1,14,14,270,90)
    $tile.AddArc(17,17,14,14,0,90)
    $tile.AddArc(1,17,14,14,90,90)
    $tile.CloseFigure()
    $paint=[Drawing.Drawing2D.LinearGradientBrush]::new([Drawing.Point]::new(2,1),[Drawing.Point]::new(30,31),[Drawing.Color]::FromArgb(117,255,207),[Drawing.Color]::FromArgb(43,195,212))
    $g.FillPath($paint,$tile)
    $pen=[Drawing.Pen]::new([Drawing.Color]::FromArgb(9,26,38),3.3)
    $pen.StartCap='Round'
    $pen.EndCap='Round'
    $pen.LineJoin='Round'
    $points=[Drawing.Point[]]@([Drawing.Point]::new(5,17),[Drawing.Point]::new(10,17),[Drawing.Point]::new(14,8),[Drawing.Point]::new(18,24),[Drawing.Point]::new(22,15),[Drawing.Point]::new(27,15))
    $g.DrawLines($pen,$points)
    $stream=[IO.MemoryStream]::new()
    $bitmap.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
    $images.Add($stream.ToArray())
    foreach($item in $stream,$bitmap,$g,$tile,$paint,$pen){$item.Dispose()}
}
$writer=[IO.BinaryWriter]::new([IO.File]::Create((Join-Path $PSScriptRoot 'icons\icon.ico')))
try {
    $writer.Write([uint16]0)
    $writer.Write([uint16]1)
    $writer.Write([uint16]$sizes.Length)
    $offset=6+16*$sizes.Length
    for($i=0;$i -lt $sizes.Length;$i++) {
        $dimension=$sizes[$i]%256
        $writer.Write([byte[]]@($dimension,$dimension,0,0,1,0,32,0))
        $writer.Write([uint32]$images[$i].Length)
        $writer.Write([uint32]$offset)
        $offset+=$images[$i].Length
    }
    foreach($bytes in $images){$writer.Write($bytes)}
} finally {$writer.Dispose()}
