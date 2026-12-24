//! PG.76 (24/12/2026): a linha neutra de `vigas/flexao.verificar` (17.2.2): as 200 bissecções da resultante das forças
//! (`forcas`, com `_perfil`, `bloco` e `Aco.tensao`), nas mesmas contas e na mesma ordem da referência em Python, que
//! continua no lugar. Igual bit a bit (tests/test_flexao_rust_pg76.py).

use pyo3::prelude::*;
use pyo3::types::{PyFloat, PyList};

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
