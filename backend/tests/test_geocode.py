from app.services.geocode import normalize_result


def test_normalize_us_address():
    item = {
        "display_name": "1600 Pennsylvania Avenue NW, Washington, DC, USA",
        "lat": "38.89",
        "lon": "-77.03",
        "address": {
            "house_number": "1600",
            "road": "Pennsylvania Avenue NW",
            "city": "Washington",
            "state": "District of Columbia",
            "ISO3166-2-lvl4": "US-DC",
            "postcode": "20500",
            "country_code": "us",
        },
    }
    r = normalize_result(item)
    assert r["street"] == "1600 Pennsylvania Avenue NW"
    assert r["city"] == "Washington"
    assert r["state"] == "DC"
    assert r["zip"] == "20500"
    assert r["country"] == "US"
    assert "Pennsylvania" in r["label"]


def test_normalize_zip_plus_four():
    item = {
        "display_name": "x",
        "address": {
            "road": "Main St",
            "city": "Austin",
            "state": "Texas",
            "ISO3166-2-lvl4": "US-TX",
            "postcode": "78701-1234",
            "country_code": "us",
        },
    }
    r = normalize_result(item)
    assert r["zip"] == "78701"
    assert r["state"] == "TX"


def test_normalize_canadian_address():
    item = {
        "display_name": "100 Queen Street West, Toronto, ON, Canada",
        "lat": "43.65",
        "lon": "-79.38",
        "address": {
            "house_number": "100",
            "road": "Queen Street West",
            "city": "Toronto",
            "state": "Ontario",
            "ISO3166-2-lvl4": "CA-ON",
            "postcode": "M5H2N2",
            "country_code": "ca",
        },
    }
    r = normalize_result(item)
    assert r["street"] == "100 Queen Street West"
    assert r["city"] == "Toronto"
    assert r["state"] == "ON"
    assert r["zip"] == "M5H 2N2"
    assert r["country"] == "CA"


def test_normalize_quebec_province_name():
    item = {
        "display_name": "x",
        "address": {
            "road": "Rue Saint-Denis",
            "city": "Montréal",
            "state": "Québec",
            "postcode": "H2X 3K4",
            "country_code": "ca",
        },
    }
    r = normalize_result(item)
    assert r["state"] == "QC"
    assert r["country"] == "CA"
    assert r["zip"] == "H2X 3K4"


def test_normalize_bc_rural_area_d_roberts_creek():
    """Rural BC often comes back as electoral Area D (Place Name), not a city."""
    item = {
        "display_name": (
            "Gibb Road, Area D (Roberts Creek), Sunshine Coast Regional District, "
            "British Columbia, V0N 2W1, Canada"
        ),
        "lat": "49.42",
        "lon": "-123.63",
        "address": {
            "road": "Gibb Road",
            "municipality": "Area D (Roberts Creek)",
            "county": "Sunshine Coast Regional District",
            "state": "British Columbia",
            "ISO3166-2-lvl4": "CA-BC",
            "postcode": "V0N 2W1",
            "country_code": "ca",
            "country": "Canada",
        },
    }
    r = normalize_result(item)
    assert r["street"] == "Gibb Road"  # no house_number from Nominatim
    assert r["house_number"] == ""
    assert r["road"] == "Gibb Road"
    assert r["city"] == "Roberts Creek"  # not "Area D (Roberts Creek)"
    assert r["state"] == "BC"
    assert r["zip"] == "V0N 2W1"
    assert r["country"] == "CA"


def test_normalize_prefers_town_over_regional_district():
    item = {
        "display_name": "Main St, Squamish, BC",
        "address": {
            "road": "Main Street",
            "town": "Squamish",
            "county": "Squamish-Lillooet Regional District",
            "state": "British Columbia",
            "ISO3166-2-lvl4": "CA-BC",
            "country_code": "ca",
        },
    }
    r = normalize_result(item)
    assert r["city"] == "Squamish"
