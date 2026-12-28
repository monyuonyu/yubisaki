//! 小さな正規表現。安全の判定に使う書き方だけ: 文字・`.`・`[...]`・`\s \d \b`・`^`・`( | )`・`? * + {n} {n,}`（かっこのあとの繰り返しは `?` だけ）
//! 大文字と小文字は、頼めば区別しない。時間が掛かりすぎる文は None を返す（呼ぶ側は「聞く」に倒す）
#[derive(Debug, Clone)] enum One { Any, Is(char), Set(bool, Vec<(char, char)>, bool, bool) }
#[derive(Debug, Clone)] enum Node { One(One, usize, usize), Word, Start, Group(Vec<Vec<Node>>, bool) }
pub struct Re { n: Vec<Vec<Node>>, fold: bool, pub src: String }
const FUEL: usize = 20_000_000;
fn low(c: char) -> char { let mut l = c.to_lowercase(); match (l.next(), l.next()) { (Some(x), None) => x, _ => c } }
pub fn space(c: char) -> bool { c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c) }
fn digit(c: char) -> bool { c.is_ascii_digit() || ('０'..='９').contains(&c) }
fn word(c: char) -> bool { c.is_alphanumeric() || c == '_' }
struct P { c: Vec<char>, i: usize }
impl P {
    fn alts(&mut self) -> Vec<Vec<Node>> { let mut v = vec![vec![]]; while let Some(&c) = self.c.get(self.i) { match c { ')' => break, '|' => { self.i += 1; v.push(vec![]) } _ => { let n = self.item(); v.last_mut().unwrap().push(n) } } } v }
    fn item(&mut self) -> Node { let c = self.c[self.i]; self.i += 1; let one = match c {
        '^' => return Node::Start, '.' => One::Any, '[' => self.set(),
        '(' => { let a = self.alts(); assert_eq!(self.c.get(self.i), Some(&')')); self.i += 1; let q = self.c.get(self.i) == Some(&'?'); if q { self.i += 1 } assert!(!matches!(self.c.get(self.i), Some('*' | '+' | '{'))); return Node::Group(a, q) }
        '\\' => { let e = self.c[self.i]; self.i += 1; match e { 'b' => return Node::Word, 's' => One::Set(false, vec![], true, false), 'd' => One::Set(false, vec![], false, true), 'n' => One::Is('\n'), e => { assert!(!e.is_alphanumeric(), "知らない書き方 \\{e}"); One::Is(e) } } } c => One::Is(c) };
        let (a, b) = match self.c.get(self.i) { Some('?') => (0, 1), Some('*') => (0, usize::MAX), Some('+') => (1, usize::MAX), Some('{') => { let e = self.i + self.c[self.i..].iter().position(|c| *c == '}').unwrap(); let t: String = self.c[self.i + 1..e].iter().collect(); self.i = e; match t.split_once(',') { Some((a, "")) => (a.parse().unwrap(), usize::MAX), Some((a, b)) => (a.parse().unwrap(), b.parse().unwrap()), None => { let n = t.parse().unwrap(); (n, n) } } } _ => return Node::One(one, 1, 1) }; self.i += 1; Node::One(one, a, b) }
    fn set(&mut self) -> One { let not = self.c[self.i] == '^'; if not { self.i += 1 } let (mut v, mut s, mut d) = (vec![], false, false); while self.c[self.i] != ']' { let mut c = self.c[self.i]; self.i += 1; if c == '\\' { let e = self.c[self.i]; self.i += 1; match e { 's' => { s = true; continue } 'd' => { d = true; continue } 'n' => c = '\n', e => c = e } } if self.c[self.i] == '-' && self.c[self.i + 1] != ']' { let e = self.c[self.i + 1]; self.i += 2; v.push((c, e)) } else { v.push((c, c)) } } self.i += 1; One::Set(not, v, s, d) }
}
struct M<'a> { t: &'a [char], fold: bool, fuel: usize }
impl M<'_> {
    fn one(&self, o: &One, c: char) -> bool { match o { One::Any => c != '\n', One::Is(x) => c == *x || self.fold && low(c) == low(*x), One::Set(not, v, s, d) => { let has = |c: char| v.iter().any(|(a, b)| (*a..=*b).contains(&c)); let up = || { let mut u = c.to_uppercase(); match (u.next(), u.next()) { (Some(x), None) => x, _ => c } }; (has(c) || self.fold && (has(low(c)) || has(up())) || *s && space(c) || *d && digit(c)) != *not } } }
    /// n を i から当てはめ、続きを k に任せる。返すのは終わりの場所
    fn go(&mut self, n: &[Node], i: usize, k: &mut dyn FnMut(&mut Self, usize) -> Option<usize>) -> Option<usize> { if self.fuel == 0 { return None } self.fuel -= 1; let Some((h, rest)) = n.split_first() else { return k(self, i) }; match h {
        Node::Start => if i == 0 { self.go(rest, i, k) } else { None }, Node::Word => { let a = i > 0 && word(self.t[i - 1]); let b = i < self.t.len() && word(self.t[i]); if a != b { self.go(rest, i, k) } else { None } }
        Node::One(o, a, b) => { let mut n = 0; while n < *b && i + n < self.t.len() && self.one(o, self.t[i + n]) { n += 1 } self.fuel = self.fuel.saturating_sub(n); loop { if n < *a { return None } if let Some(e) = self.go(rest, i + n, k) { return Some(e) } if n == 0 || self.fuel == 0 { return None } n -= 1 } }
        Node::Group(v, q) => { for a in v { if let Some(e) = self.go(a, i, &mut |m, j| m.go(rest, j, k)) { return Some(e) } } if *q { self.go(rest, i, k) } else { None } } } }
}
impl Re {
    /// 書き方の間違いは、起動のときに落ちて分かる（中身は全部このプログラムの中に書いてある物）
    pub fn new(s: &str, fold: bool) -> Re { let mut p = P { c: s.chars().collect(), i: 0 }; let n = p.alts(); assert_eq!(p.i, p.c.len(), "{s}"); Re { n, fold, src: s.into() } }
    /// 最初に当てはまる所。Err は、時間が掛かりすぎて決められなかった
    pub fn find(&self, t: &[char]) -> Result<Option<(usize, usize)>, ()> { let mut m = M { t, fold: self.fold, fuel: FUEL }; for i in 0..=t.len() { for a in &self.n { if let Some(e) = m.go(a, i, &mut |_, j| Some(j)) { return Ok(Some((i, e))) } } if m.fuel == 0 { return Err(()) } } Ok(None) }
}
