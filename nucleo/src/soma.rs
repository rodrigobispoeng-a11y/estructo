//! VE.23 (22/12/2026): a soma das parcelas de uma combinação em todas as estações (`_Avaliador.componentes` em
//! `estructo/analitico/visualizador_esforcos.py`, a referência em numpy, que continua no lugar e é a reserva sem esta
//! biblioteca). OBRA-7, 06-LAZER: dezenas de milhares de estações e várias parcelas a cada troca de combinação; em
//! numpy são ~8 passadas pelos vetores por parcela, aqui uma só por estação.
//!
//! Mesmas operações, na mesma ordem, de cada elemento da referência (a soma compensada do `sum()` do CPython 3.12+,
//! Neumaier): o 1º termo entra como 0 + f·v (o `sum()` começa no inteiro 0) e a compensação c = 0; cada termo seguinte
//! x = f·v: t = s + x; c = c + ((s − t) + x se |s| ≥ |x|, senão (x − t) + s); s = t. No fim s + c onde c ≠ 0 e finito,
//! senão s. Sem fma (o Rust só funde onde o código pede `mul_add`). Igual bit a bit (tests/test_soma_combinacao_ve23.py).

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyList;

/// `saida` (n, float64, contíguo, à parte) recebe a soma compensada de `fatores[i]·colunas[i]` (cada coluna um vetor
/// float64 contíguo de n), na ordem das parcelas. Pelo menos uma parcela.
#[pyfunction]
pub fn soma_combinacao(
    py: Python<'_>,
    colunas: &Bound<'_, PyList>,
    fatores: Vec<f64>,
    saida: &Bound<'_, PyAny>,
) -> PyResult<()> {
    if fatores.is_empty() || colunas.len() != fatores.len() {
        return Err(PyValueError::new_err("parcelas: colunas e fatores do mesmo tamanho, pelo menos uma"));
    }
    let bs = PyBuffer::<f64>::get(saida)?;
    if bs.readonly() || !bs.is_c_contiguous() {
        return Err(PyValueError::new_err("saida: esperado array gravável e contíguo"));
    }
    let n = bs.item_count();
    let mut bufs = Vec::with_capacity(fatores.len());
    for c in colunas.iter() {
        let b = PyBuffer::<f64>::get(&c)?;
        if !b.is_c_contiguous() || b.item_count() != n {
            return Err(PyValueError::new_err("colunas: esperados vetores contíguos do tamanho da saída"));
        }
        if b.buf_ptr() == bs.buf_ptr() {
            return Err(PyValueError::new_err("saida: precisa ser um array à parte"));
        }
        bufs.push(b);
    }
    // SAFETY: buffers contíguos de n float64, vivos enquanto `bufs`/`bs` existirem; a saída é outro array (conferido
    // acima) e o Python não roda durante a conta (ela segura a trava)
    let cols: Vec<&[f64]> =
        bufs.iter().map(|b| unsafe { std::slice::from_raw_parts(b.buf_ptr() as *const f64, n) }).collect();
    let s = unsafe { std::slice::from_raw_parts_mut(bs.buf_ptr() as *mut f64, n) };
    let _ = py;
    let f0 = fatores[0];
    for i in 0..n {
        let mut f_res = 0.0 + f0 * cols[0][i];
        let mut c_res = 0.0f64;
        for (col, &f) in cols.iter().zip(fatores.iter()).skip(1) {
            let x = f * col[i];
            let t = f_res + x;
            c_res = c_res + if f_res.abs() >= x.abs() { (f_res - t) + x } else { (x - t) + f_res };
            f_res = t;
        }
        s[i] = if c_res != 0.0 && c_res.is_finite() { f_res + c_res } else { f_res };
    }
    Ok(())
}

