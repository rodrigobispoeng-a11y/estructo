//! VE.19 (21/12/2026): as cores da escala TQS de muitos valores (`visualizador_esforcos.cores_tqs`, a referência em
//! numpy, que continua no lugar e é a reserva sem esta biblioteca). OBRA-7, 06-LAZER: 280 mil hachuras e 160 mil
//! estações a cada troca de combinação; em numpy são ~35 passadas pelos vetores, aqui uma só.
//!
//! Mesmas operações, na mesma ordem, de cada elemento da referência: x = (máximo − v)/passo − 0,5; o segmento pela
//! contagem das âncoras (ceil limitado a [0, N], NaN → N; +1 na escala da laje se a âncora do zero < x; limitado a
//! [1, n_seg]; 0 abaixo da 1ª âncora, n_seg + 1 acima da última ou NaN); f = (x − xa)/dx onde dx > 0, senão 1, e 0 nas
//! pontas; cor = dc·f + ca (sem fma); depois × `fator` (a hachura escurecida) e cada linha `repetir` vezes (as duas
//! pontas da hachura). O resultado é igual bit a bit (tests/test_cores_tqs_nucleo_ve19.py).

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// O conteúdo de um vetor contíguo (o tipo já conferido pelo `PyBuffer::<T>::get`).
fn vetor<'a, T: pyo3::buffer::Element>(b: &'a PyBuffer<T>, nome: &str) -> PyResult<&'a [T]> {
    if !b.is_c_contiguous() {
        return Err(PyValueError::new_err(format!("{nome}: esperado vetor contíguo")));
    }
    // SAFETY: buffer contíguo de `item_count` elementos do tipo T, vivo enquanto `b` existir; o Python não roda (e não
    // muda o array) durante a conta, que segura a trava; `saida` é um array novo, que não se sobrepõe às entradas.
    Ok(unsafe { std::slice::from_raw_parts(b.buf_ptr() as *const T, b.item_count()) })
}

/// `saida` (n·repetir × 3, float64, contíguo) recebe as cores de `v` (n). `lajes`: um byte por valor (0/1) ou vazio
/// (`laje_todas` para todos). Tabelas: `xa`, `div` (dx, ou 1 onde dx = 0), `pos` (dx > 0, bytes), `ca` e `dc` (k × 3).
/// `barras` = (d0, d1, p0, p1) e `laje` = (e0, e1, q0, q1): o início e o fim de cada escala nas tabelas e a 1ª e a
/// última âncora; `z` a âncora do zero; `com_zero` se a escala da laje vale.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
#[pyo3(signature = (v, lajes, laje_todas, maximo, passo, n_base, com_zero, z, barras, laje, xa, div, pos, ca, dc, fator, repetir, saida))]
pub fn cores_tqs(
    py: Python<'_>,
    v: &Bound<'_, PyAny>,
    lajes: &Bound<'_, PyAny>,
    laje_todas: bool,
    maximo: f64,
    passo: f64,
    n_base: i64,
    com_zero: bool,
    z: f64,
    barras: (i64, i64, f64, f64),
    laje: (i64, i64, f64, f64),
    xa: &Bound<'_, PyAny>,
    div: &Bound<'_, PyAny>,
    pos: &Bound<'_, PyAny>,
    ca: &Bound<'_, PyAny>,
    dc: &Bound<'_, PyAny>,
    fator: Option<f64>,
    repetir: usize,
    saida: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let _ = py;
    let (bv, bl) = (PyBuffer::<f64>::get(v)?, PyBuffer::<u8>::get(lajes)?);
    let (bxa, bdiv, bpos) = (PyBuffer::<f64>::get(xa)?, PyBuffer::<f64>::get(div)?, PyBuffer::<u8>::get(pos)?);
    let (bca, bdc, bs) = (PyBuffer::<f64>::get(ca)?, PyBuffer::<f64>::get(dc)?, PyBuffer::<f64>::get(saida)?);
    let v = vetor(&bv, "v")?;
    let lj = vetor(&bl, "lajes")?;
    let (xa, div, pos) = (vetor(&bxa, "xa")?, vetor(&bdiv, "div")?, vetor(&bpos, "pos")?);
    let (ca, dc) = (vetor(&bca, "ca")?, vetor(&bdc, "dc")?);
    if bs.readonly() || !bs.is_c_contiguous() {
        return Err(PyValueError::new_err("saida: esperado array gravável e contíguo"));
    }
    if [bv.buf_ptr(), bxa.buf_ptr(), bdiv.buf_ptr(), bca.buf_ptr(), bdc.buf_ptr()].contains(&bs.buf_ptr()) {
        return Err(PyValueError::new_err("saida: precisa ser um array à parte"));
    }
    // SAFETY: como em `vetor`, gravável, e só esta referência a ele durante a conta
    let s = unsafe { std::slice::from_raw_parts_mut(bs.buf_ptr() as *mut f64, bs.item_count()) };
    let n = v.len();
    let k = xa.len();
    if repetir == 0 || s.len() != n * repetir * 3 || !(lj.is_empty() || lj.len() == n) || div.len() != k
        || pos.len() != k || ca.len() != 3 * k || dc.len() != 3 * k
    {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    let (d0, d1, p0, p1) = barras;
    let (e0, e1, q0, q1) = laje;
    let nb = n_base as f64;
    for i in 0..n {
        let x = (maximo - v[i]) / passo - 0.5;
        // nº de âncoras das barras < x: ceil(x) limitado a [0, N] (np.clip), NaN → N. O inteiro sem chamar o `ceil`
        // da biblioteca C (sem SSE4.1 no alvo base ele não vira instrução): x ≤ 0 → 0; x ≥ N → N; senão o truncado,
        // mais 1 se ficou abaixo de x (o mesmo inteiro que ceil(x) dá em (0, N))
        let mut seg: i64 = if x.is_nan() || x >= nb {
            n_base
        } else if x > 0.0 {
            let t = x as i64;
            if (t as f64) < x { t + 1 } else { t }
        } else {
            0
        };
        let na_laje = com_zero && (if lj.is_empty() { laje_todas } else { lj[i] != 0 });
        let (o, n_seg, a0, a1) = if na_laje {
            if z < x {
                seg += 1;
            }
            (e0, e1 - e0 - 1, q0, q1)
        } else {
            (d0, d1 - d0 - 1, p0, p1)
        };
        // np.clip(seg, 1, n_seg) = minimum(maximum(seg, 1), n_seg)
        seg = seg.max(1).min(n_seg);
        let baixo = x <= a0;
        let alto = x > a1 || x.is_nan();
        if baixo {
            seg = 0;
        }
        if alto {
            seg = n_seg + 1;
        }
        let j = (seg + o) as usize;
        if j >= k {
            return Err(PyValueError::new_err("segmento fora da tabela"));
        }
        let mut f = if pos[j] != 0 { (x - xa[j]) / div[j] } else { 1.0 };
        if baixo || alto {
            f = 0.0;
        }
        let mut cor = [0.0f64; 3];
        for (q, c) in cor.iter_mut().enumerate() {
            let mut t = dc[3 * j + q] * f;
            t += ca[3 * j + q];
            if let Some(fa) = fator {
                t *= fa;
            }
            *c = t;
        }
        let base = i * repetir * 3;
        for r in 0..repetir {
            for q in 0..3 {
                s[base + 3 * r + q] = cor[q];
            }
        }
    }
    Ok(())
}
