//! PG.77 (24/12/2026): as contas da `sapatacalc.analysis` que ainda pesavam: o peso próprio da sapata trapezoidal
//! (`forma.PesoVariavel._poligono` e `_retangulo`), a área da seção (`forma.Forma._area_secao`) e a bissecção do
//! momento resistente da seção real (`mr_escalar` de `design._armadura_flexao_secao`). Mesmas contas, na mesma ordem e
//! com a mesma soma do numpy (par a par) e o mesmo `cblas_ddot` da OpenBLAS dele; a referência em Python continua no
//! lugar. Igual bit a bit (tests/test_sapata_rust_pg77.py).

use pyo3::buffer::PyBuffer;
use pyo3::prelude::*;

use crate::hachuras::ler;
use crate::secao::{np_clip, np_max, np_min, soma_do_bloco, soma_numpy, CblasDdot};

/// `np.searchsorted(v, x)` (lado esquerdo).
fn posicao(v: &[f64], x: f64) -> usize {
    v.partition_point(|&a| a < x)
}

fn crescente(v: &[f64]) -> bool {
    v.windows(2).all(|p| p[0] <= p[1])
}

/// `PesoVariavel._poligono(convexo)`: a soma de q nas células com o centro dentro do polígono, vezes a área da célula.
/// `cx` e `cy`: os centros das colunas e das linhas da grade. O teste da aresta numa linha da grade, (qx−px)·(cy−py) −
/// (qy−py)·(cx−px), só cresce ou só decresce com cx (também arredondado), então as células que passam por ele formam um
/// trecho contínuo, achado por busca binária. None: entrada fora do esperado (a referência faz a conta).
#[pyfunction]
pub fn sapata_peso_poligono(
    xs: &Bound<'_, PyAny>,
    ys: &Bound<'_, PyAny>,
    cx: &Bound<'_, PyAny>,
    cy: &Bound<'_, PyAny>,
    q: &Bound<'_, PyAny>,
    convexo: &Bound<'_, PyAny>,
) -> PyResult<Option<f64>> {
    let Ok(convexo) = crate::pontos2(convexo) else { return Ok(None) };
    let (bxs, bys, bq) = (PyBuffer::<f64>::get(xs)?, PyBuffer::<f64>::get(ys)?, PyBuffer::<f64>::get(q)?);
    let (bcx, bcy) = (PyBuffer::<f64>::get(cx)?, PyBuffer::<f64>::get(cy)?);
    let (xs, ys, q) = (ler(&bxs, "xs")?, ler(&bys, "ys")?, ler(&bq, "q")?);
    let (cx, cy) = (ler(&bcx, "cx")?, ler(&bcy, "cy")?);
    let (nx, ny, n) = (cx.len(), cy.len(), convexo.len());
    if n == 0 || xs.len() != nx + 1 || ys.len() != ny + 1 || q.len() != nx * ny || nx < 1 || ny < 1 {
        return Ok(None);
    }
    if !convexo.iter().all(|p| p.0.is_finite() && p.1.is_finite()) || !crescente(xs) || !crescente(ys) || !crescente(cx) {
        return Ok(None);
    }
    let menor = |f: fn(&(f64, f64)) -> f64| convexo.iter().map(f).fold(f64::INFINITY, |a, b| if b < a { b } else { a });
    let maior = |f: fn(&(f64, f64)) -> f64| convexo.iter().map(f).fold(f64::NEG_INFINITY, |a, b| if b > a { b } else { a });
    let i0 = posicao(xs, menor(|p| p.0)).saturating_sub(1).min(nx);
    let i1 = (posicao(xs, maior(|p| p.0)) + 1).min(nx);
    let j0 = posicao(ys, menor(|p| p.1)).saturating_sub(1).min(ny);
    let j1 = (posicao(ys, maior(|p| p.1)) + 1).min(ny);
    let mut dentro: Vec<f64> = Vec::new();
    if i0 < i1 {
        let cols = &cx[i0..i1];
        for j in j0..j1 {
            let (mut a, mut b) = (0usize, cols.len());
            for k in 0..n {
                let (px, py) = convexo[k];
                let (qx, qy) = convexo[(k + 1) % n];
                let (linha, dy) = ((qx - px) * (cy[j] - py), qy - py);
                let passa = |c: &f64| linha - dy * (c - px) >= -1e-12;
                if dy >= 0.0 {
                    b = b.min(a + cols[a..b].partition_point(passa));
                } else {
                    a += cols[a..b].partition_point(|c| !passa(c));
                }
                if a >= b {
                    break;
                }
            }
            if a < b {
                dentro.extend_from_slice(&q[j * nx + i0 + a..j * nx + i0 + b]);
            }
        }
    }
    let da = (xs[1] - xs[0]) * (ys[1] - ys[0]);
    Ok(Some(soma_numpy::<false>(&dentro) * da))
}

/// Três somas par a par do numpy de uma vez, de `n` valores feitos só na hora de somar (blocos de até 128).
fn somas_par_a_par(ini: usize, n: usize, folha: &mut impl FnMut(usize, usize) -> [f64; 3]) -> [f64; 3] {
    if n <= 128 {
        return folha(ini, n);
    }
    let mut n2 = n / 2;
    n2 -= n2 % 8;
    let a = somas_par_a_par(ini, n2, folha);
    let b = somas_par_a_par(ini + n2, n - n2, folha);
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

/// `PesoVariavel._retangulo(x0, x1, y0, y1)`: (Σw, Σw·cx, Σw·cy), com w = q·(área da célula dentro do retângulo).
#[pyfunction]
pub fn sapata_peso_retangulo(
    xs: &Bound<'_, PyAny>,
    ys: &Bound<'_, PyAny>,
    q: &Bound<'_, PyAny>,
    x0: f64,
    x1: f64,
    y0: f64,
    y1: f64,
) -> PyResult<Option<(f64, f64, f64)>> {
    let (bxs, bys, bq) = (PyBuffer::<f64>::get(xs)?, PyBuffer::<f64>::get(ys)?, PyBuffer::<f64>::get(q)?);
    let (xs, ys, q) = (ler(&bxs, "xs")?, ler(&bys, "ys")?, ler(&bq, "q")?);
    if xs.len() < 2 || ys.len() < 2 || q.len() != (xs.len() - 1) * (ys.len() - 1) {
        return Ok(None);
    }
    if ![x0, x1, y0, y1].iter().all(|v| v.is_finite()) {
        return Ok(None);
    }
    // (comprimento dentro do trecho, centro da parte de dentro) de cada célula
    let partes = |v: &[f64], a: f64, b: f64| -> (Vec<f64>, Vec<f64>) {
        v.windows(2)
            .map(|c| (np_max(np_min(c[1], b) - np_max(c[0], a), 0.0), (np_clip(c[0], a, b) + np_clip(c[1], a, b)) / 2.0))
            .unzip()
    };
    let (lx, cx) = partes(xs, x0, x1);
    let (ly, cy) = partes(ys, y0, y1);
    let nx = lx.len();
    let mut w = [[0.0f64; 128]; 3];
    let mut folha = |ini: usize, n: usize| {
        let mut k = 0;
        while k < n {
            let (j, i) = ((ini + k) / nx, (ini + k) % nx);
            let m = (nx - i).min(n - k); // o resto desta linha da grade
            let (l, c) = (ly[j], cy[j]);
            for t in 0..m {
                let v = q[ini + k + t] * (l * lx[i + t]);
                w[0][k + t] = v;
                w[1][k + t] = v * cx[i + t];
                w[2][k + t] = v * c;
            }
            k += m;
        }
        [soma_do_bloco(&w[0][..n]), soma_do_bloco(&w[1][..n]), soma_do_bloco(&w[2][..n])]
    };
    let s = somas_par_a_par(0, q.len(), &mut folha);
    Ok(Some((0.0 + s[0], 0.0 + s[1], 0.0 + s[2])))
}

/// `Forma._frac(u, a0, a1, meia)` num ponto.
#[inline(always)]
fn fracao(u: f64, a0: f64, a1: f64, meia: f64) -> f64 {
    let mut f = 1.0;
    if meia - a1 > 1e-12 && u > a1 {
        f = (meia - u) / (meia - a1);
    }
    if a0 + meia > 1e-12 && u < a0 {
        f = (u + meia) / (a0 + meia);
    }
    np_clip(f, 0.0, 1.0)
}

/// `Forma._area_secao`: a área da seção em `n` pontos de `ini` a `fim`. `fixo` = (s, a0, a1, meia) da direção do corte e
/// `ao_longo` = (a0, a1, meia) da direção da seção.
#[pyfunction]
pub fn sapata_area_secao(h: f64, h0: f64, fixo: (f64, f64, f64, f64), ao_longo: (f64, f64, f64), ini: f64, fim: f64, n: usize) -> Option<f64> {
    let passo = (fim - ini) / (n.max(2) - 1) as f64; // np.linspace
    if n < 2 || !passo.is_finite() || passo == 0.0 {
        return None;
    }
    let ff = fracao(fixo.0, fixo.1, fixo.2, fixo.3);
    let (a0, a1, meia) = ao_longo;
    let ponto = |i: usize| {
        let u = if i == n - 1 { fim } else { i as f64 * passo + ini };
        (u, h0 + (h - h0) * np_min(ff, fracao(u, a0, a1, meia)))
    };
    let mut ant = ponto(0);
    let faixas: Vec<f64> = (1..n)
        .map(|i| {
            let p = ponto(i);
            let v = (p.0 - ant.0) * (p.1 + ant.1) / 2.0;
            ant = p;
            v
        })
        .collect();
    Some(soma_numpy::<false>(&faixas))
}

/// A bissecção de `design._armadura_flexao_secao`: a profundidade y do bloco com mr_escalar(y) = `md`, de [0, hi] em `n`
/// voltas. `ddot`: o `cblas_ddot` da OpenBLAS do numpy (`nucleo.ddot_conferido`), o que o `@` chama em dois vetores.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn sapata_bloco_do_momento(
    ddot: usize,
    t: &Bound<'_, PyAny>,
    w: &Bound<'_, PyAny>,
    h: f64,
    d: f64,
    b_topo: f64,
    ac_fcd: f64,
    md: f64,
    hi: f64,
    n: usize,
) -> PyResult<Option<f64>> {
    let (bt, bw) = (PyBuffer::<f64>::get(t)?, PyBuffer::<f64>::get(w)?);
    let (t, w) = (ler(&bt, "t")?, ler(&bw, "w")?);
    let m = t.len();
    if ddot == 0 || m != w.len() || m == 0 {
        return Ok(None);
    }
    // SAFETY: ponteiro do cblas_ddot da OpenBLAS do numpy, conferido pela ponte contra o próprio numpy
    let f: CblasDdot = unsafe { std::mem::transmute(ddot) };
    let com_w = |c: &[f64]| 0.0 + unsafe { f(m as i64, c.as_ptr(), 1, w.as_ptr(), 1) };
    let (mut c, mut s) = (vec![0.0f64; m], vec![0.0f64; m]);
    let mut mr = |y: f64| -> f64 {
        let corte = h - y;
        for (c, &t) in c.iter_mut().zip(t) {
            *c = np_max(t - corte, 0.0);
        }
        let a = com_w(&c);
        if a <= 1e-9 {
            return 0.0;
        }
        for (s, &c) in s.iter_mut().zip(&c) {
            *s = c * (2.0 * y - c);
        }
        let zc = com_w(&s) / 2.0 / a;
        let sig = ac_fcd * if a > b_topo * y * (1.0 + 1e-6) { 0.9 } else { 1.0 };
        sig * a * (d - zc)
    };
    let (mut lo, mut hi) = (0.0f64, hi);
    for _ in 0..n {
        let y = (lo + hi) / 2.0;
        if mr(y) < md {
            lo = y;
        } else {
            hi = y;
        }
    }
    Ok(Some((lo + hi) / 2.0))
}
