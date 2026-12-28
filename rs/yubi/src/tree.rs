//! 窓の部品の木を、番号つきの短い文字にする。読み取りのしかた（Windows なら uia.rs）には関わらない
use std::collections::HashMap;
/// 同じ部品かどうかの印。Windows が付けた番号（RuntimeId）か、無ければ場所と名前
#[derive(Clone, Debug, PartialEq, Eq, Hash)] pub enum Key { Id(Vec<i32>), Look(usize, &'static str, String, [i32; 4]) }
#[derive(Clone)] pub struct Node { pub num: u32, pub key: Key, pub kind: &'static str, pub name: String, pub value: Option<String>, pub states: Vec<&'static str>, /// 左・上・幅・高さ（物理 px）
    pub rect: [i32; 4], pub depth: usize, pub password: bool, pub actions: Vec<&'static str>, /// 自分の窓を持つ部品なら、その番号
    pub hwnd: isize, pub class: String, #[cfg(windows)] pub el: Option<std::sync::Arc<crate::com::C>> }
impl Node { pub fn center(&self) -> (i32, i32) { let [l, t, w, h] = self.rect; (l + w.div_euclid(2), t + h.div_euclid(2)) } fn sign(&self) -> (&str, &Option<String>, &[&'static str]) { (&self.name, &self.value, &self.states) } }
/// 部品の番号を配る。読み取りをまたいで、同じ部品に同じ番号
pub struct Book { m: HashMap<Key, u32>, next: u32 } impl Default for Book { fn default() -> Book { Book { m: HashMap::new(), next: 1 } } } impl Book { pub fn number(&mut self, k: &Key) -> u32 { if let Some(n) = self.m.get(k) { return *n } let n = self.next; self.next += 1; self.m.insert(k.clone(), n); n } }
pub const MAX_NODES: usize = 3000; pub const MAX_LINES: usize = 400; pub const MAX_DEPTH: usize = 30; pub const MAX_VALUE: usize = 200;
/// 値を読む種類（パスワードでないと分かった物だけ）
pub fn has_value(k: &str) -> bool { matches!(k, "edit" | "combobox" | "spinner" | "slider" | "document") }
/// 名前も働きも無ければ、行にせず子だけを出す種類
fn plain(k: &str) -> bool { matches!(k, "pane" | "group" | "custom" | "window" | "titlebar" | "separator" | "thumb" | "scrollbar" | "text" | "image") }
/// 行にするか
pub fn shown(depth: usize, kind: &str, name: &str, acts: bool) -> bool { depth > 0 && !(plain(kind) && name.is_empty() && !acts) }
pub fn clean(s: &str) -> String { let s = s.replace(['\r', '\n'], " "); cut(s.trim_matches(crate::re::space), 120).map_or_else(|| s.trim_matches(crate::re::space).into(), |c| format!("{c}…")) }
fn cut(s: &str, n: usize) -> Option<&str> { s.char_indices().nth(n).map(|(i, _)| &s[..i]) }
pub fn value(v: &str) -> String { let s = v.replace("\r\n", "⏎").replace(['\n', '\r'], "⏎"); match cut(&s, MAX_VALUE) { Some(c) => format!("{c}…（全 {} 字）", v.chars().count()), None => s } }
#[derive(Default, Clone)] pub struct Snapshot { pub nodes: Vec<Node>, pub truncated: bool }
/// 絞り方。bounds は、物理 px の四角を表示用の座標に直す関数（渡すと各行に @x,y 幅x高さ）
#[derive(Default)] pub struct View<'a> { pub find: &'a str, pub under: Option<u32>, pub interactive: bool, pub bounds: Option<&'a dyn Fn([i32; 4]) -> [i32; 4]> }
impl Snapshot {
    pub fn get(&self, num: u32) -> Option<&Node> { self.nodes.iter().rev().find(|n| n.num == num) } pub fn contains(&self, s: &str) -> bool { self.nodes.iter().any(|n| n.name.contains(s) || n.value.as_deref().is_some_and(|v| v.contains(s))) }
    /// 前の読み取りと比べた印（+ 増えた・~ 変わった）を付けて、文字にする
    pub fn render(&self, old: Option<&Snapshot>, v: &View) -> String { let old: Option<HashMap<&Key, &Node>> = old.map(|o| o.nodes.iter().map(|n| (&n.key, n)).collect()); let mut l: Vec<&Node> = self.nodes.iter().collect();
        if let Some(u) = v.under { let Some(i) = self.nodes.iter().rposition(|n| n.num == u) else { return format!("部品 {u} はこの読み取りにありません") }; let d = self.nodes[i].depth; let j = (i + 1..self.nodes.len()).find(|j| self.nodes[*j].depth <= d).unwrap_or(self.nodes.len()); l = self.nodes[i..j].iter().collect() }
        if !v.find.is_empty() { let f = v.find.to_lowercase(); l.retain(|n| n.name.to_lowercase().contains(&f) || n.value.as_deref().is_some_and(|x| x.to_lowercase().contains(&f))) } if v.interactive { l.retain(|n| !n.actions.is_empty() || matches!(n.kind, "edit" | "link" | "combobox" | "checkbox" | "radio")) }
        let flat = !v.find.is_empty() || v.interactive; let base = l.iter().map(|n| n.depth).min().unwrap_or(1); let total = l.len(); let mut o: Vec<String> = l.iter().take(MAX_LINES).map(|n| { let mark = match &old { None => " ", Some(m) => match m.get(&n.key) { None => "+", Some(p) if p.sign() != n.sign() => "~", _ => " " } }; let mut s = format!("{mark}{}{} [{}] {}", if flat { String::new() } else { "  ".repeat((n.depth - base).min(8)) }, n.num, n.kind, n.name); if let Some(x) = &n.value { s += &format!(" = \"{x}\"") } if !n.states.is_empty() { s += &format!(" ({})", n.states.join("・")) } if let Some(b) = v.bounds { if n.rect[2] > 0 { let [x, y, w, h] = b(n.rect); s += &format!(" @{x},{y} {w}x{h}") } } s }).collect();
        if total > MAX_LINES { o.push(format!("…ほか {} 行。find（文字で探す）・under（部品の番号の下だけ）・interactive（操作できる部品だけ）で絞ってください", total - MAX_LINES)) } if self.truncated { o.push(format!("…（部品が {MAX_NODES} 個を超えたので、読むのを打ち切りました）")) } if flat && total == 0 { o.push("当てはまる部品がありません".into()) } o.join("\n") }
}
#[cfg(test)] mod tests { use super::*; fn n(num: u32, depth: usize, kind: &'static str, name: &str) -> Node { Node { num, key: Key::Id(vec![num as i32]), kind, name: name.into(), value: None, states: vec![], rect: [0, 0, 10, 10], depth, password: false, actions: vec![], hwnd: 0, class: String::new(), #[cfg(windows)] el: None } }
    #[test] fn marks_and_filters() { let a = Snapshot { nodes: vec![n(1, 1, "group", "A"), n(2, 2, "button", "押す"), n(3, 1, "edit", "欄")], truncated: false }; let mut b = Snapshot { nodes: a.nodes.clone(), truncated: false }; b.nodes[2].value = Some("x".into()); b.nodes.push(n(4, 1, "link", "OK")); assert_eq!(b.render(Some(&a), &View::default()), " 1 [group] A\n   2 [button] 押す\n~3 [edit] 欄 = \"x\"\n+4 [link] OK"); assert_eq!(b.render(None, &View { under: Some(1), ..Default::default() }), " 1 [group] A\n   2 [button] 押す"); assert_eq!(b.render(None, &View { find: "ok", ..Default::default() }), " 4 [link] OK"); assert_eq!(b.render(None, &View { find: "無い", ..Default::default() }), "当てはまる部品がありません") }
    #[test] fn long_names() { assert_eq!(clean(&format!(" {}\n", "あ".repeat(121))), "あ".repeat(120) + "…"); assert_eq!(clean("\r\n a \n"), "a"); assert_eq!(value(&"\r\n".repeat(201)), "⏎".repeat(200) + "…（全 402 字）"); let mut b = Book::default(); let k = |i| Key::Id(vec![i]); assert_eq!((b.number(&k(5)), b.number(&k(6)), b.number(&k(5))), (1, 2, 1)) }
}
