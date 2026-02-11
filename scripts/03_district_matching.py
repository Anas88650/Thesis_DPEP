"""
Project: DPEP and Child Development - Replication
Purpose: Efficient name-based fuzzy matching of NFHS-4 and Census 1991 districts
Author: Claude Code
Date: 2026-02-10
"""

import pandas as pd
import numpy as np
from pathlib import Path
import re
from difflib import SequenceMatcher
from rapidfuzz import fuzz, process
import warnings
warnings.filterwarnings('ignore')

# Set paths
base_path = Path("c:/Users/anasa/Desktop/Thesis_DPEP")
data_path = base_path / "data"
results_path = base_path / "results"

print("="*80)
print("DISTRICT MATCHING: NFHS-4 and Census 1991")
print("="*80)

# =============================================================================
# STEP 1: Load and extract NFHS-4 districts
# =============================================================================
print("\nSTEP 1: Loading NFHS-4 data...")

nfhs_path = data_path / "IABR74DT" / "IABR74FL.DTA"

# Read with value labels
reader = pd.io.stata.StataReader(nfhs_path)
value_labels = reader.value_labels()
nfhs = pd.read_stata(nfhs_path, columns=['sdistri', 'v024'], convert_categoricals=False)

print(f"  Total observations: {len(nfhs):,}")

# Get unique districts
nfhs_districts = nfhs[['sdistri', 'v024']].drop_duplicates().copy()

# Decode using value labels
if 'sdistri' in value_labels:
    nfhs_districts['district_nfhs_raw'] = nfhs_districts['sdistri'].map(value_labels['sdistri'])
else:
    nfhs_districts['district_nfhs_raw'] = nfhs_districts['sdistri'].astype(str)

if 'v024' in value_labels:
    nfhs_districts['state_nfhs_raw'] = nfhs_districts['v024'].map(value_labels['v024'])
else:
    nfhs_districts['state_nfhs_raw'] = nfhs_districts['v024'].astype(str)

print(f"  Unique districts: {len(nfhs_districts):,}")

# =============================================================================
# STEP 2: Load Census 1991 districts
# =============================================================================
print("\nSTEP 2: Loading Census 1991 data...")

census_path = data_path / "pca_census91_st_dist.dta"
census = pd.read_stata(census_path)

print(f"  Total districts: {len(census):,}")
print(f"  Columns: {list(census.columns)}")

# =============================================================================
# STEP 3: Clean and standardize names
# =============================================================================
print("\nSTEP 3: Cleaning and standardizing names...")

def clean_name(name):
    """Standardize district/state names for matching"""
    if pd.isna(name):
        return ""

    name = str(name).lower()

    # Remove punctuation
    name = re.sub(r'[.,\-()&]', ' ', name)

    # Replace & with 'and'
    name = name.replace('&', 'and')

    # Remove extra spaces
    name = re.sub(r'\s+', ' ', name).strip()

    return name

# Clean NFHS names (raw names already created above)
nfhs_districts['district_clean'] = nfhs_districts['district_nfhs_raw'].apply(clean_name)
nfhs_districts['state_clean'] = nfhs_districts['state_nfhs_raw'].apply(clean_name)
nfhs_districts['composite_clean'] = nfhs_districts['state_clean'] + " " + nfhs_districts['district_clean']

# Clean Census names
census['census_name_raw'] = census['dtname'].astype(str)
census['census_name_clean'] = census['census_name_raw'].apply(clean_name)

print(f"  NFHS districts cleaned: {len(nfhs_districts)}")
print(f"  Census districts cleaned: {len(census)}")

# =============================================================================
# STEP 4: Exact matching
# =============================================================================
print("\nSTEP 4: Attempting exact matches...")

# Try exact match on composite name
exact_matches = nfhs_districts.merge(
    census[['census_name_clean', 'census_name_raw']],
    left_on='composite_clean',
    right_on='census_name_clean',
    how='left',
    indicator=True
)

n_exact_composite = (exact_matches['_merge'] == 'both').sum()
print(f"  Exact matches (composite): {n_exact_composite} ({n_exact_composite/len(nfhs_districts)*100:.1f}%)")

# For unmatched, try district name only
unmatched = exact_matches[exact_matches['_merge'] == 'left_only'].copy()

district_matches = unmatched.merge(
    census[['census_name_clean', 'census_name_raw']],
    left_on='district_clean',
    right_on='census_name_clean',
    how='left',
    suffixes=('', '_dist'),
    indicator='_merge2'
)

n_exact_district = (district_matches['_merge2'] == 'both').sum()
print(f"  Additional matches (district only): {n_exact_district}")
print(f"  Total exact matches: {n_exact_composite + n_exact_district} ({(n_exact_composite + n_exact_district)/len(nfhs_districts)*100:.1f}%)")

# Consolidate exact matches
exact_matches['census_match'] = exact_matches['census_name_raw']
exact_matches['match_type'] = 'exact_composite'
exact_matches.loc[exact_matches['_merge'] == 'left_only', 'census_match'] = None
exact_matches.loc[exact_matches['_merge'] == 'left_only', 'match_type'] = None

# Update with district-only matches
district_match_idx = district_matches['_merge2'] == 'both'
for idx in district_matches[district_match_idx].index:
    orig_idx = unmatched.index[unmatched.index == idx][0] if idx in unmatched.index else None
    if orig_idx is not None and orig_idx in exact_matches.index:
        exact_matches.loc[orig_idx, 'census_match'] = district_matches.loc[idx, 'census_name_raw_dist']
        exact_matches.loc[orig_idx, 'match_type'] = 'exact_district_only'

# =============================================================================
# STEP 5: Fuzzy matching for unmatched
# =============================================================================
print("\nSTEP 5: Fuzzy matching for unmatched districts...")

unmatched_mask = exact_matches['census_match'].isna()
n_unmatched = unmatched_mask.sum()
print(f"  Unmatched districts: {n_unmatched}")

if n_unmatched > 0:
    # Create census lookup list
    census_names = census['census_name_clean'].tolist()
    census_names_raw = census['census_name_raw'].tolist()
    census_lookup = dict(zip(census_names, census_names_raw))

    fuzzy_results = []

    for idx, row in exact_matches[unmatched_mask].iterrows():
        nfhs_name = row['composite_clean']

        # Find best match using fuzzy matching
        match_result = process.extractOne(
            nfhs_name,
            census_names,
            scorer=fuzz.token_sort_ratio
        )

        if match_result:
            best_match_clean, score, _ = match_result
            best_match_raw = census_lookup[best_match_clean]

            fuzzy_results.append({
                'index': idx,
                'census_match_fuzzy': best_match_raw,
                'similarity_score': score,
                'match_type': 'fuzzy'
            })

        if len(fuzzy_results) % 10 == 0:
            print(f"    Processed {len(fuzzy_results)}/{n_unmatched}...", end='\r')

    print(f"    Processed {len(fuzzy_results)}/{n_unmatched}... Done!")

    # Apply fuzzy matches
    fuzzy_df = pd.DataFrame(fuzzy_results)
    if len(fuzzy_df) > 0:
        fuzzy_df.set_index('index', inplace=True)

        for idx, row in fuzzy_df.iterrows():
            if idx in exact_matches.index:
                if row['similarity_score'] >= 70:  # Only accept matches with 70%+ similarity
                    exact_matches.loc[idx, 'census_match'] = row['census_match_fuzzy']
                    exact_matches.loc[idx, 'match_type'] = row['match_type']
                    exact_matches.loc[idx, 'similarity_score'] = row['similarity_score']

# =============================================================================
# STEP 6: Create match status
# =============================================================================
print("\nSTEP 6: Creating match status...")

exact_matches['match_status'] = 'Not Matched'
exact_matches.loc[exact_matches['match_type'] == 'exact_composite', 'match_status'] = 'Exact Match'
exact_matches.loc[exact_matches['match_type'] == 'exact_district_only', 'match_status'] = 'Exact Match'
exact_matches.loc[exact_matches['match_type'] == 'fuzzy', 'match_status'] = 'Fuzzy Match - REVIEW'

# =============================================================================
# STEP 7: Create final concordance
# =============================================================================
print("\nSTEP 7: Creating concordance file...")

# Ensure similarity_score exists
if 'similarity_score' not in exact_matches.columns:
    exact_matches['similarity_score'] = np.nan

concordance = exact_matches[[
    'sdistri', 'district_nfhs_raw', 'state_nfhs_raw',
    'composite_clean', 'census_match', 'match_status', 'match_type', 'similarity_score'
]].copy()

concordance = concordance.sort_values(['match_status', 'state_nfhs_raw', 'district_nfhs_raw'])

# =============================================================================
# STEP 8: Summary statistics
# =============================================================================
print("\n" + "="*80)
print("MATCHING SUMMARY")
print("="*80)

summary = concordance['match_status'].value_counts()
print(summary)
print()

n_total = len(concordance)
n_exact = (concordance['match_status'] == 'Exact Match').sum()
n_fuzzy = (concordance['match_status'] == 'Fuzzy Match - REVIEW').sum()
n_unmatched = (concordance['match_status'] == 'Not Matched').sum()

print(f"Total NFHS-4 districts: {n_total}")
print(f"Exact matches: {n_exact} ({n_exact/n_total*100:.1f}%)")
print(f"Fuzzy matches (need review): {n_fuzzy} ({n_fuzzy/n_total*100:.1f}%)")
print(f"Not matched: {n_unmatched} ({n_unmatched/n_total*100:.1f}%)")
print("="*80)

# =============================================================================
# STEP 9: Save outputs
# =============================================================================
print("\nSTEP 9: Saving outputs...")

# Save as CSV
csv_path = data_path / "district_concordance_preliminary.csv"
concordance.to_csv(csv_path, index=False)
print(f"  Saved: {csv_path}")

# Save as Stata .dta
dta_path = data_path / "district_concordance_preliminary.dta"
concordance.to_stata(dta_path, write_index=False)
print(f"  Saved: {dta_path}")

# Save unmatched for review
unmatched_concordance = concordance[concordance['match_status'] == 'Not Matched']
if len(unmatched_concordance) > 0:
    unmatched_path = data_path / "unmatched_districts.csv"
    unmatched_concordance.to_csv(unmatched_path, index=False)
    print(f"  Saved unmatched: {unmatched_path}")

    print("\n" + "-"*80)
    print("UNMATCHED DISTRICTS (sample):")
    print("-"*80)
    print(unmatched_concordance[['state_nfhs_raw', 'district_nfhs_raw']].head(20).to_string(index=False))

# Save fuzzy matches for review
fuzzy_concordance = concordance[concordance['match_status'] == 'Fuzzy Match - REVIEW']
if len(fuzzy_concordance) > 0:
    fuzzy_path = data_path / "fuzzy_matches_review.csv"
    fuzzy_concordance.to_csv(fuzzy_path, index=False)
    print(f"  Saved fuzzy matches: {fuzzy_path}")

    print("\n" + "-"*80)
    print("FUZZY MATCHES FOR REVIEW (sample):")
    print("-"*80)
    print(fuzzy_concordance[['state_nfhs_raw', 'district_nfhs_raw', 'census_match', 'similarity_score']].head(20).to_string(index=False))

print("\n" + "="*80)
print("MATCHING COMPLETE!")
print("="*80)
