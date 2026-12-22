//! VE.20 (21/12/2026): os pontos e os valores das hachuras do visualizador de esforços a cada troca de combinação (a
//! referência em numpy, que continua no lugar e é a reserva sem esta biblioteca, está em `atores_diagramas`,
//! estructo_ui/janelas/visualizador_esforcos.py). OBRA-7, 06-LAZER: 280 mil hachuras; em numpy, dois `take` n × 3, as
//! contas no lugar e a cópia do molde (~5 ms), mais os valores (~2 ms).
//!
//! Mesmas operações, na mesma ordem, de cada elemento: topo = (d[k1] − d[k0])·f + d[k0] em float64, gravado em float32
//! (arredondamento ao mais próximo, como o `astype`/a atribuição do numpy) na linha ímpar do molde; a linha par é a do
//! molde (a base); valor = (v[k1] − v[k0])·f + v[k0]. Sem fma. Igual bit a bit (tests/test_hachuras_nucleo_ve20.py).

use pyo3::buffer::{Element, PyBuffer};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

fn ler<'a, T: Element>(b: &'a PyBuffer<T>, nome: &str) -> PyResult<&'a [T]> {
    if !b.is_c_contiguous() {
        return Err(PyValueError::new_err(format!("{nome}: esperado array contíguo")));
    }
    // SAFETY: buffer contíguo de `item_count` elementos do tipo T (conferido pelo `PyBuffer::<T>::get`), vivo enquanto
    // `b` existir; o Python não roda durante a conta (a trava fica com ela)
    Ok(unsafe { std::slice::from_raw_parts(b.buf_ptr() as *const T, b.item_count()) })
}

fn gravar<'a, T: Element>(b: &'a PyBuffer<T>, nome: &str) -> PyResult<&'a mut [T]> {
    if b.readonly() || !b.is_c_contiguous() {
        return Err(PyValueError::new_err(format!("{nome}: esperado array gravável e contíguo")));
    }
    // SAFETY: como em `ler`; as saídas são arrays novos, à parte das entradas (conferido pelos endereços)
    Ok(unsafe { std::slice::from_raw_parts_mut(b.buf_ptr() as *mut T, b.item_count()) })
}

/// `xyz` (2h × 3, float32) = o molde com o topo das hachuras nas linhas ímpares; `val` (h) = os valores interpolados.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn hachuras(
    desenho: &Bound<'_, PyAny>,
    vals: &Bound<'_, PyAny>,
    k0: &Bound<'_, PyAny>,
    k1: &Bound<'_, PyAny>,
    f: &Bound<'_, PyAny>,
    molde: &Bound<'_, PyAny>,
    xyz: &Bound<'_, PyAny>,
    val: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let (bd, bv, bf) = (PyBuffer::<f64>::get(desenho)?, PyBuffer::<f64>::get(vals)?, PyBuffer::<f64>::get(f)?);
    let (bk0, bk1) = (PyBuffer::<i64>::get(k0)?, PyBuffer::<i64>::get(k1)?);
    let (bm, bx, bval) = (PyBuffer::<f32>::get(molde)?, PyBuffer::<f32>::get(xyz)?, PyBuffer::<f64>::get(val)?);
    let entradas = [bd.buf_ptr(), bv.buf_ptr(), bf.buf_ptr(), bk0.buf_ptr(), bk1.buf_ptr(), bm.buf_ptr()];
    if entradas.contains(&bx.buf_ptr()) || entradas.contains(&bval.buf_ptr()) || bx.buf_ptr() == bval.buf_ptr() {
        return Err(PyValueError::new_err("saídas: precisam ser arrays à parte"));
    }
    let (d, v, fs) = (ler(&bd, "desenho")?, ler(&bv, "vals")?, ler(&bf, "f")?);
    let (k0, k1, m) = (ler(&bk0, "k0")?, ler(&bk1, "k1")?, ler(&bm, "molde")?);
    let (x, sv) = (gravar(&bx, "xyz")?, gravar(&bval, "val")?);
    let (n, h) = (v.len(), fs.len());
    if d.len() != 3 * n || k0.len() != h || k1.len() != h || m.len() != 6 * h || x.len() != 6 * h || sv.len() != h {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    x[..].copy_from_slice(m);
    for i in 0..h {
        let (a, b) = (k0[i], k1[i]);
        if a < 0 || b < 0 || a as usize >= n || b as usize >= n {
            return Err(PyValueError::new_err("índice de estação fora do vetor"));
        }
        let (a, b, fi) = (a as usize, b as usize, fs[i]);
        for q in 0..3 {
            let d0 = d[3 * a + q];
            let mut t = d[3 * b + q] - d0;
            t *= fi;
            t += d0;
            x[6 * i + 3 + q] = t as f32;
        }
        let v0 = v[a];
        let mut t = v[b] - v0;
        t *= fi;
        t += v0;
        sv[i] = t;
    }
    Ok(())
}
