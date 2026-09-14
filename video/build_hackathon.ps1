param(
    [string]$Python = ".venv/Scripts/python.exe",
    [string]$Url = "http://127.0.0.1:8765",
    [ValidateRange(-2, 5)][int]$Rate = 1
)
$ErrorActionPreference = "Stop"
& $Python -m video.hackathon --prepare --url $Url
if ($LASTEXITCODE -ne 0) { throw "Frame capture failed" }
$output = Join-Path $PSScriptRoot "testguard"
$segments = Get-Content (Join-Path $output "segments.json") -Raw | ConvertFrom-Json
$voice = New-Object -ComObject SAPI.SpVoice
$voice.Rate = $Rate
try {
    foreach ($segment in $segments) {
        $stream = New-Object -ComObject SAPI.SpFileStream
        try {
            $stream.Open((Join-Path $output "$($segment.id).wav"), 3, $false)
            $voice.AudioOutputStream = $stream
            [void]$voice.Speak($segment.text)
        }
        finally {
            $stream.Close()
            [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($stream)
        }
    }
}
finally {
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($voice)
}
& $Python -m video.hackathon
if ($LASTEXITCODE -ne 0) { throw "Video assembly or duration verification failed" }