import json
import pandas as pd


def main():
    # Read the CSV file
    input_file = 'quantum_author_affiliations_US_CA_no_dupes.csv'
    output_file = 'quantum_author_affiliations_US_CA_no_dupes_separated.csv'

    print(f"Reading data from {input_file}...")
    df = pd.read_csv(input_file)

    print(f"Processing {len(df)} rows...")

    # Parse the affiliation column and extract university and country
    # Format is: "[[\"University Name\", \"Country Code\"]]"
    def extract_affiliation(affiliation_str):
        if pd.isna(affiliation_str):
            return pd.Series({'university': None, 'country': None})

        try:
            # Parse the JSON string
            affiliation_list = json.loads(affiliation_str)
            # Extract the first (and only) affiliation
            university = affiliation_list[0][0]
            country = affiliation_list[0][1]
            return pd.Series({'university': university, 'country': country})
        except (json.JSONDecodeError, IndexError, TypeError) as e:
            print(f"Error parsing affiliation: {affiliation_str}, Error: {e}")
            return pd.Series({'university': None, 'country': None})

    # Apply the extraction function
    df[['university', 'country']] = df['affiliation'].apply(extract_affiliation)

    # Drop the original affiliation column
    df = df.drop(columns=['affiliation'])

    # Reorder columns to have university and country after authorName, keeping all other columns
    # Expected order: authorName, university, country, orcid (and any other columns)
    base_cols = ['authorName', 'university', 'country']
    other_cols = [col for col in df.columns if col not in base_cols]
    df = df[base_cols + other_cols]

    # Save to new CSV file
    df.to_csv(output_file, index=False)

    print(f"Successfully processed {len(df)} rows")
    print(f"Output saved to {output_file}")
    print(f"\nFirst few rows:")
    print(df.head())

    # Show some statistics
    print(f"\nUnique universities: {df['university'].nunique()}")
    print(f"Unique countries: {df['country'].nunique()}")
    print(f"Country distribution:")
    print(df['country'].value_counts())


if __name__ == '__main__':
    main()
