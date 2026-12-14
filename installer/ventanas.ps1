# Ventanas del instalador en Windows (ADR 0026). Las abre installer/windows_ui.py.
#
# Solo dibuja lo que manda el motor y devuelve lo elegido: una linea JSON por mensaje, por dos
# canalizaciones anonimas (window.py explica los mensajes). No toca discos ni archivos.
# Solo ASCII: PowerShell 5.1 lee los archivos sin BOM como ANSI. Los textos llegan por JSON.
param([Parameter(Mandatory = $true)][string]$InHandle, [Parameter(Mandatory = $true)][string]$OutHandle)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
# Un error de la ventana no puede dejarla colgada: se muestra y se cierra, y el motor cancela
# en cuanto sea seguro.
[System.Windows.Forms.Application]::add_ThreadException({
    param($origin, $failure)
    $script:ended = $true
    [void][System.Windows.Forms.MessageBox]::Show("La ventana fallo y se va a cerrar:`r`n" + $failure.Exception.Message, 'MIIA SysToolkit', 'OK', 'Error')
    $form.Close()
})

$utf8 = New-Object System.Text.UTF8Encoding $false
$reader = New-Object IO.StreamReader (New-Object IO.Pipes.AnonymousPipeClientStream ([IO.Pipes.PipeDirection]::In), $InHandle), $utf8
$writer = New-Object IO.StreamWriter (New-Object IO.Pipes.AnonymousPipeClientStream ([IO.Pipes.PipeDirection]::Out), $OutHandle), $utf8
$writer.AutoFlush = $true

# --- aspecto --------------------------------------------------------------------------------
$probe = [System.Drawing.Graphics]::FromHwnd([IntPtr]::Zero)
$scale = $probe.DpiX / 96.0
$probe.Dispose()
function Px([double]$n) { [int][Math]::Round($n * $scale) }
function Rgb([int]$r, [int]$g, [int]$b) { [System.Drawing.Color]::FromArgb($r, $g, $b) }
$navy = Rgb 23 37 63
$accent = Rgb 37 99 175
$faint = Rgb 96 104 118
$red = Rgb 170 32 32
$amber = Rgb 150 92 0
$green = Rgb 22 110 62
$white = [System.Drawing.Color]::White
$base = New-Object System.Drawing.Font 'Segoe UI', 9.5
$bold = New-Object System.Drawing.Font 'Segoe UI Semibold', 10
$big = New-Object System.Drawing.Font 'Segoe UI Semibold', 15

$form = New-Object System.Windows.Forms.Form
$form.Text = 'MIIA SysToolkit'
$form.Font = $base
$form.BackColor = $white
$form.StartPosition = 'CenterScreen'
$form.ClientSize = New-Object System.Drawing.Size (Px 860), (Px 580)
$form.MinimumSize = New-Object System.Drawing.Size (Px 760), (Px 520)
$form.KeyPreview = $true
# El icono de MIIA, en la barra de titulo y en la de tareas (deploy/make_icon.py). Sin el
# archivo, la ventana se abre igual.
$logo = $null
try {
    $icon = New-Object System.Drawing.Icon (Join-Path $PSScriptRoot 'miia.ico')
    $form.Icon = $icon
    $logo = New-Object System.Windows.Forms.PictureBox
    $logo.Image = (New-Object System.Drawing.Icon $icon, (Px 48), (Px 48)).ToBitmap()
    $logo.SizeMode = 'Zoom'; $logo.Size = New-Object System.Drawing.Size (Px 48), (Px 48)
    $logo.Location = New-Object System.Drawing.Point (Px 22), (Px 26)
} catch { $logo = $null }

$side = New-Object System.Windows.Forms.Panel
$side.Dock = 'Left'; $side.Width = Px 190; $side.BackColor = $navy
$side.Padding = New-Object System.Windows.Forms.Padding (Px 22), (Px 26), (Px 10), 0
$main = New-Object System.Windows.Forms.Panel
$main.Dock = 'Fill'
$footer = New-Object System.Windows.Forms.FlowLayoutPanel
$footer.Dock = 'Bottom'; $footer.Height = Px 58; $footer.FlowDirection = 'RightToLeft'; $footer.WrapContents = $false
$footer.BackColor = Rgb 243 245 248
$footer.Padding = New-Object System.Windows.Forms.Padding 0, (Px 13), (Px 18), 0
$body = New-Object System.Windows.Forms.Panel
$body.Dock = 'Fill'; $body.AutoScroll = $true
$body.Padding = New-Object System.Windows.Forms.Padding (Px 28), (Px 22), (Px 24), (Px 8)
$main.Controls.Add($body); $main.Controls.Add($footer)
$form.Controls.Add($main); $form.Controls.Add($side)

function New-FooterButton {
    $b = New-Object System.Windows.Forms.Button
    $b.AutoSize = $true; $b.FlatStyle = 'System'
    $b.MinimumSize = New-Object System.Drawing.Size (Px 104), (Px 32)
    $b.Margin = New-Object System.Windows.Forms.Padding (Px 8), 0, 0, 0
    $footer.Controls.Add($b)
    $b
}
$cancel = New-FooterButton
$next = New-FooterButton
$back = New-FooterButton
$form.AcceptButton = $next

# --- estado de la pagina --------------------------------------------------------------------
$script:page = $null        # ultima pagina recibida
$script:seq = 0
$script:radios = @()
$script:list = $null
$script:summary = $null
$script:check = $null
$script:bar = $null         # controles de la pagina de progreso
$script:ended = $false
$script:folder = ''        # ultima carpeta elegida

function Send-Event([hashtable]$data) {
    $data['seq'] = $script:seq
    try { $writer.WriteLine((ConvertTo-Json -InputObject $data -Depth 4 -Compress)) } catch { $script:ended = $true; $form.Close() }
}

function Send-Answer([string]$name, [hashtable]$more = @{}) {
    $data = @{ event = $name } + $more
    foreach ($r in $script:radios) { if ($r.Checked) { $data['choice'] = [int]$r.Tag } }
    if ($script:list) { $data['checked'] = [int[]]@($script:list.CheckedIndices | ForEach-Object { $_ }) }
    if ($script:check) { $data['check'] = [bool]$script:check.Checked }
    $next.Enabled = $false; $back.Enabled = $false
    $form.Cursor = 'WaitCursor'
    Send-Event $data
}

function Has($object, [string]$name) { $object -and ($object.PSObject.Properties.Name -contains $name) -and $object.$name }

function Update-Next {
    $p = $script:page
    $ok = $true
    if (Has $p 'choice') { $ok = [bool]($script:radios | Where-Object { $_.Checked }) }
    if ($script:check) { $ok = $ok -and $script:check.Checked }
    if ($script:list) {
        $n = 0; $bytes = [double]0
        foreach ($i in $script:list.CheckedIndices) { $n++; $bytes += [double]$p.files.items[$i].bytes }
        $size = if ($bytes -ge 1e9) { '{0:N1} GB' -f ($bytes / 1e9) } else { '{0:N0} MB' -f ($bytes / 1e6) }
        $over = $bytes -gt [double]$p.files.room
        $script:summary.Text = $p.files.summary.Replace('{n}', [string]$n).Replace('{size}', $size) + $(if ($over) { "`r`n" + $p.files.too_much })
        $script:summary.ForeColor = if ($over) { $red } else { $faint }
        $ok = $ok -and -not $over
    }
    $next.Enabled = $ok
}

# --- dibujo ---------------------------------------------------------------------------------
function Add-Row($control) {
    # Dock Top: el ultimo agregado queda arriba, por eso se trae al frente en orden.
    $control.Dock = 'Top'
    $body.Controls.Add($control)
    $control.BringToFront()
}

# Minimizada, la ventana mide cero: el texto quedaba con ancho cero y la pagina salia vacia
# (2026-12-14). Se usa el ultimo ancho bueno, y al cambiar de tamano se vuelve a acomodar.
$script:textWidth = Px 600
function Text-Width {
    $width = $body.ClientSize.Width - $body.Padding.Horizontal - (Px 18)
    if ($form.WindowState -ne 'Minimized' -and $width -ge (Px 200)) { $script:textWidth = $width }
    $script:textWidth
}

$body.Add_Resize({
    $size = New-Object System.Drawing.Size (Text-Width), 0
    foreach ($c in @($body.Controls)) {
        if ($c -is [System.Windows.Forms.Label] -and $c.MaximumSize -ne $size) { $c.MaximumSize = $size }
    }
})

function Add-Text([string]$text, $font, $color, [double]$after) {
    $l = New-Object System.Windows.Forms.Label
    $l.Text = $text.Replace("`n", "`r`n"); $l.Font = $font; $l.ForeColor = $color
    $l.UseMnemonic = $false; $l.AutoSize = $true
    $l.MaximumSize = New-Object System.Drawing.Size (Text-Width), 0
    $l.Padding = New-Object System.Windows.Forms.Padding 0, 0, 0, (Px $after)
    Add-Row $l
    $l
}

function Show-Steps($p) {
    $side.Controls.Clear()
    $y = Px 26
    if ($logo) { $side.Controls.Add($logo); $y += Px 58 }
    $name = New-Object System.Windows.Forms.Label
    $name.Text = "MIIA`r`nSysToolkit"; $name.Font = $big; $name.ForeColor = $white; $name.AutoSize = $true
    $name.Location = New-Object System.Drawing.Point (Px 20), $y
    $side.Controls.Add($name)
    $y += Px 92
    for ($i = 0; $i -lt $p.steps.Count; $i++) {
        $l = New-Object System.Windows.Forms.Label
        $now = $i -eq $p.step
        $l.Text = '{0}. {1}' -f ($i + 1), $p.steps[$i]
        $l.Font = if ($now) { $bold } else { $base }
        $l.ForeColor = if ($now) { $white } elseif ($i -lt $p.step) { Rgb 168 190 226 } else { Rgb 118 134 164 }
        $l.AutoSize = $true
        $l.Location = New-Object System.Drawing.Point (Px 22), $y
        $side.Controls.Add($l)
        $y += Px 32
    }
}

function Clear-Page {
    # Primero el estado: al desarmarse, la lista avisa cambios que ya no son de esta pagina.
    $script:radios = @(); $script:list = $null; $script:summary = $null; $script:check = $null; $script:bar = $null
    foreach ($c in @($body.Controls)) { $body.Controls.Remove($c); $c.Dispose() }
    $form.Cursor = 'Default'
}

function Add-Choices($choice) {
    for ($i = 0; $i -lt $choice.options.Count; $i++) {
        $o = $choice.options[$i]
        $on = -not (($o.PSObject.Properties.Name -contains 'enabled') -and -not $o.enabled)
        # Los botones de opcion se agrupan por contenedor: van todos directo en $body.
        $r = New-Object System.Windows.Forms.RadioButton
        $r.Text = $o.label; $r.Font = $bold; $r.Tag = $i; $r.Enabled = $on; $r.UseMnemonic = $false
        $r.AutoSize = $false; $r.Height = Px 26
        $r.Checked = ($null -ne $choice.selected) -and ($choice.selected -eq $i)
        $r.Add_CheckedChanged({ Update-Next })
        $script:radios += $r
        Add-Row $r
        $d = Add-Text $o.detail $base $(if ($on) { $faint } else { Rgb 165 170 178 }) 12
        $d.Padding = New-Object System.Windows.Forms.Padding (Px 18), 0, 0, (Px 12)
        $d.Tag = $r
        if ($on) { $d.Add_Click({ $this.Tag.Checked = $true }) }
    }
}

function Add-Files($f) {
    $buttons = New-Object System.Windows.Forms.FlowLayoutPanel
    $buttons.Height = Px 42
    foreach ($kind in 'add_files', 'add_folder') {
        if (-not (Has $f $kind)) { continue }
        $b = New-Object System.Windows.Forms.Button
        $b.Text = $f.$kind; $b.AutoSize = $true; $b.FlatStyle = 'System'; $b.Tag = $kind
        $b.MinimumSize = New-Object System.Drawing.Size (Px 130), (Px 30)
        $b.Margin = New-Object System.Windows.Forms.Padding 0, 0, (Px 8), 0
        $b.Add_Click({ Select-Path $this.Tag })
        $buttons.Controls.Add($b)
    }
    Add-Row $buttons
    $v = New-Object System.Windows.Forms.ListView
    $v.View = 'Details'; $v.CheckBoxes = $true; $v.FullRowSelect = $true; $v.Height = Px 180; $v.HeaderStyle = 'Nonclickable'
    $widths = 250, 78, 250
    for ($i = 0; $i -lt 3; $i++) { [void]$v.Columns.Add($f.columns[$i], (Px $widths[$i])) }
    foreach ($it in $f.items) {
        $row = New-Object System.Windows.Forms.ListViewItem $it.name
        [void]$row.SubItems.Add($it.size); [void]$row.SubItems.Add($it.detail)
        $row.Checked = [bool]$it.checked; $row.ToolTipText = "$($it.name)`r`n$($it.detail)"
        [void]$v.Items.Add($row)
    }
    $v.ShowItemToolTips = $true
    $v.Add_Resize({ $this.Columns[2].Width = [Math]::Max((Px 200), $this.ClientSize.Width - $this.Columns[0].Width - $this.Columns[1].Width - 2) })
    $script:list = $v
    Add-Row $v
    $script:summary = Add-Text ' ' $base $faint 8
    $script:summary.Padding = New-Object System.Windows.Forms.Padding 0, (Px 8), 0, (Px 8)
    $v.Add_ItemChecked({ Update-Next })
}

function Select-Path([string]$kind) {
    $f = $script:page.files
    if ($kind -eq 'add_files') {
        $d = New-Object System.Windows.Forms.OpenFileDialog
        $d.Title = $f.files_title; $d.Multiselect = $true; $d.Filter = "$($f.filter_name)|$(@($f.patterns) -join ';')"
        $d.RestoreDirectory = $true
        if ($d.ShowDialog($form) -eq 'OK') { Send-Answer $kind @{ paths = @($d.FileNames) } }
    } else {
        $d = New-Object System.Windows.Forms.FolderBrowserDialog
        $d.Description = $f.folder_title; $d.ShowNewFolderButton = $false
        if ($script:folder) { $d.SelectedPath = $script:folder }
        if ($d.ShowDialog($form) -eq 'OK') { $script:folder = $d.SelectedPath; Send-Answer $kind @{ paths = @($d.SelectedPath) } }
    }
    $d.Dispose()
}

function Show-Page($p) {
    $form.SuspendLayout(); $body.SuspendLayout()
    $script:page = $p; $script:seq = [int]$p.seq
    Clear-Page
    Show-Steps $p
    $kind = if (Has $p 'kind') { $p.kind } else { '' }
    $color = switch ($kind) { 'danger' { $red } 'error' { $red } 'warning' { $amber } 'ok' { $green } default { $navy } }
    [void](Add-Text $p.title $big $color 10)
    if (Has $p 'text') { [void](Add-Text $p.text $base ([System.Drawing.Color]::Black) 14) }
    if (Has $p 'error') { [void](Add-Text $p.error $bold $red 14) }
    if (Has $p 'choice') { Add-Choices $p.choice }
    if (Has $p 'files') { Add-Files $p.files }
    if (Has $p 'check') {
        $c = New-Object System.Windows.Forms.CheckBox
        $c.Text = $p.check; $c.Font = $bold; $c.UseMnemonic = $false; $c.AutoSize = $false; $c.Height = Px 48
        $c.CheckAlign = 'MiddleLeft'; $c.TextAlign = 'MiddleLeft'
        $c.Add_CheckedChanged({ Update-Next })
        $script:check = $c
        Add-Row $c
    }
    if (Has $p 'note') { [void](Add-Text $p.note $base $faint 4) }
    $next.Text = $p.next; $next.Visible = $true
    if (Has $p 'back_text') { $back.Text = $p.back_text }; $back.Visible = [bool]$p.back; $back.Enabled = $true
    $cancel.Text = $p.cancel; $cancel.Visible = [bool]$p.cancel; $cancel.Enabled = $true
    $body.AutoScrollPosition = New-Object System.Drawing.Point 0, 0
    $body.ResumeLayout(); $form.ResumeLayout()
    Update-Next
    # En la pagina que borra, Enter no tiene que confirmar nada.
    if ($kind -eq 'danger') { [void]$back.Focus() } elseif ($next.Enabled) { [void]$next.Focus() }
}

function Show-Progress($m) {
    $script:seq = [int]$m.seq
    if (-not $script:bar) {
        $steps = if ($script:page) { $script:page.steps } else { @() }
        $body.SuspendLayout()
        Clear-Page
        Show-Steps ([pscustomobject]@{ steps = $steps; step = $steps.Count - 1 })
        $title = Add-Text $m.title $big $navy 14
        $label = Add-Text ' ' $base ([System.Drawing.Color]::Black) 6
        $bar = New-Object System.Windows.Forms.ProgressBar
        $bar.Height = Px 22; $bar.MarqueeAnimationSpeed = 30
        Add-Row $bar
        $gap = Add-Text ' ' $base $faint 6
        $log = New-Object System.Windows.Forms.TextBox
        $log.Multiline = $true; $log.ReadOnly = $true; $log.ScrollBars = 'Vertical'; $log.Height = Px 230
        $log.BackColor = Rgb 248 249 251; $log.BorderStyle = 'FixedSingle'; $log.TabStop = $false
        Add-Row $log
        $script:bar = @{ title = $title; label = $label; bar = $bar; log = $log; detail = $gap }
        $body.ResumeLayout()
        $next.Visible = $false; $back.Visible = $false
        $cancel.Text = $m.cancel_text; $script:stopText = $m.confirm_stop; $cancel.Visible = $true
    }
    $b = $script:bar
    $b.title.Text = $m.title; $b.label.Text = if ($m.label -eq $m.title) { ' ' } else { $m.label }
    if ($null -eq $m.percent) {
        $b.bar.Style = 'Marquee'; $b.detail.Text = ' '
    } else {
        $b.bar.Style = 'Continuous'; $b.bar.Value = [Math]::Max(0, [Math]::Min(100, [int]$m.percent))
        $b.detail.Text = ('{0} %   {1}' -f $m.percent, $m.detail).Trim()
    }
    $cancel.Enabled = [bool]$m.cancel -and -not $script:cancelling
}

function Request-Cancel {
    $working = [bool]$script:bar
    if ($working -and -not $cancel.Enabled) { return }
    $text = if ($working) { $script:stopText } elseif (Has $script:page 'confirm_cancel') { $script:page.confirm_cancel } else { '' }
    if ($text) {
        $answer = [System.Windows.Forms.MessageBox]::Show($form, $text, $form.Text, 'YesNo', 'Question', 'Button2')
        if ($answer -ne 'Yes') { return }
    }
    if ($working) { $script:cancelling = $true; $cancel.Enabled = $false }
    Send-Answer 'cancel'
}
$script:cancelling = $false
$script:stopText = ''     # lo manda el motor, en el idioma elegido
$next.Add_Click({ Send-Answer 'next' })
$back.Add_Click({ Send-Answer 'back' })
$cancel.Add_Click({ Request-Cancel })
$form.Add_KeyDown({ if ($_.KeyCode -eq 'Escape') { $_.Handled = $true; if ($cancel.Visible) { Request-Cancel } } })
$form.Add_FormClosing({
    if ($script:ended) { return }
    $_.Cancel = $true
    if (Has $script:page 'final') { if (-not $script:bar) { Send-Answer 'close' } } else { Request-Cancel }
})

# --- mensajes del motor ---------------------------------------------------------------------
$script:task = $reader.ReadLineAsync()
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 50
$timer.Add_Tick({
    for ($n = 0; $n -lt 50 -and -not $script:ended -and $script:task.IsCompleted; $n++) {
        $line = if ($script:task.IsFaulted) { $null } else { $script:task.Result }
        if ($null -eq $line) { $script:ended = $true; $timer.Stop(); $form.Close(); return }
        $script:task = $reader.ReadLineAsync()
        $m = ConvertFrom-Json $line
        switch ($m.type) {
            'page' { $script:cancelling = $false; Show-Page $m }
            'progress' { Show-Progress $m }
            'log' { if ($script:bar) { $script:bar.log.AppendText($m.text.Replace("`n", "`r`n") + "`r`n") } }
            'close' { $script:ended = $true; $timer.Stop(); $form.Close(); return }
        }
    }
})
$form.Add_Shown({ $form.Activate(); Send-Event @{ event = 'ready' }; $timer.Start() })
[void]$form.ShowDialog()
$writer.Dispose()
