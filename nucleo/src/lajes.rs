//! PG.78 (24/12/2026): duas leituras do global, nas mesmas contas e na mesma ordem das referências em Python, que
//! continuam no lugar:
//! - `laje_picos`: os picos de momento por metro de cada linha da malha da laje em todas as estações e combinações
//!   (`lajes.esforcos._ler_em_python`);
//! - `pilar_menor_livre`: o menor espaçamento livre entre as barras do pilar (`pilares.verificacao._menor_livre`).
//!
//! Número que não seja float exato (numpy, inteiro) ou finito devolve None, e a referência faz a conta.
//! Igual bit a bit (tests/test_lajes_pilares_rust_pg78.py).

use pyo3::prelude::*;
use pyo3::types::{PyFloat, PyList, PyTuple};

use crate::encontros::arredondar;
use crate::py_hypot;

type Par = (f64, f64);
/// (barra, estação, combinação, m, mb, torção) do pico de uma linha.
type Pico = (usize, usize, usize, f64, f64, f64);
/// (pico, maior M− de barra na linha, [(distância ao eixo, maior m em cima)]) de uma linha num dos dois lados:
/// o pico até uma malha da face, o pico na face e a leitura das pontas.
type LadoDaLinha = (Option<Pico>, Option<(Pico, f64)>, Vec<Par>);
/// (pico positivo, maior M+ de barra, lado do começo, lado do fim) de uma linha.
type Linha = (Option<Pico>, f64, LadoDaLinha, LadoDaLinha);
/// (positivo de x e y; origem na ordem em que aparece; alcance, negativo e negativo na face por lado, na mesma ordem;
/// linhas). Códigos: direção 0 = x, 1 = y; lado 0 a 3 = x0, x1, y0, y1; origem = direção ou 2 + lado.
type Leitura = (Par, Vec<(usize, usize)>, Vec<(usize, f64)>, Vec<(usize, f64)>, Vec<(usize, f64)>, Vec<Linha>);

fn exato(o: &Bound<'_, PyAny>) -> Option<f64> {
    let v = o.cast_exact::<PyFloat>().ok()?.value();
    v.is_finite().then_some(v)
}

fn floats(o: &Bound<'_, PyAny>) -> Option<Vec<f64>> {
    o.cast_exact::<PyList>().ok()?.iter().map(|v| exato(&v)).collect()
}

/// Guarda `valor` no `codigo`, na ordem da primeira vez (o dicionário do Python).
fn guardar<T>(v: &mut Vec<(usize, T)>, codigo: usize, valor: T) {
    match v.iter_mut().find(|p| p.0 == codigo) {
        Some(p) => p.1 = valor,
        None => v.push((codigo, valor)),
    }
}

fn do_codigo(v: &[(usize, f64)], codigo: usize) -> f64 {
    v.iter().find(|p| p.0 == codigo).map_or(0.0, |p| p.1)
}

/// `max(a, b)` do Python: `b` só quando é maior.
fn maior(a: f64, b: f64) -> f64 {
    if b > a {
        b
    } else {
        a
    }
}

/// `n_linhas`: linhas da malha; `barras`: (linha, direção, base, base de cima); `coords`: a coordenada de cada estação ao
/// longo da barra; `mys`: por combinação, My em todas as estações, em fila; `torcoes`: por barra, None ou |Mxy| por
/// combinação e estação; `eixos`: (x0, x1, y0, y1); `faces`: por lado, (distância mínima da face, máxima), m.
#[pyfunction]
pub fn laje_picos(
    n_linhas: usize,
    barras: Vec<(usize, usize, Bound<'_, PyAny>, Bound<'_, PyAny>)>,
    coords: Vec<Bound<'_, PyAny>>,
    mys: Vec<Bound<'_, PyAny>>,
    torcoes: Option<Vec<Vec<Bound<'_, PyAny>>>>,
    eixos: [Bound<'_, PyAny>; 4],
    faces: [(f64, f64); 4],
) -> Option<Leitura> {
    let coords = coords.iter().map(floats).collect::<Option<Vec<_>>>()?;
    let mys = mys.iter().map(floats).collect::<Option<Vec<_>>>()?;
    let mut e = [0.0; 4];
    for (v, o) in e.iter_mut().zip(&eixos) {
        *v = exato(o)?;
    }
    let total: usize = coords.iter().map(Vec::len).sum();
    if coords.len() != barras.len()
        || mys.iter().any(|m| m.len() != total)
        || torcoes.as_ref().is_some_and(|t| t.len() != barras.len())
        || faces.iter().any(|f| !f.0.is_finite() || !f.1.is_finite())
    {
        return None;
    }

    let mut positivo = [0.0f64; 2];
    let mut origem: Vec<(usize, usize)> = Vec::new();
    let (mut alcance, mut negativo, mut na_face) = (Vec::new(), Vec::new(), Vec::new());
    let vazio = || (None, None, Vec::new());
    let mut linhas: Vec<Linha> = (0..n_linhas).map(|_| (None, 0.0, vazio(), vazio())).collect();
    let mut inicio = 0;
    for (ib, (g, d, base, em_cima_b)) in barras.iter().enumerate() {
        let (base, em_cima_b) = (exato(base)?, exato(em_cima_b)?);
        if *d > 1 || *g >= n_linhas || base == 0.0 || em_cima_b == 0.0 {
            return None;
        }
        let tor = match &torcoes {
            None => None,
            Some(t) => {
                let t = t[ib].iter().map(floats).collect::<Option<Vec<_>>>()?;
                if t.len() != mys.len() || t.iter().any(|v| v.len() != coords[ib].len()) {
                    return None;
                }
                Some(t)
            }
        };
        let linha = &mut linhas[*g];
        let (e0, e1) = (e[2 * d], e[2 * d + 1]);
        let n = coords[ib].len();
        for (k_e, &coord) in coords[ib].iter().enumerate() {
            // o apoio mais perto
            let lado_perto = if coord - e0 <= e1 - coord { 0 } else { 1 };
            let dist_perto = if lado_perto == 0 { coord - e0 } else { e1 - coord };
            let ponta = (k_e == 0 || k_e == n - 1).then(|| arredondar(if e1 - coord < coord - e0 { e1 - coord } else { coord - e0 }, 4));
            for (k_c, my) in mys.iter().enumerate() {
                let mb = -my[inicio + k_e];
                let m = mb / base;
                let t = tor.as_ref().map_or(0.0, |t| t[k_c][k_e]);
                let (pos, neg) = ((mb + t) / base, (t - mb) / em_cima_b);
                if linha.0.is_none_or(|p| pos > p.3) {
                    linha.0 = Some((ib, k_e, k_c, pos, mb, t));
                }
                linha.1 = maior(linha.1, mb + t);
                if pos > positivo[*d] {
                    positivo[*d] = pos;
                    guardar(&mut origem, *d, k_c);
                }
                if m < 0.0 && dist_perto > do_codigo(&alcance, 2 * d + lado_perto) {
                    guardar(&mut alcance, 2 * d + lado_perto, dist_perto);
                }
                if let Some(dist) = ponta {
                    let pontas = if lado_perto == 0 { &mut linha.2 .2 } else { &mut linha.3 .2 };
                    match pontas.iter_mut().find(|p| p.0 == dist) {
                        Some(p) => p.1 = maior(p.1, neg),
                        None => pontas.push((dist, neg)),
                    }
                }
                if neg > 0.0 {
                    for l in 0..2 {
                        let lado = 2 * d + l;
                        let dist_eixo = (coord - e[lado]).abs();
                        let aqui = if l == 0 { &mut linha.2 } else { &mut linha.3 };
                        let pico = (ib, k_e, k_c, neg, mb, t);
                        if faces[lado].0 <= dist_eixo && dist_eixo <= faces[lado].1 {
                            aqui.1 = Some(match aqui.1 {
                                None => (pico, maior(0.0, t - mb)),
                                Some((p, mx)) => (if neg > p.3 { pico } else { p }, maior(mx, t - mb)),
                            });
                            if neg > do_codigo(&na_face, lado) {
                                guardar(&mut na_face, lado, neg);
                            }
                        }
                        if dist_eixo <= faces[lado].1 {
                            if aqui.0.is_none_or(|p| neg > p.3) {
                                aqui.0 = Some(pico);
                            }
                            if neg > do_codigo(&negativo, lado) {
                                guardar(&mut negativo, lado, neg);
                                guardar(&mut origem, 2 + lado, k_c);
                            }
                        }
                    }
                }
            }
        }
        inicio += n;
    }
    Some(((positivo[0], positivo[1]), origem, alcance, negativo, na_face, linhas))
}

/// `barras`: [(x, y, bitola em mm)]. Devolve (menor livre em mm, i, j) do primeiro par com o menor valor; None também
/// quando há menos de duas barras.
#[pyfunction]
pub fn pilar_menor_livre(barras: &Bound<'_, PyList>) -> Option<(f64, usize, usize)> {
    let d = barras
        .iter()
        .map(|t| {
            let t = t.cast_into_exact::<PyTuple>().ok()?;
            if t.len() != 3 {
                return None;
            }
            Some((exato(&t.get_item(0).ok()?)?, exato(&t.get_item(1).ok()?)?, exato(&t.get_item(2).ok()?)?))
        })
        .collect::<Option<Vec<_>>>()?;
    let mut menor: Option<(f64, usize, usize)> = None;
    for (i, a) in d.iter().enumerate() {
        for (j, b) in d.iter().enumerate().skip(i + 1) {
            let (dx, dy, meio) = (a.0 - b.0, a.1 - b.1, (a.2 + b.2) / 2.0);
            let livre_min = menor.map_or(f64::INFINITY, |m| m.0);
            let alcance = livre_min + meio + 1e-6;
            if dx.abs() * 1000.0 > alcance || dy.abs() * 1000.0 > alcance {
                continue;
            }
            let livre = py_hypot(dx, dy) * 1000.0 - meio;
            if livre < livre_min {
                menor = Some((livre, i, j));
            }
        }
    }
    menor
}
