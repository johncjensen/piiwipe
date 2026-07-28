from app.services.markets import (
    broker_matches_profile,
    broker_market_countries,
    normalize_country_code,
)


class _Broker:
    def __init__(self, countries):
        self.countries_json = countries


def test_normalize_country_aliases():
    assert normalize_country_code("usa") == "US"
    assert normalize_country_code("Canada") == "CA"
    assert normalize_country_code("ca") == "CA"
    assert normalize_country_code("") is None


def test_broker_empty_matches_all():
    b = _Broker([])
    assert broker_market_countries(b) == set()
    assert broker_matches_profile(b, {"US"})
    assert broker_matches_profile(b, {"CA"})
    assert broker_matches_profile(b, set())


def test_broker_us_only():
    b = _Broker(["US"])
    assert broker_matches_profile(b, {"US"})
    assert not broker_matches_profile(b, {"CA"})
    assert broker_matches_profile(b, set())  # no profile markets → all brokers


def test_broker_ca_only():
    b = _Broker(["CA"])
    assert broker_matches_profile(b, {"CA"})
    assert not broker_matches_profile(b, {"US"})
    assert broker_matches_profile(b, {"US", "CA"})


def test_broker_multi_market():
    b = _Broker(["US", "CA"])
    assert broker_matches_profile(b, {"US"})
    assert broker_matches_profile(b, {"CA"})
