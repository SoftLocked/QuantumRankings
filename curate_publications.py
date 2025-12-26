import os
import requests
from typing import Optional, List, Dict, Any
import pandas as pd
import json
import time

INPUT = "quantum_author_affiliations_US_CA_no_dupes.csv"
OUTPUT = "quantum_author_pub_summary.csv"

DBLP_SPARQL = "https://sparql.dblp.org/sparql"
DBLP_AUTHOR_API = "https://dblp.org/search/author/api"

START_YEAR = 2015
END_YEAR = 2025

QUANTUM_VENUES = [
    "Q-DATA@SIGMOD",
    "QUASAR@HPDC",
    "Q-SE@ICSE",
    "TQC",
    "Quantum Mach. Intell.",
    "IET Quantum Commun.",
    "QCE",
    "QPL",
    "QSQW",
    "IQSOFT",
    "QSW",
    "ICQNM",
    "AIQxQIA@AI*IA",
    "Q-BATS",
    "QP4SE@ESEC/SIGSOFT FSE",
    "QSE-NE@SIGSOFT FSE",
    "QUANSWER",
    "Quantum Inf. Sci.",
    "Quantum",
    "QuantumComm",
    "QCQC",
    "Quantum Eng.",
    "Quantum Inf. Comput.",
    "Quantum Inf. Process.",
    "QI"
]

QUANTUM_KEYWORD_STEMS = [
    "quantum",
    "qubit",
    "hadamard",
    "entangle",
    "superpos", # superpose, superposition
    "measure",
    "unitary",
    "clifford",
    "pauli",
    "hamiltonian",
    "ground state",
    "ground-state",
    "spectral gap",
    "tensor network",
    "MPS",
    "PEPS",
    "boson sampling",
    "stabilizer code",
    "surface code",
    "BQP",
    "QMA",
    "QCMA",
    "QIP",
    "QSZK",
    "MIP*",
    "QMIP",
    "CHSH",
    "self-testing",
    "query complexity",
    "amplitude amplification",
    "amplitude estimation",
    "phase estimation",
    "block-encoding",
    "grover",
    "shor",
    "HHL"
]

def http_get_json(url: str, params: dict, timeout: int = 60) -> dict:
    r = requests.get(url, params=params, timeout=timeout, headers={"Accept": "application/json"})
    r.raise_for_status()
    return r.json()

def dblp_find_author_pid(name: str, max_hits: int = 10) -> Optional[str]:
    """
    Returns a DBLP author PID URL like https://dblp.org/pid/12/3456
    Picks the best candidate by exact name match if possible; else first hit.
    """
    data = http_get_json(DBLP_AUTHOR_API, {"q": name, "format": "json", "h": max_hits})
    hits = data.get("result", {}).get("hits", {}).get("hit", [])
    if not hits:
        return None

    # Normalize and pick best
    name_norm = " ".join(name.split()).lower()

    candidates = []
    for h in hits:
        info = h.get("info", {})
        author = info.get("author", "")
        url = info.get("url", "")  # canonical author page / PID url
        if author and url:
            candidates.append((author, url))

    if not candidates:
        return None

    # Prefer exact (case/space insensitive) match; else take first
    for author, url in candidates:
        if " ".join(author.split()).lower() == name_norm:
            return url

    return candidates[0][1]

def sparql_query(query: str) -> List[Dict[str, Any]]:
    """
    Run SPARQL and return list of bindings (dicts with 'value' keys).
    """
    r = requests.get(
        DBLP_SPARQL,
        params={"query": query, "format": "json"},
        timeout=60,
        headers={"Accept": "application/sparql-results+json"},
    )
    r.raise_for_status()
    return r.json()["results"]["bindings"]

def dblp_pubs_by_orcid(orcid_url: str) -> List[dict]:
    """
    Fetch publications for an author identified by ORCID in DBLP.
    Returns list of dicts with: title, venue, year, n_authors
    """
    q = f"""
        PREFIX dblp: <https://dblp.org/rdf/schema#>
        PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

        SELECT
        ?pub
        ?title
        (SAMPLE(?venue0) AS ?venue)
        ?year
        (COUNT(DISTINCT ?sig2) AS ?n_authors)
        WHERE {{
        ?pub dblp:hasSignature ?sig ;
            dblp:title ?title .

        # Identify the author via ORCID on the signature
        ?sig dblp:signatureOrcid <{orcid_url}> .

        # Count authors by counting signatures on the same publication
        ?pub dblp:hasSignature ?sig2 .

        # ----- Venue (prefer publishedIn literal; fallback to stream titles) -----
        OPTIONAL {{ ?pub dblp:publishedIn ?venueLit . }}
        OPTIONAL {{
            ?pub dblp:publishedInStream ?stream .
            OPTIONAL {{ ?stream dblp:primaryStreamTitle ?venueStream1 . }}
            OPTIONAL {{ ?stream dblp:streamTitle ?venueStream2 . }}
        }}
        BIND(COALESCE(?venueLit, ?venueStream1, ?venueStream2) AS ?venue0)

        # ----- Year (robust for journals + conferences) -----
        OPTIONAL {{ ?pub dblp:yearOfPublication ?yPub . }}
        OPTIONAL {{ ?pub dblp:yearOfEvent ?yEvt . }}
        BIND(COALESCE(?yPub, ?yEvt) AS ?year)
        BIND(xsd:integer(STR(?year)) AS ?y)
        FILTER (?y >= {START_YEAR} && ?y <= {END_YEAR})
        }}
        GROUP BY ?pub ?title ?year
        """
    rows = sparql_query(q)
    return _bindings_to_pubs(rows)

def dblp_pubs_by_pid(pid_url: str) -> List[dict]:
    """
    Fetch publications for a DBLP creator PID (e.g., https://dblp.org/pid/..).
    """
    q = f"""
        PREFIX dblp: <https://dblp.org/rdf/schema#>
        PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

        SELECT
        ?pub
        ?title
        (SAMPLE(?venue0) AS ?venue)
        ?year
        (COUNT(DISTINCT ?sig2) AS ?n_authors)
        WHERE {{
        ?pub dblp:hasSignature ?sig ;
            dblp:title ?title .

        # Identify the author via DBLP creator PID
        ?sig dblp:signatureCreator <{pid_url}> .

        # Count authors by counting signatures on the same publication
        ?pub dblp:hasSignature ?sig2 .

        # ----- Venue (prefer publishedIn literal; fallback to stream titles) -----
        OPTIONAL {{ ?pub dblp:publishedIn ?venueLit . }}
        OPTIONAL {{
            ?pub dblp:publishedInStream ?stream .
            OPTIONAL {{ ?stream dblp:primaryStreamTitle ?venueStream1 . }}
            OPTIONAL {{ ?stream dblp:streamTitle ?venueStream2 . }}
        }}
        BIND(COALESCE(?venueLit, ?venueStream1, ?venueStream2) AS ?venue0)

        # ----- Year (robust for journals + conferences) -----
        OPTIONAL {{ ?pub dblp:yearOfPublication ?yPub . }}
        OPTIONAL {{ ?pub dblp:yearOfEvent ?yEvt . }}
        BIND(COALESCE(?yPub, ?yEvt) AS ?year)
        BIND(xsd:integer(STR(?year)) AS ?y)
        FILTER (?y >= {START_YEAR} && ?y <= {END_YEAR})
        }}
        GROUP BY ?pub ?title ?year
        """
    rows = sparql_query(q)
    return _bindings_to_pubs(rows)

def _bindings_to_pubs(rows: List[dict]) -> List[dict]:
    out = []
    for b in rows:
        try:
            year = int(b["year"]["value"])
            n = int(b["n_authors"]["value"])
            venue = b.get("venue", {}).get("value", "")
            title = b.get("title", {}).get("value", "")
            out.append({"year": year, "venue": venue, "n_authors": n, "title": title})
        except Exception:
            continue
    return out

def is_irrelevant(title: str, venue: str) -> bool:
    if venue.strip().lower() == "corr":
        return True
    if venue.strip().lower() in [i.lower() for i in QUANTUM_VENUES]:
        #print('match 2: ', venue, title)
        return False
    if any(stem.lower() in title.strip().lower() for stem in QUANTUM_KEYWORD_STEMS):
        #print('match 3: ', venue, title)
        return False
    
    return True


# -------------------------
# Build publication summary
# -------------------------

def build_pub_summary(name: str, orcid_raw: str) -> List[List]:
    orcid = str(orcid_raw).strip()
    if orcid.lower() == "nan":
        orcid = ""

    orcid_summary = []
    name_summary = []

    if orcid:
        pubs = dblp_pubs_by_orcid(orcid)

        for p in pubs:
            if is_irrelevant(p["title"], p["venue"]):
                continue
            orcid_summary.append([p["year"], p["venue"], p["n_authors"]])
    
    pid = dblp_find_author_pid(name)
    if not pid:
        return []
    pubs = dblp_pubs_by_pid(pid)

    for p in pubs:
        if is_irrelevant(p["title"], p["venue"]):
            continue
        name_summary.append([p["year"], p["venue"], p["n_authors"]])
    
    if len(orcid_summary) > len(name_summary):
        orcid_summary.sort(key=lambda x: x[0])
        return orcid_summary
    else:
        name_summary.sort(key=lambda x: x[0])
        return name_summary

# -------------------------
# Main loop
# -------------------------

CHECKPOINT = 0

df = pd.read_csv(INPUT, keep_default_na=True)

if os.path.exists(OUTPUT):
    df_done = pd.read_csv(OUTPUT, keep_default_na=True)

    # Use a stable key — authorName is OK for now
    completed = set(df_done["authorName"].astype(str))

    # Keep already-written rows so we can keep appending
    rows_out = df_done.to_dict("records")

    print(f"Resuming from checkpoint: {len(completed)} authors already processed")
else:
    completed = set()
    rows_out = []
    print("Starting fresh")

start_time = time.perf_counter()
iteration_counter = 0

for i, row in enumerate(df.itertuples(index=False)):

    if i < CHECKPOINT:
        continue

    row_start_time = time.perf_counter()
    while True: # Timeout resilience
        try:
            pub_summary = build_pub_summary(row.authorName, row.orcid)
            if not pub_summary:
                break
            rows_out.append({
                "authorName": row.authorName,
                "affiliations": row.affiliations,
                "orcid": row.orcid,
                "pub_summary": json.dumps(pub_summary, ensure_ascii=False),
            })

            pd.DataFrame(rows_out).to_csv(OUTPUT, index=False)

            if (i % 20 == 0):
                time.sleep(0.3)
            
            break
        except Exception as e:
            print(e)
            print()
            print('sleeping for 10 seconds...')
            time.sleep(10)

    iteration_counter += 1
    print(f"Row {i}: Took {time.perf_counter() - row_start_time:.2f} seconds | {((4504-(CHECKPOINT+iteration_counter+1))*(time.perf_counter() - start_time)/iteration_counter)/60:.2f} minutes remaining")