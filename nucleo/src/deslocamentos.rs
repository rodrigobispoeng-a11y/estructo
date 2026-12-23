//! VE.31 (22/12/2026): os deslocamentos do visualizador de esforços a cada troca de combinação (as referências em numpy,
//! que continuam no lugar e são a reserva sem esta biblioteca: `_Avaliador.translacoes` e `cena`, em
//! estructo/analitico/visualizador_esforcos.py, e a linha da deformada em `atores_diagramas`,
//! estructo_ui/janelas/visualizador_esforcos.py). OBRA-7, 06-LAZER, no notebook: ~25 ms da troca em vetores de passagem.
//!
//! Mesmas operações, na mesma ordem, de cada estação, sem fma; as estações repartidas entre os núcleos do processador
//! (cada uma só depende de si). Igual bit a bit (tests/test_ve31_deslocamentos_nucleo.py).

use pyo3::buffer::PyBuffer;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyList;

use crate::hachuras::{gravar, ler};
use crate::paralelo::{repartir, repartir2};

/// `saida` (n × 3) = 0 + f₁·u₁ + f₂·u₂ + … (soma simples, na ordem das parcelas) da combinação de cada estação:
/// `combinacoes[escolha[i]]`, ou a única sem `escolha`. As parcelas são (posição em `casos`, fator); `casos`, n × 3.
#[pyfunction]
pub fn soma_deslocamentos(
    casos: &Bound<'_, PyList>,
    combinacoes: Vec<Vec<(usize, f64)>>,
    escolha: Option<&Bound<'_, PyAny>>,
    saida: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let bs = PyBuffer::<f64>::get(saida)?;
    let bufs = casos.iter().map(|c| PyBuffer::<f64>::get(&c)).collect::<PyResult<Vec<_>>>()?;
    let be = escolha.map(PyBuffer::<u8>::get).transpose()?;
    if bufs.iter().any(|b| b.buf_ptr() == bs.buf_ptr()) {
        return Err(PyValueError::new_err("saida: precisa ser um array à parte"));
    }
    let us = bufs.iter().map(|b| ler(b, "casos")).collect::<PyResult<Vec<_>>>()?;
    let e = be.as_ref().map(|b| ler(b, "escolha")).transpose()?;
    let s = gravar(&bs, "saida")?;
    let n = s.len() / 3;
    if s.len() != 3 * n || us.iter().any(|u| u.len() != 3 * n) || e.is_some_and(|e| e.len() != n) {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    if combinacoes.iter().flatten().any(|&(k, _)| k >= us.len()) || (e.is_none() && combinacoes.len() != 1) {
        return Err(PyValueError::new_err("parcela fora da lista de casos, ou várias combinações sem escolha"));
    }
    let certo = repartir(n, s, 3, |i0, s| {
        for (j, s) in s.chunks_exact_mut(3).enumerate() {
            let i = i0 + j;
            let Some(parcelas) = combinacoes.get(e.map_or(0, |e| e[i] as usize)) else { return false };
            let mut t = [0.0f64; 3];
            for &(k, f) in parcelas {
                let u = &us[k][3 * i..3 * i + 3];
                for q in 0..3 {
                    t[q] += f * u[q];
                }
            }
            s.copy_from_slice(&t);
        }
        true
    });
    if certo { Ok(()) } else { Err(PyValueError::new_err("escolha fora da lista de combinações")) }
}

/// `modulo` (n) = raiz da soma dos três quadrados de `u` (n × 3) pelo `sum()` do Python (0 + 1º termo e a compensação de
/// Neumaier nos seguintes; soma simples onde `simples`, os números que eram do numpy) e `direcao` (n × 3) = u/|u|, ou
/// (0, 0, 1) no nulo.
#[pyfunction]
pub fn modulo_direcao(
    u: &Bound<'_, PyAny>,
    simples: &Bound<'_, PyAny>,
    modulo: &Bound<'_, PyAny>,
    direcao: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let (bu, bt) = (PyBuffer::<f64>::get(u)?, PyBuffer::<u8>::get(simples)?);
    let (bm, bd) = (PyBuffer::<f64>::get(modulo)?, PyBuffer::<f64>::get(direcao)?);
    if bm.buf_ptr() == bu.buf_ptr() || bd.buf_ptr() == bu.buf_ptr() || bm.buf_ptr() == bd.buf_ptr() {
        return Err(PyValueError::new_err("saídas: precisam ser arrays à parte"));
    }
    let (u, simples) = (ler(&bu, "u")?, ler(&bt, "simples")?);
    let (m, d) = (gravar(&bm, "modulo")?, gravar(&bd, "direcao")?);
    let n = m.len();
    if u.len() != 3 * n || d.len() != 3 * n || simples.len() != n {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    repartir2(n, m, 1, d, 3, |i0, m, d| {
        for (j, (m, d)) in m.iter_mut().zip(d.chunks_exact_mut(3)).enumerate() {
            let i = i0 + j;
            let v = &u[3 * i..3 * i + 3];
            let mut f_res = 0.0 + v[0] * v[0];
            let mut c_res = 0.0f64;
            for a in &v[1..] {
                let x = a * a;
                let t = f_res + x;
                c_res += if f_res.abs() >= x.abs() { (f_res - t) + x } else { (x - t) + f_res };
                f_res = t;
            }
            let soma = if c_res != 0.0 && c_res.is_finite() && simples[i] == 0 { f_res + c_res } else { f_res };
            *m = soma.sqrt();
            if *m == 0.0 {
                d.copy_from_slice(&[0.0, 0.0, 1.0]);
            } else {
                for q in 0..3 {
                    d[q] = v[q] / *m;
                }
            }
        }
        true
    });
    Ok(())
}

/// A linha da deformada: `desenho` (n × 3, float64) = base + escala·vetor, ou, com `valor` (n), base + (valor·escala)·vetor;
/// `xyz` (n × 3, float32) = o mesmo, arredondado como no `astype`.
#[pyfunction]
pub fn pontos_deformada(
    base: &Bound<'_, PyAny>,
    vetor: &Bound<'_, PyAny>,
    escala: f64,
    valor: Option<&Bound<'_, PyAny>>,
    desenho: &Bound<'_, PyAny>,
    xyz: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let (bb, bw) = (PyBuffer::<f64>::get(base)?, PyBuffer::<f64>::get(vetor)?);
    let bv = valor.map(PyBuffer::<f64>::get).transpose()?;
    let (bd, bx) = (PyBuffer::<f64>::get(desenho)?, PyBuffer::<f32>::get(xyz)?);
    if [bb.buf_ptr(), bw.buf_ptr(), bx.buf_ptr()].contains(&bd.buf_ptr())
        || bv.as_ref().is_some_and(|b| b.buf_ptr() == bd.buf_ptr())
    {
        return Err(PyValueError::new_err("saídas: precisam ser arrays à parte"));
    }
    let (b, w) = (ler(&bb, "base")?, ler(&bw, "vetor")?);
    let v = bv.as_ref().map(|b| ler(b, "valor")).transpose()?;
    let (d, x) = (gravar(&bd, "desenho")?, gravar(&bx, "xyz")?);
    let n = d.len() / 3;
    if d.len() != 3 * n || b.len() != d.len() || w.len() != d.len() || x.len() != d.len() || v.is_some_and(|v| v.len() != n) {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    repartir2(n, d, 3, x, 3, |i0, d, x| {
        for (j, (d, x)) in d.chunks_exact_mut(3).zip(x.chunks_exact_mut(3)).enumerate() {
            let i = i0 + j;
            let e = v.map_or(escala, |v| v[i] * escala);
            for q in 0..3 {
                d[q] = b[3 * i + q] + e * w[3 * i + q];
                x[q] = d[q] as f32;
            }
        }
        true
    });
    Ok(())
}
