"""
Transforms the market data JSON files to replace NMP segment types
with repurposed drug market segment types as specified.

Segment mappings:
  "By Type"              → "By Approach"
  "By Organ Type"        → "By Drug Type"
  "Application/Use Case" → "By Drug Status"
  "By End User"          → "By Dosage Form"
  (new)                  → "By Therapeutic Focus"
  (new)                  → "By Distribution Channel"
  "By Region"            stays (geography, not segment)
"""

import json
import math

YEARS = [str(y) for y in range(2021, 2034)]

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def get_year_value(seg_data: dict, year: str) -> float:
    """Safely retrieve a float year value from a sub-segment dict."""
    return float(seg_data.get(year) or 0)


def sum_segs(geo_seg_type: dict, seg_names: list, year: str) -> float:
    """Sum year values across a list of sub-segment names."""
    total = 0.0
    for name in seg_names:
        seg = geo_seg_type.get(name, {})
        if isinstance(seg, dict):
            total += get_year_value(seg, year)
    return total


def apply_ratio(base_value: float, ratio: float) -> float:
    return round(base_value * ratio, 1)


def build_seg_data(values_by_year: dict) -> dict:
    """Build a clean sub-segment dict with only year keys."""
    return {year: values_by_year[year] for year in YEARS if year in values_by_year}


# --------------------------------------------------------------------------
# Transformation logic per geography
# --------------------------------------------------------------------------

def transform_geography(old_geo: dict) -> dict:
    """
    Takes a single geography dict (keys = segment types → sub-segs → {year: val})
    and returns a transformed dict with the new segment types.
    """
    new_geo = {}

    # ── 1. By Approach  (from By Type) ────────────────────────────────────
    by_type = old_geo.get("By Type", {})
    sub_nmp   = by_type.get("Sub-Normothermic Perfusion (20\u201334\u00b0C)", {})
    warm_nmp  = by_type.get("Warm or Normothermic Perfusion (35\u201337\u00b0C)", {})

    disease_centric  = {}
    target_centric   = {}
    drug_centric     = {}

    for yr in YEARS:
        sub_val  = get_year_value(sub_nmp,  yr)
        warm_val = get_year_value(warm_nmp, yr)
        disease_centric[yr]  = round(sub_val  * 0.60, 1)
        target_centric[yr]   = round(warm_val,         1)
        drug_centric[yr]     = round(sub_val  * 0.40, 1)

    new_geo["By Approach"] = {
        "Disease centric": disease_centric,
        "Target centric":  target_centric,
        "Drug centric":    drug_centric,
    }

    # ── 2. By Drug Type  (from By Organ Type) ─────────────────────────────
    by_organ = old_geo.get("By Organ Type", {})
    sm_names = ["Liver", "Heart", "Lung"]
    bio_names = [
        "Kidney",
        "Others (Pancreas, Small bowel / Intestine, Composite Tissues / Limb Perfusion (emerging use cases))"
    ]

    small_mol = {}
    biologics = {}

    for yr in YEARS:
        small_mol[yr] = round(sum_segs(by_organ, sm_names,  yr), 1)
        biologics[yr] = round(sum_segs(by_organ, bio_names, yr), 1)

    new_geo["By Drug Type"] = {
        "Small molecules": small_mol,
        "Biologics":       biologics,
    }

    # ── 3. By Drug Status  (from Application / Use Case) ──────────────────
    by_app = old_geo.get("Application / Use Case", {})
    comm_names = ["Organ Preservation", "Viability Assessment"]
    pipe_names = [
        "Physiologic Transport",
        "Reconditioning Marginal Organs",
        "Others (Research Use / Protocol development)"
    ]

    comm_drugs = {}
    pipe_drugs = {}

    for yr in YEARS:
        comm_drugs[yr] = round(sum_segs(by_app, comm_names, yr), 1)
        pipe_drugs[yr] = round(sum_segs(by_app, pipe_names, yr), 1)

    new_geo["By Drug Status"] = {
        "Commercialized Drugs": comm_drugs,
        "Pipeline Drugs":       pipe_drugs,
    }

    # ── 4. By Dosage Form  (from By End User – proportional split) ────────
    by_end = old_geo.get("By End User", {})
    all_end_user = list(by_end.keys())

    dosage_ratios = {
        "Nasal Sprays / Nasal Liquids":          0.15,
        "Sublingual Films / Tablets":            0.12,
        "Buccal Films":                          0.08,
        "Topical Creams":                        0.14,
        "Topical Foams":                         0.08,
        "Topical Gels / Lotions":                0.10,
        "Extended-Release Capsules / Tablets":   0.14,
        "Injectable / Depot Formulations":       0.10,
        "Inhaled Formulations":                  0.06,
        "Others (Suppositories & Others)":       0.03,
    }

    dosage_form = {name: {} for name in dosage_ratios}

    for yr in YEARS:
        total_end = sum_segs(by_end, all_end_user, yr)
        for name, ratio in dosage_ratios.items():
            dosage_form[name][yr] = apply_ratio(total_end, ratio)

    new_geo["By Dosage Form"] = dosage_form

    # ── 5. By Therapeutic Focus  (new – proportional from same total) ─────
    therapeutic_ratios = {
        "CNS and Neurology":                     0.20,
        "Pain Management":                       0.18,
        "Migraine and Acute Neurological Episodes": 0.12,
        "Addiction / Rescue Therapy":            0.08,
        "Dermatology":                           0.10,
        "Women's Health":                        0.09,
        "Respiratory / Allergy":                 0.08,
        "Infectious / Anti-Inflammatory Diseases": 0.07,
        "Gastrointestinal":                      0.05,
        "Others (Urology & Others)":             0.03,
    }

    therapeutic = {name: {} for name in therapeutic_ratios}

    for yr in YEARS:
        total_end = sum_segs(by_end, all_end_user, yr)
        for name, ratio in therapeutic_ratios.items():
            therapeutic[name][yr] = apply_ratio(total_end, ratio)

    new_geo["By Therapeutic Focus"] = therapeutic

    # ── 6. By Distribution Channel  (new – proportional from same total) ──
    distribution_ratios = {
        "Hospital Pharmacies":  0.45,
        "Retail Pharmacies":    0.35,
        "Online Pharmacies":    0.20,
    }

    distribution = {name: {} for name in distribution_ratios}

    for yr in YEARS:
        total_end = sum_segs(by_end, all_end_user, yr)
        for name, ratio in distribution_ratios.items():
            distribution[name][yr] = apply_ratio(total_end, ratio)

    new_geo["By Distribution Channel"] = distribution

    # ── 7. Preserve By Region unchanged ───────────────────────────────────
    if "By Region" in old_geo:
        new_geo["By Region"] = old_geo["By Region"]

    return new_geo


# --------------------------------------------------------------------------
# Transform a full data file (value.json or volume.json)
# --------------------------------------------------------------------------

def transform_data_file(input_path: str, output_path: str):
    print(f"Reading {input_path} …")
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    new_data = {}
    for geography, geo_data in data.items():
        print(f"  Transforming geography: {geography}")
        new_data[geography] = transform_geography(geo_data)

    print(f"Writing {output_path} …")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(new_data, f, indent=2, ensure_ascii=False)

    print(f"  Done. {len(new_data)} geographies written.\n")


# --------------------------------------------------------------------------
# Transform segmentation_analysis.json
# --------------------------------------------------------------------------

def transform_segmentation_analysis(input_path: str, output_path: str):
    print(f"Reading {input_path} …")
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    new_data = {}
    for geography, geo_data in data.items():
        new_geo = {}

        # By Approach (from By Type)
        new_geo["By Approach"] = {
            "Disease centric": {},
            "Target centric":  {},
            "Drug centric":    {},
        }

        # By Drug Type (from By Organ Type)
        new_geo["By Drug Type"] = {
            "Small molecules": {},
            "Biologics":       {},
        }

        # By Drug Status (from Application / Use Case)
        new_geo["By Drug Status"] = {
            "Commercialized Drugs": {},
            "Pipeline Drugs":       {},
        }

        # By Dosage Form
        new_geo["By Dosage Form"] = {
            "Nasal Sprays / Nasal Liquids":          {},
            "Sublingual Films / Tablets":            {},
            "Buccal Films":                          {},
            "Topical Creams":                        {},
            "Topical Foams":                         {},
            "Topical Gels / Lotions":                {},
            "Extended-Release Capsules / Tablets":   {},
            "Injectable / Depot Formulations":       {},
            "Inhaled Formulations":                  {},
            "Others (Suppositories & Others)":       {},
        }

        # By Therapeutic Focus
        new_geo["By Therapeutic Focus"] = {
            "CNS and Neurology":                        {},
            "Pain Management":                          {},
            "Migraine and Acute Neurological Episodes": {},
            "Addiction / Rescue Therapy":               {},
            "Dermatology":                              {},
            "Women's Health":                           {},
            "Respiratory / Allergy":                    {},
            "Infectious / Anti-Inflammatory Diseases":  {},
            "Gastrointestinal":                         {},
            "Others (Urology & Others)":                {},
        }

        # By Distribution Channel
        new_geo["By Distribution Channel"] = {
            "Hospital Pharmacies":  {},
            "Retail Pharmacies":    {},
            "Online Pharmacies":    {},
        }

        # Preserve By Region structure
        if "By Region" in geo_data:
            new_geo["By Region"] = geo_data["By Region"]

        new_data[geography] = new_geo

    print(f"Writing {output_path} …")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(new_data, f, indent=2, ensure_ascii=False)

    print(f"  Done.\n")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

if __name__ == "__main__":
    import os

    base = "public/data"

    transform_data_file(
        os.path.join(base, "value.json"),
        os.path.join(base, "value.json"),
    )

    transform_data_file(
        os.path.join(base, "volume.json"),
        os.path.join(base, "volume.json"),
    )

    transform_segmentation_analysis(
        os.path.join(base, "segmentation_analysis.json"),
        os.path.join(base, "segmentation_analysis.json"),
    )

    print("✅ All data files transformed successfully.")
