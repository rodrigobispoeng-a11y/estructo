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

/// O padrão da linha andando pela polilinha, como o `_LineTypeRenderer` compilado do ezdxf (`acc/linetypes.pyx`).
struct Tracos<'a> {
    padrao: &'a [f64],
    atual: usize,
    resta: f64,
    cheio: bool,
}

impl Tracos<'_> {
    fn virar(&mut self) {
        self.atual = (self.atual + 1) % self.padrao.len();
        self.resta = self.padrao[self.atual];
        self.cheio = !self.cheio;
    }

    /// Um pedaço que cabe no traço (ou vão) em curso.
    fn pedaco(&mut self, l: f64, saida: &mut Vec<f64>) {
        self.resta -= l;
        saida.push(if self.cheio { l } else { -l });
        if self.resta < 1e-12 {
            self.virar();
        }
    }

    /// Os pedaços do comprimento: traço positivo, vão negativo.
    fn andar(&mut self, mut l: f64, saida: &mut Vec<f64>) {
        while l > self.resta {
            l -= self.resta;
            self.pedaco(self.resta, saida);
        }
        if l > 0.0 {
            self.pedaco(l, saida);
        }
    }
}

fn traco(s: &mut String, a: P, b: P, k: f64) {
    s.push_str("\nn ");
    ponto(s, a, k, 'm');
    s.push(' ');
    ponto(s, b, k, 'l');
    s.push_str(" S");
}

type Matriz = (f64, f64, f64, f64, f64, f64);

/// Leva o ponto ao papel com x' = x·a + y·c + e, y' = x·b + y·d + f.
fn no_papel(p: P, m: &Matriz) -> P {
    (p.0 * m.0 + p.1 * m.2 + m.4, p.0 * m.1 + p.1 * m.3 + m.5)
}

fn cabe(v: &[P], k: f64) -> bool {
    v.iter().all(|p| (p.0 * k).is_finite() && (p.1 * k).is_finite())
}

/// Traço e vão alternados, nenhum negativo e com algum comprimento.
fn padrao_bom(t: &[f64]) -> bool {
    t.is_empty() || (t.len() % 2 == 0 && t.iter().all(|x| *x >= 0.0) && t.iter().sum::<f64>() > 1e-9)
}

/// Os traços dos pontos `v` no padrão, cada um «n x y m x y l S» depois de uma quebra de linha.
fn tracejar(s: &mut String, v: &[P], padrao: &[f64], k: f64) {
    let mut t = Tracos { padrao, atual: 0, resta: padrao[0], cheio: true };
    let mut pedacos = Vec::new();
    for w in v.windows(2) {
        let (mut p, q) = (w[0], w[1]);
        if perto(p.0, q.0) && perto(p.1, q.1) {
            traco(s, p, q, k);
            continue;
        }
        let (dx, dy) = (q.0 - p.0, q.1 - p.1);
        let inverso = 1.0 / (dx * dx + dy * dy).sqrt();
        let (ux, uy) = (dx * inverso, dy * inverso);
        pedacos.clear();
        t.andar((dx * dx + dy * dy).sqrt(), &mut pedacos);
        for &x in &pedacos {
            let q = (p.0 + ux * x.abs(), p.1 + uy * x.abs());
            if x > 0.0 {
                traco(s, p, q, k);
            }
            p = q;
        }
    }
}

/// A polilinha reta com os pontos já no papel: fechada, cheia (caminho e S) ou tracejada, depois de uma quebra de linha.
fn polilinha(s: &mut String, v: &mut Vec<P>, fechada: bool, padrao: &[f64], k: f64) {
    let igual = |p: f64, q: f64| (q - p).abs() <= (1e-10 * q).abs() || (q - p).abs() <= (1e-10 * p).abs();
    let (ini, fim) = (v[0], v[v.len() - 1]);
    if fechada && !(igual(ini.0, fim.0) && igual(ini.1, fim.1)) {
        v.push(ini);
    }
    if padrao.is_empty() {
        let mut caminho = String::new();
        sub(&mut caminho, v, &vec![LINHA; v.len() - 1], k, 0.01, &mut Vec::new());
        s.push('\n');
        s.push_str(&caminho);
        s.push_str("\nS");
    } else {
        tracejar(s, v, padrao, k);
    }
}

struct Polilinha {
    pontos: Vec<P>,
    fechada: bool,
    caneta: String,
    padrao: Vec<f64>,
}

/// Um bloco só de polilinhas retas (a cubeta da planta), para sair no papel em cada inserção com uma chamada: levar os
/// pontos ao papel, fechar, dividir no padrão da linha e escrever os operadores, igual texto a texto ao ezdxf e ao
/// `_FundoReportLab` (EM.30, 24/12/2026; teste tests/test_linhas_em_lote_em30.py).
#[pyclass(frozen)]
pub struct BlocoDePolilinhas {
    linhas: Vec<Polilinha>,
}

#[pymethods]
impl BlocoDePolilinhas {
    /// `linhas`: [([(x, y)...], fechada, operadores da caneta, padrão da linha ou vazio)].
    #[new]
    fn nova(linhas: Vec<(Vec<P>, bool, String, Vec<f64>)>) -> PyResult<Self> {
        if linhas.iter().any(|l| l.0.len() < 2 || !padrao_bom(&l.3)) {
            return Err(PyValueError::new_err("polilinha sem pontos ou padrão de linha sem traço e vão"));
        }
        Ok(BlocoDePolilinhas {
            linhas: linhas
                .into_iter()
                .map(|(pontos, fechada, caneta, padrao)| Polilinha { pontos, fechada, caneta, padrao })
                .collect(),
        })
    }

    /// Os operadores do bloco inserido com a matriz `m` (`no_papel`), vezes `k`; None: a referência decide.
    fn no_papel(&self, m: Matriz, k: f64) -> Option<String> {
        let mut s = String::new();
        for l in &self.linhas {
            let mut v: Vec<P> = l.pontos.iter().map(|p| no_papel(*p, &m)).collect();
            if !cabe(&v, k) {
                return None;
            }
            if !s.is_empty() {
                s.push('\n');
            }
            s.push_str(&l.caneta);
            polilinha(&mut s, &mut v, l.fechada, &l.padrao, k);
        }
        Some(s)
    }
}

/// Os operadores da reta `a` → `b` no papel, como o `draw_line` do ezdxf no `_FundoReportLab`; None: a referência decide.
#[pyfunction]
pub fn reta_pdf(caneta: &str, a: P, b: P, padrao: Vec<f64>, m: Matriz, k: f64) -> Option<String> {
    let v = [no_papel(a, &m), no_papel(b, &m)];
    if !cabe(&v, k) || !padrao_bom(&padrao) {
        return None;
    }
    let mut s = String::from(caneta);
    if padrao.is_empty() {
        traco(&mut s, v[0], v[1], k);
    } else {
        tracejar(&mut s, &v, &padrao, k);
    }
    Some(s)
}

/// Os operadores da polilinha reta no papel (`BlocoDePolilinhas` de uma só); None: a referência decide.
#[pyfunction]
pub fn polilinha_pdf(caneta: &str, pontos: Vec<P>, fechada: bool, padrao: Vec<f64>, m: Matriz, k: f64) -> Option<String> {
    let mut v: Vec<P> = pontos.iter().map(|p| no_papel(*p, &m)).collect();
    if v.len() < 2 || !cabe(&v, k) || !padrao_bom(&padrao) {
        return None;
    }
    let mut s = String::from(caneta);
    polilinha(&mut s, &mut v, fechada, &padrao, k);
    Some(s)
}
