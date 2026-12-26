//! Verificação ELU da seção dos pilares (G1c, 12/12/2026): `elu.aproveitamentos_em_ordem` no núcleo, a mesma conta na
//! mesma ordem.
//!
//! - limites de N (`limites_normal`), varredura grossa da curva Mx-My (`_varredura`: 25 direções, a busca de t de
//!   cada uma pelas 13 amostras e pela porta do `brentq` do SciPy, `brent_lote.Brent`), direção do momento
//!   (`_theta_para_direcao` e `_direcao_por_newton`) e o aproveitamento |M| / |M resistente|;
//! - planos de ruína pela faixa da direção (`_faixa_calculada`, `_plano_na_faixa`) e resultantes pela `SecaoNucleo`;
//! - `math.atan2`, `math.cos`, `math.sin` = as da biblioteca C, como no CPython; `math.remainder` e `math.hypot`
//!   portados do CPython; a memória das ruínas, dos t e das faixas vive no objeto (uma seção).
//! O que não é coberto devolve «refazer no Python»: plano uniforme e faixa com extremo nulo (perguntados ao Python
//! pelas funções da ponte, resposta guardada), e a busca de reserva (`brentq` do SciPy), erros do Brent ou um N sem
//! troca de sinal na direção, que o Python refaz para aquele momento (ou para a chamada inteira).

use pyo3::prelude::*;
use std::collections::HashMap;
use std::sync::Mutex;

use crate::secao::SecaoNucleo;

const EPS_SU: f64 = 10e-3;
const DOIS_PI: f64 = 2.0 * std::f64::consts::PI;
const RTOL: f64 = 4.0 * 2.220446049250313e-16;

/// `math.remainder` do CPython (`m_remainder`), para x e y finitos, y ≠ 0.
fn resto(x: f64, y: f64) -> f64 {
    if !x.is_finite() || !y.is_finite() || y == 0.0 {
        return f64::NAN; // não acontece aqui (ângulos finitos, 2π)
    }
    let absx = x.abs();
    let absy = y.abs();
    let m = absx % absy;
    let c = absy - m;
    let r = if m < c {
        m
    } else if m > c {
        -c
    } else {
        m - 2.0 * ((0.5 * (absx - m)) % absy)
    };
    1.0f64.copysign(x) * r
}

fn signbit(x: f64) -> bool {
    x.is_sign_negative()
}

/// Por que a conta volta ao Python.
#[derive(Debug)]
enum Volta {
    /// a chamada inteira (a referência levanta o mesmo erro ou segue outro caminho)
    Tudo,
    /// só o momento atual (busca de reserva do `_theta_para_direcao`)
    Momento,
}

/// `brent_lote.Brent` (porta do `brentq` do SciPy).
struct Brent {
    xtol: f64,
    xpre: f64,
    xcur: f64,
    xblk: f64,
    fpre: f64,
    fcur: f64,
    fblk: f64,
    spre: f64,
    scur: f64,
    iteracoes: i32,
    raiz: Option<f64>,
}

impl Brent {
    fn novo(a: f64, b: f64, fa: f64, fb: f64, xtol: f64) -> Result<Brent, Volta> {
        if fa.is_nan() || fb.is_nan() {
            return Err(Volta::Tudo);
        }
        let mut s = Brent {
            xtol,
            xpre: a,
            xcur: b,
            xblk: 0.0,
            fpre: fa,
            fcur: fb,
            fblk: 0.0,
            spre: 0.0,
            scur: 0.0,
            iteracoes: 0,
            raiz: None,
        };
        if s.fpre == 0.0 {
            s.raiz = Some(s.xpre);
        } else if s.fcur == 0.0 {
            s.raiz = Some(s.xcur);
        } else if signbit(s.fpre) == signbit(s.fcur) {
            return Err(Volta::Tudo);
        }
        Ok(s)
    }

    fn proximo(&mut self) -> Result<Option<f64>, Volta> {
        if self.raiz.is_some() {
            return Ok(None);
        }
        if self.iteracoes >= 100 {
            return Err(Volta::Tudo);
        }
        self.iteracoes += 1;
        let (mut xpre, mut xcur, mut xblk) = (self.xpre, self.xcur, self.xblk);
        let (mut fpre, mut fcur, mut fblk) = (self.fpre, self.fcur, self.fblk);
        let (mut spre, mut scur) = (self.spre, self.scur);
        if fpre != 0.0 && fcur != 0.0 && signbit(fpre) != signbit(fcur) {
            xblk = xpre;
            fblk = fpre;
            spre = xcur - xpre;
            scur = spre;
        }
        if fblk.abs() < fcur.abs() {
            let (a, b, c) = (xcur, xblk, xcur);
            xpre = a;
            xcur = b;
            xblk = c;
            let (a, b, c) = (fcur, fblk, fcur);
            fpre = a;
            fcur = b;
            fblk = c;
        }
        let delta = (self.xtol + RTOL * xcur.abs()) / 2.0;
        let sbis = (xblk - xcur) / 2.0;
        if fcur == 0.0 || sbis.abs() < delta {
            self.raiz = Some(xcur);
            return Ok(None);
        }
        if spre.abs() > delta && fcur.abs() < fpre.abs() {
            let stry = if xpre == xblk {
                -fcur * (xcur - xpre) / (fcur - fpre)
            } else {
                let dpre = (fpre - fcur) / (xpre - xcur);
                let dblk = (fblk - fcur) / (xblk - xcur);
                -fcur * (fblk * dblk - fpre * dpre) / (dblk * dpre * (fblk - fpre))
            };
            // min(a, b) do Python: fica com a, salvo se b < a
            let a = spre.abs();
            let b = 3.0 * sbis.abs() - delta;
            let mn = if b < a { b } else { a };
            if 2.0 * stry.abs() < mn {
                spre = scur;
                scur = stry;
            } else {
                spre = sbis;
                scur = sbis;
            }
        } else {
            spre = sbis;
            scur = sbis;
        }
        xpre = xcur;
        fpre = fcur;
        if scur.abs() > delta {
            xcur += scur;
        } else {
            xcur += if sbis > 0.0 { delta } else { -delta };
        }
        self.xpre = xpre;
        self.xcur = xcur;
        self.xblk = xblk;
        self.fpre = fpre;
        self.fblk = fblk;
        self.spre = spre;
        self.scur = scur;
        Ok(Some(xcur))
    }

    fn receber(&mut self, f: f64) -> Result<(), Volta> {
        if f.is_nan() {
            return Err(Volta::Tudo);
        }
        self.fcur = f;
        Ok(())
    }
}

#[derive(Clone, Copy)]
struct Faixa {
    z_topo: f64,
    z_base: f64,
    z_aco: f64,
}

#[derive(Default)]
struct Memoria {
    ruina: HashMap<(u64, u64), (f64, f64, f64)>,
    t: HashMap<(u64, u64), Option<f64>>,
    faixa: HashMap<u64, Faixa>,
    /// PG.70: planos uniformes (φ = 0) já perguntados à referência em Python, por ε0. O t = 3 é o mesmo plano em todas
    /// as direções, e cada direção de cada seção voltava ao Python por ele.
    uniforme: HashMap<u64, (f64, f64, f64)>,
    /// PG.70: a varredura do último N do `razao_ao_contorno` (o +Md e o −Md de uma faixa vêm com o mesmo N).
    contorno: Option<(u64, Option<Contorno>)>,
}

/// Amostra da curva Mx-My num N vista do centro dela: os ângulos das direções da varredura e o centro (Mx, My).
#[derive(Clone)]
struct Contorno {
    ang: Vec<f64>,
    centro: (f64, f64),
}

/// Chave de um float como o dicionário do Python a vê (0,0 e −0,0 são a mesma chave).
fn k(x: f64) -> u64 {
    (x + 0.0).to_bits()
}

#[pyclass(frozen, module = "estructo_nucleo")]
pub struct EluNucleo {
    secao: Py<SecaoNucleo>,
    vx: Vec<f64>,
    vy: Vec<f64>,
    bx: Vec<f64>,
    by: Vec<f64>,
    ecu: f64,
    ec2: f64,
    ts: Vec<f64>,
    ths: Vec<f64>,
    uniforme_py: Py<PyAny>,
    faixa_py: Py<PyAny>,
    mem: Mutex<Memoria>,
}

const MEMORIA_MAX: usize = 100_000;

impl EluNucleo {
    fn faixa(&self, mem: &mut Memoria, th: f64) -> Result<Faixa, Volta> {
        if let Some(f) = mem.faixa.get(&k(th)) {
            return Ok(*f);
        }
        let (c, s) = (th.cos(), th.sin());
        let mut zmax = f64::NEG_INFINITY;
        let mut zmin = f64::INFINITY;
        for (&x, &y) in self.vx.iter().zip(self.vy.iter()) {
            let z = x * c + y * s;
            if z > zmax {
                zmax = z;
            }
            if z < zmin {
                zmin = z;
            }
        }
        let f = if zmax == 0.0 || zmin == 0.0 || self.vx.is_empty() {
            // empate de ±0 no máximo do numpy: a faixa vem da referência em Python
            let r: (f64, f64, f64) = Python::attach(|py| self.faixa_py.call1(py, (th,)).and_then(|o| o.extract(py)))
                .map_err(|_| Volta::Tudo)?;
            Faixa { z_topo: r.0, z_base: r.1, z_aco: r.2 }
        } else {
            let mut zb = zmin;
            let mut primeiro = true;
            for (&x, &y) in self.bx.iter().zip(self.by.iter()) {
                let z = x * c + y * s;
                if primeiro || z < zb {
                    zb = z;
                    primeiro = false;
                }
            }
            Faixa { z_topo: zmax, z_base: zmin, z_aco: zb }
        };
        mem.faixa.insert(k(th), f);
        Ok(f)
    }

    /// `_plano_na_faixa`: (ε0, φx, φy).
    fn plano(&self, f: &Faixa, th: f64, t: f64) -> [f64; 3] {
        let plano = |a: f64, b: f64| [a, b * th.sin(), b * th.cos()];
        let reta = |z1: f64, e1: f64, z2: f64, e2: f64| {
            let b = (e1 - e2) / (z1 - z2);
            (e1 - b * z1, b)
        };
        let (ecu, ec2) = (self.ecu, self.ec2);
        let h = f.z_topo - f.z_base;
        if t <= 1.0 {
            let e_topo = -EPS_SU + t * (ecu + EPS_SU);
            if f.z_topo - f.z_aco < 1e-12 {
                return plano(e_topo, 0.0);
            }
            let (a, b) = reta(f.z_topo, e_topo, f.z_aco, -EPS_SU);
            return plano(a, b);
        }
        if t <= 2.0 {
            let (a1, b1) = if f.z_topo - f.z_aco > 1e-12 {
                reta(f.z_topo, ecu, f.z_aco, -EPS_SU)
            } else {
                (-EPS_SU, 0.0)
            };
            let e_base_ini = a1 + b1 * f.z_base;
            let e_base = e_base_ini + (t - 1.0) * (0.0 - e_base_ini);
            let (a, b) = reta(f.z_topo, ecu, f.z_base, e_base);
            return plano(a, b);
        }
        let z_c = f.z_topo - (1.0 - ec2 / ecu) * h;
        let e_base = (t - 2.0) * ec2;
        if (e_base - ec2).abs() < 1e-15 {
            return plano(ec2, 0.0);
        }
        let (a, b) = reta(z_c, ec2, f.z_base, e_base);
        plano(a, b)
    }

    fn resultantes(&self, mem: &mut Memoria, p: [f64; 3]) -> Result<(f64, f64, f64), Volta> {
        let sem_giro = p[1] == 0.0 && p[2] == 0.0;
        if sem_giro {
            if let Some(r) = mem.uniforme.get(&k(p[0])) {
                return Ok(*r);
            }
        }
        if let Some(r) = self.secao.get().resultantes_inclinado(p[0], p[1], p[2]) {
            return Ok(r);
        }
        let r = Python::attach(|py| self.uniforme_py.call1(py, (p[0], p[1], p[2])).and_then(|o| o.extract(py)))
            .map_err(|_| Volta::Tudo)?;
        if sem_giro {
            if mem.uniforme.len() > MEMORIA_MAX {
                mem.uniforme.clear();
            }
            mem.uniforme.insert(k(p[0]), r);
        }
        Ok(r)
    }

    /// `_ruina(secao, θ, t)` com a memória.
    fn ruina(&self, mem: &mut Memoria, th: f64, t: f64) -> Result<(f64, f64, f64), Volta> {
        if let Some(r) = mem.ruina.get(&(k(th), k(t))) {
            return Ok(*r);
        }
        if !(0.0..=3.0).contains(&t) {
            return Err(Volta::Tudo);
        }
        let f = self.faixa(mem, th)?;
        let r = self.resultantes(mem, self.plano(&f, th, t))?;
        if mem.ruina.len() > MEMORIA_MAX {
            mem.ruina.clear();
        }
        mem.ruina.insert((k(th), k(t)), r);
        Ok(r)
    }

    /// `_t_para_normal(secao, θ, n, 13)` com a memória.
    fn t_para_normal(&self, mem: &mut Memoria, th: f64, n: f64) -> Result<Option<f64>, Volta> {
        if let Some(t) = mem.t.get(&(k(th), k(n))) {
            return Ok(*t);
        }
        let am = self.ts.len();
        let mut ns: Vec<Option<f64>> = vec![None; am];
        let n_em = |me: &mut Memoria, kk: usize, ns: &mut Vec<Option<f64>>| -> Result<f64, Volta> {
            if let Some(v) = ns[kk] {
                return Ok(v);
            }
            let v = self.ruina(me, th, self.ts[kk])?.0 - n;
            ns[kk] = Some(v);
            Ok(v)
        };
        let mut achado: Option<Option<f64>> = None;
        let mut busca: Option<Brent> = None;
        if n_em(mem, am - 1, &mut ns)?.abs() < 1e-9 {
            achado = Some(Some(3.0));
        } else {
            for kk in (1..am).rev() {
                let a = n_em(mem, kk - 1, &mut ns)?;
                let b = n_em(mem, kk, &mut ns)?;
                if a * b <= 0.0 {
                    if ns[kk - 1] == Some(0.0) {
                        achado = Some(Some(self.ts[kk - 1]));
                    } else {
                        busca = Some(Brent::novo(self.ts[kk - 1], self.ts[kk], a, b, 1e-12)?);
                    }
                    break;
                }
            }
        }
        let t = match (achado, busca) {
            (Some(t), _) => t,
            (None, Some(mut b)) => {
                while let Some(x) = b.proximo()? {
                    let v = self.ruina(mem, th, x)?.0 - n;
                    b.receber(v)?;
                }
                b.raiz
            }
            (None, None) => None,
        };
        mem.t.insert((k(th), k(n)), t);
        Ok(t)
    }

    #[allow(clippy::too_many_arguments)]
    fn direcao_por_newton(
        &self,
        mem: &mut Memoria,
        n: f64,
        beta: f64,
        centro: (f64, f64),
        d: &[f64],
        kk: usize,
    ) -> Result<Option<(f64, f64)>, Volta> {
        let (t0, t1) = match (self.t_para_normal(mem, self.ths[kk], n)?, self.t_para_normal(mem, self.ths[kk + 1], n)?) {
            (Some(a), Some(b)) => (a, b),
            _ => return Ok(None),
        };
        let (a, b) = (self.ths[kk], self.ths[kk + 1]);
        let frac = d[kk] / (d[kk] - d[kk + 1]);
        let (mut th, mut t) = (a + frac * (b - a), t0 + frac * (t1 - t0));
        let h = 1e-7;
        let avaliar = |me: &mut Memoria, th: f64, t: f64| -> Result<((f64, f64), [f64; 4]), Volta> {
            let ht = if t + h <= 3.0 { h } else { -h };
            let f0 = self.faixa(me, th)?;
            let f1 = self.faixa(me, th + h)?;
            let ps = [self.plano(&f0, th, t), self.plano(&f1, th + h, t), self.plano(&f0, th, t + ht)];
            let mut f = [(0.0f64, 0.0f64); 3];
            for (i, p) in ps.iter().enumerate() {
                let r = self.resultantes(me, *p)?;
                // _direcao(r.mx − cmx, r.my − cmy)
                f[i] = (r.0 - n, resto((r.1 - centro.0).atan2(r.2 - centro.1) - beta, DOIS_PI));
            }
            Ok((
                f[0],
                [
                    (f[1].0 - f[0].0) / h,
                    (f[2].0 - f[0].0) / ht,
                    (f[1].1 - f[0].1) / h,
                    (f[2].1 - f[0].1) / ht,
                ],
            ))
        };
        let (mut f, mut j) = avaliar(mem, th, t)?;
        let escala = if j[1].abs() != 0.0 { j[1].abs() } else { 1.0 };
        let merito = |f: (f64, f64)| {
            let a = f.0 / escala;
            a * a + f.1 * f.1
        };
        for _ in 0..20 {
            let det = j[0] * j[3] - j[1] * j[2];
            if det == 0.0 || !det.is_finite() {
                return Ok(None);
            }
            let d_th = -(j[3] * f.0 - j[1] * f.1) / det;
            let d_t = -(-j[2] * f.0 + j[0] * f.1) / det;
            if d_th.abs() <= 1e-12 && d_t.abs() <= 1e-12 {
                th += d_th;
                t += d_t;
                return Ok(if a <= th && th <= b && 0.0 <= t && t <= 3.0 { Some((th, t)) } else { None });
            }
            let mut lam = 1.0f64;
            let mut novo = None;
            for _ in 0..8 {
                let (th1, t1_) = (th + lam * d_th, t + lam * d_t);
                if a <= th1 && th1 <= b && 0.0 <= t1_ && t1_ <= 3.0 {
                    let (f1, j1) = avaliar(mem, th1, t1_)?;
                    if merito(f1) < merito(f) {
                        novo = Some((th1, t1_, f1, j1));
                        break;
                    }
                }
                lam *= 0.5;
            }
            match novo {
                Some((a1, b1, c1, d1)) => {
                    th = a1;
                    t = b1;
                    f = c1;
                    j = d1;
                }
                None => return Ok(None),
            }
        }
        Ok(None)
    }

    /// `_theta_para_direcao`: (θ, t) do ponto da curva na direção β vista do `centro`, com os ângulos `ang` da varredura;
    /// None = ForaDaCurva.
    fn theta_para_direcao(
        &self,
        mem: &mut Memoria,
        n: f64,
        beta: f64,
        centro: (f64, f64),
        ang: &[f64],
    ) -> Result<Option<(f64, f64)>, Volta> {
        let nm = self.ths.len() - 1;
        let mut giro = 0.0f64;
        for kk in 0..nm {
            giro += resto(ang[kk + 1] - ang[kk], DOIS_PI);
        }
        if (giro.abs() - DOIS_PI).abs() > 1e-6 {
            return Ok(None);
        }
        let d: Vec<f64> = ang.iter().map(|&a| resto(a - beta, DOIS_PI)).collect();
        for kk in 0..nm {
            if d[kk].abs() < 1e-12 {
                return match self.t_para_normal(mem, self.ths[kk], n)? {
                    Some(t) => Ok(Some((self.ths[kk], t))),
                    None => Err(Volta::Momento),
                };
            }
            if d[kk] * d[kk + 1] < 0.0 && (d[kk] - d[kk + 1]).abs() < std::f64::consts::PI {
                return match self.direcao_por_newton(mem, n, beta, centro, &d, kk)? {
                    Some(r) => Ok(Some(r)),
                    None => Err(Volta::Momento), // brentq do SciPy: fica com o Python
                };
            }
        }
        Ok(None)
    }

    /// Um aproveitamento (o corpo do laço de `aproveitamentos_em_ordem`), com a varredura (ângulos) já feita.
    fn um(&self, mem: &mut Memoria, n: f64, ang: &[f64], mx: f64, my: f64) -> Result<f64, Volta> {
        let m = crate::py_hypot(mx, my);
        let beta = if m > 0.0 { mx.atan2(my) } else { 0.0 };
        let (th, t) = match self.theta_para_direcao(mem, n, beta, (0.0, 0.0), ang)? {
            Some(r) => r,
            None => return Ok(f64::INFINITY),
        };
        if m == 0.0 {
            return Ok(0.0);
        }
        let r = self.ruina(mem, th, t)?;
        Ok(m / crate::py_hypot(r.1, r.2))
    }

    /// Ângulos da varredura (None = ForaDaCurva ou N fora dos limites: todos infinitos).
    fn varredura(&self, mem: &mut Memoria, n: f64) -> Result<Option<Vec<f64>>, Volta> {
        let n_min = self.ruina(mem, 0.0, 0.0)?.0;
        let n_max = self.ruina(mem, 0.0, 3.0)?.0;
        if !(n_min < n && n < n_max) {
            return Ok(None);
        }
        Ok(self.curva(mem, n)?.map(|ms| ms.iter().map(|m| (m.0 - 0.0).atan2(m.1 - 0.0)).collect()))
    }

    /// Os (Mx, My) de `_varredura(secao, n)`; None = ForaDaCurva.
    fn curva(&self, mem: &mut Memoria, n: f64) -> Result<Option<Vec<(f64, f64)>>, Volta> {
        let mut ms = Vec::with_capacity(self.ths.len());
        for i in 0..self.ths.len() {
            let th = self.ths[i];
            let t = match self.t_para_normal(mem, th, n)? {
                Some(t) => t,
                None => return Ok(None),
            };
            let r = self.ruina(mem, th, t)?;
            ms.push((r.1, r.2));
        }
        Ok(Some(ms))
    }

    /// `_razao_ao_contorno(secao, n, mx, my)` (PG.70: as faixas dos pilares-parede, 15.9.3).
    fn razao(&self, mem: &mut Memoria, n: f64, mx: f64, my: f64) -> Result<f64, Volta> {
        let guardado = match &mem.contorno {
            Some((chave, c)) if *chave == k(n) => Some(c.clone()),
            _ => None,
        };
        let contorno = match guardado {
            Some(c) => c,
            None => {
                let c = self.curva(mem, n)?.map(|ms| {
                    // v[1][:-1].mean(axis=0): a soma do numpy ao longo das linhas é na ordem delas
                    let q = ms.len() - 1;
                    let mut soma = ms[0];
                    for m in &ms[1..q] {
                        soma.0 += m.0;
                        soma.1 += m.1;
                    }
                    let centro = (soma.0 / q as f64, soma.1 / q as f64);
                    let ang = ms.iter().map(|m| (m.0 - centro.0).atan2(m.1 - centro.1)).collect();
                    Contorno { ang, centro }
                });
                mem.contorno = Some((k(n), c.clone()));
                c
            }
        };
        let c = match contorno {
            Some(c) => c,
            None => return Ok(f64::INFINITY),
        };
        let (dx, dy) = (mx - c.centro.0, my - c.centro.1);
        let dm = crate::py_hypot(dx, dy);
        if dm == 0.0 {
            return Ok(0.0);
        }
        let (th, t) = match self.theta_para_direcao(mem, n, dx.atan2(dy), c.centro, &c.ang)? {
            Some(r) => r,
            None => return Ok(f64::INFINITY),
        };
        let r = self.ruina(mem, th, t)?;
        Ok(dm / crate::py_hypot(r.1 - c.centro.0, r.2 - c.centro.1))
    }
}

#[pymethods]
impl EluNucleo {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        secao: Py<SecaoNucleo>,
        vertices: (Vec<f64>, Vec<f64>),
        barras: (Vec<f64>, Vec<f64>),
        eps: (f64, f64),
        ts: Vec<f64>,
        ths: Vec<f64>,
        uniforme_py: Py<PyAny>,
        faixa_py: Py<PyAny>,
    ) -> PyResult<Self> {
        if ts.len() < 2 || ths.len() < 2 {
            return Err(pyo3::exceptions::PyValueError::new_err("amostras"));
        }
        Ok(EluNucleo {
            secao,
            vx: vertices.0,
            vy: vertices.1,
            bx: barras.0,
            by: barras.1,
            ecu: eps.0,
            ec2: eps.1,
            ts,
            ths,
            uniforme_py,
            faixa_py,
            mem: Mutex::new(Memoria::default()),
        })
    }

    /// `aproveitamentos_em_ordem(secao, n, momentos)` até o primeiro acima de `parar` (inclusive). Devolve (código,
    /// valores): código 2 = valores na ordem (menos que os momentos só se parou); 1 = o momento seguinte aos
    /// valores precisa da conta em Python (depois, chamar de novo com o resto); 0 = refazer tudo no Python.
    /// M12: a conta inteira sem a trava do Python (`crate::soltar`); a referência em Python, quando chamada, pega a
    /// trava de novo só durante a chamada, sem segurar a memória da seção.
    fn aproveitamentos(&self, py: Python<'_>, n: f64, momentos: Vec<(f64, f64)>, parar: f64) -> (i32, Vec<f64>) {
        crate::soltar(py, crate::LONGO, || self.aproveitamentos_cru(n, &momentos, parar))
    }

    /// `_razao_ao_contorno(secao, n, mx, my)`; None = a conta fica com a referência em Python.
    fn razao_ao_contorno(&self, py: Python<'_>, n: f64, mx: f64, my: f64) -> Option<f64> {
        crate::soltar(py, crate::LONGO, || self.razao(&mut self.mem.lock().unwrap(), n, mx, my).ok())
    }
}

impl EluNucleo {
    fn aproveitamentos_cru(&self, n: f64, momentos: &[(f64, f64)], parar: f64) -> (i32, Vec<f64>) {
        let mut mem = self.mem.lock().unwrap();
        let ang = match self.varredura(&mut mem, n) {
            Err(_) => return (0, vec![]),
            Ok(None) => return (2, vec![f64::INFINITY; momentos.len()]),
            Ok(Some(a)) => a,
        };
        let mut out = Vec::with_capacity(momentos.len());
        for &(mx, my) in momentos {
            match self.um(&mut mem, n, &ang, mx, my) {
                Ok(u) => {
                    out.push(u);
                    if u > parar {
                        break;
                    }
                }
                Err(Volta::Momento) => return (1, out),
                Err(Volta::Tudo) => return (0, vec![]),
            }
        }
        (2, out)
    }
}

/// `math.remainder` portado (conferência).
#[pyfunction]
pub fn resto_py(x: f64, y: f64) -> f64 {
    resto(x, y)
}
