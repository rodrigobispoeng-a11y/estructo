//! SE.10e (25/12/2026): o recalque que cada sapata ou tubulão causa em cada ponto com 1 kPa (`bases._forma`, a solução de
//! Steinbrenner com o método do canto de `settlement.recalque_retangulo`), o maior peso de ligar a bacia de recalques.
//! Mesmas operações, na mesma ordem, da referência em Python, que continua no lugar; o logaritmo e o arco tangente são os
//! PRÓPRIOS laços `d->d` do numpy (ponteiros dos ufuncs conferidos pela ponte), porque a rotina muda com o processador.
//! As bases são repartidas entre os núcleos, sem a trava do Python. Igual bit a bit (tests/test_bacia_rapida_se10e.py).

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::os::raw::{c_char, c_void};

use crate::hachuras::{gravar, ler};
use crate::secao::np_max;

type LacoNumpy = unsafe extern "C" fn(*mut *mut c_char, *const isize, *const isize, *mut c_void);
/// Pontos por bloco: os vetores de um canto cabem no cache.
const BLOCO: usize = 512;
/// Custo de um ponto num canto e numa profundidade, em passos de ~1–2 ns (`soltar`).
const PASSOS: usize = 16;

/// Um laço `d->d` do numpy.
#[derive(Clone, Copy)]
struct Laco1(usize, usize);

impl Laco1 {
    fn aplicar(self, x: &[f64], y: &mut [f64]) {
        assert_eq!(x.len(), y.len());
        let mut args = [x.as_ptr() as *mut c_char, y.as_mut_ptr() as *mut c_char];
        let (n, passos) = (x.len() as isize, [8isize, 8]);
        // SAFETY: ponteiro do laço `d->d` do ufunc, conferido pela ponte (`nucleo.lacos_log_arctan`); vetores contíguos de n
        // float64, entrada e saída à parte; o laço não usa objeto do Python (o numpy também o roda sem a trava)
        unsafe {
            let f: LacoNumpy = std::mem::transmute(self.0);
            f(args.as_mut_ptr(), &n, passos.as_ptr(), self.1 as *mut c_void);
        }
    }
}

/// O laço `d->d` do numpy sobre `x` (para a ponte conferir o ponteiro contra o próprio numpy).
#[pyfunction]
pub fn laco_numpy_1(laco: (usize, usize), x: Vec<f64>) -> Vec<f64> {
    let mut y = vec![0.0f64; x.len()];
    Laco1(laco.0, laco.1).aplicar(&x, &mut y);
    y
}

/// (profundidade de cima, de baixo, E em kPa, 1 − ν², (1 − 2ν)/(1 − ν)) de uma camada.
type Camada = (f64, f64, f64, f64, f64);
/// (peso, recalque médio, rocha, camadas).
type Meio = (f64, f64, bool, Vec<Camada>);
/// (x, y, cos, sen, bx, by, CRV, meios).
type Base = (f64, f64, f64, f64, f64, f64, f64, Vec<Meio>);

type V = [f64; BLOCO];

/// Um canto nos pontos do bloco: o que não depende da profundidade.
struct Canto {
    ok: [bool; BLOCO],
    sinal: V,
    lo: V,
    m: V,
    m2: V,
    raiz: V,
}

#[inline(always)]
fn sinal(x: f64) -> f64 {
    if x > 0.0 {
        1.0
    } else if x < 0.0 {
        -1.0
    } else {
        0.0
    }
}

#[inline(always)]
fn preparar_canto(c: &mut Canto, u: &[f64], v: &[f64]) {
    let n = u.len();
    for i in 0..n {
        let (a, b) = (u[i].abs(), v[i].abs());
        let (lo, hi) = if a <= b { (a, b) } else { (b, a) };
        c.ok[i] = lo > 1e-9;
        c.sinal[i] = sinal(u[i]) * sinal(v[i]);
        c.lo[i] = lo;
        c.m[i] = hi / lo;
        c.m2[i] = c.m[i] * c.m[i];
        c.raiz[i] = (c.m2[i] + 1.0).sqrt();
    }
}

/// F1 e F2 de Steinbrenner (`settlement._Canto._f1_f2`) na profundidade `h`. Nos pontos sem canto (`ok` falso) sai lixo.
#[inline(always)]
fn f1_f2(c: &Canto, h: f64, n: usize, log: Laco1, arctan: Laco1, f1: &mut [f64], f2: &mut [f64]) {
    let (mut x, mut y, mut t, mut nn, mut s): (V, V, V, V, V) = ([0.0; BLOCO], [0.0; BLOCO], [0.0; BLOCO], [0.0; BLOCO], [0.0; BLOCO]);
    let pi = std::f64::consts::PI;
    for i in 0..n {
        nn[i] = h / c.lo[i];
        let r = c.m2[i] + nn[i] * nn[i];
        s[i] = (r + 1.0).sqrt();
        x[i] = (1.0 + c.raiz[i]) * r.sqrt() / (c.m[i] * (1.0 + s[i]));
    }
    log.aplicar(&x[..n], &mut y[..n]);
    for i in 0..n {
        x[i] = (c.m[i] + c.raiz[i]) * (1.0 + nn[i] * nn[i]).sqrt() / (c.m[i] + s[i]);
    }
    log.aplicar(&x[..n], &mut t[..n]);
    for i in 0..n {
        f1[i] = (c.m[i] * y[i] + t[i]) / pi;
        x[i] = c.m[i] / (nn[i] * s[i]);
    }
    arctan.aplicar(&x[..n], &mut t[..n]);
    for i in 0..n {
        f2[i] = nn[i] / (2.0 * pi) * t[i];
    }
}

/// F1 e F2 de um canto numa profundidade: a divisa entre duas camadas serve às duas.
struct NaProfundidade {
    h: f64,
    f: Vec<f64>, // 4 cantos × (F1, F2) × BLOCO
}

struct Trabalho {
    cantos: Vec<Canto>,
    cima: NaProfundidade,
    baixo: NaProfundidade,
}

impl Trabalho {
    fn novo() -> Self {
        let z = [0.0; BLOCO];
        let vazia = || NaProfundidade { h: f64::NAN, f: vec![0.0; 8 * BLOCO] };
        Trabalho {
            cantos: (0..4).map(|_| Canto { ok: [false; BLOCO], sinal: z, lo: z, m: z, m2: z, raiz: z }).collect(),
            cima: vazia(),
            baixo: vazia(),
        }
    }
}

/// O bloco de pontos (`px`, `py`, no máximo BLOCO) de uma base.
#[inline(always)]
fn bloco(b: &Base, px: &[f64], py: &[f64], w: &mut [f64], tr: &mut Trabalho, log: Laco1, arctan: Laco1) {
    let n = px.len();
    let &(x, y, c, s, bx, by, kv, ref meios) = b;
    let (mut lx, mut ly): (V, V) = ([0.0; BLOCO], [0.0; BLOCO]);
    for i in 0..n {
        let (dx, dy) = (px[i] - x, py[i] - y);
        lx[i] = dx * c + dy * s;
        ly[i] = dy * c - dx * s;
    }
    let (mut u, mut v): (V, V) = ([0.0; BLOCO], [0.0; BLOCO]);
    let cantos = [(bx / 2.0, by / 2.0), (bx / 2.0, -by / 2.0), (-bx / 2.0, by / 2.0), (-bx / 2.0, -by / 2.0)];
    const SINAIS: [f64; 4] = [1.0, -1.0, -1.0, 1.0];
    for (canto, (xx, yy)) in tr.cantos.iter_mut().zip(cantos) {
        for i in 0..n {
            u[i] = xx - lx[i];
            v[i] = yy - ly[i];
        }
        preparar_canto(canto, &u[..n], &v[..n]);
    }
    (tr.cima.h, tr.baixo.h) = (f64::NAN, f64::NAN);
    w.fill(0.0);
    for (peso, medio, rocha, camadas) in meios {
        if camadas.is_empty() {
            if *rocha {
                for i in 0..n {
                    let dentro = lx[i].abs() <= bx / 2.0 + 1e-9 && ly[i].abs() <= by / 2.0 + 1e-9;
                    w[i] += peso * if dentro { 1.0 } else { 0.0 };
                }
            }
            continue;
        }
        let mut total: V = [0.0; BLOCO];
        for &(z0, z1, e, k1, k2) in camadas {
            if z0 == tr.baixo.h {
                std::mem::swap(&mut tr.cima, &mut tr.baixo);
            }
            for (z, f) in [(z0, &mut tr.cima), (z1, &mut tr.baixo)] {
                if z != f.h {
                    f.h = z;
                    if z > 1e-9 {
                        for (canto, f) in tr.cantos.iter().zip(f.f.chunks_exact_mut(2 * BLOCO)) {
                            let (f1, f2) = f.split_at_mut(BLOCO);
                            f1_f2(canto, z, n, log, arctan, f1, f2);
                        }
                    }
                }
            }
            let mut soma: V = [0.0; BLOCO];
            for (k, canto) in tr.cantos.iter().enumerate() {
                let fator = |f: &NaProfundidade, i: usize| {
                    let (f1, f2) = (f.f[2 * k * BLOCO + i], f.f[(2 * k + 1) * BLOCO + i]);
                    canto.sinal[i] * if canto.ok[i] && f.h > 1e-9 { canto.lo[i] * k1 * (f1 + k2 * f2) } else { 0.0 }
                };
                for i in 0..n {
                    soma[i] += SINAIS[k] * (fator(&tr.baixo, i) - fator(&tr.cima, i));
                }
            }
            for i in 0..n {
                total[i] += soma[i] / e;
            }
        }
        for i in 0..n {
            w[i] += peso * np_max(total[i], 0.0) / medio;
        }
    }
    for v in w.iter_mut() {
        *v /= kv;
    }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
unsafe fn bloco_avx2(b: &Base, px: &[f64], py: &[f64], w: &mut [f64], tr: &mut Trabalho, log: Laco1, arctan: Laco1) {
    bloco(b, px, py, w, tr, log, arctan)
}

/// `bases._forma` de cada base em cada ponto, em `saida` [base, ponto]. As camadas de cada meio, de cima para baixo, já só com as que
/// encolhem.
#[pyfunction]
pub fn steinbrenner_formas(
    py: Python<'_>,
    log: (usize, usize),
    arctan: (usize, usize),
    bases: Vec<Base>,
    x: &Bound<'_, PyAny>,
    y: &Bound<'_, PyAny>,
    saida: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let (bx, by, bs) = (PyBuffer::<f64>::get(x)?, PyBuffer::<f64>::get(y)?, PyBuffer::<f64>::get(saida)?);
    let (px, py_, s) = (ler(&bx, "x")?, ler(&by, "y")?, gravar(&bs, "saida")?);
    let n = px.len();
    if py_.len() != n || s.len() != n * bases.len() || [bx.buf_ptr(), by.buf_ptr()].contains(&bs.buf_ptr()) {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    if s.is_empty() {
        return Ok(());
    }
    let (log, arctan) = (Laco1(log.0, log.1), Laco1(arctan.0, arctan.1));
    #[cfg(target_arch = "x86_64")]
    let avx2 = std::arch::is_x86_feature_detected!("avx2");
    let camadas: usize = bases.iter().map(|b| b.7.iter().map(|m| m.3.len()).sum::<usize>()).sum();
    let trabalho = 4 * PASSOS * n * camadas;
    // `x` e `y` são só lidos e `saida` é de quem chama, que espera a conta: ninguém mexe neles sem a trava
    crate::soltar(py, trabalho, || {
        crate::paralelo::repartir_trabalho(trabalho, bases.len(), s, n, |b0, s| {
            let mut tr = Trabalho::novo();
            for (b, linha) in bases[b0..].iter().zip(s.chunks_exact_mut(n)) {
                for ((px, py), w) in px.chunks(BLOCO).zip(py_.chunks(BLOCO)).zip(linha.chunks_mut(BLOCO)) {
                    #[cfg(target_arch = "x86_64")]
                    if avx2 {
                        // SAFETY: o processador tem AVX2 (conferido acima)
                        unsafe { bloco_avx2(b, px, py, w, &mut tr, log, arctan) };
                        continue;
                    }
                    bloco(b, px, py, w, &mut tr, log, arctan);
                }
            }
            true
        });
    });
    Ok(())
}
