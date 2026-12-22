//! Barra do método geral em flexão composta oblíqua (G1c, 12/12/2026): `metodo_geral_obliquo.analisar_barra_obliqua`
//! inteira no núcleo, a mesma conta na mesma ordem.
//!
//! - o estado da barra (`_BarraObliqua.estado`): momentos nos nós, curvaturas pela `LeiNucleo` (com a memória dela),
//!   resíduo `a @ z + [b @ φx, b @ φy]` e jacobiano montado bloco a bloco como o numpy;
//! - o Newton da barra (`resolver`) com a busca linear, e a continuação em carga com o sinal do determinante;
//! - `a @ z`, `b @ φ`, `np.linalg.solve`, `np.linalg.det` e a norma (`x.dot(x)`) chamam os PRÓPRIOS laços do numpy
//!   (o gufunc `matmul`, os gufuncs `solve1` e `det` da LAPACK do numpy e o `cblas_ddot` da OpenBLAS dele), conferidos
//!   pela ponte em Python antes do uso: o resultado é igual bit a bit ao do numpy em qualquer processador;
//! - um nó que a lei do núcleo não cobre (código 0) é calculado pela própria `lei.curvatura` em Python (a função
//!   `curvatura_py` entregue pela ponte); qualquer outro caso fora da cobertura devolve «refazer no Python».

use pyo3::prelude::*;
use std::os::raw::{c_char, c_void};

use crate::secao::LeiNucleo;

type LacoNumpy = unsafe extern "C" fn(*mut *mut c_char, *const isize, *const isize, *mut c_void);
type CblasDdot = unsafe extern "C" fn(i64, *const f64, i64, *const f64, i64) -> f64;

fn chamar(laco: (usize, usize), args: &mut [*mut c_char], dims: &[isize], passos: &[isize]) {
    // SAFETY: ponteiro de um laço `d…->d` do numpy conferido pela ponte (estructo/geometria/nucleo.py); vetores e
    // matrizes float64 contíguos com as dimensões e os passos com que o numpy chama o mesmo laço.
    unsafe {
        let f: LacoNumpy = std::mem::transmute(laco.0);
        f(args.as_mut_ptr(), dims.as_ptr(), passos.as_ptr(), laco.1 as *mut c_void);
    }
}

/// `a @ x` (a m×k contígua, x de k posições) pelo laço do gufunc `matmul`.
fn matvec(laco: (usize, usize), a: &[f64], m: usize, k: usize, x: &[f64], saida: &mut [f64]) {
    let mut args = [a.as_ptr() as *mut c_char, x.as_ptr() as *mut c_char, saida.as_mut_ptr() as *mut c_char];
    let dims = [1isize, m as isize, k as isize, 1];
    let passos = [0isize, 0, 0, 8 * k as isize, 8, 8, 0, 8, 0];
    chamar(laco, &mut args, &dims, &passos);
}

/// `np.linalg.solve(a, b)` (a m×m contígua) pelo laço do gufunc `solve1`.
fn resolver(laco: (usize, usize), a: &[f64], b: &[f64], m: usize) -> Vec<f64> {
    let mut s = vec![0.0f64; m];
    let mut args = [a.as_ptr() as *mut c_char, b.as_ptr() as *mut c_char, s.as_mut_ptr() as *mut c_char];
    let mi = m as isize;
    let passos = [8 * mi * mi, 8 * mi, 8 * mi, 8 * mi, 8, 8, 8];
    chamar(laco, &mut args, &[1, mi], &passos);
    s
}

/// `np.linalg.det(a)` (a m×m contígua) pelo laço do gufunc `det`.
fn det(laco: (usize, usize), a: &[f64], m: usize) -> f64 {
    let mut s = [0.0f64];
    let mut args = [a.as_ptr() as *mut c_char, s.as_mut_ptr() as *mut c_char];
    let mi = m as isize;
    chamar(laco, &mut args, &[1, mi], &[8 * mi * mi, 8, 8 * mi, 8]);
    s[0]
}

/// `np.sign` de um float64.
fn sinal(x: f64) -> f64 {
    if x.is_nan() {
        f64::NAN
    } else if x > 0.0 {
        1.0
    } else if x < 0.0 {
        -1.0
    } else {
        0.0
    }
}

/// `np.max` de um vetor (propaga NaN).
fn maximo(v: &[f64]) -> f64 {
    let mut m = v[0];
    for &x in &v[1..] {
        if x.is_nan() || m.is_nan() {
            return f64::NAN;
        }
        if x > m {
            m = x;
        }
    }
    m
}

/// O estado de `_BarraObliqua.estado`: (deslocamentos, momentos, curvaturas, planos), resíduo e jacobiano.
struct Estado {
    v: Vec<f64>,
    w: Vec<f64>,
    mx: Vec<f64>,
    my: Vec<f64>,
    fx: Vec<f64>,
    fy: Vec<f64>,
    planos: Vec<f64>,
    res: Vec<f64>,
    jac: Vec<f64>,
}

/// Saída de um passo que a referência em Python não cobre: a barra inteira volta para o Python.
struct Refazer;

#[pyclass(frozen, module = "estructo_nucleo")]
pub struct BarraNucleo {
    lei: Py<LeiNucleo>,
    curvatura_py: Py<PyAny>,
    n: f64,
    m1x: Vec<f64>,
    m1y: Vec<f64>,
    v0: Vec<f64>,
    w0: Vec<f64>,
    a: Vec<f64>,
    b: Vec<f64>,
    ni: usize,
    matmul: (usize, usize),
    solve: (usize, usize),
    det: (usize, usize),
    ddot: usize,
}

impl BarraNucleo {
    fn norma(&self, x: &[f64]) -> f64 {
        // SAFETY: ponteiro do cblas_ddot da OpenBLAS do numpy conferido pela ponte; vetor contíguo, passo 1, como
        // `x.dot(x)` em `np.linalg.norm`.
        let f: CblasDdot = unsafe { std::mem::transmute(self.ddot) };
        let d = 0.0 + unsafe { f(x.len() as i64, x.as_ptr(), 1, x.as_ptr(), 1) };
        d.sqrt()
    }

    /// Curvaturas dos nós: o laço da lei no núcleo e, nos nós que ele não cobre, a `lei.curvatura` em Python.
    #[allow(clippy::too_many_arguments)]
    fn curvaturas(
        &self,
        mx: &[f64],
        my: &[f64],
        planos: Option<&[f64]>,
        fx: &mut [f64],
        fy: &mut [f64],
        fl: &mut [f64],
        pl: &mut [f64],
    ) -> Result<bool, Refazer> {
        let lei = self.lei.get();
        let nn = mx.len();
        let mut i0 = 0usize;
        while i0 < nn {
            let ini = planos.map(|p| &p[3 * i0..]);
            let (c, i) = lei.curvaturas_em(
                &mx[i0..], &my[i0..], ini, &mut fx[i0..], &mut fy[i0..], &mut fl[4 * i0..], &mut pl[3 * i0..],
            );
            if c == 2 {
                return Ok(true);
            }
            if c == 1 {
                return Ok(false);
            }
            let k = i0 + i;
            let ini_k = planos.map(|p| (p[3 * k], p[3 * k + 1], p[3 * k + 2]));
            // nó fora da cobertura do núcleo: a referência em Python, com a trava pega só durante a chamada (M12)
            let r: Option<(f64, f64, f64, f64, f64, f64, f64)> =
                Python::attach(|py| self.curvatura_py.call1(py, (mx[k], my[k], ini_k)).and_then(|o| o.extract(py)))
                    .map_err(|_| Refazer)?;
            let ini_a = ini_k.map(|p| [p.0, p.1, p.2]);
            match r {
                None => {
                    lei.guardar(mx[k], my[k], ini_a, (1, [0.0; 3], [0.0; 4]));
                    return Ok(false);
                }
                Some((e0, px, pyy, f00, f01, f10, f11)) => {
                    lei.guardar(mx[k], my[k], ini_a, (2, [e0, px, pyy], [f00, f01, f10, f11]));
                    fx[k] = px;
                    fy[k] = pyy;
                    fl[4 * k..4 * k + 4].copy_from_slice(&[f00, f01, f10, f11]);
                    pl[3 * k..3 * k + 3].copy_from_slice(&[e0, px, pyy]);
                }
            }
            i0 = k + 1;
        }
        Ok(true)
    }

    fn estado(&self, z: &[f64], f: f64, planos: Option<&[f64]>) -> Result<Option<Estado>, Refazer> {
        let ni = self.ni;
        let nn = ni + 2;
        let m2 = 2 * ni;
        let mut v = vec![0.0f64; nn];
        let mut w = vec![0.0f64; nn];
        v[1..=ni].copy_from_slice(&z[..ni]);
        w[1..=ni].copy_from_slice(&z[ni..]);
        // mx = f·m1x + f·N·(v + v0): (f·N) primeiro, como o Python avalia `f * self.n * (...)`
        let fn_ = f * self.n;
        let mut mx = vec![0.0f64; nn];
        let mut my = vec![0.0f64; nn];
        for i in 0..nn {
            mx[i] = f * self.m1x[i] + fn_ * (v[i] + self.v0[i]);
            my[i] = f * self.m1y[i] + fn_ * (w[i] + self.w0[i]);
        }
        let (mut fx, mut fy) = (vec![0.0f64; nn], vec![0.0f64; nn]);
        let (mut fl, mut pl) = (vec![0.0f64; 4 * nn], vec![0.0f64; 3 * nn]);
        if !self.curvaturas(&mx, &my, planos, &mut fx, &mut fy, &mut fl, &mut pl)? {
            return Ok(None);
        }
        // res = a @ z + concatenate([b @ fx, b @ fy])
        let mut az = vec![0.0f64; m2];
        matvec(self.matmul, &self.a, m2, m2, z, &mut az);
        let mut bfx = vec![0.0f64; ni];
        let mut bfy = vec![0.0f64; ni];
        matvec(self.matmul, &self.b, ni, nn, &fx, &mut bfx);
        matvec(self.matmul, &self.b, ni, nn, &fy, &mut bfy);
        let mut res = vec![0.0f64; m2];
        for i in 0..ni {
            res[i] = az[i] + bfx[i];
            res[ni + i] = az[ni + i] + bfy[i];
        }
        // jac = a + blocos bi·(f·N·flex[nós internos, p, q])
        let mut jac = self.a.clone();
        for p in 0..2 {
            for q in 0..2 {
                for r in 0..ni {
                    let lin = (p * ni + r) * m2 + q * ni;
                    for c in 0..ni {
                        let d = fn_ * fl[4 * (c + 1) + 2 * p + q];
                        let bi = self.b[r * nn + c + 1];
                        jac[lin + c] += bi * d;
                    }
                }
            }
        }
        Ok(Some(Estado { v, w, mx, my, fx, fy, planos: pl, res, jac }))
    }

    /// `_BarraObliqua.resolver`: Ok(None) = sem solução neste fator (a referência devolve None).
    #[allow(clippy::type_complexity)]
    fn resolver(
        &self,
        f: f64,
        z: Vec<f64>,
        planos: &mut Option<Vec<f64>>,
        tol: f64,
        max_iter: i64,
    ) -> Result<Option<(Vec<f64>, Estado)>, Refazer> {
        let ni = self.ni;
        let nn = ni + 2;
        let m2 = 2 * ni;
        let mut e = match self.estado(&z, f, planos.as_deref())? {
            Some(e) => e,
            None => return Ok(None),
        };
        let ax: Vec<f64> = e.fx.iter().map(|x| x.abs()).collect();
        let ay: Vec<f64> = e.fy.iter().map(|x| x.abs()).collect();
        let mut esc = vec![0.0f64; m2];
        matvec(self.matmul, &self.b, ni, nn, &ax, &mut esc[..ni]);
        matvec(self.matmul, &self.b, ni, nn, &ay, &mut esc[ni..]);
        let absmax: Vec<f64> = esc.iter().map(|x| x.abs()).collect();
        let m = maximo(&absmax);
        // max(m, 1e-300) do Python: fica com o primeiro, salvo se o segundo for maior
        let escala = if 1e-300 > m { 1e-300 } else { m };
        let mut z = z;
        for _ in 0..max_iter {
            let ra: Vec<f64> = e.res.iter().map(|x| x.abs()).collect();
            if maximo(&ra) <= tol * escala {
                *planos = Some(e.planos.clone());
                return Ok(Some((z, e)));
            }
            let menos: Vec<f64> = e.res.iter().map(|x| -x).collect();
            let d = resolver(self.solve, &e.jac, &menos, m2);
            if d.iter().any(|x| x.is_nan()) {
                return Err(Refazer); // sistema singular: o numpy levanta o erro; a referência decide
            }
            let n0 = self.norma(&e.res);
            let mut passo = 1.0f64;
            let mut achou = None;
            while passo > 1e-6 {
                let zn: Vec<f64> = z.iter().zip(d.iter()).map(|(a, b)| a + passo * b).collect();
                if let Some(e2) = self.estado(&zn, f, planos.as_deref())? {
                    if self.norma(&e2.res) < n0 {
                        achou = Some((zn, e2));
                        break;
                    }
                }
                passo *= 0.5;
            }
            match achou {
                Some((zn, e2)) => {
                    z = zn;
                    e = e2;
                }
                None => return Ok(None),
            }
        }
        Ok(None)
    }
}

#[pymethods]
impl BarraNucleo {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        lei: Py<LeiNucleo>,
        curvatura_py: Py<PyAny>,
        n: f64,
        m1x: Vec<f64>,
        m1y: Vec<f64>,
        v0: Vec<f64>,
        w0: Vec<f64>,
        a: Vec<f64>,
        b: Vec<f64>,
        lacos: ((usize, usize), (usize, usize), (usize, usize), usize),
    ) -> PyResult<Self> {
        let nn = m1x.len();
        if nn < 3 || m1y.len() != nn || v0.len() != nn || w0.len() != nn {
            return Err(pyo3::exceptions::PyValueError::new_err("vetores da barra com tamanhos diferentes"));
        }
        let ni = nn - 2;
        if a.len() != 4 * ni * ni || b.len() != ni * nn {
            return Err(pyo3::exceptions::PyValueError::new_err("matrizes da barra com tamanho errado"));
        }
        Ok(BarraNucleo {
            lei,
            curvatura_py,
            n,
            m1x,
            m1y,
            v0,
            w0,
            a,
            b,
            ni,
            matmul: lacos.0,
            solve: lacos.1,
            det: lacos.2,
            ddot: lacos.3,
        })
    }

    /// `analisar_barra_obliqua` depois de montada a barra. Devolve (código, fator, v, w, mx, my, φx, φy):
    /// 2 = estado final; 1 = `ForaDoDominio` no fator (sem equilíbrio estável); 3 = a lei não vale em M = 0;
    /// 4 = tangente singular na carga nula; 0 = refazer tudo no Python.
    #[allow(clippy::type_complexity)]
    /// M12: a conta inteira sem a trava do Python (`crate::soltar`).
    fn analisar(
        &self,
        py: Python<'_>,
        passos: i64,
        tol: f64,
        max_iter: i64,
    ) -> (i32, f64, Vec<f64>, Vec<f64>, Vec<f64>, Vec<f64>, Vec<f64>, Vec<f64>) {
        let vazio = |c: i32, f: f64| (c, f, vec![], vec![], vec![], vec![], vec![], vec![]);
        match crate::soltar(py, crate::LONGO, || self.analisar_cru(passos, tol, max_iter)) {
            Err(Refazer) => vazio(0, 0.0),
            Ok(Err((c, f))) => vazio(c, f),
            Ok(Ok(e)) => (2, 1.0, e.v, e.w, e.mx, e.my, e.fx, e.fy),
        }
    }
}

impl BarraNucleo {
    #[allow(clippy::type_complexity)]
    fn analisar_cru(
        &self,
        passos: i64,
        tol: f64,
        max_iter: i64,
    ) -> Result<Result<Estado, (i32, f64)>, Refazer> {
        let m2 = 2 * self.ni;
        // sinal_inicial: o estado na carga nula, sem planos (o da barra recém-montada)
        let e0 = match self.estado(&vec![0.0; m2], 0.0, None)? {
            Some(e) => e,
            None => return Ok(Err((3, 0.0))),
        };
        let sinal0 = sinal(det(self.det, &e0.jac, m2));
        if sinal0 == 0.0 {
            return Ok(Err((4, 0.0)));
        }
        if sinal0.is_nan() {
            return Err(Refazer);
        }
        let mut planos: Option<Vec<f64>> = None;
        let mut z = vec![0.0f64; m2];
        let mut e_ok: Option<Estado> = None;
        let (mut f, mut df) = (0.0f64, 1.0 / passos as f64);
        let df_min = 1.0 / (passos * 16) as f64;
        while f < 1.0 - 1e-12 {
            let soma = f + df;
            let f_novo = if 1.0 < soma { 1.0 } else { soma };
            let r = self.resolver(f_novo, z.clone(), &mut planos, tol, max_iter)?;
            let estavel = match &r {
                None => false,
                Some((_, e)) => sinal(det(self.det, &e.jac, m2)) == sinal0,
            };
            if !estavel {
                if df > df_min {
                    df *= 0.5;
                    continue;
                }
                return Ok(Err((1, f)));
            }
            let (zn, e) = r.unwrap();
            z = zn;
            e_ok = Some(e);
            f = f_novo;
        }
        match e_ok {
            Some(e) => Ok(Ok(e)),
            None => Err(Refazer), // passos ≤ 0: a referência decide
        }
    }
}

/// `a @ x` pelo laço do numpy (conferência da ponte).
#[pyfunction]
pub fn matvec_numpy(laco: (usize, usize), a: Vec<f64>, m: usize, k: usize, x: Vec<f64>) -> PyResult<Vec<f64>> {
    if a.len() != m * k || x.len() != k {
        return Err(pyo3::exceptions::PyValueError::new_err("tamanhos"));
    }
    let mut s = vec![0.0f64; m];
    matvec(laco, &a, m, k, &x, &mut s);
    Ok(s)
}

/// `np.linalg.det` pelo laço do numpy (conferência da ponte).
#[pyfunction]
pub fn det_numpy(laco: (usize, usize), a: Vec<f64>, m: usize) -> PyResult<f64> {
    if a.len() != m * m {
        return Err(pyo3::exceptions::PyValueError::new_err("tamanhos"));
    }
    Ok(det(laco, &a, m))
}

/// `np.linalg.solve` (m×m, vetor) pelo laço do numpy (conferência da ponte).
#[pyfunction]
pub fn solve_numpy(laco: (usize, usize), a: Vec<f64>, b: Vec<f64>, m: usize) -> PyResult<Vec<f64>> {
    if a.len() != m * m || b.len() != m {
        return Err(pyo3::exceptions::PyValueError::new_err("tamanhos"));
    }
    Ok(resolver(laco, &a, &b, m))
}

/// `x.dot(x)` de n posições pelo cblas_ddot do numpy (conferência da ponte).
#[pyfunction]
pub fn ddot_numpy_n(ddot: usize, x: Vec<f64>) -> f64 {
    // SAFETY: ponteiro do cblas_ddot conferido pela ponte; vetor contíguo.
    let f: CblasDdot = unsafe { std::mem::transmute(ddot) };
    0.0 + unsafe { f(x.len() as i64, x.as_ptr(), 1, x.as_ptr(), 1) }
}
