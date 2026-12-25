param([string]$Root)
# 与 tools/build_portable.py 相同的逻辑（本机没有 Python 时使用）
$skill = Join-Path $Root 'skills\masters-aesthetics'
$out = Join-Path $Root 'portable\masters-aesthetics.full.md'
$utf8 = New-Object System.Text.UTF8Encoding($false)

function ReadT($rel) { ([IO.File]::ReadAllText((Join-Path $skill $rel), [Text.Encoding]::UTF8)) -replace "`r`n", "`n" }

$py = [IO.File]::ReadAllText((Join-Path $Root 'tools\build_portable.py'), [Text.Encoding]::UTF8) -replace "`r`n", "`n"
$header = [regex]::Match($py, 'HEADER = """(.*?)"""', 'Singleline').Groups[1].Value.Trim()

function Demote($text) {
    $outLines = New-Object System.Collections.Generic.List[string]
    $title = $null; $inFence = $false
    foreach ($line in $text.Split("`n")) {
        if ($line.StartsWith('```')) { $inFence = -not $inFence; $outLines.Add($line); continue }
        if (-not $inFence) {
            $m = [regex]::Match($line, '^(#{1,5}) (.*)$')
            if ($m.Success) {
                if ($null -eq $title -and $m.Groups[1].Value -eq '#') { $title = $m.Groups[2].Value.Trim(); continue }
                $line = '#' + $line
            }
        }
        $outLines.Add($line)
    }
    return @($title, (($outLines -join "`n").Trim()))
}

$coreNote = [regex]::Match($py, 'CORE_NOTE = """(.*?)"""', 'Singleline').Groups[1].Value.Trim()

function Build($outFile, $head, $skip) {
$parts = New-Object System.Collections.Generic.List[string]
$parts.Add($head)
$parts.Add(([regex]::Replace((ReadT 'SKILL.md'), '\A---\n.*?\n---\n', '', 'Singleline')).Trim())
$apps = @(
    @('一', 'references/intent-lexicon.md'),
    @('二', 'references/craft.md'),
    @('三', 'references/page-patterns.md'),
    @('四', 'references/review.md'),
    @('五', 'references/guardrails.md'),
    @('六', 'references/canon.md'),
    @('七', 'assets/intent-brief.md'),
    @('八', 'references/style-index.md'),
    @('九', 'references/poem-to-scene.md'),
    @('十', 'references/painting-to-page.md'),
    @('十一', 'references/water.md'),
    @('十二', 'references/masters-east.md'),
    @('十三', 'references/masters-west.md'),
    @('十四', 'references/writings.md'),
    @('十五', 'references/writers.md'),
    @('十六', 'references/reading.md'),
    @('十七', 'references/american-poetry.md'),
    @('十八', 'references/photographers.md'),
    @('十九', 'references/walkthrough.md'),
    @('二十', 'references/currents.md'),
    @('二十一', 'references/tang-poems.md'),
    @('二十二', 'references/screen-and-sound.md'),
    @('二十三', 'references/places-and-things.md'),
    @('二十四', 'references/signs-and-days.md'),
    @('二十五', 'references/poetry-books.md')
)
foreach ($a in $apps) {
    if ($skip -contains $a[1]) { continue }
    $r = Demote (ReadT $a[1])
    $t = if ($r[0]) { $r[0] } else { $a[1] }
    $parts.Add(("## 附录{0} · {1}（{2}）`n`n{3}" -f $a[0], $t, $a[1], $r[1]))
}
$parts.Add(("## 附录二十六 · 基础设计变量（assets/tokens.css）`n`n``````css`n{0}`n``````" -f (ReadT 'assets/tokens.css').Trim()))
$content = ($parts -join "`n`n---`n`n") + "`n"
[IO.File]::WriteAllText($outFile, $content, $utf8)
$bytes = [IO.File]::ReadAllBytes($outFile)
$sha = [BitConverter]::ToString((New-Object Security.Cryptography.SHA256Managed).ComputeHash($bytes)).Replace('-', '').ToLower()
"{0}: {1} bytes, {2} lines, sha256 {3}" -f (Split-Path $outFile -Leaf), $bytes.Length, ($content.Split("`n").Count), $sha
}

Build $out $header @()
Build (Join-Path $Root 'portable\masters-aesthetics.core.md') ($header + "`n`n" + $coreNote) @('references/style-index.md', 'references/masters-east.md', 'references/masters-west.md', 'references/writings.md', 'references/writers.md', 'references/american-poetry.md', 'references/photographers.md', 'references/currents.md', 'references/tang-poems.md', 'references/screen-and-sound.md', 'references/places-and-things.md', 'references/signs-and-days.md', 'references/poetry-books.md')
