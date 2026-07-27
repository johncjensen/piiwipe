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
