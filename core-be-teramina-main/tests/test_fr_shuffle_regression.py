import numpy as np

from teramina.formulas.feed.fr_main_formula import generate_random_array


def test_generate_random_array_returns_an_array_with_requested_sum():
    result = generate_random_array(max_sum=10.0, max_length=7)

    assert isinstance(result, np.ndarray)
    assert result.shape == (7,)
    assert abs(result.sum() - 10.0) < 1e-9
    assert np.all(result >= 0)
