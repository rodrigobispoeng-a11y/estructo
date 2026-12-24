//! Esforços resistentes da seção de concreto armado (PG.R2, ADR-0017): `integracao.esforcos` compilado.
//!
//! Repete, operação por operação e na mesma ordem, `estructo.concreto.secao.integracao.esforcos` para um plano
//! inclinado (`_integrais_tensao_e_tangente` + `_montar` + `_barras_guardadas`), com o diagrama parábola-retângulo de
//! expoente n = 2 (concretos até C50). O resultado é igual bit a bit:
//! - as somas são a redução do numpy (`ndarray.sum` de float64 contíguo = 0,0 + soma par a par do numpy, blocos de 8
//!   acumuladores até 128 valores, metades múltiplas de 8 acima disso) — `soma_numpy`;
//! - `v ** 3` e `np.hypot` chamam o PRÓPRIO laço do numpy (o ponteiro do ufunc, entregue pela ponte em Python): o
//!   numpy escolhe a rotina de potência conforme o processador (SVML com AVX-512 no Linux, a da biblioteca C nos
//!   demais), e só chamando o mesmo laço, sobre o mesmo vetor, o valor sai igual em qualquer máquina;
//! - nenhuma contração em FMA: cada multiplicação e soma é a do numpy, na ordem dele.
//! Planos uniformes (g·escala < 1e-13), outros diagramas e outros expoentes ficam com a referência em Python.

use pyo3::prelude::*;
use std::collections::HashMap;
use std::os::raw::{c_char, c_void};
use std::sync::{Mutex, OnceLock};

type LacoNumpy = unsafe extern "C" fn(*mut *mut c_char, *const isize, *const isize, *mut c_void);
/// `cblas_ddot` da OpenBLAS de inteiros de 64 bits que acompanha o numpy.
pub(crate) type CblasDdot = unsafe extern "C" fn(i64, *const f64, i64, *const f64, i64) -> f64;

/// O bloco de até 128 valores da soma par a par do numpy, com 8 acumuladores.
#[inline(always)]
pub(crate) fn soma_do_bloco(a: &[f64]) -> f64 {
    let n = a.len();
    if n < 8 {
        let mut res = 0.0f64;
        for &x in a {
            res += x;
        }
        return res;
    }
    let mut oitos = a.chunks_exact(8);
    let mut r: [f64; 8] = oitos.next().unwrap().try_into().unwrap();
    for c in &mut oitos {
        for (x, y) in r.iter_mut().zip(c) {
            *x += y;
        }
    }
    let mut res = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]));
    for &x in oitos.remainder() {
        res += x;
    }
    res
}

/// Soma par a par do numpy (`pairwise_sum` de numpy/_core/src/umath/loops_utils.h.src).
fn soma_par_a_par(a: &[f64]) -> f64 {
    let n = a.len();
    if n <= 128 {
        return soma_do_bloco(a);
    }
    let mut n2 = n / 2;
    n2 -= n2 % 8;
    soma_par_a_par(&a[..n2]) + soma_par_a_par(&a[n2..])
}

/// `soma_par_a_par` com as instruções AVX2 (a mesma soma, na mesma ordem).
#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
unsafe fn soma_par_a_par_avx2(a: &[f64]) -> f64 {
    let n = a.len();
    if n <= 128 {
        return soma_do_bloco(a);
    }
    let mut n2 = n / 2;
    n2 -= n2 % 8;
    soma_par_a_par_avx2(&a[..n2]) + soma_par_a_par_avx2(&a[n2..])
}

/// `float(x.sum())` de um vetor float64 contíguo: a identidade 0,0 mais a soma par a par.
/// `AVX2`: quem chama já conferiu que o processador tem AVX2.
#[inline(always)]
pub(crate) fn soma_numpy<const AVX2: bool>(a: &[f64]) -> f64 {
    #[cfg(target_arch = "x86_64")]
    if AVX2 {
        // SAFETY: só as versões `…_avx2`, chamadas depois da conferência do processador, usam AVX2 = true
        return 0.0 + unsafe { soma_par_a_par_avx2(a) };
    }
    0.0 + soma_par_a_par(a)
}

/// `np.maximum(a, b)` e `np.minimum(a, b)` sem NaN.
#[inline(always)]
pub(crate) fn np_max(a: f64, b: f64) -> f64 {
    if a >= b {
        a
    } else {
        b
    }
}
#[inline(always)]
pub(crate) fn np_min(a: f64, b: f64) -> f64 {
    if a <= b {
        a
    } else {
        b
    }
}

/// `np.clip(x, lo, hi)` sem NaN.
#[inline(always)]
pub(crate) fn np_clip(x: f64, lo: f64, hi: f64) -> f64 {
    let m = if x > lo { x } else { lo };
    if m < hi {
        m
    } else {
        hi
    }
}

/// Cinco vetores de n posições (u, v, peso × tensão, peso × tangente, v³) e as nove parcelas a somar, todos do mesmo
/// bloco reaproveitado de memória.
#[allow(clippy::type_complexity)]
#[inline]
fn partes(bl: &mut Vec<f64>, n: usize) -> (&mut [f64], &mut [f64], &mut [f64], &mut [f64], &mut [f64], [&mut [f64]; 9]) {
    let n = n.max(1);
    if bl.len() < 14 * n {
        bl.resize(14 * n, 0.0);
    }
    let mut it = bl.chunks_exact_mut(n);
    let mut um = || it.next().unwrap();
    (um(), um(), um(), um(), um(), std::array::from_fn(|_| um()))
}

struct Laco {
    f: usize,
    dados: usize,
}

impl Laco {
    /// Laço binário do numpy (dd->d) sobre `x` com o segundo operando escalar `y` (passo 0), como `x ** y`.
    fn escalar(&self, x: &[f64], y: f64, saida: &mut [f64]) {
        let n = x.len();
        if n == 0 {
            return;
        }
        let y = [y];
        let mut args: [*mut c_char; 3] = [
            x.as_ptr() as *mut c_char,
            y.as_ptr() as *mut c_char,
            saida.as_mut_ptr() as *mut c_char,
        ];
        let dims: [isize; 1] = [n as isize];
        let passos: [isize; 3] = [8, 0, 8];
        // SAFETY: ponteiro do laço `dd->d` do ufunc conferido pela ponte (estructo/geometria/nucleo.py), vetores
        // float64 contíguos de tamanho n e um escalar com passo 0, o mesmo contrato com que o numpy chama o laço.
        unsafe {
            let f: LacoNumpy = std::mem::transmute(self.f);
            f(
                args.as_mut_ptr(),
                dims.as_ptr(),
                passos.as_ptr(),
                self.dados as *mut c_void,
            );
        }
    }

    /// Laço binário do numpy (dd->d) elemento a elemento sobre dois vetores contíguos, como `np.hypot(x, y)`.
    fn vetor(&self, x: &[f64], y: &[f64], saida: &mut [f64]) {
        let n = x.len();
        if n == 0 {
            return;
        }
        let mut args: [*mut c_char; 3] = [
            x.as_ptr() as *mut c_char,
            y.as_ptr() as *mut c_char,
            saida.as_mut_ptr() as *mut c_char,
        ];
        let dims: [isize; 1] = [n as isize];
        let passos: [isize; 3] = [8, 8, 8];
        // SAFETY: como em `escalar`, com os dois operandos vetores float64 contíguos de tamanho n.
        unsafe {
            let f: LacoNumpy = std::mem::transmute(self.f);
            f(
                args.as_mut_ptr(),
                dims.as_ptr(),
                passos.as_ptr(),
                self.dados as *mut c_void,
            );
        }
    }

    /// O gufunc `solve1` ((m,m),(m)->(m)) do numpy com m = 3, matriz C contígua: `np.linalg.solve(a, b)`.
    fn resolver3(&self, a: &[f64; 9], b: &[f64; 3]) -> [f64; 3] {
        let mut saida = [0.0f64; 3];
        let mut args: [*mut c_char; 3] = [
            a.as_ptr() as *mut c_char,
            b.as_ptr() as *mut c_char,
            saida.as_mut_ptr() as *mut c_char,
        ];
        // laço externo de 1 e dimensão do núcleo m = 3; passos externos e depois os do núcleo (linha, coluna de a;
        // b; saída), os mesmos que o numpy monta para matrizes contíguas.
        let dims: [isize; 2] = [1, 3];
        let passos: [isize; 7] = [72, 24, 24, 24, 8, 8, 8];
        // SAFETY: ponteiro do laço `dd->d` do gufunc conferido pela ponte contra `np.linalg.solve`.
        unsafe {
            let f: LacoNumpy = std::mem::transmute(self.f);
            f(
                args.as_mut_ptr(),
                dims.as_ptr(),
                passos.as_ptr(),
                self.dados as *mut c_void,
            );
        }
        saida
    }

    /// O laço com um par de escalares (n = 1), como `np.hypot(a, b)` em escalares.
    fn par(&self, a: f64, b: f64) -> f64 {
        let x = [a];
        let mut s = [0.0f64];
        self.escalar(&x, b, &mut s);
        s[0]
    }
}

struct Anel {
    x0: Vec<f64>,
    y0: Vec<f64>,
    x1: Vec<f64>,
    y1: Vec<f64>,
}

struct GrupoBarras {
    x: Vec<f64>,
    y: Vec<f64>,
    a: Vec<f64>,
    es: f64,
    fyd: f64,
    eps_yd: f64,
    es1000: f64,
}

/// Dados fixos de uma seção (os mesmos da `integracao._geometria`) para `esforcos` sem passar pelo numpy.
#[pyclass(frozen, module = "estructo_nucleo")]
pub struct SecaoNucleo {
    aneis: Vec<Anel>,
    barras: Vec<GrupoBarras>,
    descontar: bool,
    ec2: f64,
    pico: f64,
    coef_tan: f64,
    quebras: Vec<f64>,
    nos: Vec<f64>,
    pesos: Vec<f64>,
    escala: f64,
    potencia: Laco,
    hipot: Laco,
}

impl SecaoNucleo {
    /// `Concreto.tensao` (parábola-retângulo, n = 2: `(1 − t) ** 2.0` é o `np.square` do numpy, x·x).
    #[inline(always)]
    fn tensao(&self, e: f64) -> f64 {
        let t = np_clip(e / self.ec2, 0.0, 1.0);
        let r = 1.0 - t;
        self.pico * (1.0 - r * r)
    }

    /// `Concreto.tangente` (n = 2: `(1 − t) ** 1.0` = 1 − t; o coeficiente σpico·n/εc2 vem da ponte, mesma conta).
    #[inline(always)]
    fn tangente(&self, e: f64) -> f64 {
        let dentro = (e > 0.0) & (e < self.ec2);
        let t = np_clip(e / self.ec2, 0.0, 1.0);
        let v = self.coef_tan * (1.0 - t);
        if dentro {
            v
        } else {
            0.0
        }
    }
}

#[pymethods]
impl SecaoNucleo {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        aneis: Vec<(Vec<f64>, Vec<f64>, Vec<f64>, Vec<f64>)>,
        barras: Vec<(Vec<f64>, Vec<f64>, Vec<f64>, f64, f64, f64, f64)>,
        descontar: bool,
        ec2: f64,
        pico: f64,
        coef_tan: f64,
        quebras: Vec<f64>,
        nos: Vec<f64>,
        pesos: Vec<f64>,
        escala: f64,
        potencia: (usize, usize),
        hipot: (usize, usize),
    ) -> Self {
        SecaoNucleo {
            aneis: aneis
                .into_iter()
                .map(|(x0, y0, x1, y1)| Anel { x0, y0, x1, y1 })
                .collect(),
            barras: barras
                .into_iter()
                .map(|(x, y, a, es, fyd, eps_yd, es1000)| GrupoBarras {
                    x,
                    y,
                    a,
                    es,
                    fyd,
                    eps_yd,
                    es1000,
                })
                .collect(),
            descontar,
            ec2,
            pico,
            coef_tan,
            quebras,
            nos,
            pesos,
            escala,
            potencia: Laco {
                f: potencia.0,
                dados: potencia.1,
            },
            hipot: Laco {
                f: hipot.0,
                dados: hipot.1,
            },
        }
    }

    // M12 (13/12/2026): as chamadas do Python rodam a conta sem a trava do Python quando ela é longa o bastante
    // (`crate::soltar`, pelo número de passos da integração); a conta é a mesma função `…_cru`.

    fn esforcos(&self, py: Python<'_>, e0: f64, phi_x: f64, phi_y: f64) -> Option<(f64, f64, f64, [f64; 9])> {
        crate::soltar(py, self.trabalho(), || self.esforcos_cru(e0, phi_x, phi_y))
    }

    #[allow(clippy::too_many_arguments)]
    fn newton(
        &self,
        py: Python<'_>,
        alvo: [f64; 3],
        x: [f64; 3],
        res: [f64; 3],
        k: [f64; 9],
        w: [f64; 3],
        k_reg: [f64; 9],
        tol: f64,
        max_iter: i64,
        solve: (usize, usize),
        ddot: usize,
    ) -> Option<([f64; 3], bool, i64, f64, [f64; 9])> {
        let trabalho = self.trabalho().saturating_mul(max_iter.max(1) as usize);
        crate::soltar(py, trabalho, || self.newton_cru(alvo, x, res, k, w, k_reg, tol, max_iter, solve, ddot))
    }

    fn resultantes(&self, py: Python<'_>, e0: f64, phi_x: f64, phi_y: f64) -> Option<(f64, f64, f64)> {
        crate::soltar(py, self.trabalho(), || self.resultantes_inclinado(e0, phi_x, phi_y))
    }

    fn resultantes_varios(&self, py: Python<'_>, e0: Vec<f64>, fx: Vec<f64>, fy: Vec<f64>) -> Vec<Option<(f64, f64, f64)>> {
        let trabalho = e0.len().saturating_mul(self.trabalho());
        crate::soltar(py, trabalho, || self.resultantes_varios_cru(e0, fx, fy))
    }
}

impl SecaoNucleo {
    /// M12: passos de uma integração da seção (lados × trechos × pontos de Gauss + barras), para `crate::soltar`.
    pub(crate) fn trabalho(&self) -> usize {
        let lados: usize = self.aneis.iter().map(|a| a.x0.len()).sum();
        let barras: usize = self.barras.iter().map(|b| b.x.len()).sum();
        lados * (self.quebras.len() + 1) * self.nos.len() + barras
    }

    /// (N, Mx, My, K em 9 valores por linha) de `integracao.esforcos` no plano (e0, φx, φy); None no plano uniforme
    /// (fica com a referência em Python). PG.70: por blocos vetorizáveis, como `resultantes_cru`.
    pub(crate) fn esforcos_cru(&self, e0: f64, phi_x: f64, phi_y: f64) -> Option<(f64, f64, f64, [f64; 9])> {
        // ---- _integrais_tensao_e_tangente
        let g = self.hipot.par(phi_y, phi_x);
        if g * self.escala < 1e-13 {
            return None;
        }
        thread_local! {
            static BLOCOS: std::cell::RefCell<Vec<f64>> = const { std::cell::RefCell::new(Vec::new()) };
        }
        BLOCOS.with(|b| {
            let bl = &mut *b.borrow_mut();
            #[cfg(target_arch = "x86_64")]
            if std::arch::is_x86_feature_detected!("avx2") {
                // SAFETY: o processador tem AVX2 (conferido na linha acima)
                return Some(unsafe { self.esforcos_avx2(e0, phi_x, phi_y, g, bl) });
            }
            Some(self.esforcos_blocos::<false>(e0, phi_x, phi_y, g, bl))
        })
    }

    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2")]
    unsafe fn esforcos_avx2(&self, e0: f64, phi_x: f64, phi_y: f64, g: f64, bl: &mut Vec<f64>) -> (f64, f64, f64, [f64; 9]) {
        self.esforcos_blocos::<true>(e0, phi_x, phi_y, g, bl)
    }

    #[inline(always)]
    fn esforcos_blocos<const AVX2: bool>(&self, e0: f64, phi_x: f64, phi_y: f64, g: f64, bl: &mut Vec<f64>) -> (f64, f64, f64, [f64; 9]) {
        let (c, s_) = (phi_y / g, phi_x / g);
        let nq = self.quebras.len();
        let mut fixo = [0.0f64; 8];
        let mut maior = Vec::new();
        let qs = self.quebras_em_ordem(e0, g, &mut fixo, &mut maior);
        let ng = self.nos.len();
        let (nos, pesos) = (&self.nos[..ng], &self.pesos[..ng]);
        // J da tensão (só [0][0], [0][1] e [1][0]) e J da tangente ([0][0..3], [1][0..2] e [2][0])
        let mut j = [0.0f64; 9];
        const DIVISOR: [f64; 9] = [1.0, 2.0, 1.0, 1.0, 2.0, 3.0, 1.0, 2.0, 1.0];
        let neg_s = -s_;
        for anel in &self.aneis {
            let total = anel.x0.len() * (nq + 1) * ng;
            let (us, vs, w_s, w_t, v3, mut p) = partes(bl, total);
            let mut n = 0usize;
            for i in 0..anel.x0.len() {
                let (x0, y0, x1, y1) = (anel.x0[i], anel.y0[i], anel.x1[i], anel.y1[i]);
                let ua = c * x0 + s_ * y0;
                let va = neg_s * x0 + c * y0;
                let ub = c * x1 + s_ * y1;
                let vb = neg_s * x1 + c * y1;
                if !((ub - ua).abs() >= 1e-15) {
                    continue;
                }
                let lo = np_min(ua, ub);
                let hi = np_max(ua, ub);
                let sobe = ub > ua;
                let incl = (vb - va) / (ub - ua);
                let mut a_ = ua;
                for sg in 0..(nq + 1) {
                    let b_ = if sg == nq {
                        ub
                    } else {
                        let q = if sobe { qs[sg] } else { qs[nq - 1 - sg] };
                        np_min(np_max(q, lo), hi)
                    };
                    let h = 0.5 * (b_ - a_);
                    let m = 0.5 * (a_ + b_);
                    let (u, v) = (&mut us[n..n + ng], &mut vs[n..n + ng]);
                    let (ws, wt) = (&mut w_s[n..n + ng], &mut w_t[n..n + ng]);
                    for k in 0..ng {
                        let uk = h * nos[k] + m;
                        let w = h * pesos[k];
                        let e = e0 + g * uk;
                        u[k] = uk;
                        v[k] = va + incl * (uk - ua);
                        ws[k] = w * self.tensao(e);
                        wt[k] = w * self.tangente(e);
                    }
                    n += ng;
                    a_ = b_;
                }
            }
            if n == 0 {
                continue;
            }
            // v³ só onde a tangente não é nula: 0·v³ é o zero com o sinal de v, o mesmo de 0·v (a potência do numpy é a
            // conta mais cara daqui); `p0` e `p1` servem de rascunho dos pontos juntados
            {
                let (juntos, cubos) = p.split_at_mut(1);
                let (juntos, cubos) = (&mut *juntos[0], &mut *cubos[0]);
                let mut m = 0usize;
                for i in 0..n {
                    juntos[m] = vs[i];
                    m += usize::from(w_t[i] != 0.0);
                }
                self.potencia.escalar(&juntos[..m], 3.0, &mut cubos[..m]);
                let mut m = 0usize;
                for i in 0..n {
                    v3[i] = if w_t[i] != 0.0 { cubos[m] } else { vs[i] };
                    m += usize::from(w_t[i] != 0.0);
                }
            }
            let (u, v, ws, wt, v3) = (&us[..n], &vs[..n], &w_s[..n], &w_t[..n], &v3[..n]);
            let [p0, p1, p2, p3, p4, p5, p6, p7, p8] = p.map(|x| &mut x[..n]);
            for i in 0..n {
                let (ui, vi) = (u[i], v[i]);
                let vv = vi * vi;
                p0[i] = ws[i] * vi;
                p1[i] = ws[i] * vv;
                p2[i] = (ws[i] * ui) * vi;
                p3[i] = wt[i] * vi;
                p4[i] = wt[i] * vv;
                p5[i] = wt[i] * v3[i];
            }
            for i in 0..n {
                let (ui, vi) = (u[i], v[i]);
                let wu = wt[i] * ui;
                p6[i] = wu * vi;
                p7[i] = wu * (vi * vi);
                p8[i] = (wt[i] * (ui * ui)) * vi;
            }
            for (t, parte) in [&*p0, &*p1, &*p2, &*p3, &*p4, &*p5, &*p6, &*p7, &*p8].into_iter().enumerate() {
                j[t] -= soma_numpy::<AVX2>(parte) / DIVISOR[t];
            }
        }
        // I da tensão (grau 1) e da tangente (grau 2), como no Python
        let [is00, js01, js10, it00, jt01, jt02, jt10, jt11, jt20] = j;
        let is10 = c * js10 - s_ * js01;
        let is01 = s_ * js10 + c * js01;
        let it10 = c * jt10 - s_ * jt01;
        let it01 = s_ * jt10 + c * jt01;
        let it20 = c * c * jt20 - 2.0 * c * s_ * jt11 + s_ * s_ * jt02;
        let it02 = s_ * s_ * jt20 + 2.0 * c * s_ * jt11 + c * c * jt02;
        let it11 = c * s_ * jt20 + (c * c - s_ * s_) * jt11 - c * s_ * jt02;
        // _montar
        let (n_c, mx_c, my_c) = (is00, is01, is10);
        let kc = [it00, it01, it10, it01, it02, it11, it10, it11, it20];
        // ---- _barras_guardadas
        let (mut nb, mut mxb, mut myb) = (0.0f64, 0.0f64, 0.0f64);
        let mut kb = [0.0f64; 9];
        for gr in &self.barras {
            let n = gr.x.len();
            let (_, _, _, _, _, p) = partes(bl, n);
            let [f, fy, fx, k, ky, kx, kxy, kyy, kxx] = p.map(|x| &mut x[..n]);
            let (x, y, a) = (&gr.x[..n], &gr.y[..n], &gr.a[..n]);
            for i in 0..n {
                let e = e0 + phi_x * y[i] + phi_y * x[i];
                let mut sig = np_clip(e * gr.es * 1000.0, -gr.fyd, gr.fyd);
                let mut et = if e.abs() < gr.eps_yd { gr.es1000 } else { 0.0 };
                if self.descontar {
                    sig -= self.tensao(e);
                    et -= self.tangente(e);
                }
                f[i] = sig * a[i];
                k[i] = et * a[i];
            }
            for i in 0..n {
                fy[i] = f[i] * y[i];
                fx[i] = f[i] * x[i];
                ky[i] = k[i] * y[i];
                kx[i] = k[i] * x[i];
            }
            for i in 0..n {
                kxy[i] = kx[i] * y[i];
                kyy[i] = ky[i] * y[i];
                kxx[i] = kx[i] * x[i];
            }
            nb += soma_numpy::<AVX2>(f);
            mxb += soma_numpy::<AVX2>(fy);
            myb += soma_numpy::<AVX2>(fx);
            let (s_k, s_ky, s_kx) = (soma_numpy::<AVX2>(k), soma_numpy::<AVX2>(ky), soma_numpy::<AVX2>(kx));
            let (s_kxy, s_yy, s_xx) = (soma_numpy::<AVX2>(kxy), soma_numpy::<AVX2>(kyy), soma_numpy::<AVX2>(kxx));
            let m = [s_k, s_ky, s_kx, s_ky, s_yy, s_kxy, s_kx, s_kxy, s_xx];
            for i in 0..9 {
                kb[i] += m[i];
            }
        }
        let mut kt = [0.0f64; 9];
        for i in 0..9 {
            kt[i] = kc[i] + kb[i];
        }
        (n_c + nb, mx_c + mxb, my_c + myb, kt)
    }

    /// As quebras do diagrama em u, `(q − e0)/g`, em ordem crescente (`np.sort`: a ordenação por inserção dos vetores
    /// curtos só move o que é estritamente menor); até 8 em `fixo`, sem alocar.
    #[inline(always)]
    fn quebras_em_ordem<'a>(&self, e0: f64, g: f64, fixo: &'a mut [f64; 8], maior: &'a mut Vec<f64>) -> &'a mut [f64] {
        let nq = self.quebras.len();
        let qs: &mut [f64] = if nq <= 8 {
            &mut fixo[..nq]
        } else {
            maior.resize(nq, 0.0);
            maior
        };
        for (d, &q) in qs.iter_mut().zip(&self.quebras) {
            *d = (q - e0) / g;
        }
        for i in 1..nq {
            let mut j = i;
            while j > 0 && qs[j] < qs[j - 1] {
                qs.swap(j, j - 1);
                j -= 1;
            }
        }
        qs
    }

    /// `equilibrio._newton` (PG.46) a partir do plano `x` com o resíduo `res` e a tangente `k` já avaliados nele:
    /// Newton com busca linear, a mesma conta na mesma ordem. `solve` é o laço `dd->d` do gufunc
    /// `numpy.linalg._umath_linalg.solve1` (o que `np.linalg.solve(Kr, -res)` chama) e `ddot` o `cblas_ddot` da
    /// OpenBLAS do numpy (o que `x.dot(x)` chama num vetor float64 de 3 posições), ambos conferidos pela ponte.
    /// None quando um plano da busca é uniforme (fica com a referência em Python) ou a solução do sistema sai com
    /// NaN (tangente singular: a referência levanta o erro do numpy). Devolve (x, convergiu, iterações, norma, K).
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn newton_cru(
        &self,
        alvo: [f64; 3],
        x: [f64; 3],
        res: [f64; 3],
        k: [f64; 9],
        w: [f64; 3],
        k_reg: [f64; 9],
        tol: f64,
        max_iter: i64,
        solve: (usize, usize),
        ddot: usize,
    ) -> Option<([f64; 3], bool, i64, f64, [f64; 9])> {
        let resolver = Laco {
            f: solve.0,
            dados: solve.1,
        };
        // SAFETY: ponteiro do cblas_ddot (inteiros de 64 bits) conferido pela ponte contra `x.dot(x)` do numpy.
        let ddot: CblasDdot = unsafe { std::mem::transmute(ddot) };
        let norma_de = |r: &[f64; 3]| -> f64 {
            let v = [r[0] * w[0], r[1] * w[1], r[2] * w[2]];
            // SAFETY: vetor float64 contíguo de 3 posições, passo 1, como o numpy chama em DOUBLE_dot.
            let d = unsafe { ddot(3, v.as_ptr(), 1, v.as_ptr(), 1) };
            (0.0 + d).sqrt()
        };
        let avaliar = |v: &[f64; 3]| -> Option<([f64; 3], [f64; 9])> {
            let (n, mx, my, kk) = self.esforcos_cru(v[0], v[1], v[2])?;
            Some(([n - alvo[0], mx - alvo[1], my - alvo[2]], kk))
        };
        let (mut x, mut res, mut k) = (x, res, k);
        let mut norma = norma_de(&res);
        for it in 1..=max_iter {
            if norma < tol {
                return Some((x, true, it - 1, norma, k));
            }
            let mut kr = [0.0f64; 9];
            for i in 0..9 {
                kr[i] = k[i] + k_reg[i];
            }
            let menos = [-res[0], -res[1], -res[2]];
            let dx = resolver.resolver3(&kr, &menos);
            if dx.iter().any(|v| v.is_nan()) {
                return None;
            }
            let mut passo = 1.0f64;
            let (x_novo, res_novo, k_novo, norma_nova) = loop {
                let xn = [
                    x[0] + passo * dx[0],
                    x[1] + passo * dx[1],
                    x[2] + passo * dx[2],
                ];
                let (rn, kn) = avaliar(&xn)?;
                let nn = norma_de(&rn);
                if nn < (1.0 - 1e-4 * passo) * norma || passo < 1e-6 {
                    break (xn, rn, kn, nn);
                }
                passo *= 0.5;
            };
            if passo < 1e-6 && norma_nova >= norma {
                return Some((x, false, it, norma, k));
            }
            x = x_novo;
            res = res_novo;
            k = k_novo;
            norma = norma_nova;
        }
        Some((x, norma < tol, max_iter, norma, k))
    }

    /// `integracao._resultantes_geo` no plano inclinado (`_resultantes_inclinado`); None no plano uniforme.
    pub(crate) fn resultantes_inclinado(&self, e0: f64, phi_x: f64, phi_y: f64) -> Option<(f64, f64, f64)> {
        let g = self.hipot.par(phi_y, phi_x);
        if !(g * self.escala >= 1e-13) {
            return None;
        }
        Some(self.resultantes_cru(e0, phi_x, phi_y, g))
    }

    /// `integracao.resultantes_varios`: os planos inclinados sem lado paralelo à linha neutra (os que o Python faz
    /// juntos, mesma conta por plano); None nos outros, que ficam com `resultantes` em Python.
    fn resultantes_varios_cru(
        &self,
        e0: Vec<f64>,
        fx: Vec<f64>,
        fy: Vec<f64>,
    ) -> Vec<Option<(f64, f64, f64)>> {
        let m = e0.len();
        let mut g = vec![0.0f64; m];
        self.hipot.vetor(&fy, &fx, &mut g);
        let mut juntos: Vec<bool> = g.iter().map(|&gi| gi * self.escala >= 1e-13).collect();
        for k in 0..m {
            if !juntos[k] {
                continue;
            }
            let (c, s_) = (fy[k] / g[k], fx[k] / g[k]);
            'aneis: for anel in &self.aneis {
                for i in 0..anel.x0.len() {
                    let d = (c * anel.x1[i] + s_ * anel.y1[i]) - (c * anel.x0[i] + s_ * anel.y0[i]);
                    if !(d.abs() >= 1e-15) {
                        juntos[k] = false;
                        break 'aneis;
                    }
                }
            }
        }
        let quantos = juntos.iter().filter(|&&j| j).count();
        (0..m)
            .map(|k| {
                if !juntos[k] {
                    return None;
                }
                // um só plano: o Python vai pelo `_resultantes_inclinado`, com a hipotenusa escalar
                let gk = if quantos == 1 {
                    self.hipot.par(fy[k], fx[k])
                } else {
                    g[k]
                };
                Some(self.resultantes_cru(e0[k], fx[k], fy[k], gk))
            })
            .collect()
    }
}

impl SecaoNucleo {
    /// `_resultantes_inclinado` (grau 1, sem a tangente) com g já calculado; nenhum lado é pulado só se `todos`.
    /// PG.70: a mesma conta por blocos de um trecho (os 8 pontos de Gauss) em vetores reaproveitados, que o compilador
    /// põe nas instruções de 4 números do processador (AVX2) quando ele as tem. Cada multiplicação, soma e divisão é a
    /// de antes, sem FMA, e as somas têm a mesma ordem: o valor é igual bit a bit.
    fn resultantes_cru(&self, e0: f64, phi_x: f64, phi_y: f64, g: f64) -> (f64, f64, f64) {
        thread_local! {
            static BLOCOS: std::cell::RefCell<[Vec<f64>; 3]> = const { std::cell::RefCell::new([Vec::new(), Vec::new(), Vec::new()]) };
        }
        BLOCOS.with(|b| {
            let bl = &mut *b.borrow_mut();
            #[cfg(target_arch = "x86_64")]
            if std::arch::is_x86_feature_detected!("avx2") {
                // SAFETY: o processador tem AVX2 (conferido na linha acima)
                return unsafe { self.resultantes_avx2(e0, phi_x, phi_y, g, bl) };
            }
            self.resultantes_blocos::<false>(e0, phi_x, phi_y, g, bl)
        })
    }

    #[cfg(target_arch = "x86_64")]
    #[target_feature(enable = "avx2")]
    unsafe fn resultantes_avx2(&self, e0: f64, phi_x: f64, phi_y: f64, g: f64, bl: &mut [Vec<f64>; 3]) -> (f64, f64, f64) {
        self.resultantes_blocos::<true>(e0, phi_x, phi_y, g, bl)
    }

    #[inline(always)]
    fn resultantes_blocos<const AVX2: bool>(&self, e0: f64, phi_x: f64, phi_y: f64, g: f64, bl: &mut [Vec<f64>; 3]) -> (f64, f64, f64) {
        let [a0, a1, a2] = bl;
        let (gx, gy) = (phi_y, phi_x);
        let (c, s_) = (gx / g, gy / g);
        let nq = self.quebras.len();
        let mut fixo = [0.0f64; 8];
        let mut maior = Vec::new();
        let qs = self.quebras_em_ordem(e0, g, &mut fixo, &mut maior);
        let ng = self.nos.len();
        let (nos, pesos) = (&self.nos[..ng], &self.pesos[..ng]);
        let (mut j00, mut j01, mut j10) = (0.0f64, 0.0f64, 0.0f64);
        let neg_s = -s_;
        for anel in &self.aneis {
            let total = anel.x0.len() * (nq + 1) * ng;
            for v in [&mut *a0, &mut *a1, &mut *a2] {
                if v.len() < total {
                    v.resize(total, 0.0);
                }
            }
            let mut n = 0usize;
            for i in 0..anel.x0.len() {
                let (x0, y0, x1, y1) = (anel.x0[i], anel.y0[i], anel.x1[i], anel.y1[i]);
                let ua = c * x0 + s_ * y0;
                let va = neg_s * x0 + c * y0;
                let ub = c * x1 + s_ * y1;
                let vb = neg_s * x1 + c * y1;
                if !((ub - ua).abs() >= 1e-15) {
                    continue;
                }
                let lo = np_min(ua, ub);
                let hi = np_max(ua, ub);
                let sobe = ub > ua;
                let incl = (vb - va) / (ub - ua);
                let mut a_ = ua;
                for sg in 0..(nq + 1) {
                    let b_ = if sg == nq {
                        ub
                    } else {
                        let q = if sobe { qs[sg] } else { qs[nq - 1 - sg] };
                        np_min(np_max(q, lo), hi)
                    };
                    let h = 0.5 * (b_ - a_);
                    let m = 0.5 * (a_ + b_);
                    let (s0, s1, s2) = (&mut a0[n..n + ng], &mut a1[n..n + ng], &mut a2[n..n + ng]);
                    for k in 0..ng {
                        let u = h * nos[k] + m;
                        let w = h * pesos[k];
                        let v = va + incl * (u - ua);
                        let wf = w * self.tensao(e0 + g * u);
                        s0[k] = wf * v;
                        s1[k] = wf * (v * v);
                        s2[k] = (wf * u) * v;
                    }
                    n += ng;
                    a_ = b_;
                }
            }
            if n == 0 {
                continue;
            }
            j00 -= soma_numpy::<AVX2>(&a0[..n]);
            j01 -= soma_numpy::<AVX2>(&a1[..n]) / 2.0;
            j10 -= soma_numpy::<AVX2>(&a2[..n]);
        }
        let (mut n, mut mx, mut my) = (j00, s_ * j10 + c * j01, c * j10 - s_ * j01);
        for gr in &self.barras {
            let nb = gr.x.len();
            for v in [&mut *a0, &mut *a1, &mut *a2] {
                if v.len() < nb {
                    v.resize(nb, 0.0);
                }
            }
            let (x, y, a) = (&gr.x[..nb], &gr.y[..nb], &gr.a[..nb]);
            let (f, fy, fx) = (&mut a0[..nb], &mut a1[..nb], &mut a2[..nb]);
            for i in 0..nb {
                let e = e0 + phi_x * y[i] + phi_y * x[i];
                let mut sig = np_min(np_max(e * gr.es * 1000.0, -gr.fyd), gr.fyd);
                if self.descontar {
                    sig -= self.tensao(e);
                }
                let fi = sig * a[i];
                f[i] = fi;
                fy[i] = fi * y[i];
                fx[i] = fi * x[i];
            }
            n += soma_numpy::<AVX2>(f);
            mx += soma_numpy::<AVX2>(fy);
            my += soma_numpy::<AVX2>(fx);
        }
        (n, mx, my)
    }
}

/// O laço `dd->d` do numpy sobre `x` com o escalar `y` (para a ponte conferir o ponteiro contra o próprio numpy).
#[pyfunction]
pub fn laco_numpy(laco: (usize, usize), x: Vec<f64>, y: f64) -> Vec<f64> {
    let mut s = vec![0.0f64; x.len()];
    Laco {
        f: laco.0,
        dados: laco.1,
    }
    .escalar(&x, y, &mut s);
    s
}

/// A soma do `ndarray.sum` (exposta para o teste de igualdade).
#[pyfunction]
pub fn soma_como_numpy(x: Vec<f64>) -> f64 {
    soma_numpy::<false>(&x)
}

/// `np.linalg.solve(a, b)` de 3×3 pelo laço do gufunc (conferência da ponte).
#[pyfunction]
pub fn resolver_numpy(laco: (usize, usize), a: [f64; 9], b: [f64; 3]) -> [f64; 3] {
    Laco {
        f: laco.0,
        dados: laco.1,
    }
    .resolver3(&a, &b)
}

/// `0,0 + cblas_ddot(3, v, 1, v, 1)` (conferência da ponte).
#[pyfunction]
pub fn ddot_numpy(ddot: usize, v: [f64; 3]) -> f64 {
    // SAFETY: a ponte só chama com o ponteiro do símbolo cblas_ddot da OpenBLAS do numpy.
    let f: CblasDdot = unsafe { std::mem::transmute(ddot) };
    0.0 + unsafe { f(3, v.as_ptr(), 1, v.as_ptr(), 1) }
}

/// Chama um laço de gufunc do numpy (`numpy.linalg._umath_linalg`) com as dimensões e os passos dados.
fn gufunc(laco: (usize, usize), args: &mut [*mut c_char], dims: &[isize], passos: &[isize]) {
    // SAFETY: ponteiro do laço `d->d` do gufunc conferido pela ponte contra o numpy; matrizes float64 contíguas com
    // os passos que o numpy monta para elas.
    unsafe {
        let f: LacoNumpy = std::mem::transmute(laco.0);
        f(args.as_mut_ptr(), dims.as_ptr(), passos.as_ptr(), laco.1 as *mut c_void);
    }
}

/// `np.linalg.inv` de 3×3 (gufunc `inv`, (m,m)->(m,m)).
fn inv3(laco: (usize, usize), a: &[f64; 9]) -> [f64; 9] {
    let mut s = [0.0f64; 9];
    let mut args = [a.as_ptr() as *mut c_char, s.as_mut_ptr() as *mut c_char];
    gufunc(laco, &mut args, &[1, 3], &[72, 72, 24, 8, 24, 8]);
    s
}

/// `np.linalg.eigvalsh` de 2×2 com UPLO='L' (gufunc `eigvalsh_lo`, (m,m)->(m)).
fn eigvalsh2(laco: (usize, usize), a: &[f64; 4]) -> [f64; 2] {
    let mut s = [0.0f64; 2];
    let mut args = [a.as_ptr() as *mut c_char, s.as_mut_ptr() as *mut c_char];
    gufunc(laco, &mut args, &[1, 2], &[32, 16, 16, 8, 8]);
    s
}

/// `np.linalg.inv` de 3×3 pelo laço do gufunc (conferência da ponte).
#[pyfunction]
pub fn inv_numpy(laco: (usize, usize), a: [f64; 9]) -> [f64; 9] {
    inv3(laco, &a)
}

/// `np.linalg.eigvalsh` de 2×2 pelo laço do gufunc (conferência da ponte).
#[pyfunction]
pub fn eigvalsh_numpy(laco: (usize, usize), a: [f64; 4]) -> [f64; 2] {
    eigvalsh2(laco, &a)
}

/// `metodo_geral_obliquo.LeiSecao2D._curvatura` com plano inicial (PG.47): Newton a partir do plano vizinho,
/// `momento_curvatura._excesso`, inversa da tangente e autovalores da flexibilidade, as mesmas contas na mesma ordem.
#[pyclass(frozen, module = "estructo_nucleo")]
pub struct LeiNucleo {
    secao: Py<SecaoNucleo>,
    alvo_n: f64,
    gama: f64,
    w: [f64; 3],
    k_reg: [f64; 9],
    vx: Vec<f64>,
    vy: Vec<f64>,
    bx: Vec<f64>,
    by: Vec<f64>,
    eps_cu: f64,
    eps_c2: f64,
    eps_su: f64,
    solve: (usize, usize),
    ddot: usize,
    inv: (usize, usize),
    eigh: (usize, usize),
    feitos: Mutex<HashMap<[u64; 5], Resposta>>,
    /// G1c: (N, Mx, My) e tangente da seção no plano de partida (1e-4, 0, 0) do `equilibrio` sem plano inicial,
    /// calculados pelo Python (plano uniforme: fica com a referência), para a curvatura «fria» no núcleo.
    partida: OnceLock<([f64; 3], [f64; 9])>,
}

/// Chave da memória para a curvatura sem plano inicial (as três últimas posições nunca são bits de um plano real).
const SEM_PLANO: [u64; 3] = [u64::MAX, u64::MAX - 1, u64::MAX - 2];

/// (código, plano, flexibilidade) de `LeiNucleo.curvatura`.
pub(crate) type Resposta = (i32, [f64; 3], [f64; 4]);

impl LeiNucleo {
    /// `_excesso(secao, plano)` (PG.45, em escalares).
    fn excesso(&self, e0: f64, fx: f64, fy: f64) -> f64 {
        let mut ec = f64::NEG_INFINITY;
        let mut primeiro = true;
        for (&x, &y) in self.vx.iter().zip(self.vy.iter()) {
            let v = e0 + fx * y + fy * x;
            // max() do Python: troca só quando estritamente maior
            if primeiro || v > ec {
                ec = v;
                primeiro = false;
            }
        }
        let mut es = 0.0f64;
        let mut primeiro = true;
        for (&x, &y) in self.bx.iter().zip(self.by.iter()) {
            let v = e0 + fx * y + fy * x;
            if primeiro || v < es {
                es = v;
                primeiro = false;
            }
        }
        let k = crate::py_hypot(fx, fy);
        let e_c = if k > 0.0 {
            let (mut zmax, mut zmin) = (0.0f64, 0.0f64);
            let mut primeiro = true;
            for (&x, &y) in self.vx.iter().zip(self.vy.iter()) {
                let z = (x * fy + y * fx) / k;
                if primeiro {
                    zmax = z;
                    zmin = z;
                    primeiro = false;
                } else {
                    if z > zmax {
                        zmax = z;
                    }
                    if z < zmin {
                        zmin = z;
                    }
                }
            }
            let z_c = zmax - (1.0 - self.eps_c2 / self.eps_cu) * (zmax - zmin);
            e0 + k * z_c
        } else {
            e0
        };
        // max() do Python de três: fica com o primeiro maior
        let mut m = ec / self.eps_cu;
        let b = -es / self.eps_su;
        if b > m {
            m = b;
        }
        let c = e_c / self.eps_c2;
        if c > m {
            m = c;
        }
        m - 1.0
    }
}

#[pymethods]
impl LeiNucleo {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        secao: Py<SecaoNucleo>,
        alvo_n: f64,
        gama: f64,
        w: [f64; 3],
        k_reg: [f64; 9],
        vertices: (Vec<f64>, Vec<f64>),
        barras: (Vec<f64>, Vec<f64>),
        limites: (f64, f64, f64),
        solve: (usize, usize),
        ddot: usize,
        inv: (usize, usize),
        eigh: (usize, usize),
    ) -> Self {
        LeiNucleo {
            secao,
            alvo_n,
            gama,
            w,
            k_reg,
            vx: vertices.0,
            vy: vertices.1,
            bx: barras.0,
            by: barras.1,
            eps_cu: limites.0,
            eps_c2: limites.1,
            eps_su: limites.2,
            solve,
            ddot,
            inv,
            eigh,
            feitos: Mutex::new(HashMap::new()),
            partida: OnceLock::new(),
        }
    }

    /// G1c: o resíduo (N, Mx, My) e a tangente no plano (1e-4, 0, 0), da referência em Python.
    fn definir_partida(&self, r: [f64; 3], k: [f64; 9]) {
        let _ = self.partida.set((r, k));
    }

    /// G1c: `LeiSecao2D._curvatura` sem plano inicial (o `equilibrio` partindo de (1e-4, 0, 0), tol 1e-11 e 60
    /// iterações); código 0 quando o Newton não converge direto (a continuação em carga fica no Python).
    fn curvatura_fria(&self, py: Python<'_>, mx: f64, my: f64) -> (i32, [f64; 3], [f64; 4]) {
        crate::soltar(py, self.trabalho_de_um_no(), || self.fria_cru(mx, my))
    }

    /// (código, plano, flexibilidade): código 0 = refazer no Python, 1 = sem equilíbrio (None), 2 = plano e
    /// flexibilidade [[f00, f01], [f10, f11]] válidos.
    fn curvatura(&self, py: Python<'_>, mx: f64, my: f64, inicial: [f64; 3]) -> (i32, [f64; 3], [f64; 4]) {
        crate::soltar(py, self.trabalho_de_um_no(), || self.curvatura_cru(mx, my, inicial))
    }

    /// PG.48: `_BarraObliqua.estado` nos nós (o laço de `lei.curvatura` com a memória da lei, PG.37): para cada nó
    /// i, a curvatura em (mx[i], my[i]) a partir do plano `iniciais[3i..3i+3]`. Devolve (código, índice, φx, φy,
    /// flexibilidades 4 por nó, planos 3 por nó): código 2 = todos os nós; 1 = o nó `índice` sem equilíbrio (o
    /// estado é None); 0 = o nó `índice` precisa da conta em Python (o laço inteiro volta para o Python).
    #[allow(clippy::type_complexity)]
    fn curvaturas(
        &self,
        py: Python<'_>,
        mx: Vec<f64>,
        my: Vec<f64>,
        iniciais: Vec<f64>,
    ) -> (i32, usize, Vec<f64>, Vec<f64>, Vec<f64>, Vec<f64>) {
        let n = mx.len();
        let (mut fx, mut fy) = (vec![0.0; n], vec![0.0; n]);
        let (mut fl, mut pl) = (vec![0.0; 4 * n], vec![0.0; 3 * n]);
        let trabalho = n.saturating_mul(self.trabalho_de_um_no());
        let (c, i) = crate::soltar(py, trabalho, || {
            self.curvaturas_em(&mx, &my, Some(&iniciais), &mut fx, &mut fy, &mut fl, &mut pl)
        });
        (c, i, fx, fy, fl, pl)
    }
}

impl LeiNucleo {
    /// M12: passos de uma curvatura (um Newton de ~10 integrações da seção), para `crate::soltar`.
    fn trabalho_de_um_no(&self) -> usize {
        self.secao.get().trabalho().saturating_mul(10)
    }

    /// O laço de `curvaturas` (PG.48) sobre fatias já alocadas; `iniciais` None = nós sem plano (curvatura fria).
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn curvaturas_em(
        &self,
        mx: &[f64],
        my: &[f64],
        iniciais: Option<&[f64]>,
        fx: &mut [f64],
        fy: &mut [f64],
        fl: &mut [f64],
        pl: &mut [f64],
    ) -> (i32, usize) {
        let n = mx.len();
        let mut feitos = self.feitos.lock().unwrap();
        for i in 0..n {
            let ini = iniciais.map(|v| [v[3 * i], v[3 * i + 1], v[3 * i + 2]]);
            let chave = match ini {
                Some(p) => [mx[i].to_bits(), my[i].to_bits(), p[0].to_bits(), p[1].to_bits(), p[2].to_bits()],
                None => [mx[i].to_bits(), my[i].to_bits(), SEM_PLANO[0], SEM_PLANO[1], SEM_PLANO[2]],
            };
            let r = match feitos.get(&chave) {
                Some(r) => *r,
                None => {
                    let r = match ini {
                        Some(p) => self.curvatura_cru(mx[i], my[i], p),
                        None => self.fria_cru(mx[i], my[i]),
                    };
                    if r.0 != 0 {
                        feitos.insert(chave, r);
                    }
                    r
                }
            };
            if r.0 != 2 {
                return (r.0, i);
            }
            fx[i] = r.1[1];
            fy[i] = r.1[2];
            fl[4 * i..4 * i + 4].copy_from_slice(&r.2);
            pl[3 * i..3 * i + 3].copy_from_slice(&r.1);
        }
        (2, n)
    }

    /// G1c: guarda na memória da lei a resposta que a referência em Python deu a um ponto que o núcleo não cobre
    /// (a mesma função pura dos mesmos argumentos: o próximo pedido igual sai da memória).
    pub(crate) fn guardar(&self, mx: f64, my: f64, ini: Option<[f64; 3]>, r: Resposta) {
        let chave = match ini {
            Some(p) => [mx.to_bits(), my.to_bits(), p[0].to_bits(), p[1].to_bits(), p[2].to_bits()],
            None => [mx.to_bits(), my.to_bits(), SEM_PLANO[0], SEM_PLANO[1], SEM_PLANO[2]],
        };
        self.feitos.lock().unwrap().insert(chave, r);
    }

    fn fria_cru(&self, mx: f64, my: f64) -> Resposta {
        let nada = (0, [0.0; 3], [0.0; 4]);
        let (r0, k0) = match self.partida.get() {
            Some(p) => *p,
            None => return nada,
        };
        let g = self.gama;
        let alvo = [self.alvo_n / g, mx / g, my / g];
        let res0 = [r0[0] - alvo[0], r0[1] - alvo[1], r0[2] - alvo[2]];
        let s = self.secao.get();
        let r = s.newton_cru(
            alvo, [1e-4, 0.0, 0.0], res0, k0, self.w, self.k_reg, 1e-11, 60, self.solve, self.ddot,
        );
        match r {
            Some((x, true, _, _, k)) => self.final_da_curvatura(x, k),
            _ => nada, // sem convergência direta: continuação e região de confiança ficam no Python
        }
    }

    fn curvatura_cru(&self, mx: f64, my: f64, inicial: [f64; 3]) -> Resposta {
        let nada = (0, [0.0; 3], [0.0; 4]);
        let g = self.gama;
        let alvo = [self.alvo_n / g, mx / g, my / g];
        let s = self.secao.get();
        let (n0, mx0, my0, k0) = match s.esforcos_cru(inicial[0], inicial[1], inicial[2]) {
            Some(r) => r,
            None => return nada,
        };
        let res0 = [n0 - alvo[0], mx0 - alvo[1], my0 - alvo[2]];
        let r = s.newton_cru(
            alvo, inicial, res0, k0, self.w, self.k_reg, 1e-11, 40, self.solve, self.ddot,
        );
        let (x, ok, _, _, k) = match r {
            Some(v) => v,
            None => return nada,
        };
        if !ok {
            return (1, x, [0.0; 4]);
        }
        self.final_da_curvatura(x, k)
    }

    /// O fim de `_curvatura`: limites de deformação, inversa da tangente e autovalores da flexibilidade.
    fn final_da_curvatura(&self, x: [f64; 3], k: [f64; 9]) -> Resposta {
        let nada = (0, [0.0; 3], [0.0; 4]);
        let g = self.gama;
        if self.excesso(x[0], x[1], x[2]) > 1e-9 {
            return (1, x, [0.0; 4]);
        }
        let ki = inv3(self.inv, &k);
        if ki.iter().any(|v| v.is_nan()) {
            return nada; // singular: o Python decide (LinAlgError → None)
        }
        let f = [ki[4] / g, ki[5] / g, ki[7] / g, ki[8] / g];
        let sim = [
            0.5 * (f[0] + f[0]),
            0.5 * (f[1] + f[2]),
            0.5 * (f[2] + f[1]),
            0.5 * (f[3] + f[3]),
        ];
        let ev = eigvalsh2(self.eigh, &sim);
        if ev.iter().any(|v| v.is_nan()) {
            return nada;
        }
        if ev[0] <= 0.0 || ev[1] <= 0.0 {
            return (1, x, f);
        }
        (2, x, f)
    }
}
