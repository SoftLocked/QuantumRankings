import pandas as pd
import re
import json

INPUT = "quantum_author_affiliations.csv"
OUTPUT = "quantum_author_affiliations_clean.csv"

######################################################################
# Read CSV
######################################################################

df = pd.read_csv(
    INPUT,
    dtype={"authorName": str, "affiliations": str, "orcid": str},
    keep_default_na=False,
)

######################################################################
# Filter US/Canada affiliations only
######################################################################

def filter_us_canada_affiliations(affil_str: str) -> str:
    """
    Parse affiliations JSON string and keep only US and Canada (CA) institutions.
    Returns filtered affiliations as JSON string, or empty list if no US/CA affiliations.
    """
    if not affil_str or affil_str.strip() == "":
        return "[]"

    try:
        # Parse the affiliations string as JSON
        affiliations = json.loads(affil_str)

        # Filter to keep only US and CA affiliations
        us_canada_affiliations = [
            aff for aff in affiliations
            if len(aff) >= 2 and aff[1] in ["US", "CA"]
        ]

        return json.dumps(us_canada_affiliations)
    except (json.JSONDecodeError, Exception):
        return "[]"

# Apply filtering to all rows
df["affiliations"] = df["affiliations"].apply(filter_us_canada_affiliations)

# Remove authors with no US/Canada affiliations
df = df[df["affiliations"] != "[]"].reset_index(drop=True)

######################################################################
# Remove Duplicate Names
######################################################################

def first_word(name: str) -> str:
    return name.strip().split()[0].lower()

def last_word(name: str) -> str:
    return name.strip().split()[-1].lower()

def has_orcid(v: str) -> bool:
    return bool((v or "").strip())

def is_clean_utf8(name: str) -> bool:
    """
    Reject names with Unicode replacement characters or
    names that fail a strict UTF-8 round-trip.
    """
    if not name:
        return False

    # Replacement character indicates decode failure upstream
    if "\ufffd" in name:
        return False

    try:
        name.encode("utf-8").decode("utf-8")
    except UnicodeError:
        return False

    return True

drop = set()

i = 0
while i < len(df) - 1:
    if i in drop:
        i += 1
        continue

    j = i + 1
    # "Consecutive pair" among remaining rows: skip rows already marked for drop
    while j < len(df) and j in drop:
        j += 1
    if j >= len(df):
        break
    
    # UTF-8 cleanliness check
    if not is_clean_utf8(df.at[j, "authorName"]):
        #drop.add(j)
        continue

    a = df.at[i, "authorName"]
    b = df.at[j, "authorName"]

    fi, li = first_word(a), last_word(a)
    fj, lj = first_word(b), last_word(b)

    match = (fi == fj) and (li == lj)

    if match:

        print(fi, li)
        print(fj, lj)
        print()

        oi = has_orcid(df.at[i, "orcid"])
        oj = has_orcid(df.at[j, "orcid"])

        if oi and not oj:
            drop.add(j)
        elif oj and not oi:
            drop.add(i)
            i = j  # advance because i was dropped
        else:
            drop.add(j)  # tie-break: keep earlier row
        # keep i as-is if it wasn't dropped, and compare it against the next surviving row
    else:
        i = j

print(drop)

df_out = df.drop(index=sorted(drop)).reset_index(drop=True)
df_out.to_csv(OUTPUT, index=False)