//! SE.10e (25/12/2026): a soma de Mindlin nas subcamadas de `estructo/fundacoes/interacao/fonte.py` (`Fonte.recalques`),
//! que pesava ao ligar a bacia de recalques: 241 distâncias por estaca, cada uma com todas as subcamadas × fatias do fuste.
//! O que não depende da distância é feito uma vez; as operações e a ordem são as de `mindlin` em Python, com a soma par a
//! par do numpy. Igual bit a bit (tests/test_bacia_rapida_se10e.py). Sem fma.

use pyo3::prelude::*;

use crate::secao::soma_numpy;

/// O que só depende da profundidade da carga e do ponto: d2, s2, a·s2 − 2·cz, 6·cz·s2.
#[derive(Clone, Copy)]
struct Fixo(f64, f64, f64, f64);

struct Camada {
    e: f64,
    a: f64,
    coef: f64,
    k0: f64, // 8·(1−ν)² − a
}

#[inline(always)]
fn mindlin(l: &Camada, f: &Fixo, rr: f64) -> f64 {
    let (i1, i2) = (1.0 / (rr + f.0).sqrt(), 1.0 / (rr + f.1).sqrt());
    let q2 = i2 * i2;
    l.coef * (i1 * (l.a + f.0 * i1 * i1) + i2 * (l.k0 + q2 * (f.2 + f.3 * q2)))
}

#[inline(always)]
fn contar<const AVX2: bool>(camadas: &[Camada], fixos: &[(Fixo, Fixo)], q: &[f64], r: &[f64], m: usize) -> Vec<f64> {
    let n = q.len();
    let mut parcelas = vec![0.0f64; camadas.len() * n];
    let mut rr = vec![0.0f64; n];
    r.chunks_exact(m)
        .map(|r| {
            for (j, x) in rr.iter_mut().enumerate() {
                let v = r[if m == 1 { 0 } else { j }];
                *x = v * v;
            }
            for ((l, fx), p) in camadas.iter().zip(fixos.chunks_exact(n)).zip(parcelas.chunks_exact_mut(n)) {
                for j in 0..n {
                    p[j] = q[j] * (mindlin(l, &fx[j].0, rr[j]) - mindlin(l, &fx[j].1, rr[j])) / l.e;
                }
            }
            soma_numpy::<AVX2>(&parcelas)
        })
        .collect()
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
unsafe fn contar_avx2(camadas: &[Camada], fixos: &[(Fixo, Fixo)], q: &[f64], r: &[f64], m: usize) -> Vec<f64> {
    contar::<true>(camadas, fixos, q, r, m)
}

/// Para cada distância, a soma de q·(mindlin(c, r, início) − mindlin(c, r, fim)) / E em todas as `subcamadas` (início, fim,
/// E, ν) e `cargas` (q, c). `r`: uma distância por ponto (`m` = 1) ou uma por carga (`m` = nº de cargas), ponto a ponto.
/// None: entrada fora do esperado (a referência faz a conta).
#[pyfunction]
pub fn mindlin_somas(py: Python<'_>, subcamadas: Vec<(f64, f64, f64, f64)>, cargas: Vec<(f64, f64)>, r: Vec<f64>, m: usize) -> Option<Vec<f64>> {
    let n = cargas.len();
    if n == 0 || subcamadas.is_empty() || (m != 1 && m != n) || r.len() % m != 0 {
        return None;
    }
    Some(crate::soltar(py, 4 * r.len() / m * n * subcamadas.len(), move || {
        let quad = |x: f64| x * x;
        let mut camadas = Vec::with_capacity(subcamadas.len());
        let mut fixos = Vec::with_capacity(subcamadas.len() * n);
        for &(ini, fim, e, nu) in &subcamadas {
            let a = 3.0 - 4.0 * nu;
            let coef = (1.0 + nu) / (8.0 * std::f64::consts::PI * (1.0 - nu));
            camadas.push(Camada { e, a, coef, k0: 8.0 * quad(1.0 - nu) - a });
            for &(_q, c) in &cargas {
                let em = |z: f64| {
                    let (d2, s2, cz) = (quad(z - c), quad(z + c), c * z);
                    Fixo(d2, s2, a * s2 - 2.0 * cz, 6.0 * cz * s2)
                };
                fixos.push((em(ini), em(fim)));
            }
        }
        let q: Vec<f64> = cargas.iter().map(|c| c.0).collect();
        #[cfg(target_arch = "x86_64")]
        if std::arch::is_x86_feature_detected!("avx2") {
            // SAFETY: o processador tem AVX2 (conferido na linha acima)
            return unsafe { contar_avx2(&camadas, &fixos, &q, &r, m) };
        }
        contar::<false>(&camadas, &fixos, &q, &r, m)
    }))
}
