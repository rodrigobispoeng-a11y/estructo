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

use crate::paralelo::repartir2;

pub(crate) fn ler<'a, T: Element>(b: &'a PyBuffer<T>, nome: &str) -> PyResult<&'a [T]> {
    if !b.is_c_contiguous() {
        return Err(PyValueError::new_err(format!("{nome}: esperado array contíguo")));
    }
    // SAFETY: buffer contíguo de `item_count` elementos do tipo T (conferido pelo `PyBuffer::<T>::get`), vivo enquanto
    // `b` existir; o Python não roda durante a conta (a trava fica com ela)
    Ok(unsafe { std::slice::from_raw_parts(b.buf_ptr() as *const T, b.item_count()) })
}

pub(crate) fn gravar<'a, T: Element>(b: &'a PyBuffer<T>, nome: &str) -> PyResult<&'a mut [T]> {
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
    // VE.26: as hachuras repartidas entre os núcleos (cada uma só depende das suas duas estações)
    let certo = repartir2(h, x, 6, sv, 1, |i0, x, sv| {
        for (j, (x, sv)) in x.chunks_exact_mut(6).zip(sv.iter_mut()).enumerate() {
            let i = i0 + j;
            let (a, b) = (k0[i], k1[i]);
            if a < 0 || b < 0 || a as usize >= n || b as usize >= n {
                return false;
            }
            let (a, b, fi) = (a as usize, b as usize, fs[i]);
            x[..3].copy_from_slice(&m[6 * i..6 * i + 3]);
            for q in 0..3 {
                let d0 = d[3 * a + q];
                let mut t = d[3 * b + q] - d0;
                t *= fi;
                t += d0;
                x[3 + q] = t as f32;
            }
            let v0 = v[a];
            let mut t = v[b] - v0;
            t *= fi;
            t += v0;
            *sv = t;
        }
        true
    });
    if !certo {
        return Err(PyValueError::new_err("índice de estação fora do vetor"));
    }
    Ok(())
}

/// VE.26: a linha do diagrama e os pontos das faixas. `desenho` (n × 3, float64) = base + (valor·escala)·direção, com as
/// contas da referência em numpy na mesma ordem (sem fma); `xyz` (float32) = o `molde` (o eixo já posto) com a estação i
/// na linha `topo[i]`.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn pontos_diagrama(
    base: &Bound<'_, PyAny>,
    valor: &Bound<'_, PyAny>,
    escala: f64,
    direcao: &Bound<'_, PyAny>,
    topo: &Bound<'_, PyAny>,
    molde: &Bound<'_, PyAny>,
    desenho: &Bound<'_, PyAny>,
    xyz: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let (bb, bv, bdir) = (PyBuffer::<f64>::get(base)?, PyBuffer::<f64>::get(valor)?, PyBuffer::<f64>::get(direcao)?);
    let (bt, bm) = (PyBuffer::<i64>::get(topo)?, PyBuffer::<f32>::get(molde)?);
    let (bd, bx) = (PyBuffer::<f64>::get(desenho)?, PyBuffer::<f32>::get(xyz)?);
    let entradas = [bb.buf_ptr(), bv.buf_ptr(), bdir.buf_ptr(), bt.buf_ptr(), bm.buf_ptr()];
    if entradas.contains(&bd.buf_ptr()) || entradas.contains(&bx.buf_ptr()) || bd.buf_ptr() == bx.buf_ptr() {
        return Err(PyValueError::new_err("saídas: precisam ser arrays à parte"));
    }
    let (b, v, dir) = (ler(&bb, "base")?, ler(&bv, "valor")?, ler(&bdir, "direcao")?);
    let (t, m) = (ler(&bt, "topo")?, ler(&bm, "molde")?);
    let (d, x) = (gravar(&bd, "desenho")?, gravar(&bx, "xyz")?);
    let n = v.len();
    if b.len() != 3 * n || dir.len() != 3 * n || t.len() != n || d.len() != 3 * n || m.len() != x.len() {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    x.copy_from_slice(m);
    for i in 0..n {
        let k = t[i];
        if k < 0 || k as usize >= x.len() / 3 {
            return Err(PyValueError::new_err("linha fora do molde"));
        }
        let (k, ve) = (k as usize, v[i] * escala);
        for q in 0..3 {
            let p = b[3 * i + q] + ve * dir[3 * i + q];
            d[3 * i + q] = p;
            x[3 * k + q] = p as f32;
        }
    }
    Ok(())
}

/// VE.26: a posição (na barra) do primeiro maior e do primeiro menor valor de cada barra: a barra i ocupa
/// `vals[inicio[i]..]` até o início da seguinte (a última, até o fim). Sem NaN e sem barra vazia (senão, erro).
#[pyfunction]
pub fn extremos_barras(
    vals: &Bound<'_, PyAny>,
    inicio: &Bound<'_, PyAny>,
    i_max: &Bound<'_, PyAny>,
    i_min: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let (bv, bo) = (PyBuffer::<f64>::get(vals)?, PyBuffer::<i64>::get(inicio)?);
    let (ba, bb) = (PyBuffer::<i64>::get(i_max)?, PyBuffer::<i64>::get(i_min)?);
    if ba.buf_ptr() == bb.buf_ptr() || [ba.buf_ptr(), bb.buf_ptr()].contains(&bo.buf_ptr()) {
        return Err(PyValueError::new_err("saídas: precisam ser arrays à parte"));
    }
    let (v, o) = (ler(&bv, "vals")?, ler(&bo, "inicio")?);
    let (a, b) = (gravar(&ba, "i_max")?, gravar(&bb, "i_min")?);
    if a.len() != o.len() || b.len() != o.len() {
        return Err(PyValueError::new_err("tamanhos incompatíveis"));
    }
    for i in 0..o.len() {
        let (de, ate) = (o[i], if i + 1 < o.len() { o[i + 1] } else { v.len() as i64 });
        if de < 0 || de >= ate || ate as usize > v.len() {
            return Err(PyValueError::new_err("barra vazia ou fora do vetor"));
        }
        let barra = &v[de as usize..ate as usize];
        let (mut ja, mut jb) = (0, 0);
        for (j, &x) in barra.iter().enumerate() {
            if x.is_nan() {
                return Err(PyValueError::new_err("valor NaN"));
            }
            if x > barra[ja] {
                ja = j;
            }
            if x < barra[jb] {
                jb = j;
            }
        }
        a[i] = ja as i64;
        b[i] = jb as i64;
    }
    Ok(())
}

/// VE.28: o menor e o maior x, y e z de `xyz` (n × 3, float32, n > 0, sem NaN): os limites dos pontos dos diagramas.
#[pyfunction]
pub fn limites_pontos(xyz: &Bound<'_, PyAny>) -> PyResult<([f32; 3], [f32; 3])> {
    let b = PyBuffer::<f32>::get(xyz)?;
    let p = ler(&b, "xyz")?;
    if p.is_empty() || p.len() % 3 != 0 {
        return Err(PyValueError::new_err("esperado n × 3, n > 0"));
    }
    let (mut menor, mut maior) = ([f32::INFINITY; 3], [f32::NEG_INFINITY; 3]);
    for q in p.chunks_exact(3) {
        for k in 0..3 {
            menor[k] = if q[k] < menor[k] { q[k] } else { menor[k] };
            maior[k] = if q[k] > maior[k] { q[k] } else { maior[k] };
        }
    }
    Ok((menor, maior))
}
