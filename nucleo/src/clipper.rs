//! IU.F163 (22/12/2026): o Clipper 6.4.2 do pyclipper (C++, `clipper/`), chamado pela ponte em C (`clipper/ponte.cpp`).
//! Mesmo código e mesmas opções do `pyclipper.Pyclipper()` (sem InitOptions): os polígonos saem iguais aos do Python.

use std::os::raw::c_int;

extern "C" {
    fn estructo_clipper_arvore(xy: *const i64, npts: *const i64, tipos: *const i32, ncaminhos: i32, operacao: i32,
                               preench_sujeito: i32, preench_recorte: i32, saida: *mut *mut i64, nsaida: *mut i64) -> c_int;
    fn estructo_clipper_caminhos(xy: *const i64, npts: *const i64, tipos: *const i32, ncaminhos: i32, operacao: i32,
                                 preench_sujeito: i32, preench_recorte: i32, saida: *mut *mut i64, nsaida: *mut i64) -> c_int;
    fn estructo_clipper_area(xy: *const i64, n: i64) -> f64;
    fn estructo_clipper_liberar(p: *mut i64);
}

pub type Caminho = Vec<(i64, i64)>;

// ClipType e PolyFillType do Clipper
pub const INTERSECAO: i32 = 0;
pub const DIFERENCA: i32 = 2;
pub const PAR_IMPAR: i32 = 0;
pub const NAO_ZERO: i32 = 1;

/// Como o pyclipper termina: `Caminho` = AddPath recusou (ClipperException no `AddPath`); `Excecao` = exceção do C++
/// (RuntimeError no Python); `Falhou` = Execute devolveu falso (ClipperException no `Execute`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Erro {
    Caminho,
    Excecao,
    Falhou,
}

/// Nó da PolyTree: é furo, contorno, filhos (na ordem do Clipper).
pub struct No {
    pub furo: bool,
    pub contorno: Caminho,
    pub filhos: Vec<No>,
}

fn montar(caminhos: &[(&[(i64, i64)], bool)]) -> (Vec<i64>, Vec<i64>, Vec<i32>) {
    let mut xy = Vec::new();
    let mut npts = Vec::with_capacity(caminhos.len());
    let mut tipos = Vec::with_capacity(caminhos.len());
    for (c, recorte) in caminhos {
        for &(x, y) in c.iter() {
            xy.push(x);
            xy.push(y);
        }
        npts.push(c.len() as i64);
        tipos.push(if *recorte { 1 } else { 0 });
    }
    (xy, npts, tipos)
}

type Funcao = unsafe extern "C" fn(*const i64, *const i64, *const i32, i32, i32, i32, i32, *mut *mut i64, *mut i64) -> c_int;

fn chamar(f: Funcao, caminhos: &[(&[(i64, i64)], bool)], operacao: i32, fs: i32, fc: i32) -> Result<Vec<i64>, Erro> {
    let (xy, npts, tipos) = montar(caminhos);
    let mut saida: *mut i64 = std::ptr::null_mut();
    let mut n: i64 = 0;
    // SAFETY: os vetores vivem até o fim da chamada; a ponte só lê `npts[i]` pontos de cada caminho e devolve um
    // bloco de `n` inteiros alocado por ela, liberado abaixo por `estructo_clipper_liberar`.
    let r = unsafe {
        f(xy.as_ptr(), npts.as_ptr(), tipos.as_ptr(), caminhos.len() as i32, operacao, fs, fc, &mut saida, &mut n)
    };
    let dados = if !saida.is_null() {
        // SAFETY: bloco de `n` inteiros escrito pela ponte.
        let v = unsafe { std::slice::from_raw_parts(saida, n as usize) }.to_vec();
        unsafe { estructo_clipper_liberar(saida) };
        v
    } else {
        Vec::new()
    };
    match r {
        0 => Ok(dados),
        1 => Err(Erro::Caminho),
        3 => Err(Erro::Falhou),
        _ => Err(Erro::Excecao),
    }
}

fn ler_no(s: &[i64], k: &mut usize) -> No {
    let furo = s[*k] != 0;
    let n = s[*k + 1] as usize;
    *k += 2;
    let mut contorno = Vec::with_capacity(n);
    for _ in 0..n {
        contorno.push((s[*k], s[*k + 1]));
        *k += 2;
    }
    let nf = s[*k] as usize;
    *k += 1;
    let filhos = (0..nf).map(|_| ler_no(s, k)).collect();
    No { furo, contorno, filhos }
}

/// `Pyclipper.Execute2`: os filhos da raiz da PolyTree. `caminhos`: (pontos, é recorte), na ordem dos `AddPath`.
pub fn arvore(caminhos: &[(&[(i64, i64)], bool)], operacao: i32, fs: i32, fc: i32) -> Result<Vec<No>, Erro> {
    let s = chamar(estructo_clipper_arvore, caminhos, operacao, fs, fc)?;
    let mut k = 1;
    Ok((0..s[0] as usize).map(|_| ler_no(&s, &mut k)).collect())
}

/// `Pyclipper.Execute`: os caminhos da solução.
pub fn caminhos(caminhos: &[(&[(i64, i64)], bool)], operacao: i32, fs: i32, fc: i32) -> Result<Vec<Caminho>, Erro> {
    let s = chamar(estructo_clipper_caminhos, caminhos, operacao, fs, fc)?;
    let mut k = 1;
    let mut saida = Vec::with_capacity(s[0] as usize);
    for _ in 0..s[0] as usize {
        let n = s[k] as usize;
        k += 1;
        saida.push((0..n).map(|j| (s[k + 2 * j], s[k + 2 * j + 1])).collect());
        k += 2 * n;
    }
    Ok(saida)
}

/// `pyclipper.Area`.
pub fn area(c: &[(i64, i64)]) -> f64 {
    let xy: Vec<i64> = c.iter().flat_map(|&(x, y)| [x, y]).collect();
    // SAFETY: `xy` tem 2·n inteiros.
    unsafe { estructo_clipper_area(xy.as_ptr(), c.len() as i64) }
}
