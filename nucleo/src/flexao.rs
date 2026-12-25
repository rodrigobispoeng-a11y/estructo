//! PG.76 (24/12/2026): a linha neutra de `vigas/flexao.verificar` (17.2.2): as 200 bissecções da resultante das forças
//! (`forcas`, com `_perfil`, `bloco` e `Aco.tensao`), nas mesmas contas e na mesma ordem da referência em Python, que
//! continua no lugar. Igual bit a bit (tests/test_flexao_rust_pg76.py).

use pyo3::prelude::*;
use pyo3::types::{PyFloat, PyList, PyTuple};

use crate::encontros::soma_py;

struct Dados {
    d_max: f64,
    eps_cu: f64,
    eps_su: f64,
    lam: f64,
    sigma_cd: f64,
    h: f64,
    b1: f64,
    t1: f64,
    b2: f64,
    fyd: f64,
    es: f64,
    camadas: Vec<(f64, f64)>, // (área, profundidade)
}

impl Dados {
    /// `forcas(x)[0]`: a resultante do concreto e do aço com a linha neutra em x.
    fn resultante(&self, x: f64) -> f64 {
        // `_perfil`
        let x23 = self.eps_cu / (self.eps_cu + self.eps_su);
        let (eps_c, k) = if x <= x23 * self.d_max {
            let k = self.eps_su / (self.d_max - x);
            (k * x, k)
        } else {
            (self.eps_cu, self.eps_cu / x)
        };
        // `bloco`
        let lx = self.lam * x;
        let y = if self.h < lx { self.h } else { lx };
        let s = self.sigma_cd;
        let rc = if y <= self.t1 || self.t1 == 0.0 {
            let largura = if self.t1 != 0.0 { self.b1 } else { self.b2 };
            s * largura * y
        } else {
            s * (self.b1 - self.b2) * self.t1 + s * self.b2 * y
        };
        rc + soma_py(self.camadas.iter().map(|&(area, yc)| {
            // `Aco.tensao`: max(−fyd, min(fyd, es·ε))
            let v = self.es * (eps_c - k * yc);
            let m = if v < self.fyd { v } else { self.fyd };
            area * if m > -self.fyd { m } else { -self.fyd }
        }))
    }
}

/// A linha neutra x (média do último intervalo da bissecção). None: algum valor não é float exato do Python, e a
/// referência faz a conta. `dados` = [d_max, εcu, εsu, λ, σcd, h, b1, t1, b2, fyd, Es]; −inf: a armadura não se equilibra.
#[pyfunction]
pub fn flexao_linha_neutra(dados: &Bound<'_, PyList>, areas: &Bound<'_, PyList>, ys: &Bound<'_, PyList>) -> Option<f64> {
    let ler = |l: &Bound<'_, PyList>| -> Option<Vec<f64>> {
        l.iter().map(|v| v.cast_exact::<PyFloat>().ok().map(|f| f.value()).filter(|f| f.is_finite())).collect()
    };
    let v = ler(dados)?;
    let (areas, ys) = (ler(areas)?, ler(ys)?);
    let [d_max, eps_cu, eps_su, lam, sigma_cd, h, b1, t1, b2, fyd, es] = v[..] else { return None };
    if areas.len() != ys.len() {
        return None;
    }
    let d = Dados { d_max, eps_cu, eps_su, lam, sigma_cd, h, b1, t1, b2, fyd, es, camadas: areas.into_iter().zip(ys).collect() };
    let (mut lo, mut hi) = (1e-6, d_max * (1.0 - 1e-9));
    if d.resultante(hi) < 0.0 {
        return Some(f64::NEG_INFINITY);
    }
    for _ in 0..200 {
        let meio = (lo + hi) / 2.0;
        if d.resultante(meio) > 0.0 {
            hi = meio;
        } else {
            lo = meio;
        }
    }
    Some((lo + hi) / 2.0)
}

// ------------------------------------------------------------------- PG.81: a envoltória de M deslocada de aℓ (18.3.2.3.1)

const TOL: f64 = 1e-9; // vigas/esforcos.TOL

fn finitos(o: &Bound<'_, PyAny>) -> Option<Vec<f64>> {
    o.cast_exact::<PyTuple>()
        .ok()?
        .iter_borrowed()
        .map(|v| v.cast_exact::<PyFloat>().ok().map(|v| v.value()).filter(|v| v.is_finite()))
        .collect()
}

/// `max(a, b)` e `min(a, b)` do Python: nos iguais (0.0 e −0.0) fica o primeiro.
fn maximo(a: f64, b: f64) -> f64 {
    if b > a {
        b
    } else {
        a
    }
}

fn minimo(a: f64, b: f64) -> f64 {
    if b < a {
        b
    } else {
        a
    }
}

/// `dimensionamento._valores`: cada valor da série em x, na ordem.
fn valores(xs: &[f64], ys: &[f64], x: f64, f: &mut impl FnMut(f64)) {
    let (x0, x1) = (xs[0], xs[xs.len() - 1]);
    let mut na_ponta = |p: f64| xs.iter().zip(ys).filter(|(v, _)| (*v - p).abs() <= TOL).for_each(|(_, &y)| f(y));
    if x <= x0 + TOL {
        return if x < x0 - TOL { f(ys[0]) } else { na_ponta(x0) };
    }
    if x >= x1 - TOL {
        return if x > x1 + TOL { f(ys[ys.len() - 1]) } else { na_ponta(x1) };
    }
    let lo = xs.partition_point(|&v| v < x - TOL);
    let hi = xs.partition_point(|&v| v <= x + TOL);
    if lo < hi {
        return ys[lo..hi].iter().for_each(|&y| f(y));
    }
    let i = lo - 1;
    f(ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i]))
}

/// A `janela` de `dimensionamento.envoltoria_decalada` em cada x de `gx`: o maior (ou o menor) valor da série na faixa de
/// ±aℓ de cada vão. `faixas`: [(início, fim, aℓ)], com início e fim talvez infinitos. None quando um número não é float
/// do Python, a série não está em ordem ou um x não tem valor (a referência faz a conta, ou acusa o erro).
#[pyfunction]
pub fn viga_janelas_decaladas(
    xs: &Bound<'_, PyAny>,
    ys: &Bound<'_, PyAny>,
    faixas: Vec<(Bound<'_, PyAny>, Bound<'_, PyAny>, Bound<'_, PyAny>)>,
    gx: Vec<Bound<'_, PyAny>>,
    maior: bool,
) -> Option<Vec<f64>> {
    let (xs, ys) = (finitos(xs)?, finitos(ys)?);
    if xs.is_empty() || xs.len() != ys.len() || xs.windows(2).any(|p| p[0] > p[1]) {
        return None;
    }
    let exato = |v: &Bound<'_, PyAny>| v.cast_exact::<PyFloat>().ok().map(|v| v.value()).filter(|v| !v.is_nan());
    let faixas: Vec<(f64, f64, f64)> =
        faixas.iter().map(|(a, b, al)| Some((exato(a)?, exato(b)?, exato(al)?))).collect::<Option<_>>()?;
    let (x0, x1) = (xs[0], xs[xs.len() - 1]);
    let mut saida = Vec::with_capacity(gx.len());
    for x in &gx {
        let x = exato(x).filter(|v| v.is_finite())?;
        let mut r: Option<f64> = None;
        let mut junta = |y: f64| {
            r = Some(match r {
                None => y,
                Some(v) if maior => maximo(v, y),
                Some(v) => minimo(v, y),
            })
        };
        for &(a, b, al) in &faixas {
            let lo = maximo(maximo(x - al, a), x0);
            let hi = minimo(minimo(x + al, b), x1);
            if !(lo <= hi + TOL) {
                continue;
            }
            valores(&xs, &ys, lo, &mut junta);
            valores(&xs, &ys, hi, &mut junta);
            let i = xs.partition_point(|&v| v < lo - TOL);
            for (&v, &y) in xs[i..].iter().zip(&ys[i..]) {
                if v > hi + TOL {
                    break;
                }
                junta(y);
            }
        }
        saida.push(r.filter(|v| v.is_finite())?);
    }
    Some(saida)
}
