mod engine;
mod scan;

use engine::{ENGINE, Engine};
use pyo3::types::{PyInt, PyList};
use pyo3::{exceptions::PyValueError, prelude::*};

#[pyclass(frozen, module = "krok_token")]
struct Encoding {
    engine: &'static Engine,
    // Immutable Python integers can be shared across fresh result lists.
    pool: Vec<Py<PyInt>>,
}

#[pymethods]
impl Encoding {
    /// Tokenize ordinary text. Special token markers are literal strings.
    fn encode_ordinary<'py>(&self, py: Python<'py>, text: &str) -> PyResult<Bound<'py, PyList>> {
        let ids = self.engine.encode(text);
        PyList::new(py, ids.iter().map(|&id| self.pool[id as usize].bind(py)))
    }
    fn _plain(&self, text: &str) -> Vec<u32> {
        self.engine.encode(text)
    }
    /// Count ordinary tokens without creating a Python list.
    fn count_ordinary(&self, text: &str) -> usize {
        self.engine.count(text)
    }
    fn _baseline(&self, text: &str) -> Vec<u32> {
        self.engine.tokenizer.encode(text)
    }
    fn _split(&self, text: &str) -> usize {
        self.engine.tokenizer.split(text).count()
    }
    fn _scan(&self, text: &str) -> usize {
        let mut count = 0;
        scan::pieces(text, |_| count += 1);
        count
    }
    fn _native(&self, text: &str) -> usize {
        self.engine.tokenizer.encode(text).len()
    }
    fn _fast_native(&self, text: &str) -> usize {
        self.engine.encode(text).len()
    }
}

/// Load the shared o200k_base vocabulary, bundled with the extension.
#[pyfunction]
#[pyo3(pass_module)]
fn get_encoding(module: &Bound<'_, PyModule>, name: &str) -> PyResult<Py<Encoding>> {
    if name != "o200k_base" {
        return Err(PyValueError::new_err("Expected o200k_base"));
    }
    if let Some(instance) = module.dict().get_item("_encoding")? {
        return Ok(instance.extract()?);
    }
    let py = module.py();
    let result = Py::new(
        py,
        Encoding {
            engine: &ENGINE,
            pool: (0..ENGINE.tokenizer.bpe.num_tokens() as u32)
                .map(|id| id.into_pyobject(py).unwrap().unbind())
                .collect(),
        },
    )?;
    module.add("_encoding", &result)?;
    Ok(result)
}

#[pymodule]
fn krok_token(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Encoding>()?;
    m.add_function(wrap_pyfunction!(get_encoding, m)?)
}
