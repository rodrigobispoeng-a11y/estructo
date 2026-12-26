//! Primitivas geométricas compiladas do Estructo (ADR-0017).
//!
//! Cada função repete, operação por operação e na mesma ordem, a versão de referência em Python (citada em cada uma):
//! o resultado é igual bit a bit. Regras para manter isso:
//! - nenhuma contração em FMA: o Rust só funde multiplicação e soma onde o código pede `mul_add`, e aqui isso só
//!   aparece onde a referência também funde (`math.fma` em `recorte_malha._fora`, `dl_mul` do `math.hypot`);
//! - `max`/`min` do Python (`max(a, b)` fica com `a` salvo se `b > a`) escritos com a mesma comparação;
//! - `math.hypot` do CPython 3.13 portado (`vector_norm`), não o `hypot` da biblioteca C.
//! A referência em Python continua no lugar e é a reserva quando esta biblioteca falta (`estructo/geometria/nucleo.py`).

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyValueError;
use pyo3::intern;
use pyo3::prelude::*;
use pyo3::marker::Ungil;
use pyo3::types::{PyFloat, PyInt, PyString};
use std::sync::atomic::{AtomicU64, Ordering};

mod barra;
mod clipper;
mod encontros;
mod caminho_pdf;
mod cargas;
mod chamadas;
mod copias;
mod cores;
mod deslocamentos;
mod flexao;
mod grelha;
mod hachuras;
mod lajes;
mod mindlin;
mod paralelo;
mod rotulos;
mod elu;
mod sapata;
mod secao;
mod soma;
mod steinbrenner;
mod textos;

// ------------------------------------------------------------------------------- M12: soltar a trava do Python (GIL)

/// Identificador da linha principal do Python (`threading.main_thread().ident`), lido na carga do módulo.
static LINHA_PRINCIPAL: AtomicU64 = AtomicU64::new(0);

/// Trabalho (passos elementares do laço, ~1–2 ns cada) a partir do qual uma linha de fundo solta a trava: abaixo disso
/// soltar e pegar de volta custa mais que a conta e só faz as linhas de fundo se revezarem à toa.
pub(crate) const SOLTAR_NO_FUNDO: usize = 20_000;
/// O mesmo na linha principal (a da tela). Quem solta a trava pode esperar até o intervalo de troca do Python (5 ms)
/// para pegá-la de volta se uma linha de fundo a tomou: na linha da tela, só vale em conta bem mais longa que isso.
pub(crate) const SOLTAR_NA_TELA: usize = 5_000_000;
/// Trabalho de uma conta que sempre vale soltar (Newton da barra do método geral, verificação ELU inteira).
pub(crate) const LONGO: usize = usize::MAX;

/// M12 (13/12/2026): roda `f` sem a trava do Python (GIL) quando o `trabalho` estimado passa do limite da linha em que
/// está (`SOLTAR_NO_FUNDO` numa linha de fundo, `SOLTAR_NA_TELA` na principal). Enquanto o núcleo conta, as outras
/// linhas do Python andam de verdade em paralelo (a tela não espera a conta do 3D em segundo plano). `f` não toca em
/// objeto do Python; se precisar chamar a referência em Python, pega a trava de novo com `Python::attach`. Travas do
/// próprio núcleo (memórias em `Mutex`) só são tomadas dentro de `f`, sem a trava do Python, e nunca seguradas numa
/// chamada ao Python: assim nenhuma linha espera a trava do Python segurando a do núcleo.
pub(crate) fn soltar<T, F>(py: Python<'_>, trabalho: usize, f: F) -> T
where
    F: Ungil + FnOnce() -> T,
    T: Ungil,
{
    let principal = LINHA_PRINCIPAL.load(Ordering::Relaxed);
    // SAFETY: função do CPython sem pré-condição (identificador da linha atual).
    let atual = unsafe { pyo3::ffi::PyThread_get_thread_ident() } as u64;
    let limite = if principal != 0 && atual == principal { SOLTAR_NA_TELA } else { SOLTAR_NO_FUNDO };
    if trabalho >= limite {
        py.detach(f)
    } else {
        f()
    }
}

// ------------------------------------------------------------------------------------------------ math.hypot (CPython)

/// 2**k exato para k em [-1074, 1023].
fn exp2i(k: i32) -> f64 {
    if k >= -1022 {
        f64::from_bits(((k + 1023) as u64) << 52)
    } else {
        f64::from_bits(1u64 << (k + 1074))
    }
}

/// Expoente de `frexp` (x = m·2**e, 0,5 ≤ |m| < 1) para x finito e não nulo.
fn frexp_e(x: f64) -> i32 {
    let bits = x.to_bits();
    let e = ((bits >> 52) & 0x7ff) as i32;
    if e == 0 {
        // subnormal: escala exata por 2**54
        frexp_e(x * exp2i(54)) - 54
    } else {
        e - 1022
    }
}

#[inline]
fn dl_mul(x: f64, y: f64) -> (f64, f64) {
    let z = x * y;
    (z, x.mul_add(y, -z))
}

#[inline]
fn dl_fast_sum(a: f64, b: f64) -> (f64, f64) {
    let x = a + b;
    (x, (a - x) + b)
}

/// `vector_norm` de Modules/mathmodule.c (CPython 3.13) para n = 2.
fn vector_norm2(mut v: [f64; 2], max: f64, found_nan: bool) -> f64 {
    if max.is_infinite() {
        return max;
    }
    if found_nan {
        return f64::NAN;
    }
    if max == 0.0 {
        return max;
    }
    let max_e = frexp_e(max);
    if max_e < -1023 {
        for x in v.iter_mut() {
            *x /= f64::MIN_POSITIVE;
        }
        return f64::MIN_POSITIVE * vector_norm2(v, max / f64::MIN_POSITIVE, found_nan);
    }
    let scale = exp2i(-max_e);
    let mut csum = 1.0f64;
    let mut frac1 = 0.0f64;
    let mut frac2 = 0.0f64;
    for &x0 in v.iter() {
        let x = x0 * scale;
        let pr = dl_mul(x, x);
        let sm = dl_fast_sum(csum, pr.0);
        csum = sm.0;
        frac1 += pr.1;
        frac2 += sm.1;
    }
    let mut h = (csum - 1.0 + (frac1 + frac2)).sqrt();
    let pr = dl_mul(-h, h);
    let sm = dl_fast_sum(csum, pr.0);
    csum = sm.0;
    frac1 += pr.1;
    frac2 += sm.1;
    let x = csum - 1.0 + (frac1 + frac2);
    h += x / (2.0 * h);
    h / scale
}

/// `math.hypot(a, b)` do CPython 3.13.
pub fn py_hypot(a: f64, b: f64) -> f64 {
    let v = [a.abs(), b.abs()];
    let mut max = 0.0f64;
    let mut found_nan = false;
    for &x in v.iter() {
        found_nan |= x.is_nan();
        if x > max {
            max = x;
        }
    }
    vector_norm2(v, max, found_nan)
}

// ------------------------------------------------------------------------------------- poligonos.ponto_no_poligono

const TOL: f64 = 1e-6; // estructo.geometria.poligonos.TOL
const DENTRO: u8 = 0;
const BORDA: u8 = 1;
const FORA: u8 = 2;

/// `poligonos.distancia_ponto_segmento`
fn distancia_ponto_segmento(px: f64, py: f64, ax: f64, ay: f64, bx: f64, by: f64) -> f64 {
    let dx = bx - ax;
    let dy = by - ay;
    let comp2 = dx * dx + dy * dy;
    if comp2 == 0.0 {
        return py_hypot(px - ax, py - ay);
    }
    let mut t = ((px - ax) * dx + (py - ay) * dy) / comp2;
    if t < 0.0 {
        t = 0.0;
    } else if t > 1.0 {
        t = 1.0;
    }
    py_hypot(px - (ax + t * dx), py - (ay + t * dy))
}

/// `poligonos.ponto_no_poligono` (PG.23 e I4 inclusos): DENTRO, BORDA ou FORA.
pub fn ponto_no_poligono_cru(x: f64, y: f64, pol: &[(f64, f64)]) -> u8 {
    if pol.is_empty() {
        return FORA;
    }
    let mut xmin = pol[0].0;
    let mut xmax = xmin;
    let mut ymin = pol[0].1;
    let mut ymax = ymin;
    for &(qx, qy) in pol {
        if qx < xmin {
            xmin = qx;
        } else if qx > xmax {
            xmax = qx;
        }
        if qy < ymin {
            ymin = qy;
        } else if qy > ymax {
            ymax = qy;
        }
    }
    let folga = 2.0 * TOL;
    if x < xmin - folga || x > xmax + folga || y < ymin - folga || y > ymax + folga {
        return FORA;
    }
    let n = pol.len();
    for i in 0..n {
        let (ax, ay) = pol[i];
        let (bx, by) = pol[(i + 1) % n];
        if (x < ax - folga && x < bx - folga) || (x > ax + folga && x > bx + folga) {
            continue;
        }
        if (y < ay - folga && y < by - folga) || (y > ay + folga && y > by + folga) {
            continue;
        }
        if distancia_ponto_segmento(x, y, ax, ay, bx, by) <= TOL {
            return BORDA;
        }
    }
    let mut dentro = false;
    for i in 0..n {
        let (x1, y1) = pol[i];
        let (x2, y2) = pol[(i + 1) % n];
        if (y1 > y) != (y2 > y) {
            let x_corte = x1 + (y - y1) * (x2 - x1) / (y2 - y1);
            if x_corte > x {
                dentro = !dentro;
            }
        }
    }
    if dentro {
        DENTRO
    } else {
        FORA
    }
}

fn nome<'py>(py: Python<'py>, r: u8) -> Bound<'py, PyString> {
    match r {
        DENTRO => intern!(py, "dentro").clone(),
        BORDA => intern!(py, "borda").clone(),
        _ => intern!(py, "fora").clone(),
    }
}

/// Pontos 2D de qualquer sequência de pares (tupla, lista, array): p[0], p[1] como float.
fn pontos2(obj: &Bound<'_, PyAny>) -> PyResult<Vec<(f64, f64)>> {
    let mut v = Vec::new();
    for item in obj.try_iter()? {
        let item = item?;
        let x: f64 = item.get_item(0)?.extract()?;
        let y: f64 = item.get_item(1)?.extract()?;
        v.push((x, y));
    }
    Ok(v)
}

/// Pares (x, y) exatamente de 2 elementos, como o desempacotamento `(x, y), (u, v)` da referência.
fn pares2(obj: &Bound<'_, PyAny>) -> PyResult<Vec<(f64, f64)>> {
    let mut v = Vec::new();
    for item in obj.try_iter()? {
        let item = item?;
        if item.len()? != 2 {
            return Err(PyValueError::new_err("cada vértice deve ter 2 coordenadas"));
        }
        let x: f64 = item.get_item(0)?.extract()?;
        let y: f64 = item.get_item(1)?.extract()?;
        v.push((x, y));
    }
    Ok(v)
}

#[pyfunction]
fn ponto_no_poligono<'py>(py: Python<'py>, p: &Bound<'py, PyAny>, poligono: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyString>> {
    let x: f64 = p.get_item(0)?.extract()?;
    let y: f64 = p.get_item(1)?.extract()?;
    let pol = pontos2(poligono)?;
    Ok(nome(py, ponto_no_poligono_cru(x, y, &pol)))
}

/// O laço inteiro: a resposta de `ponto_no_poligono` para cada ponto, com o polígono lido uma vez.
#[pyfunction]
fn ponto_no_poligono_lote<'py>(py: Python<'py>, pontos: &Bound<'py, PyAny>, poligono: &Bound<'py, PyAny>) -> PyResult<Vec<Bound<'py, PyString>>> {
    let pol = pontos2(poligono)?;
    let pts = pontos2(pontos)?;
    let r: Vec<u8> = soltar(py, pts.len() * pol.len(), || pts.iter().map(|&(x, y)| ponto_no_poligono_cru(x, y, &pol)).collect());
    Ok(r.into_iter().map(|c| nome(py, c)).collect())
}

/// Contorno com furos lido uma vez. `dentro(x, y)` = `encontros._dentro`: DENTRO do contorno e FORA de todos os furos.
#[pyclass(frozen, module = "estructo_nucleo")]
struct Regiao {
    contorno: Vec<(f64, f64)>,
    furos: Vec<Vec<(f64, f64)>>,
}

impl Regiao {
    /// Vértices de todos os anéis (o trabalho de um ponto).
    fn tamanho(&self) -> usize {
        self.contorno.len() + self.furos.iter().map(|f| f.len()).sum::<usize>()
    }

    fn dentro_cru(&self, x: f64, y: f64) -> bool {
        if ponto_no_poligono_cru(x, y, &self.contorno) != DENTRO {
            return false;
        }
        self.furos.iter().all(|f| ponto_no_poligono_cru(x, y, f) == FORA)
    }
}

#[pymethods]
impl Regiao {
    #[new]
    #[pyo3(signature = (contorno, furos=None))]
    fn new(contorno: &Bound<'_, PyAny>, furos: Option<&Bound<'_, PyAny>>) -> PyResult<Self> {
        let mut fs = Vec::new();
        if let Some(furos) = furos {
            for f in furos.try_iter()? {
                fs.push(pontos2(&f?)?);
            }
        }
        Ok(Regiao { contorno: pontos2(contorno)?, furos: fs })
    }

    fn dentro(&self, x: f64, y: f64) -> bool {
        self.dentro_cru(x, y)
    }

    fn dentro_lote(&self, py: Python<'_>, pontos: &Bound<'_, PyAny>) -> PyResult<Vec<bool>> {
        let pts = pontos2(pontos)?;
        Ok(soltar(py, pts.len() * self.tamanho(), || pts.iter().map(|&(x, y)| self.dentro_cru(x, y)).collect()))
    }
}

// --------------------------------------------------------------------- sapatacalc: clip_positive, _clip_convex, moments

/// `geometry.clip_positive`: recorte pelo semiplano a + b·x + c·y ≥ 0 (Sutherland–Hodgman).
fn clip_positive_cru(pts: &[(f64, f64)], a: f64, b: f64, c: f64) -> Vec<(f64, f64)> {
    let n = pts.len();
    let mut out = Vec::with_capacity(n + 2);
    for i in 0..n {
        let p = pts[i];
        let q = pts[(i + 1) % n];
        let fp = a + b * p.0 + c * p.1;
        let fq = a + b * q.0 + c * q.1;
        if fp >= 0.0 {
            out.push(p);
        }
        if (fp >= 0.0) != (fq >= 0.0) {
            let t = fp / (fp - fq);
            out.push((p.0 + t * (q.0 - p.0), p.1 + t * (q.1 - p.1)));
        }
    }
    out
}

/// `design._clip_convex`: recorte pelo semiplano à esquerda de cada lado do convexo (anti-horário).
fn clip_convex_cru(poly: &[(f64, f64)], convex: &[(f64, f64)]) -> Vec<(f64, f64)> {
    let mut poly = poly.to_vec();
    let m = convex.len();
    for i in 0..m {
        let (px, py) = convex[i];
        let (qx, qy) = convex[(i + 1) % m];
        if poly.len() < 3 {
            return Vec::new();
        }
        let b = -(qy - py);
        let c = qx - px;
        poly = clip_positive_cru(&poly, -(b * px + c * py), b, c);
    }
    poly
}

/// `geometry.moments`: A, ∫x, ∫y, ∫x², ∫xy, ∫y².
fn moments_cru(pts: &[(f64, f64)]) -> [f64; 6] {
    let mut s = [0.0f64; 6];
    let n = pts.len();
    for i in 0..n {
        let (x, y) = pts[i];
        let (u, v) = pts[(i + 1) % n];
        let k = x * v - u * y;
        s[0] = s[0] + k / 2.0;
        s[1] = s[1] + (x + u) * k / 6.0;
        s[2] = s[2] + (y + v) * k / 6.0;
        s[3] = s[3] + (x * x + x * u + u * u) * k / 12.0;
        s[4] = s[4] + (2.0 * x * y + x * v + u * y + 2.0 * u * v) * k / 24.0;
        s[5] = s[5] + (y * y + y * v + v * v) * k / 12.0;
    }
    if s[0] < 0.0 {
        for a in s.iter_mut() {
            *a = -*a;
        }
    }
    s
}

#[pyfunction]
fn clip_positive(points: &Bound<'_, PyAny>, coefficients: (f64, f64, f64)) -> PyResult<Vec<(f64, f64)>> {
    let (a, b, c) = coefficients;
    Ok(clip_positive_cru(&pares2(points)?, a, b, c))
}

#[pyfunction]
fn clip_convex(poly: &Bound<'_, PyAny>, convex: &Bound<'_, PyAny>) -> PyResult<Vec<(f64, f64)>> {
    Ok(clip_convex_cru(&pares2(poly)?, &pares2(convex)?))
}

#[pyfunction]
fn moments(points: &Bound<'_, PyAny>) -> PyResult<(f64, f64, f64, f64, f64, f64)> {
    let s = moments_cru(&pares2(points)?);
    Ok((s[0], s[1], s[2], s[3], s[4], s[5]))
}

// Tipo do resultado, como na referência: no Python, uma coordenada `numpy.float64` (ou outro float que não seja o
// `float` do Python) contamina toda conta em que entra, e `moments` devolve `numpy.float64` se algum termo somado o
// for. Os valores são os mesmos bits; o tipo muda o `repr` e a impressão digital do processamento. Aqui cada valor
// leva a marca «numpy» (`bool`) e as contas propagam a marca como o Python propaga o tipo.

#[derive(Clone, Copy)]
struct Pt {
    x: f64,
    y: f64,
    fx: bool,
    fy: bool,
}

fn eh_numpy(o: &Bound<'_, PyAny>) -> bool {
    !(o.is_exact_instance_of::<PyFloat>() || o.is_instance_of::<PyInt>())
}

fn pares2_marcados(obj: &Bound<'_, PyAny>) -> PyResult<Vec<Pt>> {
    let mut v = Vec::new();
    for item in obj.try_iter()? {
        let item = item?;
        if item.len()? != 2 {
            return Err(PyValueError::new_err("cada vértice deve ter 2 coordenadas"));
        }
        let ox = item.get_item(0)?;
        let oy = item.get_item(1)?;
        v.push(Pt { x: ox.extract()?, y: oy.extract()?, fx: eh_numpy(&ox), fy: eh_numpy(&oy) });
    }
    Ok(v)
}

/// `clip_positive` com as marcas de tipo (coeficientes a, b, c com as suas).
fn clip_positive_marcado(pts: &[Pt], a: (f64, bool), b: (f64, bool), c: (f64, bool)) -> Vec<Pt> {
    let n = pts.len();
    let mut out = Vec::with_capacity(n + 2);
    for i in 0..n {
        let p = pts[i];
        let q = pts[(i + 1) % n];
        let fp = a.0 + b.0 * p.x + c.0 * p.y;
        let fq = a.0 + b.0 * q.x + c.0 * q.y;
        let coef = a.1 | b.1 | c.1;
        if fp >= 0.0 {
            out.push(p);
        }
        if (fp >= 0.0) != (fq >= 0.0) {
            let t = fp / (fp - fq);
            let ft = coef | p.fx | p.fy | q.fx | q.fy;
            out.push(Pt {
                x: p.x + t * (q.x - p.x),
                y: p.y + t * (q.y - p.y),
                fx: p.fx | ft | q.fx,
                fy: p.fy | ft | q.fy,
            });
        }
    }
    out
}

/// O laço inteiro de `CampoRigido.poligono`: `design._momentos(design._clip_convex(poly, convex))`. Devolve os seis
/// momentos e se a referência os daria como `numpy.float64`.
#[pyfunction]
fn momentos_recorte_convexo(poly: &Bound<'_, PyAny>, convex: &Bound<'_, PyAny>) -> PyResult<((f64, f64, f64, f64, f64, f64), bool)> {
    let mut poly = pares2_marcados(poly)?;
    let convex = pares2_marcados(convex)?;
    let zero = ((0.0, 0.0, 0.0, 0.0, 0.0, 0.0), false);
    let m = convex.len();
    for i in 0..m {
        let p = convex[i];
        let q = convex[(i + 1) % m];
        if poly.len() < 3 {
            return Ok(zero);
        }
        let b = (-(q.y - p.y), q.fy | p.fy);
        let c = (q.x - p.x, q.fx | p.fx);
        let a = (-(b.0 * p.x + c.0 * p.y), b.1 | c.1 | p.fx | p.fy);
        poly = clip_positive_marcado(&poly, a, b, c);
    }
    if poly.len() < 3 {
        return Ok(zero);
    }
    let cru: Vec<(f64, f64)> = poly.iter().map(|p| (p.x, p.y)).collect();
    let marca = poly.iter().any(|p| p.fx | p.fy);
    let s = moments_cru(&cru);
    Ok(((s[0], s[1], s[2], s[3], s[4], s[5]), marca))
}

// --------------------------------------------------------------------------------------------- recorte_malha._fora

const TOL_MALHA: f64 = 1e-6; // estructo.geometria.recorte_malha.TOL

/// Linhas (x, y, z, d) de uma peça: array numpy (k, 4) de float64 contíguo, ou qualquer sequência de quádruplas.
fn planos_da_peca(py: Python<'_>, peca: &Bound<'_, PyAny>) -> PyResult<Vec<[f64; 4]>> {
    if let Ok(buf) = PyBuffer::<f64>::get(peca) {
        let forma = buf.shape();
        if buf.dimensions() == 2 && forma[1] == 4 && buf.is_c_contiguous() {
            let v = buf.to_vec(py)?;
            return Ok(v.chunks_exact(4).map(|c| [c[0], c[1], c[2], c[3]]).collect());
        }
    }
    let mut v = Vec::new();
    for linha in peca.try_iter()? {
        let linha = linha?;
        if linha.len()? != 4 {
            return Err(PyValueError::new_err("cada plano deve ter 4 valores (x, y, z, d)"));
        }
        v.push([
            linha.get_item(0)?.extract()?,
            linha.get_item(1)?.extract()?,
            linha.get_item(2)?.extract()?,
            linha.get_item(3)?.extract()?,
        ]);
    }
    Ok(v)
}

/// `p · n + d` como a referência: fma(p2, n2, fma(p1, n1, p0·n0)) + d.
#[inline]
fn lado(p: &[f64; 3], x: f64, y: f64, z: f64, d: f64) -> f64 {
    p[2].mul_add(z, p[1].mul_add(y, p[0] * x)) + d
}

fn fora_cru(a: &[f64; 3], b: &[f64; 3], pecas: &[Vec<[f64; 4]>]) -> Vec<(f64, f64)> {
    let mut dentro: Vec<(f64, f64)> = Vec::new();
    for planos in pecas {
        let mut s0 = 0.0f64;
        let mut s1 = 1.0f64;
        for &[x, y, z, d] in planos {
            let da = lado(a, x, y, z, d);
            let db = lado(b, x, y, z, d);
            if da > TOL_MALHA && db > TOL_MALHA {
                s0 = 1.0;
                s1 = 0.0;
                break;
            }
            if da <= TOL_MALHA && db <= TOL_MALHA {
                continue;
            }
            let s = (da - TOL_MALHA) / (da - db);
            if da > TOL_MALHA {
                if s > s0 {
                    s0 = s;
                }
            } else if s < s1 {
                s1 = s;
            }
        }
        if s1 - s0 > 1e-9 {
            dentro.push((s0, s1));
        }
    }
    // list.sort() das tuplas (s0, s1): estável, lexicográfica
    dentro.sort_by(|p, q| {
        p.0.partial_cmp(&q.0)
            .unwrap_or(std::cmp::Ordering::Equal)
            .then(p.1.partial_cmp(&q.1).unwrap_or(std::cmp::Ordering::Equal))
    });
    let mut saida = Vec::new();
    let mut atual = 0.0f64;
    for (s0, s1) in dentro {
        if s0 > atual + 1e-9 {
            saida.push((atual, s0));
        }
        if s1 > atual {
            atual = s1;
        }
    }
    if atual < 1.0 - 1e-9 {
        saida.push((atual, 1.0));
    }
    saida
}

fn ponto3(p: &Bound<'_, PyAny>) -> PyResult<[f64; 3]> {
    Ok([p.get_item(0)?.extract()?, p.get_item(1)?.extract()?, p.get_item(2)?.extract()?])
}

/// `recorte_malha._fora` depois da triagem das peças: trechos [s0, s1] do segmento a → b fora de todas as `pecas`.
#[pyfunction]
fn fora(py: Python<'_>, a: &Bound<'_, PyAny>, b: &Bound<'_, PyAny>, pecas: &Bound<'_, PyAny>) -> PyResult<Vec<(f64, f64)>> {
    let mut ps = Vec::new();
    for peca in pecas.try_iter()? {
        ps.push(planos_da_peca(py, &peca?)?);
    }
    let (a, b) = (ponto3(a)?, ponto3(b)?);
    let trabalho = 4 * ps.iter().map(|p| p.len()).sum::<usize>();
    Ok(soltar(py, trabalho, || fora_cru(&a, &b, &ps)))
}

#[pymodule]
fn estructo_nucleo(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("VERSAO", env!("CARGO_PKG_VERSION"))?;
    // M12: a linha principal do Python (onde roda a tela), para `soltar` escolher o limite
    let principal: u64 = m.py().import("threading")?.call_method0("main_thread")?.getattr("ident")?.extract()?;
    LINHA_PRINCIPAL.store(principal, Ordering::Relaxed);
    m.add_function(wrap_pyfunction!(ponto_no_poligono, m)?)?;
    m.add_function(wrap_pyfunction!(ponto_no_poligono_lote, m)?)?;
    m.add_class::<Regiao>()?;
    m.add_function(wrap_pyfunction!(clip_positive, m)?)?;
    m.add_function(wrap_pyfunction!(clip_convex, m)?)?;
    m.add_function(wrap_pyfunction!(moments, m)?)?;
    m.add_function(wrap_pyfunction!(momentos_recorte_convexo, m)?)?;
    m.add_function(wrap_pyfunction!(fora, m)?)?;
    m.add_function(wrap_pyfunction!(hypot, m)?)?;
    m.add_class::<secao::SecaoNucleo>()?;
    m.add_function(wrap_pyfunction!(secao::laco_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(secao::soma_como_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(secao::resolver_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(secao::ddot_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(secao::inv_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(secao::eigvalsh_numpy, m)?)?;
    m.add_class::<secao::LeiNucleo>()?;
    m.add_class::<barra::BarraNucleo>()?;
    m.add_class::<elu::EluNucleo>()?;
    m.add_function(wrap_pyfunction!(elu::resto_py, m)?)?;
    m.add_function(wrap_pyfunction!(barra::matvec_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(barra::det_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(barra::solve_numpy, m)?)?;
    m.add_function(wrap_pyfunction!(barra::ddot_numpy_n, m)?)?;
    m.add_function(wrap_pyfunction!(textos::cortes_matriz, m)?)?;
    m.add_function(wrap_pyfunction!(textos::conta_textos, m)?)?;
    m.add_function(wrap_pyfunction!(textos::interacoes_textos, m)?)?;
    m.add_function(wrap_pyfunction!(copias::copiar_vazios, m)?)?;
    m.add_function(wrap_pyfunction!(caminho_pdf::caminho_pdf, m)?)?;
    m.add_class::<caminho_pdf::BlocoDePolilinhas>()?;
    m.add_function(wrap_pyfunction!(caminho_pdf::reta_pdf, m)?)?;
    m.add_function(wrap_pyfunction!(caminho_pdf::polilinha_pdf, m)?)?;
    m.add_function(wrap_pyfunction!(cores::cores_tqs, m)?)?;
    m.add_function(wrap_pyfunction!(soma::soma_combinacao, m)?)?;
    m.add_function(wrap_pyfunction!(hachuras::hachuras, m)?)?;
    m.add_function(wrap_pyfunction!(hachuras::pontos_diagrama, m)?)?;
    m.add_function(wrap_pyfunction!(hachuras::extremos_barras, m)?)?;
    m.add_function(wrap_pyfunction!(hachuras::limites_pontos, m)?)?;
    m.add_function(wrap_pyfunction!(deslocamentos::soma_deslocamentos, m)?)?;
    m.add_function(wrap_pyfunction!(deslocamentos::modulo_direcao, m)?)?;
    m.add_function(wrap_pyfunction!(deslocamentos::pontos_deformada, m)?)?;
    m.add_class::<rotulos::RotulosEmBloco>()?;
    m.add_function(wrap_pyfunction!(flexao::flexao_linha_neutra, m)?)?;
    m.add_function(wrap_pyfunction!(grelha::grelha_dentro, m)?)?;
    m.add_function(wrap_pyfunction!(grelha::grelha_intervalos, m)?)?;
    m.add_function(wrap_pyfunction!(grelha::distancia_ao_poligono, m)?)?;
    m.add_function(wrap_pyfunction!(cargas::trechos_das_vigas, m)?)?;
    m.add_function(wrap_pyfunction!(cargas::faixas_das_barras, m)?)?;
    m.add_function(wrap_pyfunction!(cargas::intervalo_na_faixa, m)?)?;
    m.add_function(wrap_pyfunction!(chamadas::obstaculos_do_texto, m)?)?;
    m.add_function(wrap_pyfunction!(chamadas::linhas_do_texto, m)?)?;
    m.add_function(wrap_pyfunction!(chamadas::retangulos_do_texto, m)?)?;
    m.add_function(wrap_pyfunction!(flexao::viga_janelas_decaladas, m)?)?;
    m.add_function(wrap_pyfunction!(lajes::laje_picos, m)?)?;
    m.add_function(wrap_pyfunction!(lajes::pilar_menor_livre, m)?)?;
    m.add_function(wrap_pyfunction!(mindlin::mindlin_somas, m)?)?;
    m.add_function(wrap_pyfunction!(steinbrenner::laco_numpy_1, m)?)?;
    m.add_function(wrap_pyfunction!(steinbrenner::steinbrenner_formas, m)?)?;
    m.add_function(wrap_pyfunction!(sapata::sapata_peso_poligono, m)?)?;
    m.add_function(wrap_pyfunction!(sapata::sapata_peso_retangulo, m)?)?;
    m.add_function(wrap_pyfunction!(sapata::sapata_area_secao, m)?)?;
    m.add_function(wrap_pyfunction!(sapata::sapata_bloco_do_momento, m)?)?;
    m.add_function(wrap_pyfunction!(encontros::recortar_edicao, m)?)?;
    m.add_function(wrap_pyfunction!(encontros::soma_python, m)?)?;
    m.add_function(wrap_pyfunction!(encontros::arredondar_python, m)?)?;
    Ok(())
}

/// `math.hypot(a, b)` portado (exposto para o teste de igualdade).
#[pyfunction]
fn hypot(a: f64, b: f64) -> f64 {
    py_hypot(a, b)
}
