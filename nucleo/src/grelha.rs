//! PG.76 (24/12/2026): os trechos das linhas da malha dentro da laje (`grelha._dentro` e `grelha._intervalos`, com
//! `_longe_da_reta`, `_corte_reta`, `_parametro` e `_laje_ao_lado`), nas mesmas contas e na mesma ordem da referência em
//! Python, que continua no lugar (estructo/analitico/grelha.py).
//!
//! Só entra na conta o que a referência trataria como float do Python: coordenada que não seja float exato (numpy, inteiro
//! no polígono), infinita ou NaN, ou direção nula devolvem None, e a referência faz a conta (ou acusa o erro) no lugar.
//! Igual bit a bit (tests/test_grelha_rust_pg76.py).

use pyo3::prelude::*;
use pyo3::types::{PyFloat, PyInt, PyList, PyTuple};
use std::hint::black_box;

use crate::encontros::arredondar;
use crate::{distancia_ponto_segmento, ponto_no_poligono_cru, DENTRO, FORA, TOL};

type Pt = (f64, f64);

extern "C" {
    fn pow(x: f64, y: f64) -> f64;
}

/// `x ** 2` do Python (a `pow` da biblioteca C, que o CPython chama; o `black_box` impede a troca por `x * x`).
fn quadrado(x: f64) -> f64 {
    // SAFETY: função da biblioteca C sem pré-condição
    unsafe { pow(x, black_box(2.0)) }
}

fn exato(o: &Bound<'_, PyAny>) -> Option<f64> {
    let v = o.cast_exact::<PyFloat>().ok()?.value();
    v.is_finite().then_some(v)
}

/// Float exato ou inteiro pequeno: o ponto e a direção da reta, que só entram em contas com floats.
fn numero(o: &Bound<'_, PyAny>) -> Option<f64> {
    if let Some(v) = exato(o) {
        return Some(v);
    }
    let n: i32 = o.cast_exact::<PyInt>().ok()?.extract().ok()?;
    Some(n as f64)
}

fn par(o: &Bound<'_, PyAny>, ler: fn(&Bound<'_, PyAny>) -> Option<f64>) -> Option<Pt> {
    if let Ok(t) = o.cast_exact::<PyTuple>() {
        if t.len() < 2 {
            return None;
        }
        return Some((ler(&t.get_item(0).ok()?)?, ler(&t.get_item(1).ok()?)?));
    }
    let l = o.cast_exact::<PyList>().ok()?;
    if l.len() < 2 {
        return None;
    }
    Some((ler(&l.get_item(0).ok()?)?, ler(&l.get_item(1).ok()?)?))
}

fn poligono(o: &Bound<'_, PyAny>) -> Option<Vec<Pt>> {
    if let Ok(t) = o.cast_exact::<PyTuple>() {
        return t.iter_borrowed().map(|p| par(&p, exato)).collect();
    }
    o.cast_exact::<PyList>().ok()?.iter().map(|p| par(&p, exato)).collect()
}

/// `sorted(set(valores))`: dos iguais (0.0 e −0.0) fica o primeiro.
fn ordenado_sem_repetir(mut v: Vec<f64>) -> Vec<f64> {
    v.sort_by(|a, b| a.partial_cmp(b).unwrap()); // estável; sem NaN aqui
    v.dedup();
    v
}

/// `grelha._corte_reta`
fn corte_reta(p0: Pt, d: Pt, a: Pt, b: Pt) -> Option<f64> {
    let r = (b.0 - a.0, b.1 - a.1);
    let den = d.0 * r.1 - d.1 * r.0;
    if den.abs() < 1e-12 {
        return None;
    }
    let w = (a.0 - p0.0, a.1 - p0.1);
    let t = (w.0 * r.1 - w.1 * r.0) / den;
    let u = (w.0 * d.1 - w.1 * d.0) / den;
    (-1e-9 <= u && u <= 1.0 + 1e-9).then_some(t)
}

/// `grelha._dentro`; None quando um valor deixa de ser finito.
fn dentro_cru(p0: Pt, d: Pt, poli: &[Pt], borda: bool, lim: Option<Pt>) -> Option<Vec<Pt>> {
    let n = poli.len();
    let mut ts: Vec<f64> = Vec::with_capacity(n + 4);
    for i in 0..n {
        let (a, b) = (poli[i], poli[(i + 1) % n]);
        match corte_reta(p0, d, a, b) {
            Some(t) => ts.push(t),
            None => {
                for q in [a, b] {
                    let w = (q.0 - p0.0, q.1 - p0.1);
                    if (w.0 * d.1 - w.1 * d.0).abs() <= 1e-9 {
                        ts.push(w.0 * d.0 + w.1 * d.1);
                    }
                }
            }
        }
    }
    if let Some((l0, l1)) = lim {
        for t in ts.iter_mut() {
            let m = if l0 > *t { l0 } else { *t };
            *t = if l1 < m { l1 } else { m };
        }
        ts.push(l0);
        ts.push(l1);
    }
    if ts.iter().any(|t| !t.is_finite()) {
        return None;
    }
    let ts = ordenado_sem_repetir(ts.into_iter().map(|t| arredondar(t, 12)).collect());
    let mut saida: Vec<Pt> = Vec::new();
    for par in ts.windows(2) {
        let (t0, t1) = (par[0], par[1]);
        if t1 - t0 <= 1e-12 {
            continue;
        }
        let tm = (t0 + t1) / 2.0;
        let lugar = ponto_no_poligono_cru(p0.0 + tm * d.0, p0.1 + tm * d.1, poli);
        if lugar == DENTRO || (borda && lugar != FORA) {
            match saida.last_mut() {
                Some(u) if (u.1 - t0).abs() <= 1e-12 => u.1 = t1,
                _ => saida.push((t0, t1)),
            }
        }
    }
    Some(saida)
}

/// `grelha._longe_da_reta`
fn longe_da_reta(p0: Pt, d: Pt, poli: &[Pt]) -> bool {
    let mut lados = poli.iter().map(|q| (q.0 - p0.0) * d.1 - (q.1 - p0.1) * d.0);
    let Some(primeiro) = lados.next() else { return true };
    let (mut menor, mut maior) = (primeiro, primeiro);
    for v in lados {
        if v < menor {
            menor = v;
        }
        if v > maior {
            maior = v;
        }
    }
    let (a, b) = (menor.abs(), maior.abs());
    let relativa = 1e-8 * if b > a { b } else { a };
    let folga = if relativa > 1e-6 { relativa } else { 1e-6 };
    menor > folga || maior < -folga
}

/// `grelha._laje_ao_lado` (delta = 1e-4)
fn laje_ao_lado(p0: Pt, d: Pt, t: f64, contorno: &[Pt], obstaculos: &[Vec<Pt>]) -> bool {
    const DELTA: f64 = 1e-4;
    let m = (p0.0 + t * d.0, p0.1 + t * d.1);
    [-1.0f64, 1.0].iter().any(|sinal| {
        let q = (m.0 - sinal * DELTA * d.1, m.1 + sinal * DELTA * d.0);
        ponto_no_poligono_cru(q.0, q.1, contorno) != FORA
            && obstaculos.iter().all(|o| ponto_no_poligono_cru(q.0, q.1, o) == FORA)
    })
}

/// `grelha._intervalos`; `colado[i]`: do obstáculo i conta também a borda.
fn intervalos_cru(p0: Pt, d: Pt, contorno: &[Pt], obstaculos: &[Vec<Pt>], colado: &[bool], trecho_minimo: f64) -> Option<Vec<Pt>> {
    let mut trechos = dentro_cru(p0, d, contorno, true, None)?;
    for (poli, &borda) in obstaculos.iter().zip(colado) {
        if longe_da_reta(p0, d, poli) {
            continue;
        }
        for (c0, c1) in dentro_cru(p0, d, poli, borda, None)? {
            let mut novos = Vec::with_capacity(trechos.len() + 1);
            for &(t0, t1) in &trechos {
                if c1 <= t0 || c0 >= t1 {
                    novos.push((t0, t1));
                    continue;
                }
                if c0 > t0 + TOL {
                    novos.push((t0, c0));
                }
                if c1 < t1 - TOL {
                    novos.push((c1, t1));
                }
            }
            trechos = novos;
        }
    }
    trechos.retain(|&(t0, t1)| t1 - t0 > trecho_minimo);
    let den = quadrado(d.0) + quadrado(d.1);
    if den == 0.0 {
        return None; // direção nula: a referência acusa a divisão por zero
    }
    let mut cortes = Vec::new();
    for poli in std::iter::once(contorno).chain(obstaculos.iter().map(|o| o.as_slice())) {
        for q in poli {
            if ((q.0 - p0.0) * d.1 - (q.1 - p0.1) * d.0).abs() <= TOL {
                cortes.push(((q.0 - p0.0) * d.0 + (q.1 - p0.1) * d.1) / den);
            }
        }
    }
    if cortes.iter().any(|t| !t.is_finite()) {
        return None;
    }
    let cortes = ordenado_sem_repetir(cortes);
    let mut saida: Vec<Pt> = Vec::new();
    let mut marcos: Vec<f64> = Vec::new();
    for (t0, t1) in trechos {
        marcos.clear();
        marcos.push(t0);
        marcos.extend(cortes.iter().copied().filter(|&t| t0 + TOL < t && t < t1 - TOL));
        marcos.push(t1);
        for m in marcos.windows(2) {
            let (a, b) = (m[0], m[1]);
            if !laje_ao_lado(p0, d, (a + b) / 2.0, contorno, obstaculos) {
                continue;
            }
            match saida.last_mut() {
                Some(u) if (u.1 - a).abs() <= TOL => u.1 = b,
                _ => saida.push((a, b)),
            }
        }
    }
    saida.retain(|&(a, b)| b - a > TOL);
    Some(saida)
}

/// `grelha._dentro(p0, d, poli, borda=borda, lim=lim)`, ou None (a referência faz a conta).
#[pyfunction]
#[pyo3(signature = (p0, d, poli, borda, lim=None))]
pub fn grelha_dentro(p0: &Bound<'_, PyAny>, d: &Bound<'_, PyAny>, poli: &Bound<'_, PyAny>, borda: bool, lim: Option<&Bound<'_, PyAny>>) -> Option<Vec<Pt>> {
    let lim = match lim {
        Some(l) => Some(par(l, exato)?),
        None => None,
    };
    dentro_cru(par(p0, numero)?, par(d, numero)?, &poligono(poli)?, borda, lim)
}

/// `grelha._intervalos(p0, d, (contorno, obstaculos), colados)`, ou None (a referência faz a conta).
#[pyfunction]
pub fn grelha_intervalos(
    p0: &Bound<'_, PyAny>,
    d: &Bound<'_, PyAny>,
    contorno: &Bound<'_, PyAny>,
    obstaculos: &Bound<'_, PyAny>,
    colados: &Bound<'_, PyAny>,
    trecho_minimo: f64,
) -> Option<Vec<Pt>> {
    let (p0, d) = (par(p0, numero)?, par(d, numero)?);
    let colados: Vec<Bound<'_, PyAny>> = colados.try_iter().ok()?.collect::<PyResult<_>>().ok()?;
    let (mut obs, mut colado) = (Vec::new(), Vec::new());
    for o in obstaculos.try_iter().ok()? {
        let o = o.ok()?;
        obs.push(poligono(&o)?);
        colado.push(colados.iter().any(|c| c.is(&o)));
    }
    intervalos_cru(p0, d, &poligono(contorno)?, &obs, &colado, trecho_minimo)
}

/// Ponto de duas coordenadas (o Python separa `x, y`: com três acusa o erro na referência).
fn planta(o: &Bound<'_, PyAny>) -> Option<Pt> {
    (o.len().ok()? == 2).then(|| par(o, exato)).flatten()
}

/// PG.81: `grelha._distancia_poligono` (e a cópia do pórtico): 0 dentro ou na borda, senão a menor distância aos lados.
#[pyfunction]
pub fn distancia_ao_poligono(p: &Bound<'_, PyAny>, poli: &Bound<'_, PyAny>) -> Option<f64> {
    let p = planta(p)?;
    let poli: Vec<Pt> = if let Ok(t) = poli.cast_exact::<PyTuple>() {
        t.iter_borrowed().map(|q| planta(&q)).collect::<Option<_>>()?
    } else {
        poli.cast_exact::<PyList>().ok()?.iter().map(|q| planta(&q)).collect::<Option<_>>()?
    };
    if poli.is_empty() {
        return None;
    }
    if ponto_no_poligono_cru(p.0, p.1, &poli) != FORA {
        return Some(0.0);
    }
    let n = poli.len();
    let mut menor = f64::INFINITY;
    for i in 0..n {
        let (a, b) = (poli[i], poli[(i + 1) % n]);
        let d = distancia_ponto_segmento(p.0, p.1, a.0, a.1, b.0, b.1);
        if !d.is_finite() {
            return None;
        }
        if d < menor {
            menor = d;
        }
    }
    Some(menor)
}
