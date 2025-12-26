import json
import pandas as pd
from collections import defaultdict


YEAR_START = 2015
YEAR_END = 2025

def calculate_author_score(pub_summary):
    """
    Calculate an author's score based on their publications.
    Each publication contributes 1/(author_count) to the total score.

    Args:
        pub_summary: List of [year, venue, author_count] triples

    Returns:
        float: The author's total score
    """
    if not pub_summary:
        return 0.0
    return sum(1.0 / pub[2] for pub in pub_summary)


def main():
    # Read the CSV file
    input_file = 'quantum_author_affiliations_US_CA_no_dupes_separated.csv'

    print(f"Reading data from {input_file}...")

    # Read CSV with pandas
    df = pd.read_csv(input_file)

    print(f"Processing {len(df)} authors...")

    # Parse string representations to actual lists (only pub_summary needs parsing now)
    df['pub_summary'] = df['pub_summary'].apply(lambda x: json.loads(x) if pd.notna(x) else [])

    # Calculate author scores
    df['score'] = df['pub_summary'].apply(calculate_author_score)

    # Use defaultdict for efficient aggregation
    universities = defaultdict(lambda: {'Score': 0.0, 'Authors': [], 'Country': None})

    # Process each author
    def process_author(row):
        author_name = row['authorName']
        author_score = row['score']
        university = row['university']
        country = row['country']

        # Only process if university and country are not null
        if pd.notna(university) and pd.notna(country):
            universities[university]['Score'] += author_score
            universities[university]['Authors'].append(author_name)
            universities[university]['Country'] = country  # Store country code

    df.apply(process_author, axis=1)

    # Convert defaultdict to regular dict
    universities = dict(universities)

    print(f"Processed {len(df)} authors")
    print(f"Found {len(universities)} universities")

    # Write results to JSON file
    output_file = 'university_scores.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(universities, f, indent=2, ensure_ascii=False)

    print(f"\nResults written to {output_file}")


    # Print all Indian universities
    print("\n\nAll US/CA Universities by Score:")
    indian_universities = [(name, data) for name, data in universities.items()]
    sorted_indian = sorted(indian_universities, key=lambda x: x[1]['Score'], reverse=True)

    # Print to console
    for i, (uni_name, data) in enumerate(sorted_indian, 1):
        print(f"{i}. {uni_name} ({data['Country']}): {data['Score']:.6f} (Authors: {len(data['Authors'])})")

    with open("allschools.txt", "w", encoding="utf-8") as f:
        for i, (uni_name, data) in enumerate(sorted_indian, 1):
            f.write(f"{i}. {uni_name} ({data['Country']}): {data['Score']:.6f} (Authors: {len(data['Authors'])})\n")


if __name__ == '__main__':
    main()