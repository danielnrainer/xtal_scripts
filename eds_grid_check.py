#!/usr/bin/env python3
"""
TEM-EDS Grid Compatibility Checker
CLI + GUI
Covers all elements (Z=1–92)
"""

import argparse
import sys
import tkinter as tk
from tkinter import ttk, messagebox

ENERGY_TOLERANCE = 0.15  # keV

# -----------------------------
# Periodic table peak database
# -----------------------------
# Energies in keV (all major TEM-relevant K, L, and M lines)

PERIODIC_TABLE = {
    # Light elements (K-lines only)
    "Li": {"Kα": 0.055},
    "Be": {"Kα": 0.108},
    "B": {"Kα": 0.183},
    "C": {"Kα": 0.277},
    "N": {"Kα": 0.392},
    "O": {"Kα": 0.525},
    "F": {"Kα": 0.677},
    "Ne": {"Kα": 0.848},
    
    # Kα and Kβ lines
    "Na": {"Kα": 1.041, "Kβ": 1.071},
    "Mg": {"Kα": 1.253, "Kβ": 1.302},
    "Al": {"Kα": 1.486, "Kβ": 1.557},
    "Si": {"Kα": 1.740, "Kβ": 1.835},
    "P": {"Kα": 2.013, "Kβ": 2.136},
    "S": {"Kα": 2.307, "Kβ": 2.464},
    "Cl": {"Kα": 2.622, "Kβ": 2.815},
    "Ar": {"Kα": 2.957, "Kβ": 3.190},
    "K": {"Kα": 3.312, "Kβ": 3.590},
    "Ca": {"Kα": 3.690, "Kβ": 4.012},
    "Sc": {"Kα": 4.090, "Kβ": 4.460},
    "Ti": {"Kα": 4.508, "Kβ": 4.931},
    "V": {"Kα": 4.952, "Kβ": 5.427},
    "Cr": {"Kα": 5.415, "Kβ": 5.946},
    "Mn": {"Kα": 5.899, "Kβ": 6.490},
    "Fe": {"Kα": 6.404, "Kβ": 7.058},
    "Co": {"Kα": 6.930, "Kβ": 7.649},
    "Ni": {"Kα": 7.478, "Kβ": 8.265},
    "Cu": {"Kα": 8.047, "Kβ": 8.905},
    "Zn": {"Kα": 8.638, "Kβ": 9.572},
    "Ga": {"Kα": 9.251, "Kβ": 10.264},
    "Ge": {"Kα": 9.886, "Kβ": 10.982},
    "As": {"Kα": 10.543, "Kβ": 11.726},
    "Se": {"Kα": 11.222, "Kβ": 12.495},
    "Br": {"Kα": 11.924, "Kβ": 13.291},
    "Kr": {"Kα": 12.648, "Kβ": 14.112},
    
    # Transition region (K and L lines)
    "Rb": {"Kα": 13.395, "Kβ": 14.961, "Lα": 1.694, "Lβ": 1.752},
    "Sr": {"Kα": 14.165, "Kβ": 15.835, "Lα": 1.806, "Lβ": 1.871},
    "Y": {"Kα": 14.958, "Kβ": 16.738, "Lα": 1.922, "Lβ": 1.995},
    "Zr": {"Kα": 15.775, "Kβ": 17.668, "Lα": 2.042, "Lβ": 2.124},
    "Nb": {"Kα": 16.615, "Kβ": 18.622, "Lα": 2.166, "Lβ": 2.257},
    "Mo": {"Kα": 17.480, "Kβ": 19.608, "Lα": 2.293, "Lβ": 2.395},
    "Tc": {"Kα": 18.367, "Kβ": 20.619, "Lα": 2.424, "Lβ": 2.538},
    "Ru": {"Kα": 19.279, "Kβ": 21.656, "Lα": 2.558, "Lβ": 2.683},
    "Rh": {"Kα": 20.216, "Kβ": 22.723, "Lα": 2.696, "Lβ": 2.834},
    "Pd": {"Kα": 21.177, "Kβ": 23.819, "Lα": 2.838, "Lβ": 2.990},
    "Ag": {"Kα": 22.163, "Kβ": 24.942, "Lα": 2.984, "Lβ": 3.151},
    "Cd": {"Kα": 23.173, "Kβ": 26.095, "Lα": 3.133, "Lβ": 3.316},
    "In": {"Kα": 24.210, "Kβ": 27.275, "Lα": 3.286, "Lβ": 3.487},
    "Sn": {"Kα": 25.271, "Kβ": 28.486, "Lα": 3.444, "Lβ": 3.662},
    "Sb": {"Kα": 26.359, "Kβ": 29.725, "Lα": 3.605, "Lβ": 3.843},
    "Te": {"Kα": 27.472, "Kβ": 30.995, "Lα": 3.769, "Lβ": 4.029},
    "I": {"Kα": 28.612, "Kβ": 32.294, "Lα": 3.937, "Lβ": 4.220},
    "Xe": {"Kα": 29.779, "Kβ": 33.624, "Lα": 4.109, "Lβ": 4.416},
    
    # Heavy elements (L-lines dominant)
    "Cs": {"Lα": 4.286, "Lβ": 4.619, "Lγ": 4.851},
    "Ba": {"Lα": 4.465, "Lβ": 4.827, "Lγ": 5.156},
    "La": {"Lα": 4.650, "Lβ": 5.042, "Lγ": 5.383},
    "Ce": {"Lα": 4.839, "Lβ": 5.262, "Lγ": 5.613},
    "Pr": {"Lα": 5.033, "Lβ": 5.488, "Lγ": 5.850},
    "Nd": {"Lα": 5.230, "Lβ": 5.721, "Lγ": 6.089},
    "Pm": {"Lα": 5.432, "Lβ": 5.961, "Lγ": 6.339},
    "Sm": {"Lα": 5.636, "Lβ": 6.205, "Lγ": 6.586},
    "Eu": {"Lα": 5.846, "Lβ": 6.456, "Lγ": 6.843},
    "Gd": {"Lα": 6.056, "Lβ": 6.713, "Lγ": 7.102},
    "Tb": {"Lα": 6.273, "Lβ": 6.978, "Lγ": 7.367},
    "Dy": {"Lα": 6.495, "Lβ": 7.247, "Lγ": 7.636},
    "Ho": {"Lα": 6.719, "Lβ": 7.525, "Lγ": 7.911},
    "Er": {"Lα": 6.948, "Lβ": 7.810, "Lγ": 8.189},
    "Tm": {"Lα": 7.179, "Lβ": 8.101, "Lγ": 8.468},
    "Yb": {"Lα": 7.415, "Lβ": 8.401, "Lγ": 8.758},
    "Lu": {"Lα": 7.655, "Lβ": 8.709, "Lγ": 9.048},
    "Hf": {"Lα": 7.899, "Lβ": 9.022, "Lγ": 9.347},
    "Ta": {"Lα": 8.146, "Lβ": 9.343, "Lγ": 9.651},
    "W": {"Lα": 8.398, "Lβ": 9.672, "Lγ": 9.961},
    "Re": {"Lα": 8.652, "Lβ": 10.010, "Lγ": 10.275},
    "Os": {"Lα": 8.911, "Lβ": 10.355, "Lγ": 10.598},
    "Ir": {"Lα": 9.175, "Lβ": 10.708, "Lγ": 10.920},
    "Pt": {"Lα": 9.442, "Lβ": 11.070, "Lγ": 11.250},
    "Au": {"Lα": 9.712, "Lβ": 11.442, "Lγ": 11.584, "Mα": 2.123},
    "Hg": {"Lα": 9.988, "Lβ": 11.822, "Lγ": 11.924, "Mα": 2.195},
    "Tl": {"Lα": 10.269, "Lβ": 12.213, "Lγ": 12.271, "Mα": 2.270},
    "Pb": {"Lα": 10.551, "Lβ": 12.614, "Lγ": 12.622, "Mα": 2.346},
    "Bi": {"Lα": 10.839, "Lβ": 13.023, "Lγ": 12.979, "Mα": 2.423},
    "Po": {"Lα": 11.130, "Lβ": 13.447, "Mα": 2.502},
    "At": {"Lα": 11.427, "Lβ": 13.876, "Mα": 2.583},
    "Rn": {"Lα": 11.727, "Lβ": 14.316, "Mα": 2.665},
    "Fr": {"Lα": 12.031, "Mα": 2.750},
    "Ra": {"Lα": 12.339, "Mα": 2.836},
    "Ac": {"Lα": 12.652, "Mα": 2.923},
    "Th": {"Lα": 12.968, "Lβ": 15.623, "Mα": 3.013, "Mβ": 3.954},
    "Pa": {"Lα": 13.291, "Mα": 3.104},
    "U": {"Lα": 13.614, "Lβ": 16.428, "Mα": 3.171, "Mβ": 4.023},
}

# -----------------------------
# Grid & artefact definitions
# -----------------------------
GRID_MATERIALS = {
    "Copper": {"Cu"},
    "Gold": {"Au"},
    "Nickel": {"Ni"}
}

# Approximate relative line strengths for quick overlap-risk scoring.
LINE_INTENSITY_WEIGHTS = {
    "Kα": 1.00,
    "Kβ": 0.20,
    "Lα": 0.70,
    "Lβ": 0.35,
    "Lγ": 0.15,
    "Mα": 0.25,
    "Mβ": 0.10,
}

# Common contamination / instrumental contributors that can mimic sample peaks.
COMMON_INTERFERENCE_ELEMENTS = {
    "C": "common hydrocarbon contamination",
    "Fe": "common holder/instrument contribution",
    "Cr": "possible stainless-steel component",
    "Ni": "possible stainless-steel component",
    "Cu": "possible support/grid contribution",
    "Si": "common support or detector-window contribution",
    "O": "common oxidation/contamination background",
}

# -----------------------------
# Core logic
# -----------------------------
def element_peaks(el):
    return PERIODIC_TABLE.get(el, {})

def overlap(e1, e2):
    return abs(e1 - e2) <= ENERGY_TOLERANCE

def normalize_element_symbol(text):
    if not text:
        return text
    token = text.strip()
    if len(token) == 1:
        return token.upper()
    return token[0].upper() + token[1:].lower()

def normalize_line_name(text):
    token = text.strip()
    alias_map = {
        "Ka": "Kα", "Kalpha": "Kα", "K-alpha": "Kα",
        "Kb": "Kβ", "Kbeta": "Kβ", "K-beta": "Kβ",
        "La": "Lα", "Lalpha": "Lα", "L-alpha": "Lα",
        "Lb": "Lβ", "Lbeta": "Lβ", "L-beta": "Lβ",
        "Lg": "Lγ", "Lgamma": "Lγ", "L-gamma": "Lγ",
        "Ma": "Mα", "Malpha": "Mα", "M-alpha": "Mα",
        "Mb": "Mβ", "Mbeta": "Mβ", "M-beta": "Mβ",
    }
    return alias_map.get(token, token)

def line_intensity(line_name, line_weights=None):
    weights = line_weights if line_weights is not None else LINE_INTENSITY_WEIGHTS
    return weights.get(line_name, 0.10)

def overlap_impact(intensity_a, intensity_b, delta):
    closeness = max(0.0, 1.0 - (delta / ENERGY_TOLERANCE))
    return min(intensity_a, intensity_b) * closeness

def impact_level(score):
    if score >= 0.55:
        return "HIGH"
    if score >= 0.25:
        return "MEDIUM"
    return "LOW"

def flatten_peaks(elements, line_weights=None):
    peaks = []
    for el in elements:
        for line, energy in element_peaks(el).items():
            peaks.append(
                {
                    "element": el,
                    "line": line,
                    "energy": energy,
                    "intensity": line_intensity(line, line_weights=line_weights),
                }
            )
    return peaks

def parse_element_list(values):
    if not values:
        return []
    normalized = []
    for value in values:
        symbol = normalize_element_symbol(value)
        if symbol in PERIODIC_TABLE:
            normalized.append(symbol)
    return sorted(set(normalized))

def parse_line_weight_overrides(entries):
    weights = dict(LINE_INTENSITY_WEIGHTS)
    if not entries:
        return weights

    for entry in entries:
        if "=" not in entry:
            raise ValueError(f"Invalid line weight '{entry}'. Use LINE=VALUE, e.g. Kβ=0.25")

        raw_line, raw_value = entry.split("=", 1)
        line = normalize_line_name(raw_line)
        if line not in LINE_INTENSITY_WEIGHTS:
            allowed = ", ".join(sorted(LINE_INTENSITY_WEIGHTS))
            raise ValueError(f"Unsupported line '{raw_line}'. Supported lines: {allowed}")

        try:
            value = float(raw_value)
        except ValueError as exc:
            raise ValueError(f"Invalid numeric weight in '{entry}'") from exc

        if value < 0:
            raise ValueError(f"Line weight must be >= 0 in '{entry}'")

        weights[line] = value

    return weights

def build_interference_map(override_elements=None, add_elements=None):
    if override_elements is None:
        interference_map = dict(COMMON_INTERFERENCE_ELEMENTS)
    else:
        interference_map = {
            el: "user-specified impurity/instrument contribution"
            for el in override_elements
        }

    for el in (add_elements or []):
        if el not in interference_map:
            interference_map[el] = "user-specified impurity/instrument contribution"

    return interference_map

def collect_overlaps(source_peaks, target_peaks, source_label, target_label):
    overlaps = []
    for source in source_peaks:
        for target in target_peaks:
            delta = abs(source["energy"] - target["energy"])
            if delta <= ENERGY_TOLERANCE:
                score = overlap_impact(source["intensity"], target["intensity"], delta)
                overlaps.append(
                    {
                        "source_label": source_label,
                        "target_label": target_label,
                        "source": source,
                        "target": target,
                        "delta": delta,
                        "score": score,
                        "level": impact_level(score),
                    }
                )
    overlaps.sort(key=lambda item: item["score"], reverse=True)
    return overlaps

def format_overlap(record):
    source = record["source"]
    target = record["target"]
    return (
        f"{record['level']}: {record['source_label']} {source['element']} {source['line']} "
        f"({source['energy']:.3f} keV) ↔ {record['target_label']} {target['element']} "
        f"{target['line']} ({target['energy']:.3f} keV), ΔE={record['delta']:.3f} keV, "
        f"impact={record['score']:.2f}"
    )

def recommendation_for_conflicts(conflicts):
    levels = {item["level"] for item in conflicts}
    if "HIGH" in levels:
        return "RECOMMENDATION: Avoid for EDS"
    if "MEDIUM" in levels:
        return "RECOMMENDATION: Use with caution; verify with multiple lines"
    return "RECOMMENDATION: Likely suitable"

def analyze(sample_elements, interference_map=None, line_weights=None):
    results = []

    if interference_map is None:
        interference_map = COMMON_INTERFERENCE_ELEMENTS

    normalized_elements = [normalize_element_symbol(el) for el in sample_elements]
    sample_elements = [el for el in normalized_elements if el in PERIODIC_TABLE]
    if not sample_elements:
        return []

    sample_peaks = flatten_peaks(sample_elements, line_weights=line_weights)

    impurity_candidates = [
        el for el in interference_map
        if el not in sample_elements and el in PERIODIC_TABLE
    ]
    impurity_peaks = flatten_peaks(impurity_candidates, line_weights=line_weights)
    impurity_overlaps = collect_overlaps(
        source_peaks=impurity_peaks,
        target_peaks=sample_peaks,
        source_label="possible impurity/instrument",
        target_label="sample",
    )

    impurity_warnings = []
    for overlap_record in impurity_overlaps:
        impurity_el = overlap_record["source"]["element"]
        reason = interference_map.get(impurity_el, "possible interference")
        impurity_warnings.append(
            f"{format_overlap(overlap_record)} [{reason}]"
        )

    for grid, grid_elements in GRID_MATERIALS.items():
        grid_peaks = flatten_peaks(grid_elements, line_weights=line_weights)
        conflicts = collect_overlaps(
            source_peaks=grid_peaks,
            target_peaks=sample_peaks,
            source_label="grid",
            target_label="sample",
        )

        results.append(
            {
                "grid": grid,
                "conflicts": conflicts,
                "impurity_warnings": list(impurity_warnings),
            }
        )

    return results

# -----------------------------
# CLI
# -----------------------------
def run_cli(elements, interference_map=None, line_weights=None):
    results = analyze(elements, interference_map=interference_map, line_weights=line_weights)
    if not results:
        print("No valid element symbols recognised. Example usage: --elements Fe O Si")
        return

    print("\nTEM-EDS GRID COMPATIBILITY REPORT")
    print("=" * 45)

    for result in results:
        grid = result["grid"]
        conflicts = result["conflicts"]
        impurity_warnings = result["impurity_warnings"]

        print(f"\nGrid: {grid}")
        print("-" * 25)

        if conflicts:
            for c in conflicts:
                print("CONFLICT:", format_overlap(c))
            print(recommendation_for_conflicts(conflicts))
        else:
            print("No direct peak overlaps detected.")
            print("RECOMMENDATION: Suitable")

        if impurity_warnings:
            print("Possible impurity/instrument overlaps with sample peaks:")
            for warning in impurity_warnings:
                print("WARNING:", warning)

# -----------------------------
# GUI
# -----------------------------
def run_gui():
    root = tk.Tk()
    root.title("TEM-EDS Grid Checker")

    ttk.Label(root, text="Sample elements (space-separated):").pack(pady=5)
    entry = ttk.Entry(root, width=40)
    entry.pack()

    output = tk.Text(root, width=90, height=25)
    output.pack(padx=10, pady=10)

    def run_check():
        output.delete("1.0", tk.END)
        els = entry.get().split()
        results = analyze(els)

        if not results:
            messagebox.showwarning("Input warning", "No valid elements recognised.")
            return

        for result in results:
            grid = result["grid"]
            conflicts = result["conflicts"]
            impurity_warnings = result["impurity_warnings"]

            output.insert(tk.END, f"\nGrid: {grid}\n")
            output.insert(tk.END, "-" * 40 + "\n")

            if conflicts:
                for c in conflicts:
                    output.insert(tk.END, f"CONFLICT: {format_overlap(c)}\n")
                output.insert(tk.END, f"{recommendation_for_conflicts(conflicts)}\n")
            else:
                output.insert(tk.END, "No direct peak overlaps\n")
                output.insert(tk.END, "RECOMMENDATION: Suitable\n")

            if impurity_warnings:
                output.insert(tk.END, "Possible impurity/instrument overlaps:\n")
                for warning in impurity_warnings:
                    output.insert(tk.END, f"WARNING: {warning}\n")

    ttk.Button(root, text="Check grids", command=run_check).pack(pady=5)
    root.mainloop()

# -----------------------------
# Entry point
# -----------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TEM-EDS grid compatibility checker")
    parser.add_argument("--elements", nargs="+", help="Sample elements (e.g. Fe O Si)")
    parser.add_argument(
        "--impurities",
        nargs="+",
        help="Override default impurity/instrument elements (e.g. C Fe Cr)",
    )
    parser.add_argument(
        "--add-impurities",
        nargs="+",
        help="Add extra impurity/instrument elements to defaults",
    )
    parser.add_argument(
        "--line-weight",
        action="append",
        metavar="LINE=VALUE",
        help="Override line intensity weights (repeatable), e.g. --line-weight Kβ=0.30",
    )
    parser.add_argument("--gui", action="store_true", help="Launch GUI")

    args = parser.parse_args()

    if args.gui:
        run_gui()
    elif args.elements:
        try:
            line_weights = parse_line_weight_overrides(args.line_weight)
            override_impurities = None
            if args.impurities:
                override_impurities = parse_element_list(args.impurities)
            added_impurities = parse_element_list(args.add_impurities)
            interference_map = build_interference_map(
                override_elements=override_impurities,
                add_elements=added_impurities,
            )
        except ValueError as exc:
            print(f"Input error: {exc}")
            sys.exit(2)

        run_cli(
            args.elements,
            interference_map=interference_map,
            line_weights=line_weights,
        )
    else:
        print("Use --elements or --gui")
        sys.exit(1)
