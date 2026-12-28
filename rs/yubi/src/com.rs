//! Windows の COM を直接呼ぶための小さな道具。何番目の関数かは、mingw の見出しから出した
use std::{ffi::c_void, ptr::null_mut}; pub type P = *mut c_void; pub type Hr = i32;
#[repr(C)] #[derive(Clone, Copy, PartialEq)] pub struct Guid(u32, u16, u16, [u8; 8]); pub const fn g(a: u32, b: u16, c: u16, d: u64) -> Guid { Guid(a, b, c, d.to_be_bytes()) }
#[macro_export] macro_rules! com { ($o:expr, $n:expr, fn($($t:ty),*) -> $r:ty $(, $a:expr)*) => {{ let o: $crate::com::P = $o; let f: unsafe extern "system" fn($crate::com::P $(, $t)*) -> $r = std::mem::transmute(*(*o.cast::<*const *const std::ffi::c_void>()).add($n)); f(o $(, $a)*) }}; }
#[link(name = "ole32")] extern "system" { fn CoInitializeEx(p: P, f: u32) -> Hr; fn CoCreateInstance(c: *const Guid, o: P, x: u32, i: *const Guid, p: *mut P) -> Hr; }
#[link(name = "oleaut32")] extern "system" { fn VariantClear(v: *mut Var) -> Hr; fn SysAllocStringLen(p: *const u16, n: u32) -> *mut u16; fn SysFreeString(p: *mut u16); fn SysStringLen(p: *const u16) -> u32; }
/// COM の物 1 つ。捨てると手放す。糸をまたげるのは、全部の糸を「どこからでも呼べる」組（MTA）にしているため
pub struct C(pub P); unsafe impl Send for C {} unsafe impl Sync for C {} impl Drop for C { fn drop(&mut self) { if !self.0.is_null() { unsafe { com!(self.0, 2, fn() -> u32) }; } } }
/// 失敗の番号
#[derive(Debug, Clone, Copy, PartialEq)] pub struct Bad(pub Hr); pub type R<T> = Result<T, Bad>; pub fn ck(h: Hr) -> R<()> { if h < 0 { Err(Bad(h)) } else { Ok(()) } }
/// 受け取る。成功でも空のことがある（None）
pub fn got(h: Hr, p: P) -> R<Option<C>> { ck(h)?; Ok((!p.is_null()).then_some(C(p))) } pub fn need(h: Hr, p: P) -> R<C> { got(h, p)?.ok_or(Bad(-1)) }
impl C { pub fn ask(&self, i: &Guid) -> R<C> { let mut p = null_mut(); let h = unsafe { com!(self.0, 0, fn(*const Guid, *mut P) -> Hr, i, &mut p) }; need(h, p) } }
pub fn init() { unsafe { CoInitializeEx(null_mut(), 0); } } pub fn make(class: &Guid, i: &Guid) -> R<C> { init(); let mut p = null_mut(); let h = unsafe { CoCreateInstance(class, null_mut(), 1 | 4, i, &mut p) }; need(h, p) }
/// 何でも入る箱（VARIANT）
#[repr(C)] pub struct Var { t: u16, r: [u16; 3], v: u64, w: u64 } impl Default for Var { fn default() -> Var { Var { t: 0, r: [0; 3], v: 0, w: 0 } } } impl Drop for Var { fn drop(&mut self) { unsafe { VariantClear(self); } } }
#[repr(C)] struct Arr { dims: u16, fl: u16, sz: u32, locks: u32, _p: u32, data: P, n: u32, lo: i32 }
impl Var { /// 空（VT_EMPTY・VT_NULL）か
    pub fn none(&self) -> bool { self.t < 2 } pub fn bool(&self) -> Option<bool> { match self.t { 11 => Some(self.v as i16 != 0), 3 => Some(self.v as i32 != 0), _ => None } } pub fn int(&self) -> Option<i32> { (self.t == 3).then_some(self.v as i32) }
    pub fn text(&self) -> Option<String> { if self.t != 8 { return None } let p = self.v as *const u16; if p.is_null() { return Some(String::new()) } Some(unsafe { String::from_utf16_lossy(std::slice::from_raw_parts(p, SysStringLen(p) as usize)) }) }
    fn array<T: Copy>(&self, t: u16) -> Option<Vec<T>> { if self.t != 0x2000 | t { return None } let a = self.v as *const Arr; if a.is_null() { return None } unsafe { let a = &*a; if a.dims != 1 || a.sz as usize != size_of::<T>() || a.data.is_null() && a.n > 0 { return None } if a.n == 0 { return Some(vec![]) } Some(std::slice::from_raw_parts(a.data.cast::<T>(), a.n as usize).to_vec()) } } pub fn ints(&self) -> Option<Vec<i32>> { self.array(3) } pub fn reals(&self) -> Option<Vec<f64>> { self.array(5) } }
/// COM に渡す文字
pub struct Bstr(pub *mut u16); impl Bstr { pub fn new(s: &str) -> Bstr { let v: Vec<u16> = s.encode_utf16().collect(); Bstr(unsafe { SysAllocStringLen(v.as_ptr(), v.len() as u32) }) } /// もらった文字を取り出す
    pub fn text(&self) -> String { if self.0.is_null() { return String::new() } unsafe { String::from_utf16_lossy(std::slice::from_raw_parts(self.0, SysStringLen(self.0) as usize)) } } } impl Drop for Bstr { fn drop(&mut self) { unsafe { SysFreeString(self.0) } } }
