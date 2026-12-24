//! PG.79 (24/12/2026): as contas de cada carga contra todas as barras de viga da grelha (`analitico/cargas.py`):
//! `projecoes` = `_projecao` de cada barra com o filtro da largura, de `_pontuais_na_grelha`; `perto` = o
//! `pg.distancia_ponto_segmento` de cada barra com o mesmo filtro, de `_partes_da_linha`. As mesmas contas e a mesma
//! ordem das referências em Python, que continuam no lugar.
//!
//! PG.82: `faixas_das_barras` = o peso de cada vazio da nervurada repartido pelas barras cuja faixa o cobre
//! (`_sem_o_peso_dos_vazios`: a área do recorte), e `intervalo_na_faixa` = `lajes/esforcos_rpu._intervalo_na_faixa`.
//!
//! Número que não seja float exato e finito devolve None, e a referência faz a conta. Igual bit a bit
//! (tests/test_cargas_rust_pg79.py).

use pyo3::prelude::*;
use pyo3::types::{PyFloat, PyList, PyTuple};

use crate::py_hypot;

type P3 = (f64, f64, f64);

struct Trecho {
    a: P3,
    c: P3,
    comp: f64,
    limite: f64,
}

/// Os trechos deformáveis das barras de viga, com a distância máxima de cada uma, na ordem do Python.
#[pyclass(frozen)]
pub struct TrechosDasVigas(Vec<Trecho>);

fn exato(o: &Bound<'_, PyAny>) -> Option<f64> {
    let v = o.cast_exact::<PyFloat>().ok()?.value();
    v.is_finite().then_some(v)
}

fn numeros<const N: usize>(o: &Bound<'_, PyAny>) -> Option<[f64; N]> {
    let t = o.cast_exact::<PyTuple>().ok()?;
    if t.len() != N {
        return None;
    }
    let mut r = [0.0; N];
    for (v, x) in r.iter_mut().zip(t.iter_borrowed()) {
        *v = exato(&x)?;
    }
    Some(r)
}

/// `trechos`: [(ponta a, ponta c, comprimento)] de `_Geometria.trecho`; `limites`: a distância máxima de cada barra.
#[pyfunction]
pub fn trechos_das_vigas(trechos: &Bound<'_, PyList>, limites: &Bound<'_, PyList>) -> Option<TrechosDasVigas> {
    if trechos.len() != limites.len() {
        return None;
    }
    let mut v = Vec::with_capacity(trechos.len());
    for (t, l) in trechos.iter().zip(limites.iter()) {
        let t = t.cast_into_exact::<PyTuple>().ok()?;
        if t.len() != 3 {
            return None;
        }
        let a = numeros::<3>(&t.get_item(0).ok()?)?;
        let c = numeros::<3>(&t.get_item(1).ok()?)?;
        v.push(Trecho {
            a: (a[0], a[1], a[2]),
            c: (c[0], c[1], c[2]),
            comp: exato(&t.get_item(2).ok()?)?,
            limite: exato(&l)?,
        });
    }
    Some(TrechosDasVigas(v))
}

/// `cargas._projecao`
fn projecao(t: &Trecho, p: (f64, f64)) -> (f64, P3, f64) {
    let (a, c, comp) = (t.a, t.c, t.comp);
    if comp <= 0.0 {
        return (0.0, a, py_hypot(a.0 - p.0, a.1 - p.1));
    }
    let u = ((c.0 - a.0) / comp, (c.1 - a.1) / comp, (c.2 - a.2) / comp);
    let mut s = (p.0 - a.0) * u.0 + (p.1 - a.1) * u.1;
    // `min(max(s, 0.0), comp)` do Python: troca só quando o outro é maior (menor)
    if 0.0 > s {
        s = 0.0;
    }
    if comp < s {
        s = comp;
    }
    let q = (a.0 + s * u.0, a.1 + s * u.1, a.2 + s * u.2);
    (s, q, py_hypot(q.0 - p.0, q.1 - p.1))
}

/// `pg.distancia_ponto_segmento`, em planta
fn distancia(t: &Trecho, p: (f64, f64)) -> f64 {
    let (dx, dy) = (t.c.0 - t.a.0, t.c.1 - t.a.1);
    let comp2 = dx * dx + dy * dy;
    if comp2 == 0.0 {
        return py_hypot(p.0 - t.a.0, p.1 - t.a.1);
    }
    let mut s = ((p.0 - t.a.0) * dx + (p.1 - t.a.1) * dy) / comp2;
    if s < 0.0 {
        s = 0.0;
    } else if s > 1.0 {
        s = 1.0;
    }
    py_hypot(p.0 - (t.a.0 + s * dx), p.1 - (t.a.1 + s * dy))
}

#[pymethods]
impl TrechosDasVigas {
    /// [(barra, posição, ponto projetado, distância)] das barras a até o limite delas do ponto, na ordem.
    fn projecoes(&self, ponto: &Bound<'_, PyAny>) -> Option<Vec<(usize, f64, P3, f64)>> {
        let p = numeros::<2>(ponto)?;
        Some(
            self.0
                .iter()
                .enumerate()
                .filter_map(|(i, t)| {
                    let (s, q, d) = projecao(t, (p[0], p[1]));
                    (d <= t.limite).then_some((i, s, q, d))
                })
                .collect(),
        )
    }

    /// As barras (número, na ordem) a até o limite delas do ponto.
    fn perto(&self, ponto: &Bound<'_, PyAny>) -> Option<Vec<usize>> {
        let p = numeros::<2>(ponto)?;
        Some(self.0.iter().enumerate().filter(|(_, t)| distancia(t, (p[0], p[1])) <= t.limite).map(|(i, _)| i).collect())
    }
}

// ----------------------------------------------------------------------------------- PG.82: os vazios da nervurada

type P2 = (f64, f64);

struct Faixa {
    a: P2,
    t: P2, // direção da barra
    comp: f64,
    w: f64,
    caixa: [f64; 4],
}

/// As faixas das barras da laje (a barra com a meia largura `w` para cada lado), na ordem do Python.
#[pyclass(frozen)]
pub struct FaixasDasBarras(Vec<Faixa>);

fn menor(a: f64, b: f64) -> f64 {
    if b < a {
        b
    } else {
        a
    }
}

fn maior(a: f64, b: f64) -> f64 {
    if b > a {
        b
    } else {
        a
    }
}

/// `trechos`: [((ponta a, ponta c, comprimento), meia largura)].
#[pyfunction]
pub fn faixas_das_barras(trechos: &Bound<'_, PyList>) -> Option<FaixasDasBarras> {
    let mut v = Vec::with_capacity(trechos.len());
    for item in trechos.iter() {
        let item = item.cast_into_exact::<PyTuple>().ok()?;
        if item.len() != 2 {
            return None;
        }
        let t = item.get_item(0).ok()?.cast_into_exact::<PyTuple>().ok()?;
        if t.len() != 3 {
            return None;
        }
        let a = numeros::<3>(&t.get_item(0).ok()?)?;
        let c = numeros::<3>(&t.get_item(1).ok()?)?;
        let comp = exato(&t.get_item(2).ok()?)?;
        let w = exato(&item.get_item(1).ok()?)?;
        v.push(Faixa {
            a: (a[0], a[1]),
            t: if comp > 0.0 { ((c[0] - a[0]) / comp, (c[1] - a[1]) / comp) } else { (0.0, 0.0) },
            comp,
            w,
            caixa: [menor(a[0], c[0]) - w, menor(a[1], c[1]) - w, maior(a[0], c[0]) + w, maior(a[1], c[1]) + w],
        });
    }
    Some(FaixasDasBarras(v))
}

/// Uma passada de `cargas._recortar`: a parte do polígono do lado de dentro de uma reta.
fn recortar_lado(pts: &[P2], dentro: impl Fn(P2) -> bool, corte: impl Fn(P2, P2) -> P2) -> Vec<P2> {
    let mut saida = Vec::with_capacity(pts.len() + 2);
    for (i, &b) in pts.iter().enumerate() {
        let a = pts[if i == 0 { pts.len() - 1 } else { i - 1 }];
        if dentro(b) {
            if !dentro(a) {
                saida.push(corte(a, b));
            }
            saida.push(b);
        } else if dentro(a) {
            saida.push(corte(a, b));
        }
    }
    saida
}

fn recortar(pts: Vec<P2>, x0: f64, y0: f64, x1: f64, y1: f64) -> Vec<P2> {
    let em_x = |x: f64| move |a: P2, b: P2| (x, a.1 + (x - a.0) * (b.1 - a.1) / (b.0 - a.0));
    let em_y = |y: f64| move |a: P2, b: P2| (a.0 + (y - a.1) * (b.0 - a.0) / (b.1 - a.1), y);
    let pts = recortar_lado(&pts, |p| p.0 >= x0, em_x(x0));
    let pts = recortar_lado(&pts, |p| p.0 <= x1, em_x(x1));
    let pts = recortar_lado(&pts, |p| p.1 >= y0, em_y(y0));
    recortar_lado(&pts, |p| p.1 <= y1, em_y(y1))
}

/// `pg.area_assinada`
fn area_assinada(p: &[P2]) -> f64 {
    if p.len() < 3 {
        return 0.0;
    }
    let mut soma = 0.0;
    for (i, a) in p.iter().enumerate() {
        let b = p[(i + 1) % p.len()];
        soma += a.0 * b.1 - b.0 * a.1;
    }
    soma / 2.0
}

#[pymethods]
impl FaixasDasBarras {
    /// [(número da barra, área da base do vazio coberta pela faixa dela)] das `candidatas`, na ordem delas.
    fn cobertas(&self, base: &Bound<'_, PyAny>, candidatas: Vec<usize>) -> Option<Vec<(usize, f64)>> {
        let base: Vec<P2> = if let Ok(l) = base.cast_exact::<PyList>() {
            l.iter().map(|q| numeros::<2>(&q).map(|q| (q[0], q[1]))).collect::<Option<_>>()?
        } else {
            base.cast_exact::<PyTuple>().ok()?.iter().map(|q| numeros::<2>(&q).map(|q| (q[0], q[1]))).collect::<Option<_>>()?
        };
        let &(x, y) = base.first()?;
        let (mut x0, mut y0, mut x1, mut y1) = (x, y, x, y);
        for q in &base {
            x0 = menor(x0, q.0);
            y0 = menor(y0, q.1);
            x1 = maior(x1, q.0);
            y1 = maior(y1, q.1);
        }
        let mut saida = Vec::new();
        for k in candidatas {
            let f = self.0.get(k)?;
            let c = &f.caixa;
            if f.comp <= 0.0 || x1 <= c[0] || x0 >= c[2] || y1 <= c[1] || y0 >= c[3] {
                continue;
            }
            let (tx, ty) = f.t;
            let local = base
                .iter()
                .map(|q| {
                    let (dx, dy) = (q.0 - f.a.0, q.1 - f.a.1);
                    (dx * tx + dy * ty, -dx * ty + dy * tx)
                })
                .collect();
            let area = area_assinada(&recortar(local, 0.0, -f.w, f.comp, f.w)).abs();
            if area > 1e-9 {
                saida.push((k, area));
            }
        }
        Some(saida)
    }
}

/// `esforcos_rpu._intervalo_na_faixa`: (corta?, início, fim) do trecho da reta (origem, u) no retângulo da barra a–b com a
/// largura dada.
#[pyfunction]
pub fn intervalo_na_faixa(
    origem: &Bound<'_, PyAny>,
    u: &Bound<'_, PyAny>,
    a: &Bound<'_, PyAny>,
    b: &Bound<'_, PyAny>,
    largura: &Bound<'_, PyAny>,
) -> Option<(bool, f64, f64)> {
    let (o, u, a, b) = (numeros::<2>(origem)?, numeros::<2>(u)?, numeros::<2>(a)?, numeros::<2>(b)?);
    let largura = exato(largura)?;
    let (dx, dy) = (b[0] - a[0], b[1] - a[1]);
    let n = py_hypot(dx, dy);
    if n == 0.0 {
        return None; // a referência acusa a divisão por zero
    }
    let d = (dx / n, dy / n);
    let comp = py_hypot(a[0] - b[0], a[1] - b[1]);
    let (mut lo, mut hi) = (f64::NEG_INFINITY, f64::INFINITY);
    let w = (o[0] - a[0], o[1] - a[1]);
    for (eixo, mn, mx) in [(d, 0.0, comp), ((-d.1, d.0), -largura / 2.0, largura / 2.0)] {
        let p0 = w.0 * eixo.0 + w.1 * eixo.1;
        let du = u[0] * eixo.0 + u[1] * eixo.1;
        if du.abs() < 1e-12 {
            if !(mn - 1e-12 <= p0 && p0 <= mx + 1e-12) {
                return Some((false, 0.0, 0.0));
            }
            continue;
        }
        let (t1, t2) = ((mn - p0) / du, (mx - p0) / du);
        lo = maior(lo, menor(t1, t2));
        hi = menor(hi, maior(t1, t2));
    }
    Some(if hi - lo > 1e-9 { (true, lo, hi) } else { (false, 0.0, 0.0) })
}
