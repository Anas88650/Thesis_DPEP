"""
Script  : 05_merge_census_nfhs.py
Purpose : Merge Census 1991 district-level data with NFHS-4 birth recode data
Inputs  : data/IABR74DT/IABR74FL.DTA, data/pca_census91_st_dist.dta
Outputs : data/district_concordance_final.dta, data/nfhs_census_merged.dta
"""

import pandas as pd
import numpy as np
from pathlib import Path
import re
from rapidfuzz import fuzz, process
import warnings
warnings.filterwarnings('ignore')

BASE = Path("c:/Users/anasa/Desktop/Thesis_DPEP")
DATA = BASE / "data"
NFHS_PATH = DATA / "IABR74DT" / "IABR74FL.DTA"
CENSUS_PATH = DATA / "pca_census91_st_dist.dta"

print("=" * 70)
print("MERGE: Census 1991 x NFHS-4 at District Level")
print("=" * 70)

# ─────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────

# NFHS state  →  Census 1991 parent state (state bifurcations post-1991)
STATE_MAP = {
    'chhattisgarh': 'madhya pradesh',   # carved from MP in 2000
    'jharkhand':    'bihar',            # carved from Bihar in 2000
    'uttarakhand':  'uttar pradesh',    # carved from UP in 2000
    'telangana':    'andhra pradesh',   # carved from AP in 2014
}

# Census state name standardisation (typos + name changes)
CENSUS_STATE_FIX = {
    'andaman & nicobar islands': 'andaman and nicobar islands',
    'chandigargh':               'chandigarh',
    'orissa':                    'odisha',
    'pondicheery':               'puducherry',
    'dadra & nagar haveli':      'dadra and nagar haveli',
    'daman & diu':               'daman and diu',
}

# ─────────────────────────────────────────────────────────────────────
# Manual district mapping: (nfhs_state_clean, nfhs_district_CLEANED)
#   → Census dtname UPPERCASE (as stored in Census data)
# Used for: post-1991 bifurcations and major name changes.
# Census state is determined by STATE_MAP (or same state if not in map).
# ─────────────────────────────────────────────────────────────────────
MANUAL_MAP = {
    # ── Andhra Pradesh ────────────────────────────────────────────────
    ('andhra pradesh', 'y s r'):                          'CUDDAPAH',
    ('andhra pradesh', 'sri potti sriramulu nellore'):    'NELLORE',

    # ── Bihar ─────────────────────────────────────────────────────────
    ('bihar', 'sheohar'):           'SITAMARHI',
    ('bihar', 'supaul'):            'SAHARSA',
    ('bihar', 'banka'):             'BHAGALPUR',
    ('bihar', 'lakhisarai'):        'MUNGER',
    ('bihar', 'sheikhpura'):        'MUNGER',
    ('bihar', 'jamui'):             'MUNGER',
    ('bihar', 'buxar'):             'BHOJPUR',
    ('bihar', 'kaimur bhabua'):     'ROHTAS',
    ('bihar', 'arwal'):             'JEHANABAD',

    # ── Chhattisgarh (looks up in Madhya Pradesh Census) ──────────────
    ('chhattisgarh', 'korea koriya'):           'SARGUJA',
    ('chhattisgarh', 'jashpur'):                'RAIGARH',
    ('chhattisgarh', 'korba'):                  'BILASPUR',
    ('chhattisgarh', 'janjgir champa'):         'BILASPUR',
    ('chhattisgarh', 'kabirdham'):              'RAJNANDGAON',
    ('chhattisgarh', 'mahasamund'):             'RAIPUR',
    ('chhattisgarh', 'dhamtari'):               'RAIPUR',
    ('chhattisgarh', 'gariaband'):              'RAIPUR',
    ('chhattisgarh', 'uttar bastar kanker'):    'BASTAR',
    ('chhattisgarh', 'narayanpur'):             'BASTAR',
    ('chhattisgarh', 'dakshin bastar dantewada'): 'BASTAR',
    ('chhattisgarh', 'bijapur'):                'BASTAR',
    ('chhattisgarh', 'kondagaon'):              'BASTAR',
    ('chhattisgarh', 'sukma'):                  'BASTAR',
    ('chhattisgarh', 'koriya'):                 'SARGUJA',
    ('chhattisgarh', 'bemetara'):               'DURG',
    ('chhattisgarh', 'balod'):                  'DURG',
    ('chhattisgarh', 'mungeli'):                'BILASPUR',
    ('chhattisgarh', 'balrampur'):              'SARGUJA',
    ('chhattisgarh', 'surajpur'):               'SARGUJA',

    # ── Jharkhand (looks up in Bihar Census) ──────────────────────────
    ('jharkhand', 'garhwa'):                'PALAMU',
    ('jharkhand', 'chatra'):                'HAZARIBAG',
    ('jharkhand', 'kodarma'):               'GIRIDIH',
    ('jharkhand', 'bokaro'):                'DHANBAD',
    ('jharkhand', 'latehar'):               'PALAMU',
    ('jharkhand', 'ramgarh'):               'HAZARIBAG',
    ('jharkhand', 'pakur'):                 'SAHIBGANJ',
    ('jharkhand', 'jamtara'):               'DUMKA',
    ('jharkhand', 'khunti'):                'RANCHI',
    ('jharkhand', 'simdega'):               'GUMLA',
    ('jharkhand', 'saraikela kharsawan'):   'PASHCHIMI SINGHBHUM',

    # ── Uttarakhand (looks up in Uttar Pradesh Census) ────────────────
    ('uttarakhand', 'rudraprayag'):         'CHAMOLI',
    ('uttarakhand', 'bageshwar'):           'ALMORA',
    ('uttarakhand', 'champawat'):           'PITHORAGARH',
    ('uttarakhand', 'udham singh nagar'):   'NAINITAL',

    # ── Telangana (looks up in Andhra Pradesh Census) ─────────────────
    ('telangana', 'nizamabad'):     'NNIZAMABAD',   # typo in Census
    ('telangana', 'rangareddy'):    'RANGAREDDI',
    ('telangana', 'mahbubnagar'):   'MAHBUBNAGAR',
    ('telangana', 'adilabad'):      'ADILABAD',
    ('telangana', 'karimnagar'):    'KARIMNAGAR',
    ('telangana', 'warangal'):      'WARANGAL',
    ('telangana', 'khammam'):       'KHAMMAM',
    ('telangana', 'nalgonda'):      'NALGONDA',
    ('telangana', 'hyderabad'):     'HYDERABAD',
    ('telangana', 'medak'):         'MEDAK',

    # ── Gujarat ───────────────────────────────────────────────────────
    ('gujarat', 'patan'):           'MAHASANA',
    ('gujarat', 'porbandar'):       'JUNAGADH',
    ('gujarat', 'anand'):           'KHEDA',
    ('gujarat', 'dohad'):           'PANCH MAHALS',
    ('gujarat', 'narmada'):         'BHARUCH',
    ('gujarat', 'navsari'):         'VALSAD',
    ('gujarat', 'tapi'):            'SURAT',
    ('gujarat', 'devbhumi dwarka'): 'JAMNAGAR',
    ('gujarat', 'gir somnath'):     'JUNAGADH',
    ('gujarat', 'botad'):           'BHAVNAGAR',
    ('gujarat', 'morbi'):           'RAJKOT',
    ('gujarat', 'chhota udaipur'):  'VADODARA',
    ('gujarat', 'mahisagar'):       'PANCH MAHALS',
    ('gujarat', 'aravalli'):        'SABAR KANTHA',

    # ── Haryana ───────────────────────────────────────────────────────
    ('haryana', 'panchkula'):   'AMBALA',
    ('haryana', 'fatehabad'):   'HISAR',
    ('haryana', 'jhajjar'):     'ROHTAK',
    ('haryana', 'mewat'):       'GURGAON',
    ('haryana', 'palwal'):      'FARIDABAD',

    # ── Karnataka ─────────────────────────────────────────────────────
    ('karnataka', 'bagalkot'):          'BIJAPUR',
    ('karnataka', 'koppal'):            'RAICHUR',
    ('karnataka', 'gadag'):             'DHARWAD',
    ('karnataka', 'haveri'):            'DHARWAD',
    ('karnataka', 'davanagere'):        'CHITRADURGA',
    ('karnataka', 'udupi'):             'DAKSHIN KANNAD',
    ('karnataka', 'chamarajanagar'):    'MYSORE',
    ('karnataka', 'yadgir'):            'GULBARGA',
    ('karnataka', 'chikkaballapura'):   'KOLAR',
    ('karnataka', 'ramanagara'):        'BANGALORE RURAL',

    # ── Madhya Pradesh ────────────────────────────────────────────────
    ('madhya pradesh', 'sheopur'):                  'MORENA',
    ('madhya pradesh', 'umaria'):                   'SHAHDOL',
    ('madhya pradesh', 'neemuch'):                  'MANDSAUR',
    ('madhya pradesh', 'khargone west nimar'):       'WEST NIMAR',
    ('madhya pradesh', 'barwani'):                  'WEST NIMAR',
    ('madhya pradesh', 'harda'):                    'HOSHANGABAD',
    ('madhya pradesh', 'katni'):                    'JABALPUR',
    ('madhya pradesh', 'dindori'):                  'MANDLA',
    ('madhya pradesh', 'ashoknagar'):               'GUNA',
    ('madhya pradesh', 'anuppur'):                  'SHAHDOL',
    ('madhya pradesh', 'singrauli'):                'SIDHI',
    ('madhya pradesh', 'alirajpur'):                'JHABUA',
    ('madhya pradesh', 'khandwa east nimar'):       'EAST NIMAR',
    ('madhya pradesh', 'burhanpur'):                'EAST NIMAR',

    # ── Maharashtra ───────────────────────────────────────────────────
    ('maharashtra', 'nandurbar'):       'DHULE',
    ('maharashtra', 'washim'):          'AKOLA',
    ('maharashtra', 'gondiya'):         'BHANDARA',
    ('maharashtra', 'hingoli'):         'PARBHANI',
    ('maharashtra', 'mumbai'):          'GREATER BOMBAY',
    ('maharashtra', 'mumbai suburban'): 'GREATER BOMBAY',
    ('maharashtra', 'palghar'):         'THANE',

    # ── Odisha ────────────────────────────────────────────────────────
    ('odisha', 'bargarh'):          'SAMBALPUR',
    ('odisha', 'jharsuguda'):       'SAMBALPUR',
    ('odisha', 'debagarh'):         'SAMBALPUR',
    ('odisha', 'bhadrak'):          'BALESHWAR',
    ('odisha', 'kendrapara'):       'CUTTACK',
    ('odisha', 'jagatsinghapur'):   'CUTTACK',
    ('odisha', 'jajapur'):          'CUTTACK',
    ('odisha', 'anugul'):           'DHENKANAL',
    ('odisha', 'nayagarh'):         'PURI',
    ('odisha', 'khordha'):          'PURI',
    ('odisha', 'gajapati'):         'GANJAM',
    ('odisha', 'kandhamal'):        'PHULBANI',
    ('odisha', 'baudh'):            'PHULBANI',
    ('odisha', 'subarnapur'):       'BALANGIR',
    ('odisha', 'nuapada'):          'KALAHANDI',
    ('odisha', 'rayagada'):         'KORAPUT',
    ('odisha', 'nabarangapur'):     'KORAPUT',
    ('odisha', 'malkangiri'):       'KORAPUT',

    # ── Punjab ────────────────────────────────────────────────────────
    ('punjab', 'fatehgarh sahib'):          'PATIALA',
    ('punjab', 'moga'):                     'FARIDKOT',
    ('punjab', 'muktsar'):                  'FARIDKOT',
    ('punjab', 'mansa'):                    'BATHINDA',
    ('punjab', 'tarn taran'):               'AMRITSAR',
    ('punjab', 'sahibzada ajit singh nagar'): 'RUPNAGAR',
    ('punjab', 'shahid bhagat singh nagar'):  'JALANDHAR',
    ('punjab', 'barnala'):                  'SANGRUR',

    # ── Rajasthan ─────────────────────────────────────────────────────
    ('rajasthan', 'hanumangarh'):   'GANGANAGAR',
    ('rajasthan', 'karauli'):       'SAWAI MADHOPUR',
    ('rajasthan', 'dausa'):         'JAIPUR',
    ('rajasthan', 'rajsamand'):     'UDAIPUR',
    ('rajasthan', 'baran'):         'KOTA',
    ('rajasthan', 'pratapgarh'):    'CHITTORGARH',

    # ── Tamil Nadu ────────────────────────────────────────────────────
    ('tamil nadu', 'chennai'):          'MADRAS',
    ('tamil nadu', 'thiruvallur'):      'CHENGALPATTU-MGR',
    ('tamil nadu', 'kancheepuram'):     'CHENGALPATTU-MGR',
    ('tamil nadu', 'vellore'):          'NORTH ARCOT-AMBEDKAR',
    ('tamil nadu', 'tiruvannamalai'):   'TIRUVANNAMALAI-SAMBUVARA.',
    ('tamil nadu', 'viluppuram'):       'SOUTH ARCOT',
    ('tamil nadu', 'cuddalore'):        'SOUTH ARCOT',
    ('tamil nadu', 'namakkal'):         'SALEM',
    ('tamil nadu', 'erode'):            'PERIYAR',
    ('tamil nadu', 'tiruppur'):         'COIMBATORE',
    ('tamil nadu', 'karur'):            'TIRUCHIRAPALLI',
    ('tamil nadu', 'perambalur'):       'TIRUCHIRAPALLI',
    ('tamil nadu', 'ariyalur'):         'TIRUCHIRAPALLI',
    ('tamil nadu', 'nagapattinam'):     'THANJAVUR',
    ('tamil nadu', 'thiruvarur'):       'THANJAVUR',
    ('tamil nadu', 'theni'):            'MADURAI',
    ('tamil nadu', 'sivaganga'):        'PASUMPON M. THEVAR',
    ('tamil nadu', 'virudhunagar'):     'KAMARAJAR',
    ('tamil nadu', 'thoothukkudi'):     'CHIDAMBARANAR',
    ('tamil nadu', 'tirunelveli'):      'TIRUNELVELI-KATTABOMMAN',
    ('tamil nadu', 'krishnagiri'):      'DHARMAPURI',

    # ── Uttar Pradesh ─────────────────────────────────────────────────
    ('uttar pradesh', 'jyotiba phule nagar'):        'MORADABAD',
    ('uttar pradesh', 'baghpat'):                    'MEERUT',
    ('uttar pradesh', 'gautam buddha nagar'):        'BULANDSHAHR',
    ('uttar pradesh', 'mahamaya nagar'):             'ALIGARH',
    ('uttar pradesh', 'kannauj'):                    'FARRUKHABAD',
    ('uttar pradesh', 'auraiya'):                    'ETAWAH',
    ('uttar pradesh', 'mahoba'):                     'HAMIRPUR',
    ('uttar pradesh', 'chitrakoot'):                 'BANDA',
    ('uttar pradesh', 'kaushambi'):                  'ALLAHABAD',
    ('uttar pradesh', 'ambedkar nagar'):             'FAIZABAD',
    ('uttar pradesh', 'shrawasti'):                  'BAHRAICH',
    ('uttar pradesh', 'balrampur'):                  'GONDA',
    ('uttar pradesh', 'sant kabir nagar'):           'BASTI',
    ('uttar pradesh', 'mahrajganj'):                 'GORAKHPUR',
    ('uttar pradesh', 'kushinagar'):                 'DEORIA',
    ('uttar pradesh', 'chandauli'):                  'VARANASI',
    ('uttar pradesh', 'sant ravidas nagar bhadohi'): 'VARANASI',
    ('uttar pradesh', 'kanshiram nagar'):            'ETAH',
    ('uttar pradesh', 'bara banki'):                 'BARABANKI',

    # ── West Bengal ───────────────────────────────────────────────────
    ('west bengal', 'uttar dinajpur'):              'WEST DINAJPUR',
    ('west bengal', 'dakshin dinajpur'):            'WEST DINAJPUR',
    ('west bengal', 'haora'):                       'HOWRAH',
    ('west bengal', 'kolkata'):                     'CALCUTTA',
    ('west bengal', 'paschim medinipur'):           'MEDINIPUR',
    ('west bengal', 'purba medinipur'):             'MEDINIPUR',
    ('west bengal', 'north twenty four parganas'):  'NORTH 24 PARAGANAS',
    ('west bengal', 'south twenty four parganas'):  'SOUTH 24 PARAGANAS',
    ('west bengal', 'alipurduar'):                  'JALPAIGURI',
    ('west bengal', 'jhargram'):                    'MEDINIPUR',

    # ── Andaman & Nicobar Islands ─────────────────────────────────────
    ('andaman and nicobar islands', 'north middle andaman'): 'ANDAMANS',
    ('andaman and nicobar islands', 'south andaman'):        'ANDAMANS',

    # ── Delhi (Census has one district; NFHS has 9 sub-districts) ─────
    ('delhi', 'north west'):  'DELHI DISTRICT',
    ('delhi', 'north'):       'DELHI DISTRICT',
    ('delhi', 'north east'):  'DELHI DISTRICT',
    ('delhi', 'east'):        'DELHI DISTRICT',
    ('delhi', 'new delhi'):   'DELHI DISTRICT',
    ('delhi', 'central'):     'DELHI DISTRICT',
    ('delhi', 'west'):        'DELHI DISTRICT',
    ('delhi', 'south west'):  'DELHI DISTRICT',
    ('delhi', 'south'):       'DELHI DISTRICT',

    # ── Puducherry ────────────────────────────────────────────────────
    ('puducherry', 'puducherry'): 'PONDICHERRY',
    ('puducherry', 'mahe'):       'MANE',

    # ── Lakshadweep ──────────────────────────────────────────────────
    ('lakshadweep', 'lakshadweep'): 'LAKSHADWEEP DISTRICT',

    # ── Arunachal Pradesh (post-1991 bifurcations) ────────────────────
    ('arunachal pradesh', 'papumpare'):    'LOWER SUBANSIRI',
    ('arunachal pradesh', 'upper siang'):  'EAST SIANG',
    ('arunachal pradesh', 'kurung kumey'): 'EAST KAMENG',
    ('arunachal pradesh', 'anjaw'):        'LOHIT',

    # ── Assam (post-1991 bifurcations) ───────────────────────────────
    ('assam', 'dima hasao'):           'NORTH CACHAR HILLS',
    ('assam', 'chirang'):              'KOKRAJHAR',
    ('assam', 'kamrup metropolitan'):  'KAMRUP',
    ('assam', 'baksa'):                'BARPETA',
    ('assam', 'udalguri'):             'DARRANG',

    # ── Manipur ───────────────────────────────────────────────────────
    ('manipur', 'senapati excluding 3 sub divisions'): 'SENAPATI',
    ('manipur', 'imphal west'): 'IMPHAL',
    ('manipur', 'imphal east'): 'IMPHAL',

    # ── Meghalaya ─────────────────────────────────────────────────────
    ('meghalaya', 'ribhoi'): 'EAST KHASI HILLS',

    # ── Mizoram (Census has only 3 districts; 6 new ones in NFHS) ─────
    ('mizoram', 'mamit'):     'AIZAWL',
    ('mizoram', 'kolasib'):   'AIZAWL',
    ('mizoram', 'champhai'):  'AIZAWL',
    ('mizoram', 'serchhip'):  'AIZAWL',
    ('mizoram', 'lawngtlai'): 'LUNGLEI',
    ('mizoram', 'saiha'):     'CHHIMTUIPUI',

    # ── Nagaland (post-1991 bifurcations) ────────────────────────────
    ('nagaland', 'dimapur'):  'KOHIMA',
    ('nagaland', 'longleng'): 'TUENSANG',
    ('nagaland', 'kiphire'):  'TUENSANG',
    ('nagaland', 'peren'):    'KOHIMA',

    # ── Rajasthan ─────────────────────────────────────────────────────
    ('rajasthan', 'jalor'): 'JALAUR',

    # ── Tamil Nadu ────────────────────────────────────────────────────
    ('tamil nadu', 'the nilgiris'): 'NILGIRI',
    ('tamil nadu', 'dindigul'):     'DINDIGUL ANNA',

    # ── Tripura ───────────────────────────────────────────────────────
    ('tripura', 'dhalai'): 'SOUTH TRIPURA',

    # ── Gujarat (spacing issues in Census names) ──────────────────────
    ('gujarat', 'sabarkantha'): 'SABAR KANTHA',
    ('gujarat', 'panchmahal'):  'PANCH MAHALS',
}


# ─────────────────────────────────────────────────────────────────────
# HELPER
# ─────────────────────────────────────────────────────────────────────
def clean_name(name):
    """Lowercase, remove punctuation, collapse whitespace."""
    if pd.isna(name):
        return ""
    s = str(name).lower().strip()
    s = re.sub(r"[.,\-()&:'/]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# ─────────────────────────────────────────────────────────────────────
# STEP 1: Load NFHS-4 – extract unique district/state codes + names
# ─────────────────────────────────────────────────────────────────────
print("\n[1] Loading NFHS-4 district list ...")

with pd.io.stata.StataReader(NFHS_PATH) as reader:
    vl = reader.value_labels()

sdistri_labels = vl["SDISTRI"]   # {int_code: 'name', …}
v024_labels    = vl["V024"]      # {int_code: 'name', …}

# Read only the two key columns (fast)
nfhs_raw = pd.read_stata(NFHS_PATH, columns=["sdistri", "v024"],
                         convert_categoricals=False)
print(f"  NFHS-4 total rows  : {len(nfhs_raw):,}")

nfhs_districts = (nfhs_raw[["sdistri", "v024"]]
                  .drop_duplicates()
                  .sort_values(["v024", "sdistri"])
                  .reset_index(drop=True))
nfhs_districts["district_nfhs"] = nfhs_districts["sdistri"].map(sdistri_labels)
nfhs_districts["state_nfhs"]    = nfhs_districts["v024"].map(v024_labels)
print(f"  Unique NFHS-4 districts: {len(nfhs_districts)}")


# ─────────────────────────────────────────────────────────────────────
# STEP 2: Load Census 1991 – drop state aggregate rows
# ─────────────────────────────────────────────────────────────────────
print("\n[2] Loading Census 1991 ...")

census_full = pd.read_stata(CENSUS_PATH)
print(f"  Census total rows  : {len(census_full)}")

# State aggregate rows
census_states = (census_full[census_full["dist_code91"] == "00"]
                 [["st_code91", "dtname"]]
                 .rename(columns={"dtname": "state_name_census"})
                 .copy())

# District rows only
census_dist = census_full[census_full["dist_code91"] != "00"].copy()
census_dist = census_dist.merge(census_states, on="st_code91", how="left")
print(f"  Census district rows: {len(census_dist)}")


# ─────────────────────────────────────────────────────────────────────
# STEP 3: Clean names
# ─────────────────────────────────────────────────────────────────────
print("\n[3] Cleaning names ...")

census_dist["district_clean"] = census_dist["dtname"].apply(clean_name)
census_dist["state_clean"] = (census_dist["state_name_census"]
                               .str.lower()
                               .map(lambda x: CENSUS_STATE_FIX.get(x, x)))

nfhs_districts["district_clean"] = nfhs_districts["district_nfhs"].apply(clean_name)
nfhs_districts["state_clean"]    = nfhs_districts["state_nfhs"].str.lower()
nfhs_districts["census_state"]   = nfhs_districts["state_clean"].map(
    lambda x: STATE_MAP.get(x, x))

# Build fast lookup: (census_state_clean, census_district_clean) → code91
census_lookup = {}
for _, row in census_dist.iterrows():
    census_lookup[(row["state_clean"], row["district_clean"])] = row["code91"]

# Also build per-state candidate lists for fuzzy matching
state_candidates = {}
for _, row in census_dist.iterrows():
    st = row["state_clean"]
    state_candidates.setdefault(st, [])
    state_candidates[st].append(row["district_clean"])


# ─────────────────────────────────────────────────────────────────────
# STEP 4: Multi-stage matching
# ─────────────────────────────────────────────────────────────────────
print("\n[4] Matching districts ...")

FUZZY_THRESHOLD = 80

records = []
for _, row in nfhs_districts.iterrows():
    nfhs_st   = row["state_clean"]
    nfhs_d    = row["district_clean"]
    cen_st    = row["census_state"]
    candidates = state_candidates.get(cen_st, [])

    code91       = None
    match_type   = "unmatched"
    sim_score    = np.nan
    matched_name = ""

    # ── Stage 0: Manual override ──────────────────────────────────────
    manual_key = (nfhs_st, nfhs_d)
    if manual_key in MANUAL_MAP:
        target_clean = clean_name(MANUAL_MAP[manual_key])
        found = census_lookup.get((cen_st, target_clean))
        if found:
            code91       = found
            match_type   = "manual"
            matched_name = MANUAL_MAP[manual_key]
        else:
            # Warn but don't crash – will end up unmatched
            print(f"  WARNING: manual map entry not found in Census: "
                  f"{manual_key} → '{MANUAL_MAP[manual_key]}' in state '{cen_st}'")

    # ── Stage 1: Exact match ──────────────────────────────────────────
    if code91 is None and candidates:
        exact = census_lookup.get((cen_st, nfhs_d))
        if exact:
            code91       = exact
            match_type   = "exact"
            matched_name = nfhs_d

    # ── Stage 2: Fuzzy match ──────────────────────────────────────────
    if code91 is None and candidates:
        result = process.extractOne(nfhs_d, candidates,
                                    scorer=fuzz.token_sort_ratio)
        if result and result[1] >= FUZZY_THRESHOLD:
            best_clean   = result[0]
            sim_score    = result[1]
            code91       = census_lookup.get((cen_st, best_clean))
            match_type   = "fuzzy"
            matched_name = best_clean

    # ── Append ────────────────────────────────────────────────────────
    # Retrieve Census dtname for display
    census_dtname = ""
    if code91:
        r = census_dist[census_dist["code91"] == code91]
        census_dtname = r["dtname"].values[0] if len(r) else ""

    records.append({
        "sdistri":         int(row["sdistri"]),
        "district_nfhs":   row["district_nfhs"],
        "state_nfhs":      row["state_nfhs"],
        "census_dtname":   census_dtname,
        "census_code91":   code91 if code91 else "",
        "census_st_code":  census_dist[census_dist["code91"] == code91]["st_code91"].values[0]
                           if code91 else "",
        "match_type":      match_type,
        "similarity":      sim_score,
    })

concordance = pd.DataFrame(records)
print(f"  Matching complete.")


# ─────────────────────────────────────────────────────────────────────
# STEP 5: Diagnostics
# ─────────────────────────────────────────────────────────────────────
print("\n" + "=" * 70)
print("MATCHING SUMMARY")
print("=" * 70)

ct = concordance["match_type"].value_counts()
total = len(concordance)
for mt, n in ct.items():
    print(f"  {mt:<12}: {n:>4}  ({n/total*100:.1f}%)")

unmatched = concordance[concordance["match_type"] == "unmatched"]
print(f"\n  TOTAL districts     : {total}")
print(f"  Matched             : {total - len(unmatched)}  ({(total-len(unmatched))/total*100:.1f}%)")
print(f"  Unmatched           : {len(unmatched)}")

if len(unmatched):
    print("\n  Unmatched districts:")
    for _, r in unmatched.iterrows():
        print(f"    [{r['state_nfhs']}] {r['district_nfhs']}")

fuzzy_matches = concordance[concordance["match_type"] == "fuzzy"]
if len(fuzzy_matches):
    print(f"\n  Fuzzy matches (review these):")
    for _, r in fuzzy_matches.sort_values("similarity").iterrows():
        print(f"    [{r['state_nfhs']}] '{r['district_nfhs']}'"
              f"  ->  '{r['census_dtname']}'  (score={r['similarity']:.0f})")

print("=" * 70)


# ─────────────────────────────────────────────────────────────────────
# STEP 6: Save concordance
# ─────────────────────────────────────────────────────────────────────
print("\n[6] Saving concordance ...")

conc_out = concordance.copy()
# Fill NaN strings for Stata compatibility
for col in ["census_dtname", "census_code91", "census_st_code", "match_type"]:
    conc_out[col] = conc_out[col].fillna("").astype(str)
conc_out["similarity"] = conc_out["similarity"].fillna(-1).astype(float)

conc_path = DATA / "district_concordance_final.dta"
conc_out.to_stata(str(conc_path), write_index=False, version=118)
print(f"  Saved: {conc_path}")

# Also save CSV for easy inspection
csv_path = DATA / "district_concordance_final.csv"
concordance.to_csv(str(csv_path), index=False)
print(f"  Saved: {csv_path}")


# ─────────────────────────────────────────────────────────────────────
# STEP 7: Merge Census data into full NFHS dataset
# ─────────────────────────────────────────────────────────────────────
print("\n[7] Loading full NFHS-4 file (this may take a moment) ...")

# Workaround for a pandas bug: _do_convert_missing is called even when
# convert_missing=False, which causes spurious MemoryErrors on large files.
import pandas.io.stata as _stata
_orig_dcm = _stata.StataReader._do_convert_missing
def _patched_dcm(self, data, convert_missing):
    if not convert_missing:
        return data
    return _orig_dcm(self, data, convert_missing)
_stata.StataReader._do_convert_missing = _patched_dcm

nfhs_full = pd.read_stata(NFHS_PATH, convert_categoricals=False,
                          convert_missing=False)
print(f"  Loaded {len(nfhs_full):,} rows x {len(nfhs_full.columns)} cols")

# Bridge: sdistri (int) → census_code91 (string)
bridge = (concordance[concordance["census_code91"] != ""]
          [["sdistri", "census_code91"]]
          .copy())

# Join 1: add census_code91 to every NFHS row
merged = nfhs_full.merge(bridge, on="sdistri", how="left")
print(f"  After Join-1: {len(merged):,} rows  "
      f"(matched: {merged['census_code91'].notna().sum():,})")

# Prepare Census columns to merge (drop helper columns)
census_for_merge = census_dist.drop(
    columns=["district_clean", "state_clean", "state_name_census"],
    errors="ignore"
)

# Join 2: add all Census variables via code91
merged = merged.merge(census_for_merge,
                      left_on="census_code91",
                      right_on="code91",
                      how="left",
                      suffixes=("", "_census"))

print(f"  After Join-2: {len(merged):,} rows x {len(merged.columns)} cols")
print(f"  Census data attached to {merged['code91'].notna().sum():,} rows")
print(f"  Rows without Census match: {merged['code91'].isna().sum():,}")


# ─────────────────────────────────────────────────────────────────────
# STEP 8: Save merged dataset
# ─────────────────────────────────────────────────────────────────────
print("\n[8] Saving merged dataset ...")

out_path = DATA / "nfhs_census_merged.dta"

# Convert any remaining categoricals to their codes (Stata can't handle Python categoricals)
for col in merged.select_dtypes(["category"]).columns:
    merged[col] = merged[col].cat.codes

# Stata 118 supports up to 32,767 variables; strings up to 2045 chars
try:
    merged.to_stata(str(out_path), write_index=False, version=118)
    print(f"  Saved: {out_path}")
except Exception as e:
    print(f"  WARNING: Could not save .dta directly ({e})")
    print("  Trying parquet as fallback ...")
    pq_path = DATA / "nfhs_census_merged.parquet"
    merged.to_parquet(str(pq_path), index=False)
    print(f"  Saved parquet: {pq_path}")

# Diagnostic summary
total_rows = len(merged)
matched_rows = merged["code91"].notna().sum()
print(f"\n  Final row count : {total_rows:,}  (should equal original NFHS rows)")
print(f"  Rows with Census data: {matched_rows:,}  ({matched_rows/total_rows*100:.1f}%)")
print(f"  Rows without Census  : {total_rows - matched_rows:,}")

print("\n" + "=" * 70)
print("DONE")
print("=" * 70)
