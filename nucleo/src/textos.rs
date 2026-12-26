//! GD.15 (14/12/2026): a matriz de cortes do arranjo dos textos das lajes (`laje_desenho._cortes_matriz`), a conta
//! mais chamada do «Otimizar textos das lajes» (OBRA-3, Cobertura: 75 mil chamadas, ~3 s em numpy com matrizes
//! pequenas). Mesmas operações, na mesma ordem, de cada elemento da referência em numpy: o resultado é o mesmo.

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyByteArray;

/// As linhas (n × 4) de um array numpy de float64 de 2 dimensões.
fn linhas4(py: Python<'_>, obj: &Bound<'_, PyAny>) -> PyResult<Vec<f64>> {
    let buf = PyBuffer::<f64>::get(obj)?;
    let forma = buf.shape();
    if buf.dimensions() != 2 || forma[1] != 4 {
        return Err(PyValueError::new_err("esperado array (n, 4) de float64"));
    }
    buf.to_vec(py)
}

/// `np.minimum`/`np.maximum` sem NaN: o menor/maior; no empate, qualquer um (mesmo valor; ±0 só muda o sinal de um zero,
/// que não muda nenhuma comparação com 0 adiante nem uma soma que não dê zero).
#[inline]
fn menor(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}
#[inline]
fn maior(a: f64, b: f64) -> f64 {
    if b > a { b } else { a }
}

/// Matriz n × m (bytes 0/1, por linhas): o segmento i de `segs` (x0, y0, x1, y1) passa dentro do retângulo j de
/// `caixas` (x0, y0, x1, y1), contato na borda incluído; as contas de `laje_desenho._cortes_matriz` (o ramo denso e o
/// esparso fazem as mesmas operações em cada par).
#[pyfunction]
pub fn cortes_matriz<'py>(py: Python<'py>, segs: &Bound<'py, PyAny>, caixas: &Bound<'py, PyAny>)
                          -> PyResult<Bound<'py, PyByteArray>> {
    let s = linhas4(py, segs)?;
    let c = linhas4(py, caixas)?;
    let (n, m) = (s.len() / 4, c.len() / 4);
    let mut saida = vec![0u8; n * m];
    for i in 0..n {
        let (px, py_, qx, qy) = (s[4 * i], s[4 * i + 1], s[4 * i + 2], s[4 * i + 3]);
        let (mnx, mxx, mny, mxy) = (menor(px, qx), maior(px, qx), menor(py_, qy), maior(py_, qy));
        let dx = qx - px;
        let dy = qy - py_;
        let k = dx * py_ - dy * px;
        let linha = &mut saida[i * m..(i + 1) * m];
        for j in 0..m {
            let (x0, y0, x1, y1) = (c[4 * j], c[4 * j + 1], c[4 * j + 2], c[4 * j + 3]);
            if !(mnx <= x1 && mxx >= x0 && mny <= y1 && mxy >= y0) {
                continue;
            }
            let (ax0, ax1, by0, by1) = (dy * x0, dy * x1, dx * y0, dx * y1);
            let lo = menor(ax0, ax1) - maior(by0, by1) + k;
            let hi = maior(ax0, ax1) - menor(by0, by1) + k;
            if lo <= 0.0 && hi >= 0.0 {
                linha[j] = 1;
            }
        }
    }
    Ok(PyByteArray::new(py, &saida))
}

/// O segmento passa dentro do retângulo: as contas de `cortes_matriz` para um par.
#[inline]
fn corta(s: &[f64], c: &[f64]) -> bool {
    let (px, py_, qx, qy) = (s[0], s[1], s[2], s[3]);
    let (x0, y0, x1, y1) = (c[0], c[1], c[2], c[3]);
    if !(menor(px, qx) <= x1 && maior(px, qx) >= x0 && menor(py_, qy) <= y1 && maior(py_, qy) >= y0) {
        return false;
    }
    let dx = qx - px;
    let dy = qy - py_;
    let k = dx * py_ - dy * px;
    let (ax0, ax1, by0, by1) = (dy * x0, dy * x1, dx * y0, dx * y1);
    let lo = menor(ax0, ax1) - maior(by0, by1) + k;
    let hi = maior(ax0, ax1) - menor(by0, by1) + k;
    lo <= 0.0 && hi >= 0.0
}

/// `laje_desenho._toques_matriz` para um par de caixas.
#[inline]
fn toca(a: &[f64], b: &[f64]) -> bool {
    a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]
}

fn cortes(segs: &[f64], caixas: &[f64]) -> i64 {
    segs.chunks_exact(4).map(|s| caixas.chunks_exact(4).filter(|c| corta(s, c)).count() as i64).sum()
}

fn toques(a: &[f64], b: &[f64]) -> i64 {
    a.chunks_exact(4).map(|x| b.chunks_exact(4).filter(|y| toca(x, y)).count() as i64).sum()
}

/// GD.20 (22/12/2026): `laje_desenho._conta_textos_py` (a referência): os encostos de um ferro
/// (`segs`, `caixas` infladas, `est` encolhidas) com os outros e com ele mesmo, com os `pesos` (linha de outro, texto
/// sobre texto, encosto de verdade). Só contagens inteiras.
#[pyfunction]
pub fn conta_textos(py: Python<'_>, gf: [Bound<'_, PyAny>; 3], viz: [Bound<'_, PyAny>; 3], pesos: (i64, i64, i64),
                    so_real: bool) -> PyResult<i64> {
    let (segs, o_segs) = (linhas4(py, &gf[0])?, linhas4(py, &viz[0])?);
    let encostos = |i: usize| -> PyResult<i64> {
        let (c, o) = (linhas4(py, &gf[i])?, linhas4(py, &viz[i])?);
        let m = c.len() / 4;
        let entre_si: i64 = (0..m).map(|j| toques(&c[4 * j..4 * j + 4], &c[4 * j + 4..])).sum();
        Ok(pesos.0 * cortes(&o_segs, &c) + cortes(&segs, &c) + pesos.1 * (toques(&o, &c) + entre_si)
           + pesos.0 * cortes(&segs, &o))
    };
    if so_real {
        return encostos(2);
    }
    let n = encostos(1)?;
    Ok(if n != 0 { n + pesos.2 * encostos(2)? } else { 0 })
}

/// As opções de um ferro: [(segs, caixas infladas, caixas encolhidas)].
fn opcoes(py: Python<'_>, ops: &[[Bound<'_, PyAny>; 3]]) -> PyResult<Vec<[Vec<f64>; 3]>> {
    ops.iter().map(|o| Ok([linhas4(py, &o[0])?, linhas4(py, &o[1])?, linhas4(py, &o[2])?])).collect()
}

/// GD.20: `laje_desenho._interacoes_py` (a referência): a matriz (float64 por linhas, em
/// bytes) dos encostos entre cada opção de um ferro e cada opção de outro.
#[pyfunction]
pub fn interacoes_textos<'py>(py: Python<'py>, op_a: Vec<[Bound<'py, PyAny>; 3]>, op_b: Vec<[Bound<'py, PyAny>; 3]>,
                              pesos: (i64, i64, i64)) -> PyResult<Bound<'py, PyByteArray>> {
    let (a, b) = (opcoes(py, &op_a)?, opcoes(py, &op_b)?);
    let mut saida = Vec::with_capacity(8 * a.len() * b.len());
    for x in &a {
        for y in &b {
            let par = |k: usize| pesos.0 * (cortes(&x[0], &y[k]) + cortes(&y[0], &x[k])) + pesos.1 * toques(&x[k], &y[k]);
            saida.extend_from_slice(&((par(1) + pesos.2 * par(2)) as f64).to_ne_bytes());
        }
    }
    Ok(PyByteArray::new(py, &saida))
}
