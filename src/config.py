import os

EDGE_THRESHOLD = float(os.getenv("EDGE_THRESHOLD", "0.05"))

# Cities where GFS ensemble reliably matches ASOS resolution source (backtest GFS% ≥ 25%).
# Excludes cities where GFS grid diverges significantly from the WUnderground station used
# for Polymarket resolution (Seoul, Tokyo, Singapore, Buenos Aires, Miami, Moscow, etc.)
RELIABLE_CITIES: frozenset[str] = frozenset({
    "houston", "chicago", "atlanta", "denver", "dallas",
    "los angeles", "panama city", "paris", "amsterdam",
    "nyc", "new york", "london", "toronto",
})

# City name → (lat, lon, temperature_unit) — grid coords for GFS ensemble forecast
CITY_COORDS: dict[str, tuple[float, float, str]] = {
    "new york":     (40.7769,  -73.8740, "fahrenheit"),  # LaGuardia KLGA
    "nyc":          (40.7769,  -73.8740, "fahrenheit"),
    "paris":        (49.0097,    2.5479, "celsius"),     # CDG LFPG
    "toronto":      (43.6777,  -79.6248, "celsius"),     # Pearson CYYZ
    "denver":       (39.7173, -104.7517, "fahrenheit"),  # Buckley KBKF
    "dallas":       (32.8481,  -96.8512, "fahrenheit"),  # Love Field KDAL
    "amsterdam":    (52.3105,    4.7683, "celsius"),     # Schiphol EHAM
    "guangzhou":    (23.3924,  113.2988, "celsius"),     # Baiyun ZGGG
    "atlanta":      (33.6367,  -84.4281, "fahrenheit"),  # Hartsfield KATL
    "taipei":       (25.0694,  121.5526, "celsius"),     # Songshan RCSS
    "london":       (51.4775,   -0.4614, "celsius"),     # Heathrow EGLL
    "chicago":      (41.9742,  -87.9073, "fahrenheit"),  # O'Hare KORD
    "miami":        (25.7959,  -80.2870, "fahrenheit"),  # Miami Intl KMIA
    "los angeles":  (33.9425, -118.4081, "fahrenheit"),  # LAX KLAX
    "houston":      (29.9902,  -95.3368, "fahrenheit"),  # IAH KIAH
    "berlin":       (52.3667,   13.5033, "celsius"),     # BER EDDB
    "sydney":       (-33.9461, 151.1772, "celsius"),     # Kingsford YSSY
    "tokyo":        (35.5494,  139.7798, "celsius"),     # Haneda RJTT
    "dubai":        (25.2532,   55.3657, "celsius"),     # DXB OMDB
    "singapore":    (1.3644,   103.9915, "celsius"),     # Changi WSSS
    "seoul":        (37.4602,  126.4407, "celsius"),     # Incheon RKSI
    "chengdu":      (30.5785,  103.9473, "celsius"),     # ZUUU
    "manila":       (14.5086,  121.0197, "celsius"),     # Ninoy Aquino RPLL
    "ankara":       (39.9499,   32.6886, "celsius"),     # Esenboga LTAC
    "warsaw":       (52.1657,   20.9671, "celsius"),     # Chopin EPWA
    "milan":        (45.6306,    8.7231, "celsius"),     # Malpensa LIMC
    "cape town":    (-33.9648,  18.6017, "celsius"),     # FACT
    "panama city":  (9.0714,   -79.3836, "celsius"),     # Tocumen MPTO
    "chongqing":    (29.7197,  106.6419, "celsius"),     # ZUCK
    "moscow":       (55.9726,   37.4146, "celsius"),     # Sheremetyevo UUEE
    "buenos aires": (-34.8222, -58.5358, "celsius"),     # Ezeiza SAEZ
    "jeddah":       (21.6796,   39.1565, "celsius"),     # OEJN
}

# City name → ICAO code — ASOS stations matching WUnderground resolution source
CITY_ICAO: dict[str, str] = {
    "new york":     "KLGA",
    "nyc":          "KLGA",
    "paris":        "LFPG",
    "toronto":      "CYYZ",
    "denver":       "KDEN",
    "dallas":       "KDFW",
    "amsterdam":    "EHAM",
    "guangzhou":    "ZGGG",
    "atlanta":      "KATL",
    "taipei":       "RCTP",
    "london":       "EGLL",
    "chicago":      "KORD",
    "miami":        "KMIA",
    "los angeles":  "KLAX",
    "houston":      "KIAH",
    "berlin":       "EDDB",
    "sydney":       "YSSY",
    "tokyo":        "RJTT",
    "dubai":        "OMDB",
    "singapore":    "WSSS",
    "seoul":        "RKSI",
    "chengdu":      "ZUUU",
    "manila":       "RPLL",
    "ankara":       "LTAC",
    "warsaw":       "EPWA",
    "milan":        "LIMC",
    "cape town":    "FACT",
    "panama city":  "MPTO",
    "chongqing":    "ZUCK",
    "moscow":       "UUEE",
    "buenos aires": "SAEZ",
    "jeddah":       "OEJN",
}


def lookup_icao(city: str) -> str | None:
    city = city.lower()
    for key, icao in CITY_ICAO.items():
        if key in city or city in key:
            return icao
    return None
