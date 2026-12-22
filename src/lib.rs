mod engine;
mod scan;

use bpe::byte_pair_encoding::BytePairEncoding;
use engine::Engine;
use pyo3::types::{PyBytes, PyInt, PyList};
use pyo3::{
    exceptions::{PyKeyError, PyValueError},
    prelude::*,
};

#[pyclass(frozen, subclass, module = "krok_token._native")]
struct Core {
    engine: Engine,
    // Immutable Python integers can be shared across fresh result lists.
    pool: Vec<Py<PyInt>>,
}

#[pymethods]
impl Core {
    #[new]
    fn new(py: Python<'_>, vocabulary: &Bound<'_, PyBytes>) -> PyResult<Self> {
        // Only construct an index from known-good ranks. The underlying BPE
        // builder expects a complete byte alphabet in the official order.
        let digest: String = py
            .import("hashlib")?
            .call_method1("sha256", (vocabulary,))?
            .call_method0("hexdigest")?
            .extract()?;
        if digest != "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d" {
            return Err(PyValueError::new_err(
                "Invalid o200k_base vocabulary checksum",
            ));
        }
        let ranks = std::str::from_utf8(vocabulary.as_bytes())
            .map_err(|_| PyValueError::new_err("Invalid ranks"))?;
        let bpe = BytePairEncoding::from_tiktoken(ranks, Some(17846336922010275747))
            .map_err(|_| PyValueError::new_err("Cannot load o200k_base"))?;
        let pool = (0..bpe.num_tokens() as u32)
            .map(|id| id.into_pyobject(py).unwrap().unbind())
            .collect();
        Ok(Self {
            engine: Engine::new(bpe),
            pool,
        })
    }

    fn _single(&self, data: &[u8]) -> PyResult<u32> {
        let id = self.engine.lookup(data);
        if id == u32::MAX {
            return Err(PyKeyError::new_err("Unknown token"));
        }
        Ok(id)
    }

    fn decode_bytes<'py>(
        &self,
        py: Python<'py>,
        tokens: Vec<u32>,
    ) -> PyResult<Bound<'py, PyBytes>> {
        let mut bytes = Vec::with_capacity(tokens.len());
        for token in tokens {
            let piece = match token {
                199999 => b"<|endoftext|>".as_slice(),
                200018 => b"<|endofprompt|>".as_slice(),
                id if (id as usize) < self.pool.len() => self.engine.bpe.token_bytes(id),
                id => return Err(PyKeyError::new_err(id)),
            };
            bytes.extend_from_slice(piece);
        }
        Ok(PyBytes::new(py, &bytes))
    }

    /// Tokenize ordinary text. Special token markers are literal strings.
    fn encode_ordinary<'py>(&self, py: Python<'py>, text: &str) -> PyResult<Bound<'py, PyList>> {
        let ids = self.engine.encode(text);
        PyList::new(py, ids.iter().map(|&id| self.pool[id as usize].bind(py)))
    }
    // Controlled intermediate paths for bench/stages.py only.
    #[cfg(feature = "bench-stages")]
    fn _reserved(&self, text: &str) -> Vec<u32> {
        let mut ids = Vec::with_capacity(text.len() / 3 + 8);
        let tokenizer = bpe_openai::o200k_base();
        for piece in tokenizer.split(text) {
            ids.extend(tokenizer.bpe.encode_via_backtracking(piece.as_bytes()));
        }
        ids
    }
    #[cfg(feature = "bench-stages")]
    fn _scanner(&self, text: &str) -> Vec<u32> {
        let mut ids = Vec::with_capacity(text.len() / 3 + 8);
        scan::pieces(text, |piece| {
            ids.extend(self.engine.bpe.encode_via_backtracking(piece.as_bytes()));
        });
        ids
    }
    #[cfg(feature = "bench-stages")]
    fn _indexed(&self, text: &str) -> Vec<u32> {
        let mut ids = Vec::with_capacity(text.len() / 3 + 8);
        self.engine.run::<false, false>(text, &mut ids);
        ids
    }
    #[cfg(feature = "bench-stages")]
    fn _plain(&self, text: &str) -> Vec<u32> {
        self.engine.encode(text)
    }
    /// Count ordinary tokens without creating a Python list.
    fn count_ordinary(&self, text: &str) -> usize {
        self.engine.count(text)
    }
    #[cfg(feature = "bench-stages")]
    fn _baseline(&self, text: &str) -> Vec<u32> {
        bpe_openai::o200k_base().encode(text)
    }
    #[cfg(feature = "bench-stages")]
    fn _split(&self, text: &str) -> usize {
        bpe_openai::o200k_base().split(text).count()
    }
    #[cfg(feature = "bench-stages")]
    fn _scan(&self, text: &str) -> usize {
        let mut count = 0;
        scan::pieces(text, |_| count += 1);
        count
    }
    #[cfg(feature = "bench-stages")]
    fn _native(&self, text: &str) -> usize {
        bpe_openai::o200k_base().encode(text).len()
    }
    #[cfg(feature = "bench-stages")]
    fn _fast_native(&self, text: &str) -> usize {
        self.engine.encode(text).len()
    }
}

#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Core>()?;
    Ok(())
}
