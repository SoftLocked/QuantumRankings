import time
import requests

ENDPOINT = "https://sparql.dblp.org/sparql"

YEAR_MIN = 2024
YEAR_MAX = 2025

# Streams with NO title filter
QUANTUM_STREAMS = [
    
    "https://dblp.org/streams/conf/tqc",                # TQC
    "https://dblp.org/streams/conf/q-data",             # Q-DATA
    "https://dblp.org/streams/conf/quasar",             # QUASAR
    "https://dblp.org/streams/conf/icse-qse",           # Q-SE
    "https://dblp.org/streams/conf/qce",                # QCE
    "https://dblp.org/streams/conf/iqsoft",             # IQSOFT
    "https://dblp.org/streams/conf/qsw",                # QSW
    "https://dblp.org/streams/conf/aiqxqia",            # AIQxQIA
    "https://dblp.org/streams/conf/qse-ne",             # QSE-NE
    "https://dblp.org/streams/conf/aiqxqia",             # AIQxQIA

    "https://dblp.org/streams/journals/qmi",            # Quantum Machine Intelligence
    "https://dblp.org/streams/journals/qe",             # Quantum Engineering
    "https://dblp.org/streams/journals/quantum",        # Quantum
    "https://dblp.org/streams/journals/qic",            # Quantum Information & Computation
    "https://dblp.org/streams/journals/qip",            # Quantum Information Processing
    "https://dblp.org/streams/journals/iet-qtc",        # IET Quantum Communication

    
]

# Streams with title filter: include only papers whose title contains "quantum" (case-insensitive)
TCS_STREAMS = [
    "https://dblp.org/streams/conf/innovations",    # ITCS
    "https://dblp.org/streams/conf/stoc",           # STOC
    "https://dblp.org/streams/conf/focs",           # FOCS
    "https://dblp.org/streams/conf/soda",           # SODA
    "https://dblp.org/streams/conf/compgeom",       # SODA
]

TITLE_KEYWORD_REGEX = "quantum"  # simple + messy, as you intended

QUERY_TEMPLATE = """
PREFIX dblp: <https://dblp.org/rdf/schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT DISTINCT ?authorName ?orcid
WHERE {{
  {{
    # 1) Everyone who published in quantum streams
    VALUES ?stream {{ {quantum_streams} }}
    ?pub dblp:publishedInStream ?stream ;
        dblp:yearOfPublication ?year ;
        dblp:hasSignature ?sig .
    BIND(xsd:integer(STR(?year)) AS ?y)
    FILTER (?y >= {year_min} && ?y <= {year_max}) .

    ?sig dblp:signatureCreator ?author ;
         dblp:signatureDblpName ?authorName .

    OPTIONAL {{ ?sig dblp:signatureOrcid ?sigOrcid . }}
    OPTIONAL {{ ?author dblp:orcid ?creatorOrcid . }}
    BIND(COALESCE(?sigOrcid, ?creatorOrcid) AS ?orcid)
  }}
  UNION
  {{
    # 2) Everyone who published in TCS streams *with "quantum" in the title
    VALUES ?stream {{ {tcs_streams} }}
    ?pub dblp:publishedInStream ?stream ;
         dblp:title ?title ;
         dblp:yearOfPublication ?year ;
         dblp:hasSignature ?sig .
    BIND(xsd:integer(STR(?year)) AS ?y)
    FILTER (?y >= {year_min} && ?y <= {year_max}) .
    FILTER regex(?title, "{title_regex}", "i") .
    ?sig dblp:signatureCreator ?author ;
         dblp:signatureDblpName ?authorName .
        
    OPTIONAL {{ ?sig dblp:signatureOrcid ?sigOrcid . }}
    OPTIONAL {{ ?author dblp:orcid ?creatorOrcid . }}
    BIND(COALESCE(?sigOrcid, ?creatorOrcid) AS ?orcid)
  }}
}}
ORDER BY LCASE(STR(?authorName))
LIMIT {limit}
OFFSET {offset}
"""

def fetch_all_authors(limit=10000, sleep_s=0.2, out_csv="quantum_authors.csv"):
    quantum_streams = " ".join(f"<{s}>" for s in QUANTUM_STREAMS)
    tcs_streams = " ".join(f"<{s}>" for s in TCS_STREAMS)

    offset = 0
    rows = []
    while True:
        q = QUERY_TEMPLATE.format(
            quantum_streams=quantum_streams,
            tcs_streams=tcs_streams,
            title_regex=TITLE_KEYWORD_REGEX.replace('"', '\\"'),
            limit=limit,
            offset=offset,
            year_min=YEAR_MIN,
            year_max=YEAR_MAX
        )
        r = requests.get(
            ENDPOINT,
            params={"query": q},
            headers={"Accept": "text/csv"},
            timeout=60,
        )
        r.raise_for_status()

        lines = [ln for ln in r.text.splitlines() if ln.strip()]
        if len(lines) <= 1:  # header only
            break

        # First line is CSV header: authorName,orcid
        chunk = lines[1:]
        rows.extend(chunk)

        offset += limit
        time.sleep(sleep_s)

    # Dedup again defensively (SPARQL DISTINCT should already do this).
    rows = sorted(set(rows), key=lambda s: s.lower())

    with open(out_csv, "w", encoding="utf-8") as f:
        f.write("authorName,orcid\n")
        for row in rows:
            f.write(row + "\n")

    print(f"Wrote {len(rows)} unique authors to {out_csv}")

if __name__ == "__main__":
    fetch_all_authors()