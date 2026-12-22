//! IU.F150 (20/12/2026, apagar viga ≤ 50 ms): a cópia da lista de vazios de uma nervurada, igual à
//! `elementos._copia_dos_vazios` do Python (a referência, que continua no lugar e é a reserva sem esta biblioteca).
//!
//! Mesma ordem e mesmas operações: para cada item, o `memo` do `deepcopy` (pelo `id`) primeiro; o `VazioLaje` só de
//! números e da tupla de dois números do centro (o `__dict__` com exatamente `centro`, `medida_x` e `medida_y`) ganha um
//! objeto novo (`object.__new__`) com o mesmo `__dict__` (`update`), guardado no `memo`; qualquer outro item vai ao
//! `copy.deepcopy(item, memo)`. A lista nova entra no `memo` antes do laço, como na referência.

use pyo3::ffi;
use pyo3::intern;
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyList, PyString, PyTuple, PyType};

/// `type(x) in (float, int, str, bool, NoneType)`: o tipo exato, como o `_ATOMOS_SET` da referência.
fn atomo(x: &Bound<'_, PyAny>) -> bool {
    x.is_none()
        || x.is_exact_instance_of::<PyFloat>()
        || x.is_exact_instance_of::<PyInt>()
        || x.is_exact_instance_of::<PyString>()
        || x.is_exact_instance_of::<PyBool>()
}

/// O vazio é «simples» (referência: o `try` com `d["centro"]`, `len(d) == 3`, centro tupla de 2 átomos, medidas átomos).
fn simples(d: &Bound<'_, PyDict>) -> PyResult<bool> {
    let py = d.py();
    let Some(c) = d.get_item(intern!(py, "centro"))? else { return Ok(false) };
    if d.len() != 3 || !c.is_exact_instance_of::<PyTuple>() {
        return Ok(false);
    }
    let c = c.cast_into::<PyTuple>().map_err(PyErr::from)?;
    if c.len() != 2 || !atomo(&c.get_item(0)?) || !atomo(&c.get_item(1)?) {
        return Ok(false);
    }
    let (Some(mx), Some(my)) = (d.get_item(intern!(py, "medida_x"))?, d.get_item(intern!(py, "medida_y"))?) else {
        return Ok(false);
    };
    Ok(atomo(&mx) && atomo(&my))
}

/// A lista nova (a referência devolve `nova`; o `_keep_alive` fica no Python).
#[pyfunction]
pub fn copiar_vazios<'py>(
    py: Python<'py>,
    vazios: &Bound<'py, PyList>,
    classe: &Bound<'py, PyType>,
    memo: &Bound<'py, PyDict>,
    deepcopy: &Bound<'py, PyAny>,
) -> PyResult<Bound<'py, PyList>> {
    let nova = PyList::empty(py);
    memo.set_item(vazios.as_ptr() as usize, &nova)?;
    let vazio = PyTuple::empty(py);
    // o laço pelo índice, como o `for` do Python numa lista (que pode mudar no meio: o `deepcopy` roda código)
    let mut k = 0;
    while k < vazios.len() {
        let v = vazios.get_item(k)?;
        k += 1;
        if let Some(ja) = memo.get_item(v.as_ptr() as usize)? {
            nova.append(ja)?;
            continue;
        }
        if v.get_type().is(classe) {
            // `v.__dict__` (o descritor do `__dict__` das instâncias chama o `PyObject_GenericGetDict`)
            let d = unsafe { Bound::from_owned_ptr_or_err(py, ffi::PyObject_GenericGetDict(v.as_ptr(), std::ptr::null_mut()))? };
            let d = d.cast_into::<PyDict>().map_err(PyErr::from)?;
            if simples(&d)? {
                // `object.__new__(classe)`: o `tp_new` da classe é o do `object` (conferido no Python antes de chamar)
                let n = unsafe {
                    let novo = (*classe.as_type_ptr()).tp_new.expect("tp_new")(classe.as_type_ptr(), vazio.as_ptr(), std::ptr::null_mut());
                    Bound::from_owned_ptr_or_err(py, novo)?
                };
                let nd = unsafe { Bound::from_owned_ptr_or_err(py, ffi::PyObject_GenericGetDict(n.as_ptr(), std::ptr::null_mut()))? };
                if unsafe { ffi::PyDict_Update(nd.as_ptr(), d.as_ptr()) } != 0 {
                    return Err(PyErr::fetch(py));
                }
                memo.set_item(v.as_ptr() as usize, &n)?;
                nova.append(n)?;
                continue;
            }
        }
        nova.append(deepcopy.call1((&v, memo))?)?;
    }
    Ok(nova)
}
