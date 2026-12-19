var f = new Form { Text = "試験の窓", Width = 400, Height = 200 };
var t = new TextBox { Left = 10, Top = 10, Width = 300, Name = "入力" };
var b = new Button { Left = 10, Top = 50, Text = "押す", Name = "押す" };
var l = new Label { Left = 10, Top = 90, Width = 300, Text = "まだ" };
b.Click += (_, _) => l.Text = "押された: " + t.Text;
f.Controls.AddRange(new Control[] { t, b, l });
Application.Run(f);
