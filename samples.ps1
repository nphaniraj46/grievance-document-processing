$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
$folder = Join-Path $PSScriptRoot "samples"
New-Item -ItemType Directory -Path $folder -Force | Out-Null
$pages = @{
    water = @("Our drinking water supply has stopped.", "The taps in Willow Court have been dry for two days.", "Please restore the water supply.")
    sanitation = @("Garbage collection missed our street again.", "The waste bin outside Pebble Hall is overflowing.", "Please send the collection truck.")
    roads = @("Deep potholes cover the road by Cloud Bridge.", "The damaged pavement is unsafe for bicycles.", "Please repair the road.")
    electricity = @("Our street lights have been dark for a week.", "There are also frequent power cuts on Plum Lane.", "Please inspect the electricity supply.")
}
foreach ($name in $pages.Keys) {
    $bitmap = [Drawing.Bitmap]::new(1450, 480)
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    $font = [Drawing.Font]::new("Arial", 26)
    try {
        $graphics.Clear([Drawing.Color]::White)
        $graphics.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $y = 50
        foreach ($line in (@("FICTIONAL COMPLAINT") + $pages[$name])) {
            $graphics.DrawString($line, $font, [Drawing.Brushes]::Black, 55, $y)
            $y += 95
        }
        $bitmap.Save((Join-Path $folder "$name.png"), [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $font.Dispose()
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}
