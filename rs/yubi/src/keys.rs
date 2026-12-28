//! 送る入力の列を組み立てる（送りはしない）。座標は物理 px
/// 自分が送った入力の印（人の入力と見分ける）。"YUBI"
pub const MARK: usize = 0x59554249;
#[derive(Clone, Copy, Debug, PartialEq)] pub enum Ev { Key { vk: u16, scan: u16, fl: u32 }, Mouse { x: i32, y: i32, data: u32, fl: u32 } }
const VK: &[(&str, u16)] = &[("enter", 0xd), ("return", 0xd), ("tab", 0x9), ("esc", 0x1b), ("escape", 0x1b), ("space", 0x20), ("backspace", 0x8), ("delete", 0x2e), ("del", 0x2e), ("insert", 0x2d), ("home", 0x24), ("end", 0x23), ("pageup", 0x21), ("pagedown", 0x22), ("left", 0x25), ("up", 0x26), ("right", 0x27), ("down", 0x28), ("ctrl", 0x11), ("control", 0x11), ("shift", 0x10), ("alt", 0x12), ("win", 0x5b), ("menu", 0x5d), ("apps", 0x5d), ("printscreen", 0x2c), ("capslock", 0x14), ("henkan", 0x1c), ("muhenkan", 0x1d), ("kanji", 0x19), ("変換", 0x1c), ("無変換", 0x1d), ("半角/全角", 0x19), ("f1", 0x70), ("f2", 0x71), ("f3", 0x72), ("f4", 0x73), ("f5", 0x74), ("f6", 0x75), ("f7", 0x76), ("f8", 0x77), ("f9", 0x78), ("f10", 0x79), ("f11", 0x7a), ("f12", 0x7b), ("f13", 0x7c), ("f14", 0x7d), ("f15", 0x7e), ("f16", 0x7f), ("f17", 0x80), ("f18", 0x81), ("f19", 0x82), ("f20", 0x83), ("f21", 0x84), ("f22", 0x85), ("f23", 0x86), ("f24", 0x87)];
/// 0x21〜0x28 など、右側にもう 1 つある物の印が要るキー
fn far(v: u16) -> bool { matches!(v, 0x21..=0x28 | 0x2d | 0x2e | 0x5b..=0x5d | 0x6f | 0x90 | 0xa3 | 0xa5) }
pub fn key(vk: u16, up: bool) -> Ev { Ev::Key { vk, scan: 0, fl: if up { 2 } else { 0 } | far(vk) as u32 } }
/// "ctrl+s" を (キー, 離すか) の並びに。2 つ目は、飾りの無い 1 文字か（日本語入力がオンのときは押さない）。scan は、文字からキーを引く関数（引けなければ -1）
pub fn chord(s: &str, scan: impl Fn(char) -> i16) -> Result<(Vec<(u16, bool)>, bool), String> { let s = s.to_lowercase().replace(' ', ""); let p: Vec<&str> = s.split('+').filter(|p| !p.is_empty()).collect(); if p.is_empty() { return Err("key が空です".into()) } let named = |p: &str| VK.iter().find(|v| v.0 == p).map(|v| v.1); let mut v = vec![]; for p in &p { let mut c = p.chars(); match (named(p), c.next(), c.next()) { (Some(k), ..) => v.push(k), (None, Some(c), None) if c.is_ascii_alphanumeric() => v.push(c.to_ascii_uppercase() as u16), (None, Some(c), None) => { let r = scan(c); if r == -1 { return Err(format!("キー「{c}」を出せません")) } if r & 0x100 != 0 { v.push(0x10) } v.push(r as u16 & 0xff) } _ => return Err(format!("知らないキー「{p}」")) } } let bare = p.len() == 1 && named(p[0]).is_none(); Ok((v.iter().map(|k| (*k, false)).chain(v.iter().rev().map(|k| (*k, true))).collect(), bare)) }
/// 文字をそのまま（日本語入力を通らない）。改行は Shift+Enter（チャットで Enter だと送信されるため）
pub fn text(s: &str) -> Vec<Ev> { let mut o = vec![]; for c in s.replace("\r\n", "\n").replace('\r', "\n").chars() { if c == '\n' { o.extend([key(0x10, false), key(0x0d, false), key(0x0d, true), key(0x10, true)]); continue } for u in c.encode_utf16(&mut [0; 2]) { for up in [0, 2] { o.push(Ev::Key { vk: 0, scan: *u, fl: 4 | up }) } } } o }
/// 全部のモニタを合わせた範囲（左・上・幅・高さ）
#[derive(Clone, Copy, Debug)] pub struct Desk(pub i32, pub i32, pub i32, pub i32);
impl Desk { pub fn to(&self, x: i32, y: i32) -> Ev { let f = |v: i32, o: i32, n: i32| ((v as f64 - o as f64) * 65535.0 / (n - 1).max(1) as f64).round_ties_even() as i32; Ev::Mouse { x: f(x, self.0, self.2), y: f(y, self.1, self.3), data: 0, fl: 0xc001 } }
    /// 移動・押す・元の場所へ戻る、を 1 度に送る形で（間に人の動きが割り込めない）。button は 0 左・1 右・2 中
    pub fn click(&self, x: i32, y: i32, button: usize, count: usize, back: Option<(i32, i32)>) -> Vec<Ev> { let mut v = vec![self.to(x, y)]; for _ in 0..count { v.extend(press(button)) } v.extend(back.map(|b| self.to(b.0, b.1))); v }
    pub fn wheel(&self, x: i32, y: i32, n: i32, side: bool, back: Option<(i32, i32)>) -> Vec<Ev> { let mut v = vec![self.to(x, y), Ev::Mouse { x: 0, y: 0, data: (if side { n } else { -n } * 120) as u32, fl: if side { 0x1000 } else { 0x800 } }]; v.extend(back.map(|b| self.to(b.0, b.1))); v }
    /// 途中の場所（12 等分）
    pub fn path(&self, a: (i32, i32), b: (i32, i32)) -> Vec<Ev> { (1..=12).map(|i| { let f = |p: i32, q: i32| (p as f64 + (q as f64 - p as f64) * i as f64 / 12.0).round_ties_even() as i32; self.to(f(a.0, b.0), f(a.1, b.1)) }).collect() } }
pub fn press(button: usize) -> [Ev; 2] { let (d, u) = [(2, 4), (8, 0x10), (0x20, 0x40)][button]; [d, u].map(|fl| Ev::Mouse { x: 0, y: 0, data: 0, fl }) }
