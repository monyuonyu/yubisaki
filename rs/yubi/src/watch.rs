//! 見張りの判断（Windows には関わらない）。人の入力と自分の入力を見分け、Esc を 1 秒以内に 2 回で一時停止、手の最中に触られたら印を付ける（止めない）
/// 割り当ての無いキー。ほかのソフトが「空押し」に使う。人が打つキーには出ない
fn unused(v: u32) -> bool { matches!(v, 0x07 | 0x0a | 0x0b | 0x0e | 0x0f | 0x3a..=0x40 | 0x5e | 0x88..=0x8f | 0x97..=0x9f | 0xb8 | 0xb9 | 0xc1..=0xda | 0xe0 | 0xe8 | 0xff) }
/// 時刻は秒。始めは、どれも「ずっと前」
pub struct Watch { pub stopped: bool, pub paused: bool, pub reason: String, busy: bool, cut: String, touched: String, pub human: f64, esc: f64, ended: f64, anchor: Option<(i32, i32)>, /// 自分の印つきの入力が最後に届いた時刻（見張りが生きているかの確かめ）
    pub marked: f64 }
impl Default for Watch { fn default() -> Watch { Watch { stopped: false, paused: false, reason: String::new(), busy: false, cut: String::new(), touched: String::new(), human: 0.0, esc: 0.0, ended: -1e9, anchor: None, marked: 0.0 } } }
pub enum Mouse { Press, Move, Other }
impl Watch {
    /// down は押したとき、soft はほかのソフトが送った物、mine は自分の印つき
    pub fn key(&mut self, vk: u32, down: bool, soft: bool, mine: bool, now: f64) { if mine { self.marked = now; return } if soft && unused(vk) || !down { return } if vk == 0x1b { if now - self.esc < 1.0 && (self.busy || now - self.ended < 30.0) { self.paused = true } self.esc = now } self.human = now; if self.busy && self.touched.is_empty() { self.touched = format!("キーボードが押されました（vk=0x{vk:02X}）") } }
    pub fn mouse(&mut self, k: Mouse, x: i32, y: i32, mine: bool, now: f64) { if mine { self.marked = now; self.anchor = Some((x, y)); return } let why = match k { Mouse::Press => "マウスがクリックされました", Mouse::Move => match self.anchor { None => { self.anchor = Some((x, y)); return } Some(a) if (x - a.0).abs() + (y - a.1).abs() > 12 => { self.anchor = Some((x, y)); "マウスが動かされました" } _ => return }, Mouse::Other => return }; self.human = now; if self.busy && self.touched.is_empty() { self.touched = why.into() } }
    pub fn begin(&mut self) { if !self.stopped { self.cut.clear() } self.touched.clear(); self.anchor = None; self.busy = true } pub fn end(&mut self, now: f64) { self.busy = false; self.ended = now } /// この手のあいだに人が触ったか（読んだら消す）
    pub fn note(&mut self, t: &str) { self.touched = t.into() } pub fn touch(&mut self) -> String { std::mem::take(&mut self.touched) } pub fn interrupted(&self) -> &str { if !self.cut.is_empty() { &self.cut } else if self.stopped { &self.reason } else { "" } } pub fn resume(&mut self) { self.stopped = false; self.reason.clear(); self.cut.clear() } pub fn stop(&mut self, why: &str) { self.stopped = true; self.reason = why.into(); self.cut = why.into() }
}
