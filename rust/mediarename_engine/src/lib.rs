use pyo3::prelude::*;
use unicode_normalization::{char::is_combining_mark, UnicodeNormalization};

/// Normaliza texto para comparar nombres de producciones:
/// elimina diacríticos, reduce letras repetidas y unifica separadores.
#[pyfunction]
fn normalize_text(value: &str) -> String {
    let folded: String = value
        .nfkd()
        .filter(|ch| !is_combining_mark(*ch))
        .flat_map(char::to_lowercase)
        .collect();

    let mut output = String::with_capacity(folded.len());
    let mut previous: Option<char> = None;

    for ch in folded.chars() {
        if ch.is_ascii_alphanumeric() {
            if previous != Some(ch) {
                output.push(ch);
            }
            previous = Some(ch);
        } else {
            if !output.is_empty() && !output.ends_with(' ') {
                output.push(' ');
            }
            previous = None;
        }
    }

    output.trim().to_string()
}

#[pymodule]
fn mediarename_native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(normalize_text, module)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::normalize_text;

    #[test]
    fn folds_accents_and_case() {
        assert_eq!(normalize_text("GÜNESİN DOĞDUĞU YER"), "gunesin dogdugu yer");
    }

    #[test]
    fn collapses_artificial_repetition() {
        assert_eq!(normalize_text("be yyyblaaadeeesitosssxxxx"), "be ybladesitosx");
    }

    #[test]
    fn unifies_punctuation() {
        assert_eq!(normalize_text("Black Torch - S01E02"), "black torch s01e02");
    }
}
