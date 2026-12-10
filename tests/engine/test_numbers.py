from src.engine.numbers import exceeds_i64


def test_values_beyond_64_bits_are_spotted():
    assert not exceeds_i64(2**63 - 1, -(2**63 - 1))
    assert exceeds_i64(1000 * 150**8)
    assert exceeds_i64(100**10)
