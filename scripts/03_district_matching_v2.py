"""
District Matching - NFHS-4 and Census 1991
Properly handles Stata value labels and duplicate district names
"""

import pandas as pd
import numpy as np
from pathlib import Path
import re
from rapidfuzz import fuzz, process

base_path = Path("c:/Users/anasa/Desktop/Thesis_DPEP")
data_path = base_path / "data"

print("="*80)
print("DISTRICT MATCHING: NFHS-4 and Census 1991")
print("="*80)

# =============================================================================
# STEP 1: Load NFHS-4 with proper label handling
# =============================================================================
print("\nSTEP 1: Loading NFHS-4...")

# Read state names (these convert properly)
nfhs_state = pd.read_stata(
    data_path / "IABR74DT" / "IABR74FL.DTA",
    columns=['v024'],
    convert_categoricals=True
)

# Read district codes
nfhs_dist = pd.read_stata(
    data_path / "IABR74DT" / "IABR74FL.DTA",
    columns=['sdistri', 'v024'],
    convert_categoricals=False
)

# Get value labels for sdistri
reader = pd.io.stata.StataReader(data_path / "IABR74DT" / "IABR74FL.DTA")
value_labels_dict = reader.value_labels()

# Manually decode sdistri (handling duplicates by keeping state context)
sdistri_labels = value_labels_dict.get('sdistri', {})

# Combine data
nfhs_dist['state_name'] = nfhs_state['v024']

# Map district codes to names
nfhs_dist['district_name'] = nfhs_dist['sdistri'].map(sdistri_labels)

# Get unique combinations
nfhs_unique = nfhs_dist[['sdistri', 'state_name', 'district_name']].drop_duplicates()

print(f"  Total unique districts: {len(nfhs_unique)}")
print("\n  Sample NFHS districts:")
print(nfhs_unique.head(15)[['state_name', 'district_name']])

# =============================================================================
# STEP 2: Load Census 1991
# =============================================================================
print("\n" + "="*80)
print("STEP 2: Loading Census 1991...")

census = pd.read_stata(data_path / "pca_census91_st_dist.dta")
print(f"  Total records: {len(census)}")
print("\n  Sample Census dtname:")
print(census['dtname'].head(20).tolist())

# Census structure: first row per state is state name, rest are districts
# Need to parse this structure
census_parsed = []
current_state = None

for idx, row in census.iterrows():
    name = row['dtname']

    # Check if this is a state name (all caps, matches known states)
    if name.isupper() and len(name.split()) <= 3:
        # Likely a state name
        current_state = name
    else:
        # This is a district
        if current_state:
            census_parsed.append({
                'state_name': current_state,
                'district_name': name,
                'dtname': row['dtname'],
                'census_idx': idx
            })

census_districts = pd.DataFrame(census_parsed)
print(f"\n  Parsed districts: {len(census_districts)}")
print("\n  Sample parsed:")
print(census_districts.head(15))

# =============================================================================
# STEP 3: Clean names
# =============================================================================
print("\n" + "="*80)
print("STEP 3: Cleaning names...")

def clean_name(name):
    if pd.isna(name):
        return ""
    name = str(name).lower().strip()
    name = re.sub(r'[.,\-()&:]', ' ', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name

# Clean NFHS
nfhs_unique['state_clean'] = nfhs_unique['state_name'].apply(clean_name)
nfhs_unique['district_clean'] = nfhs_unique['district_name'].apply(clean_name)
nfhs_unique['composite'] = nfhs_unique['state_clean'] + " " + nfhs_unique['district_clean']

# Clean Census
census_districts['state_clean'] = census_districts['state_name'].apply(clean_name)
census_districts['district_clean'] = census_districts['district_name'].apply(clean_name)
census_districts['composite'] = census_districts['state_clean'] + " " + census_districts['district_clean']

print(f"  NFHS cleaned: {len(nfhs_unique)}")
print(f"  Census cleaned: {len(census_districts)}")

# =============================================================================
# STEP 4: Exact Matching
# =============================================================================
print("\n" + "="*80)
print("STEP 4: Exact matching...")

# Match on composite (state + district)
matched = nfhs_unique.merge(
    census_districts[['composite', 'state_name', 'district_name', 'census_idx']],
    on='composite',
    how='left',
    suffixes=('_nfhs', '_census')
)

matched['matched'] = ~matched['census_idx'].isna()
matched['match_type'] = matched['matched'].apply(lambda x: 'exact' if x else None)

n_exact = matched['matched'].sum()
print(f"  Exact matches (composite): {n_exact} ({n_exact/len(nfhs_unique)*100:.1f}%)")

# Try state + district separately for unmatched
unmatched = matched[~matched['matched']].copy()
if len(unmatched) > 0:
    unmatched_districts = unmatched.merge(
        census_districts[['state_clean', 'district_clean', 'state_name', 'district_name', 'census_idx']],
        on=['state_clean', 'district_clean'],
        how='left',
        suffixes=('', '_match2')
    )

    newly_matched = ~unmatched_districts['census_idx_match2'].isna()
    n_newly = newly_matched.sum()
    print(f"  Additional state+district matches: {n_newly}")

    # Update main matched dataframe
    for idx in unmatched_districts[newly_matched].index:
        if idx in matched.index:
            matched.loc[idx, 'state_name_census'] = unmatched_districts.loc[idx, 'state_name_match2']
            matched.loc[idx, 'district_name_census'] = unmatched_districts.loc[idx, 'district_name_match2']
            matched.loc[idx, 'census_idx'] = unmatched_districts.loc[idx, 'census_idx_match2']
            matched.loc[idx, 'matched'] = True
            matched.loc[idx, 'match_type'] = 'exact'

n_total_exact = matched['matched'].sum()
print(f"  Total exact matches: {n_total_exact} ({n_total_exact/len(nfhs_unique)*100:.1f}%)")

# =============================================================================
# STEP 5: Fuzzy Matching
# =============================================================================
print("\n" + "="*80)
print("STEP 5: Fuzzy matching for unmatched...")

unmatched_final = matched[~matched['matched']].copy()
n_unmatched = len(unmatched_final)
print(f"  Unmatched: {n_unmatched}")

if n_unmatched > 0:
    # Create lookup
    census_lookup = census_districts.set_index('composite')

    for idx, row in unmatched_final.iterrows():
        nfhs_comp = row['composite']

        # Find best fuzzy match
        result = process.extractOne(
            nfhs_comp,
            census_districts['composite'].tolist(),
            scorer=fuzz.token_sort_ratio
        )

        if result and result[1] >= 75:  # 75% threshold
            best_match = result[0]
            score = result[1]

            # Get census info
            census_info = census_lookup.loc[best_match]

            matched.loc[idx, 'state_name_census'] = census_info['state_name']
            matched.loc[idx, 'district_name_census'] = census_info['district_name']
            matched.loc[idx, 'census_idx'] = census_info['census_idx']
            matched.loc[idx, 'matched'] = True
            matched.loc[idx, 'match_type'] = 'fuzzy'
            matched.loc[idx, 'similarity'] = score

        if unmatched_final.index.get_loc(idx) % 10 == 0:
            print(f"    Processed {unmatched_final.index.get_loc(idx) + 1}/{n_unmatched}...", end='\r')

    print(f"    Processed {n_unmatched}/{n_unmatched}... Done!")

# =============================================================================
# STEP 6: Create Final Concordance
# =============================================================================
print("\n" + "="*80)
print("STEP 6: Creating concordance...")

matched['match_status'] = matched['matched'].apply(
    lambda x: 'Matched' if x else 'Not Matched'
)

# Summary
print("\nMATCHING SUMMARY:")
print("-" * 80)
print(matched['match_status'].value_counts())
print()
print(f"Match rate: {matched['matched'].sum() / len(matched) * 100:.1f}%")
print("By match type:")
print(matched[matched['matched']]['match_type'].value_counts())

# =============================================================================
# STEP 7: Save
# =============================================================================
print("\n" + "="*80)
print("STEP 7: Saving outputs...")

# Prepare final concordance
concordance = matched[[
    'sdistri', 'state_name_nfhs', 'district_name',
    'state_name_census', 'district_name_census',
    'match_status', 'match_type'
]].copy()

concordance.columns = [
    'sdistri_code', 'nfhs_state', 'nfhs_district',
    'census_state', 'census_district',
    'match_status', 'match_type'
]

# Save CSV
csv_path = data_path / "district_concordance_preliminary.csv"
concordance.to_csv(csv_path, index=False)
print(f"  Saved: {csv_path}")

# Save Stata
try:
    dta_path = data_path / "district_concordance_preliminary.dta"
    concordance_dta = concordance.copy()
    # Fill NaN with empty strings for Stata
    concordance_dta = concordance_dta.fillna("")
    concordance_dta.to_stata(dta_path, write_index=False)
    print(f"  Saved: {dta_path}")
except Exception as e:
    print(f"  Warning: Could not save .dta file: {e}")

# Show unmatched
unmatched_final = concordance[concordance['match_status'] == 'Not Matched']
if len(unmatched_final) > 0:
    print(f"\n  Unmatched districts: {len(unmatched_final)}")
    print(unmatched_final[['nfhs_state', 'nfhs_district']].head(20))

print("\n" + "="*80)
print("MATCHING COMPLETE!")
print("="*80)
