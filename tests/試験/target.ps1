# 試験の窓（WinForms）。PowerShell 5.1 は BOM 付き UTF-8 で読む。
Add-Type -AssemblyName System.Windows.Forms
$f = New-Object Windows.Forms.Form
$f.Text = "試験の窓"; $f.Width = 460; $f.Height = 330; $f.StartPosition = "CenterScreen"
$name = New-Object Windows.Forms.TextBox; $name.Left = 20; $name.Top = 20; $name.Width = 300; $name.AccessibleName = "お名前"
$pw = New-Object Windows.Forms.TextBox; $pw.Left = 20; $pw.Top = 55; $pw.Width = 300; $pw.UseSystemPasswordChar = $true; $pw.Text = "ひみつ123"; $pw.AccessibleName = "パスワード"
$chk = New-Object Windows.Forms.CheckBox; $chk.Left = 20; $chk.Top = 90; $chk.Width = 200; $chk.Text = "お知らせを受け取る"
$push = New-Object Windows.Forms.Button; $push.Left = 20; $push.Top = 125; $push.Width = 120; $push.Text = "押す"
$send = New-Object Windows.Forms.Button; $send.Left = 150; $send.Top = 125; $send.Width = 120; $send.Text = "送信する"
$memo = New-Object Windows.Forms.TextBox; $memo.Left = 20; $memo.Top = 165; $memo.Width = 400; $memo.Height = 60; $memo.Multiline = $true; $memo.AccessibleName = "メモ"
$out = New-Object Windows.Forms.Label; $out.Left = 20; $out.Top = 240; $out.Width = 400; $out.Text = "まだ押されていません"
$push.Add_Click({ $out.Text = "押されました: " + $name.Text })
$send.Add_Click({ $out.Text = "送信されました" })
$save = New-Object Windows.Forms.Button; $save.Left = 280; $save.Top = 125; $save.Width = 120; $save.Text = "保存…"
$save.Add_Click({
  $d = New-Object Windows.Forms.SaveFileDialog; $d.Filter = "テキスト (*.txt)|*.txt"; $d.Title = "名前を付けて保存"
  if ($d.ShowDialog($f) -eq "OK") { [IO.File]::WriteAllText($d.FileName, $memo.Text, [Text.Encoding]::UTF8); $out.Text = "保存しました: " + [IO.Path]::GetFileName($d.FileName) }
})
$f.Controls.AddRange(@($name, $pw, $chk, $push, $send, $save, $memo, $out))
[Windows.Forms.Application]::Run($f)
