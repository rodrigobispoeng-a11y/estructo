//! EM.24 (22/12/2026, emissão): os operadores do caminho no PDF («n x y m x y l … h») de uma lista de caminhos do
//! ezdxf (`NumpyPath2d`), igual texto a texto ao `_FundoReportLab._caminho` de `estructo/desenho/saida_folha.py` (a
//! referência, que continua no lugar e é a reserva sem esta biblioteca). Era ~12 % do processador da emissão.
//!
//! Mesmas operações, na mesma ordem: os subcaminhos (`sub_paths`), o achatamento das curvas (`flattening(0.01)`, 4
//! trechos e meio a meio até a flecha caber, como `Bezier3P`/`Bezier4P` do ezdxf), o fechamento (`is_closed`: tolerâncias
//! 1e-9 relativa e 1e-12 absoluta) e o texto dos números do reportlab (`fp_str` do `rl_accel`). Sem fma. Igual pelo
//! teste tests/test_caminho_pdf_em24.py.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use std::fmt::Write;

type P = (f64, f64);
const LINHA: u8 = 1;
const CURVA3: u8 = 2;
const CURVA4: u8 = 3;
const MOVER: u8 = 4;
const SEGMENTOS: f64 = 4.0;
const NIVEL_MAXIMO: u32 = 1000;

fn perto(a: f64, b: f64) -> bool {
    let d = (b - a).abs();
    d <= (1e-9 * b).abs() || d <= (1e-9 * a).abs() || d <= 1e-12
}

/// `fp_str` do `rl_accel` para um número (até 6 casas, menos a parte inteira; sem zeros no fim; «.5» sem o zero).
fn numero(s: &mut String, d: f64) {
    let a = d.abs();
    if a <= 1.0e-7 {
        s.push('0');
        return;
    }
    let casas = if a > 1.0 { (6 - a.log10() as i64).clamp(0, 6) as usize } else { 6 };
    let ini = s.len();
    let _ = write!(s, "{d:.casas$}");
    if casas > 0 {
        let fim = s.trim_end_matches('0').len();
        s.truncate(fim);
        if s.ends_with('.') {
            s.truncate(fim - 1);
        } else if s[ini..].starts_with("0.") {
            s.remove(ini);
        }
    }
}

fn ponto(s: &mut String, p: P, k: f64, op: char) {
    numero(s, p.0 * k);
    s.push(' ');
    numero(s, p.1 * k);
    s.push(' ');
    s.push(op);
}

/// A curva com o primeiro ponto de controle na origem, como `FastQuadCurve` e `FastCubicCurve`.
struct Curva {
    o: P,
    c: [P; 3],
    cubica: bool,
}

impl Curva {
    fn nova(p: &[P]) -> Self {
        let o = p[0];
        let mut c = [(0.0, 0.0); 3];
        for (i, q) in p[1..].iter().enumerate() {
            c[i] = (q.0 - o.0, q.1 - o.1);
        }
        Curva { o, c, cubica: p.len() == 4 }
    }

    fn em(&self, t: f64) -> P {
        let (pesos, n) = if self.cubica {
            let t2 = t * t;
            let u = 1.0 - t;
            ([3.0 * u * u * t, 3.0 * u * t2, t2 * t], 3)
        } else {
            ([2.0 * t * (1.0 - t), t * t, 0.0], 2)
        };
        let (mut x, mut y) = (0.0, 0.0);
        for i in 0..n {
            x += self.c[i].0 * pesos[i];
            y += self.c[i].1 * pesos[i];
        }
        (x + self.o.0, y + self.o.1)
    }

    fn dividir(&self, a: P, b: P, ta: f64, tb: f64, dist: f64, nivel: u32, saida: &mut Vec<P>) -> bool {
        if nivel > NIVEL_MAXIMO {
            return false;
        }
        let tm = (ta + tb) * 0.5;
        let m = self.em(tm);
        let (dx, dy) = (m.0 - (a.0 + (b.0 - a.0) * 0.5), m.1 - (a.1 + (b.1 - a.1) * 0.5));
        if (dx * dx + dy * dy).sqrt() < dist {
            saida.push(b);
            return true;
        }
        self.dividir(a, m, ta, tm, dist, nivel + 1, saida) && self.dividir(m, b, tm, tb, dist, nivel + 1, saida)
    }

    fn achatar(&self, ini: P, fim: P, dist: f64, saida: &mut Vec<P>) -> bool {
        let dt = 1.0 / SEGMENTOS;
        let (mut t0, mut a) = (0.0, ini);
        while t0 < 1.0 {
            let mut t1 = t0 + dt;
            let b = if perto(t1, 1.0) {
                t1 = 1.0;
                fim
            } else {
                self.em(t1)
            };
            if !self.dividir(a, b, t0, t1, dist, 0, saida) {
                return false;
            }
            t0 = t1;
            a = b;
        }
        true
    }
}

/// Um subcaminho (sem MOVER) nos operadores; false para a referência resolver (curva que não achata).
fn sub(s: &mut String, v: &[P], cmds: &[u8], k: f64, dist: f64, pts: &mut Vec<P>) -> bool {
    if cmds.is_empty() {
        return true;
    }
    pts.clear();
    pts.push(v[0]);
    let mut i = 1;
    for &c in cmds {
        let n = c as usize; // 1, 2 ou 3 vértices por comando
        let fim = v[i + n - 1];
        if n == 1 {
            pts.push(fim);
        } else if !Curva::nova(&v[i - 1..i + n]).achatar(v[i - 1], fim, dist, pts) {
            return false;
        }
        i += n;
    }
    if s.is_empty() {
        s.push('n');
    }
    s.push(' ');
    ponto(s, pts[0], k, 'm');
    for &p in &pts[1..] {
        s.push(' ');
        ponto(s, p, k, 'l');
    }
    let (a, b) = (v[0], v[v.len() - 1]);
    if v.len() > 1 && perto(a.0, b.0) && perto(a.1, b.1) {
        s.push_str(" h");
    }
    true
}

/// O texto dos `caminhos` [(vértices f64 em bytes, comandos i8 em bytes)] vezes `k`; None quando a referência deve
/// decidir (número não finito, curva que não achata).
#[pyfunction]
pub fn caminho_pdf(caminhos: Vec<(Bound<'_, PyBytes>, Bound<'_, PyBytes>)>, k: f64, dist: f64) -> PyResult<Option<String>> {
    let mut s = String::new();
    let mut pts: Vec<P> = Vec::new();
    for (bv, bc) in &caminhos {
        let v: Vec<P> = bv
            .as_bytes()
            .chunks_exact(16)
            .map(|c| (f64::from_ne_bytes(c[..8].try_into().unwrap()), f64::from_ne_bytes(c[8..].try_into().unwrap())))
            .collect();
        let cmds = bc.as_bytes();
        let mut esperados = 1;
        for &c in cmds {
            esperados += match c {
                LINHA | MOVER => 1,
                CURVA3 => 2,
                CURVA4 => 3,
                _ => return Err(PyValueError::new_err("comando de caminho desconhecido")),
            };
        }
        if cmds.is_empty() {
            continue;
        }
        if v.len() != esperados || v.iter().any(|p| !(p.0 * k).is_finite() || !(p.1 * k).is_finite()) {
            return Ok(None);
        }
        let (mut v0, mut v1, mut c0) = (0, 0, 0);
        for (j, &c) in cmds.iter().enumerate() {
            if c == MOVER {
                if !sub(&mut s, &v[v0..=v1], &cmds[c0..j], k, dist, &mut pts) {
                    return Ok(None);
                }
                v1 += 1;
                v0 = v1;
                c0 = j + 1;
            } else {
                v1 += c as usize;
            }
        }
        if c0 < cmds.len() && !sub(&mut s, &v[v0..=v1], &cmds[c0..], k, dist, &mut pts) {
            return Ok(None);
        }
    }
    Ok(Some(s))
}
