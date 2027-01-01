param([ValidateSet("phrases", "reserve", "confirmation")][string]$Lot = "phrases")
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$cases = Get-Content -LiteralPath (Join-Path $PSScriptRoot ($Lot + '.json')) -Raw -Encoding UTF8 | ConvertFrom-Json
$speaker = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    foreach ($case in $cases) {
        $speaker.SelectVoice($case.voice)
        $speaker.Rate = $case.rate
        $speaker.SetOutputToWaveFile((Join-Path $PSScriptRoot ($case.id + '.wav')))
        $speaker.Speak($case.transcription)
        $speaker.SetOutputToNull()
    }
} finally {
    $speaker.Dispose()
}
