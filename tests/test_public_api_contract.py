from __future__ import annotations

import inspect

import pypva


def test_public_api_contract_symbols_are_stable() -> None:
    # This is the deliberately supported surface (see docs/public_api.md).
    expected = {
        "__api_version__",
        "__version__",
        "ConfigError",
        "PVAConfig",
        "PVAResult",
        "RunMetadata",
        "expected_growth_rate",
        "load_config",
        "run",
        "validate_config",
        "write_outputs",
    }
    assert hasattr(pypva, "__all__")
    assert set(pypva.__all__) == expected
    for name in expected:
        assert hasattr(pypva, name)


def test_public_api_contract_signatures_are_compatible() -> None:
    run_sig = inspect.signature(pypva.run)
    assert "seed" in run_sig.parameters
    assert "workers" in run_sig.parameters
    assert run_sig.parameters["seed"].kind is inspect.Parameter.KEYWORD_ONLY
    assert run_sig.parameters["workers"].kind is inspect.Parameter.KEYWORD_ONLY

    write_sig = inspect.signature(pypva.write_outputs)
    assert "overwrite" in write_sig.parameters
    assert "make_plots" in write_sig.parameters
    assert write_sig.parameters["overwrite"].kind is inspect.Parameter.KEYWORD_ONLY
    assert write_sig.parameters["make_plots"].kind is inspect.Parameter.KEYWORD_ONLY
