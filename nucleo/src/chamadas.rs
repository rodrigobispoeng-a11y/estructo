//! PG.83 (24/12/2026): o texto de uma chamada contra as linhas e os outros textos do detalhe
//! (`desenho/chamadas_tipicos.afastar`): `_ret_x_seg` com a triagem de `perto`, e `_ret_x_ret`, nas mesmas contas da
//! referência em Python, que continua no lugar. Número que não seja float exato e finito devolve None, e a referência faz a
//! conta. PG.84: `Linhas` e `Retangulos` = `_segmento_no_retangulo` e `_retangulos_se_tocam` de
//! `aplicacoes/cabos_laje_desenho.py`, as cotas da planta de cabos. A mesma contagem (tests/test_chamadas_rust_pg83.py).

use pyo3::prelude::*;
use pyo3::types::{PyFloat, PyList, PyTuple};

use crate::py_hypot;

type Pt = (f64, f64);

fn ponto(o: &Bound<'_, PyAny>) -> Option<Pt> {
    let t = o.cast_exact::<PyTuple>().ok()?;
    if t.len() != 2 {
        return None;
    }
    let n = |i: usize| t.get_borrowed_item(i).ok()?.cast_exact::<PyFloat>().ok().map(|v| v.value()).filter(|v| v.is_finite());
    Some((n(0)?, n(1)?))
}

fn retangulo(o: &Bound<'_, PyAny>) -> Option<[Pt; 4]> {
    let l = o.cast_exact::<PyList>().ok()?;
    if l.len() != 4 {
        return None;
    }
    let mut r = [(0.0, 0.0); 4];
    for (v, q) in r.iter_mut().zip(l.iter()) {
        *v = ponto(&q)?;
    }
    Some(r)
}

/// `o` de `_cruza`
fn lado(p: Pt, q: Pt, r: Pt) -> f64 {
    (q.0 - p.0) * (r.1 - p.1) - (q.1 - p.1) * (r.0 - p.0)
}

fn cruza(a: Pt, b: Pt, c: Pt, d: Pt) -> bool {
    lado(a, b, c) * lado(a, b, d) < 0.0 && lado(c, d, a) * lado(c, d, b) < 0.0
}

fn dentro(p: Pt, r: &[Pt; 4]) -> bool {
    let s: [f64; 4] = std::array::from_fn(|i| lado(r[i], r[(i + 1) % 4], p));
    s.iter().all(|&v| v > 0.0) || s.iter().all(|&v| v < 0.0)
}

fn ret_x_seg(r: &[Pt; 4], a: Pt, b: Pt) -> bool {
    dentro(a, r) || dentro(b, r) || (0..4).any(|i| cruza(r[i], r[(i + 1) % 4], a, b))
}

fn ret_x_ret(r1: &[Pt; 4], r2: &[Pt; 4]) -> bool {
    (0..4).any(|i| ret_x_seg(r1, r2[i], r2[(i + 1) % 4])) || dentro(r2[0], r1) || dentro(r1[0], r2)
}

/// O que o texto não pode encostar: as linhas e os retângulos dos outros textos (já sem a folga deles).
#[pyclass(frozen)]
pub struct Obstaculos {
    segmentos: Vec<(Pt, Pt)>,
    retangulos: Vec<[Pt; 4]>,
}

fn ler_segmentos(lista: &Bound<'_, PyList>) -> Option<Vec<(Pt, Pt)>> {
    lista
        .iter()
        .map(|s| {
            let s = s.cast_into_exact::<PyTuple>().ok()?;
            (s.len() == 2).then_some(())?;
            Some((ponto(&s.get_item(0).ok()?)?, ponto(&s.get_item(1).ok()?)?))
        })
        .collect()
}

#[pyfunction]
pub fn obstaculos_do_texto(segmentos: &Bound<'_, PyList>, retangulos: &Bound<'_, PyList>) -> Option<Obstaculos> {
    let segmentos = ler_segmentos(segmentos)?;
    let retangulos = retangulos.iter().map(|r| retangulo(&r)).collect::<Option<_>>()?;
    Some(Obstaculos { segmentos, retangulos })
}

#[pymethods]
impl Obstaculos {
    /// Quantas linhas e quantos textos os `textos` (retângulos) tocam, somados.
    fn tocados(&self, textos: &Bound<'_, PyList>) -> Option<usize> {
        let mut n = 0;
        for t in textos.iter() {
            let r = retangulo(&t)?;
            let (mut x0, mut y0, mut x1, mut y1) = (r[0].0, r[0].1, r[0].0, r[0].1);
            for q in &r[1..] {
                x0 = x0.min(q.0);
                y0 = y0.min(q.1);
                x1 = x1.max(q.0);
                y1 = y1.max(q.1);
            }
            n += self
                .segmentos
                .iter()
                .filter(|(a, b)| {
                    !(a.0.max(b.0) < x0 || a.0.min(b.0) > x1 || a.1.max(b.1) < y0 || a.1.min(b.1) > y1) && ret_x_seg(&r, *a, *b)
                })
                .count();
            n += self.retangulos.iter().filter(|o| ret_x_ret(&r, o)).count();
        }
        Some(n)
    }
}

// ---------------------------------------------------------------------------------------- PG.84: a planta de cabos

/// `max(a, b)` e `min(a, b)` do Python.
fn maior(a: f64, b: f64) -> f64 {
    if b > a {
        b
    } else {
        a
    }
}

fn menor(a: f64, b: f64) -> f64 {
    if b < a {
        b
    } else {
        a
    }
}

/// Os segmentos que o texto não pode tocar.
#[pyclass(frozen)]
pub struct Linhas(Vec<(Pt, Pt)>);

#[pyfunction]
pub fn linhas_do_texto(segmentos: &Bound<'_, PyList>) -> Option<Linhas> {
    ler_segmentos(segmentos).map(Linhas)
}

#[pymethods]
impl Linhas {
    /// Quantos segmentos chegam a menos de `folga` do retângulo girado (`_segmento_no_retangulo`).
    fn tocados(&self, ret: &Bound<'_, PyAny>, folga: f64) -> Option<usize> {
        let r = retangulo(ret)?;
        let (o, p1, p3) = (r[0], r[1], r[3]);
        let (ux, uy) = (p1.0 - o.0, p1.1 - o.1);
        let (vx, vy) = (p3.0 - o.0, p3.1 - o.1);
        let (lu, lv) = (py_hypot(ux, uy), py_hypot(vx, vy));
        if lu < 1e-12 || lv < 1e-12 {
            return Some(0);
        }
        let (ux, uy, vx, vy) = (ux / lu, uy / lu, vx / lv, vy / lv);
        let loc = |p: Pt| ((p.0 - o.0) * ux + (p.1 - o.1) * uy, (p.0 - o.0) * vx + (p.1 - o.1) * vy);
        let toca = |a: Pt, b: Pt| {
            let ((x0, y0), (x1, y1)) = (loc(a), loc(b));
            let (mut t0, mut t1) = (0.0, 1.0);
            let (dx, dy) = (x1 - x0, y1 - y0);
            for (p, q) in [(-dx, x0 + folga), (dx, lu + folga - x0), (-dy, y0 + folga), (dy, lv + folga - y0)] {
                if p.abs() < 1e-15 {
                    if q < 0.0 {
                        return false;
                    }
                } else {
                    let r = q / p;
                    if p < 0.0 {
                        t0 = maior(t0, r);
                    } else {
                        t1 = menor(t1, r);
                    }
                    if t0 > t1 {
                        return false;
                    }
                }
            }
            true
        };
        Some(self.0.iter().filter(|(a, b)| toca(*a, *b)).count())
    }
}

/// Os retângulos dos textos já colocados.
#[pyclass(frozen)]
pub struct Retangulos(Vec<[Pt; 4]>);

#[pyfunction]
pub fn retangulos_do_texto(retangulos: &Bound<'_, PyList>) -> Option<Retangulos> {
    retangulos.iter().map(|r| retangulo(&r)).collect::<Option<_>>().map(Retangulos)
}

/// `_retangulos_se_tocam`: separação por eixos.
fn se_tocam(r1: &[Pt; 4], r2: &[Pt; 4], folga: f64) -> bool {
    let faixa = |r: &[Pt; 4], ax: f64, ay: f64| {
        let p = r.map(|q| q.0 * ax + q.1 * ay);
        (p.iter().copied().fold(p[0], menor), p.iter().copied().fold(p[0], maior))
    };
    for ret in [r1, r2] {
        for k in 0..2 {
            let (ex, ey) = (ret[k + 1].0 - ret[k].0, ret[k + 1].1 - ret[k].1);
            let n = py_hypot(ex, ey);
            if n < 1e-12 {
                continue;
            }
            let (ax, ay) = (-ey / n, ex / n);
            let ((min1, max1), (min2, max2)) = (faixa(r1, ax, ay), faixa(r2, ax, ay));
            if max1 + folga < min2 || max2 + folga < min1 {
                return false;
            }
        }
    }
    true
}

#[pymethods]
impl Retangulos {
    /// Quantos retângulos ficam a menos de `folga` do retângulo `ret`.
    fn tocados(&self, ret: &Bound<'_, PyAny>, folga: f64) -> Option<usize> {
        let r = retangulo(ret)?;
        Some(self.0.iter().filter(|o| se_tocam(&r, o, folga)).count())
    }
}
