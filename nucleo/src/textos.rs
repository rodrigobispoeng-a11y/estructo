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
