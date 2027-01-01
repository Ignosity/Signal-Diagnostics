param([string]$Folder,[int]$OwnerId)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$owner=Get-Process -Id $OwnerId
$tray=New-Object System.Windows.Forms.NotifyIcon
$tray.Icon=[System.Drawing.SystemIcons]::Information
$tray.Text='Signal Diagnostics'
$form=New-Object System.Windows.Forms.Form
$form.Text='Signal'
$form.FormBorderStyle='FixedToolWindow'
$form.ControlBox=$false
$form.ShowInTaskbar=$false
$form.TopMost=$true
$form.StartPosition='Manual'
$form.Location=New-Object System.Drawing.Point(30,40)
$form.ClientSize=New-Object System.Drawing.Size(310,60)
$form.BackColor=[System.Drawing.Color]::FromArgb(12,23,34)
$label=New-Object System.Windows.Forms.Label
$label.Dock='Fill'
$label.TextAlign='MiddleCenter'
$label.Font=New-Object System.Drawing.Font('Consolas',10)
$label.ForeColor=[System.Drawing.Color]::Aquamarine
$form.Controls.Add($label)
$timer=New-Object System.Windows.Forms.Timer
$timer.Interval=800
$script:last=''
$script:overlay=$null
# Toggle the overlay without changing the background tray state.
$tray.add_DoubleClick({
 if($form.Visible){$form.Hide()}else{$form.Show()}
})
$menu=New-Object System.Windows.Forms.ContextMenuStrip
[void]$menu.Items.Add('Show / hide overlay',$null,{if($form.Visible){$form.Hide()}else{$form.Show()}})
[void]$menu.Items.Add('Exit widget',$null,{[System.Windows.Forms.Application]::ExitThread()})
$tray.ContextMenuStrip=$menu
# Read the latest status snapshot, update UI controls, and exit when the owner stops.
$timer.add_Tick({
 if($owner.HasExited -or [IO.File]::Exists("$Folder\stop")){[System.Windows.Forms.Application]::ExitThread();return}
 try{$v=[IO.File]::ReadAllText("$Folder\state.json") | ConvertFrom-Json}catch{return}
 $tray.Text=("Signal | "+$v.health+" | "+$v.ping).Substring(0,[Math]::Min(63,("Signal | "+$v.health+" | "+$v.ping).Length))
 $label.Text="Ping $($v.ping)   Jitter $($v.jitter)" + [Environment]::NewLine + "Loss $($v.loss)   $($v.health)"
 if($v.overlay -ne $script:overlay){
  if($v.overlay){$form.Show()}else{$form.Hide()}
  $script:overlay=$v.overlay
 }
 if($v.alert -and $script:last -ne $v.alert){$tray.ShowBalloonTip(4000,'Signal Diagnostics',$v.alert,[System.Windows.Forms.ToolTipIcon]::Info)}
 $script:last=$v.alert
})
try{
 $tray.Visible=$true
 $timer.Start()
 [IO.File]::WriteAllText("$Folder\ready",'1')
 [System.Windows.Forms.Application]::Run()
}finally{
 $timer.Dispose()
 $tray.Visible=$false
 $tray.Dispose()
 $form.Dispose()
}
