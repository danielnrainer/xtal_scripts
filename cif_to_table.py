#!/usr/bin/env python3
"""
cif_to_table.py

Generate crystallographic tables from CIF files for inclusion in reports.
Exports data to Excel format with proper formatting.

Needs future proofing for different CIF variants.

Usage examples:
  python cif_to_table.py structure.cif --output report_table.xlsx
  python cif_to_table.py merged.cif --merged --exp-root ./data --output table.xlsx
  python cif_to_table.py structure.cif  # auto-detect merged dataset

"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("Error: openpyxl is required. Install with: pip install openpyxl", file=sys.stderr)
    sys.exit(1)


class CIFParser:
    """Parser for CIF (Crystallographic Information File) format."""
    
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.data = {}
        self._parse()
    
    def _parse(self):
        """Parse the CIF file and extract key-value pairs."""
        with open(self.filepath, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        
        # Extract data block name
        data_match = re.search(r'^data_(\S+)', content, re.MULTILINE)
        if data_match:
            self.data['_data_name'] = data_match.group(1)
        
        # Parse multiline text blocks first (format: _key\n;\ntext\n;)
        multiline_pattern = re.compile(r'^(_[\w.-]+)\s*\n;\s*\n(.*?)\n;\s*$', re.MULTILINE | re.DOTALL)
        for match in multiline_pattern.finditer(content):
            key = match.group(1)
            value = match.group(2).strip()
            self.data[key] = value
        
        # Parse simple key-value pairs (format: _key value)
        # Keys can contain letters, numbers, dots, hyphens, underscores, and slashes
        pattern = re.compile(r'^(_[\w./-]+)\s+(.+?)$', re.MULTILINE)
        for match in pattern.finditer(content):
            key = match.group(1)
            # Skip if already parsed as multiline
            if key in self.data:
                continue
            value = match.group(2).strip()
            # Remove quotes if present
            if value.startswith("'") and value.endswith("'"):
                value = value[1:-1]
            elif value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            self.data[key] = value
    
    def get(self, key: str, default: str = '?') -> str:
        """Get a value from the CIF data."""
        return self.data.get(key, default)

    def get_first(self, keys: List[str], default: str = '?') -> str:
        """Get the first non-empty value from a list of CIF keys."""
        for key in keys:
            value = self.get(key, default)
            if value not in ('?', '.', ''):
                return value
        return default

    def is_electron_diffraction(self) -> bool:
        """Check whether diffraction probe indicates electron diffraction data."""
        probe = self.get('_diffrn_radiation_probe', '')
        return 'electron' in probe.lower()
    
    def has_merged_runs(self) -> bool:
        """Check if this CIF contains merged data collections."""
        measurement_details = self.get('_diffrn_measurement_details', '')
        return 'List of Runs' in measurement_details
    
    def get_formula_weight(self) -> str:
        """Get formula weight with proper formatting."""
        fw = self.get('_chemical_formula_weight')
        try:
            return f"{float(fw):.3f}"
        except ValueError:
            return fw
    
    def get_theta_range(self) -> str:
        """Get 2θ range for data collection."""
        theta_min = self.get('_diffrn_reflns_theta_min')
        theta_max = self.get('_diffrn_reflns_theta_max')
        
        if theta_min != '?' and theta_max != '?':
            try:
                # Values are in radians (theta), display as 2theta in radians
                theta_min_val = float(theta_min)
                theta_max_val = float(theta_max)
                two_theta_min = theta_min_val * 2
                two_theta_max = theta_max_val * 2
                return f"{two_theta_min:.2f} to {two_theta_max:.2f}"
            except ValueError:
                pass
        return f"{theta_min} to {theta_max}"
    
    def get_index_ranges(self) -> str:
        """Get Miller index ranges."""
        h_min = self.get('_diffrn_reflns_limit_h_min')
        h_max = self.get('_diffrn_reflns_limit_h_max')
        k_min = self.get('_diffrn_reflns_limit_k_min')
        k_max = self.get('_diffrn_reflns_limit_k_max')
        l_min = self.get('_diffrn_reflns_limit_l_min')
        l_max = self.get('_diffrn_reflns_limit_l_max')
        
        return f"{h_min} ≤ h ≤ {h_max}, {k_min} ≤ k ≤ {k_max}, {l_min} ≤ l ≤ {l_max}"
    
    def get_independent_reflections(self) -> str:
        """Get independent reflections with R values."""
        n_total = self.get('_reflns_number_total')
        rint = self.get('_diffrn_reflns_av_R_equivalents')
        rsigma = self.get('_diffrn_reflns_av_unetI/netI')
        
        return f"{n_total} [Rint = {rint}, Rsigma = {rsigma}]"
    
    def get_data_restraints_params(self) -> str:
        """Get data/restraints/parameters."""
        data = self.get('_refine_ls_number_reflns')
        restraints = self.get('_refine_ls_number_restraints')
        params = self.get('_refine_ls_number_parameters')
        
        return f"{data}/{restraints}/{params}"
    
    def get_final_r_i(self) -> str:
        """Get final R indexes for I>=2σ(I)."""
        r1 = self.get('_refine_ls_R_factor_gt')
        wr2 = self.get('_refine_ls_wR_factor_gt')
        
        return f"R1 = {r1}, wR2 = {wr2}"
    
    def get_final_r_all(self) -> str:
        """Get final R indexes for all data."""
        r1 = self.get('_refine_ls_R_factor_all')
        wr2 = self.get('_refine_ls_wR_factor_ref')
        
        return f"R1 = {r1}, wR2 = {wr2}"
    
    def get_diff_potential(self) -> str:
        """Get difference potential max/min."""
        max_pot = self.get('_refine_diff.potential_max')
        min_pot = self.get('_refine_diff.potential_min')
        
        return f"{max_pot}, {min_pot}"
    
    def get_density_potential(self) -> str:
        """Get electron density max/min."""
        max_den = self.get('_refine_diff_density_max')
        min_den = self.get('_refine_diff_density_min')
        
        return f"{max_den}, {min_den}"
    
    def extract_loop(self, *field_names: str) -> List[Dict[str, str]]:
        """Extract data from a loop_ construct in the CIF file.
        
        Args:
            field_names: CIF data names to extract from the loop
            
        Returns:
            List of dictionaries, one per data row, with keys being the field names
        """
        with open(self.filepath, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            # Find loop_ keyword
            if line == 'loop_':
                # Collect field names in this loop
                loop_fields = []
                i += 1
                
                while i < len(lines):
                    field_line = lines[i].strip()
                    if not field_line or field_line.startswith('#'):
                        i += 1
                        continue
                    if field_line.startswith('_'):
                        loop_fields.append(field_line)
                        i += 1
                    else:
                        break
                
                # Check if this loop contains any of our requested fields
                if any(field in loop_fields for field in field_names):
                    # Parse data rows
                    data_rows = []
                    
                    while i < len(lines):
                        data_line = lines[i].strip()
                        
                        # Stop at next CIF construct or empty section
                        if (not data_line or 
                            data_line.startswith('_') or 
                            data_line.startswith('loop_') or
                            data_line.startswith('data_') or
                            data_line.startswith('#')):
                            break
                        
                        # Parse the data line (handle quoted values)
                        values = self._parse_data_line(data_line)
                        
                        if values and len(values) == len(loop_fields):
                            row_dict = dict(zip(loop_fields, values))
                            data_rows.append(row_dict)
                        
                        i += 1
                    
                    return data_rows
            
            i += 1
        
        return []
    
    def _parse_data_line(self, line: str) -> List[str]:
        """Parse a CIF data line handling quoted values."""
        values = []
        in_quotes = False
        current_value = ""
        quote_char = None
        
        j = 0
        while j < len(line):
            char = line[j]
            
            if not in_quotes:
                if char in ("'", '"'):
                    in_quotes = True
                    quote_char = char
                    current_value = ""
                elif char.isspace():
                    if current_value:
                        values.append(current_value)
                        current_value = ""
                else:
                    current_value += char
            else:
                if char == quote_char:
                    in_quotes = False
                    values.append(current_value)
                    current_value = ""
                    quote_char = None
                else:
                    current_value += char
            
            j += 1
        
        if current_value:
            values.append(current_value)
        
        return values


def parse_cif_od(filepath: Path) -> Dict[str, str]:
    """Parse a .cif_od file to extract cell parameters for individual collections."""
    data = {}
    
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    
    # Parse key-value pairs (keys can contain letters, numbers, dots, hyphens, underscores)
    pattern = re.compile(r'^(_[\w.-]+)\s+(.+?)$', re.MULTILINE)
    for match in pattern.finditer(content):
        key = match.group(1)
        value = match.group(2).strip()
        if value.startswith("'") and value.endswith("'"):
            value = value[1:-1]
        elif value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        data[key] = value
    
    return data


def find_exp_folders(root_dir: Path, cif_name: str) -> List[int]:
    """Find exp_# folders that correspond to this merged CIF file.
    
    Extract experiment numbers from CIF filename (e.g., m_971_973_974... -> [971, 973, 974, ...])
    """
    # Extract numbers from filename like "m_971_973_974_978_980_981"
    numbers = re.findall(r'\d+', cif_name)
    exp_numbers = [int(n) for n in numbers]
    
    # Verify these folders exist (allow suffixes like exp_4290_cf)
    existing = []
    for num in exp_numbers:
        direct_matches = [p for p in root_dir.glob(f"exp_{num}*") if p.is_dir()]
        if direct_matches:
            existing.append(num)
            continue

        recursive_matches = [p for p in root_dir.rglob(f"exp_{num}*") if p.is_dir()]
        if recursive_matches:
            existing.append(num)
    
    return sorted(set(existing))


def find_all_exp_folders(root_dir: Path) -> List[int]:
    """Find all exp_#### folders in a directory.
    
    Args:
        root_dir: Root directory to search
        
    Returns:
        Sorted list of experiment numbers found
    """
    exp_numbers = []
    
    for item in root_dir.iterdir():
        if item.is_dir():
            match = re.match(r'^exp_(\d+)$', item.name)
            if match:
                exp_numbers.append(int(match.group(1)))
    
    return sorted(exp_numbers)


def collect_merged_data(root_dir: Path, exp_numbers: Optional[List[int]] = None) -> List[Tuple[str, Dict[str, str]]]:
    """Collect cell parameters from individual .cif_od files.
    
    If exp_numbers is provided, looks for .cif_od files in exp_### subdirectories.
    If exp_numbers is None or empty, collects all .cif_od files directly from root_dir.
    
    Returns:
        List of tuples: (filename, data_dict)
    """
    collections = []
    
    def is_individual_collection_file(path: Path) -> bool:
        # Prefer individual collection files over merged files like m_4290_4291.cif_od
        return path.name.lower().startswith("exp_")

    # If exp_numbers provided, use exp_### folder structure
    if exp_numbers:
        for exp_num in exp_numbers:
            candidate_folders = [p for p in root_dir.glob(f"exp_{exp_num}*") if p.is_dir()]
            if not candidate_folders:
                candidate_folders = [p for p in root_dir.rglob(f"exp_{exp_num}*") if p.is_dir()]

            if not candidate_folders:
                print(f"Warning: Folder not found for exp_{exp_num} under {root_dir}", file=sys.stderr)
                continue

            # Prefer direct files in each folder, then recursive files
            selected_for_exp = None
            for exp_folder in sorted(candidate_folders):
                direct_files = sorted(exp_folder.glob(f"exp_{exp_num}*.cif_od"))
                recursive_files = sorted(exp_folder.rglob(f"exp_{exp_num}*.cif_od")) if not direct_files else []
                candidate_files = direct_files if direct_files else recursive_files

                if not candidate_files:
                    continue

                individual_files = [p for p in candidate_files if is_individual_collection_file(p)]
                files_to_consider = individual_files if individual_files else candidate_files

                # Prefer exact exp_####.cif_od if present
                exact_name = f"exp_{exp_num}.cif_od"
                preferred = next((p for p in files_to_consider if p.name.lower() == exact_name), None)
                selected_for_exp = preferred if preferred else files_to_consider[0]
                break

            if selected_for_exp is None:
                print(f"Warning: No .cif_od file found for exp_{exp_num}", file=sys.stderr)
                continue

            print(f"  Loading: {selected_for_exp.relative_to(root_dir)}")
            data = parse_cif_od(selected_for_exp)
            collections.append((str(selected_for_exp.relative_to(root_dir)), data))
    else:
        # Fallback: prefer individual exp_*.cif_od files in subfolders, then root-level .cif_od files
        print(f"  No matched exp_### folders found, searching for individual .cif_od files under {root_dir}")
        exp_cif_od_files = sorted(
            p for p in root_dir.rglob("exp_*.cif_od")
            if p.is_file()
        )

        cif_od_files = exp_cif_od_files if exp_cif_od_files else sorted(
            p for p in root_dir.glob("*.cif_od")
            if p.is_file()
        )

        if not cif_od_files:
            print(f"Warning: No .cif_od files found in {root_dir}", file=sys.stderr)
            return collections
        
        # In root-level fallback, prefer non-merged files when available
        if not exp_cif_od_files:
            non_merged = [p for p in cif_od_files if not p.name.lower().startswith("m_")]
            if non_merged:
                cif_od_files = non_merged

        print(f"  Found {len(cif_od_files)} .cif_od files")
        for cif_od_file in cif_od_files:
            rel_path = cif_od_file.relative_to(root_dir) if cif_od_file.is_relative_to(root_dir) else cif_od_file
            print(f"  Loading: {rel_path}")
            data = parse_cif_od(cif_od_file)
            collections.append((str(rel_path), data))
    
    return collections


def build_collection_stems_by_exp(collections: List[Tuple[str, Dict[str, str]]]) -> Dict[int, List[str]]:
    """Map experiment numbers to individual collection stems from merged data files."""
    stems_by_exp: Dict[int, List[str]] = {}

    for filename, _ in collections:
        stem = Path(filename).stem
        match = re.search(r'exp_(\d+)', stem, re.IGNORECASE)
        if not match:
            continue

        exp_num = int(match.group(1))
        stems = stems_by_exp.setdefault(exp_num, [])
        if stem not in stems:
            stems.append(stem)

    return stems_by_exp


def resolve_enantiomers_search_root(root_dir: Path, is_merged: bool) -> Path:
    """Resolve where Enantiomers refinements should be searched for."""
    if not is_merged:
        return root_dir

    parent_dir = root_dir.parent
    if parent_dir != root_dir and any(path.is_dir() for path in parent_dir.glob('exp_*')):
        return parent_dir

    return root_dir


def create_alternative_table(cif: CIFParser) -> List[Tuple[str, str]]:
    """Create alternative format crystallographic data table."""
    
    # Calculate Z' = Z / multiplicity of general position
    def get_z_prime():
        # Try to get Z' directly from CIF first
        z_prime_direct = cif.get('_cell_formula_units_Z_prime')
        if z_prime_direct != '?':
            return z_prime_direct
        
        # Calculate from Z and space group multiplicity
        z_val = cif.get('_cell_formula_units_Z')
        if z_val == '?':
            return '?'
        
        # Get multiplicity from symmetry operations loop
        symops = cif.extract_loop('_space_group_symop_id', '_space_group_symop_operation_xyz')
        if symops:
            multiplicity = len(symops)
            try:
                z = float(z_val)
                z_prime = z / multiplicity
                return f"{z_prime:.3f}".rstrip('0').rstrip('.')
            except ValueError:
                return '?'
        
        return '?'
    
    table_data = [
        ("Formula", cif.get('_chemical_formula_sum')),
        ("ρ(calc) / g cm^{-3}", cif.get('_exptl_crystal_density_diffrn')),
        ("Formula Weight", cif.get_formula_weight()),
        ("Colour", cif.get('_exptl_crystal_colour')),  # TODO: Verify CIF data name
        ("T / K", cif.get('_cell_measurement_temperature')),
        ("Crystal System", cif.get('_space_group_crystal_system')),
        ("Space Group", cif.get('_space_group_name_H-M_alt')),
        ("\\textit{a} / Å", cif.get('_cell_length_a')),
        ("\\textit{b} / Å", cif.get('_cell_length_b')),
        ("\\textit{c} / Å", cif.get('_cell_length_c')),
        ("\\textit{α} / °", cif.get('_cell_angle_alpha')),
        ("\\textit{β} / °", cif.get('_cell_angle_beta')),
        ("\\textit{γ} / °", cif.get('_cell_angle_gamma')),
        ("V / Å^{3}", cif.get('_cell_volume')),
        ("Z", cif.get('_cell_formula_units_Z')),
        ("Z'", get_z_prime()),
        ("Radiation type", cif.get('_diffrn_radiation_probe')),
        ("Wavelength λ / Å", cif.get('_diffrn_radiation_wavelength')),
        ("θ_{min} / °", cif.get('_diffrn_reflns_theta_min')),
        ("θ_{max} / °", cif.get('_diffrn_reflns_theta_max')),
        ("Measured Refl's.", cif.get('_diffrn_reflns_number')),
        ("Indep't Refl's", cif.get('_reflns_number_total')),
        ("Refl's I≥2 σ(I)", cif.get('_reflns_number_gt')),
        ("Rint", cif.get('_diffrn_reflns_av_R_equivalents')),
    ]

    if cif.is_electron_diffraction():
        table_data.append(("Refinement theory", cif.get('_refine.diffraction_theory')))
        table_data.append(("Number of crystals", cif.get('_exptl_crystals_number')))

    table_data.extend([
        ("Parameters", cif.get('_refine_ls_number_parameters')),
        ("Restraints", cif.get('_refine_ls_number_restraints')),
        ("Largest Peak", (lambda: cif.get('_refine_diff.potential_max') if cif.is_electron_diffraction() else cif.get('_refine_diff_density_max'))()),
        ("Deepest Hole", (lambda: cif.get('_refine_diff.potential_min') if cif.is_electron_diffraction() else cif.get('_refine_diff_density_min'))()),
        # ("Deepest Hole", cif.get('_refine_diff.potential_min')),
        ("GooF", cif.get('_refine_ls_goodness_of_fit_ref')),
        ("wR_{2} (all data)", cif.get('_refine_ls_wR_factor_ref')),
        ("wR_{2}", cif.get('_refine_ls_wR_factor_gt')),
        ("R_{1} (all data)", cif.get('_refine_ls_R_factor_all')),
        ("R_{1}", cif.get('_refine_ls_R_factor_gt')),
    ])

    return table_data


def create_main_table(cif: CIFParser) -> List[Tuple[str, str]]:
    """Create the main crystallographic data table."""
    # Format cell parameters with uncertainty
    def format_cell_param(key):
        val = cif.get(key)
        return val.replace('(', '(') if val != '?' else val
    
    table_data = [
        ("Identification code", cif.get('_data_name', cif.data.get('_data_name', '?'))),
        ("Empirical formula", cif.get('_chemical_formula_sum')),
        ("Formula weight", cif.get_formula_weight()),
        ("Temperature / K", cif.get('_cell_measurement_temperature')),
        ("Crystal system", cif.get('_space_group_crystal_system')),
        ("Space group", cif.get('_space_group_name_H-M_alt')),
        ("\\textit{a} / Å", format_cell_param('_cell_length_a')),
        ("\\textit{b} / Å", format_cell_param('_cell_length_b')),
        ("\\textit{c} / Å", format_cell_param('_cell_length_c')),
        ("\\textit{α} / °", format_cell_param('_cell_angle_alpha')),
        ("\\textit{β} / °", format_cell_param('_cell_angle_beta')),
        ("\\textit{γ} / °", format_cell_param('_cell_angle_gamma')),
        ("Volume / Å^{3}", format_cell_param('_cell_volume')),
        ("Z", cif.get('_cell_formula_units_Z')),
        ("ρ(calc) / g cm³", cif.get('_exptl_crystal_density_diffrn')),
        ("F(000)", cif.get('_exptl_crystal_F_000')),
        ("Radiation", cif.get('_diffrn_radiation_probe')),
        ("Wavelength λ / Å", cif.get('_diffrn_radiation_wavelength')),
        ("2Θ range for data collection/°", cif.get_theta_range()),
        ("Index ranges", cif.get_index_ranges()),
        ("Reflections collected", cif.get('_diffrn_reflns_number')),
        ("Independent reflections", cif.get_independent_reflections()),
    ]

    if cif.is_electron_diffraction():
        table_data.append(("Refinement theory", cif.get('_refine.diffraction_theory')))
        table_data.append(("Number of crystals", cif.get('_exptl_crystals_number')))

    table_data.extend([
        ("Data/restraints/parameters", cif.get_data_restraints_params()),
        ("Goodness-of-fit on F^{2}", cif.get('_refine_ls_goodness_of_fit_ref')),
        ("Final R indexes [I>=2σ (I)]", cif.get_final_r_i()),
        ("Final R indexes [all data]", cif.get_final_r_all()),
    ])

    if cif.is_electron_diffraction():
        table_data.append(("Δφmax, Δφmin (e Å^{-1})", cif.get_diff_potential()))
    else:
        table_data.append(("Δρmax, Δρmin (e Å^{-3})", cif.get_density_potential()))

    return table_data


def create_atom_site_table(cif: CIFParser) -> Tuple[List[str], List[List[str]]]:
    """Create fractional atomic coordinates table."""
    # Extract atom site loop
    atoms = cif.extract_loop(
        '_atom_site_label',
        '_atom_site_type_symbol',
        '_atom_site_fract_x',
        '_atom_site_fract_y',
        '_atom_site_fract_z',
        '_atom_site_U_iso_or_equiv',
        '_atom_site_occupancy'
    )
    
    if not atoms:
        return [], []
    
    headers = ['Atom', 'x', 'y', 'z', 'U(eq)']
    rows = []
    
    for atom in atoms:
        # Skip hydrogen atoms for this table
        label = atom.get('_atom_site_label', '')
        if label.startswith('H'):
            continue
        
        rows.append([
            label,
            atom.get('_atom_site_fract_x', '?'),
            atom.get('_atom_site_fract_y', '?'),
            atom.get('_atom_site_fract_z', '?'),
            atom.get('_atom_site_U_iso_or_equiv', '?')
        ])
    
    return headers, rows


def create_aniso_table(cif: CIFParser) -> Tuple[List[str], List[List[str]]]:
    """Create anisotropic displacement parameters table."""
    aniso = cif.extract_loop(
        '_atom_site_aniso_label',
        '_atom_site_aniso_U_11',
        '_atom_site_aniso_U_22',
        '_atom_site_aniso_U_33',
        '_atom_site_aniso_U_23',
        '_atom_site_aniso_U_13',
        '_atom_site_aniso_U_12'
    )
    
    if not aniso:
        return [], []
    
    headers = ['Atom', 'U11', 'U22', 'U33', 'U23', 'U13', 'U12']
    rows = []
    
    for atom in aniso:
        rows.append([
            atom.get('_atom_site_aniso_label', '?'),
            atom.get('_atom_site_aniso_U_11', '?'),
            atom.get('_atom_site_aniso_U_22', '?'),
            atom.get('_atom_site_aniso_U_33', '?'),
            atom.get('_atom_site_aniso_U_23', '?'),
            atom.get('_atom_site_aniso_U_13', '?'),
            atom.get('_atom_site_aniso_U_12', '?')
        ])
    
    return headers, rows


def create_bond_lengths_table(cif: CIFParser) -> Tuple[List[str], List[List[str]]]:
    """Create bond lengths table."""
    bonds = cif.extract_loop(
        '_geom_bond_atom_site_label_1',
        '_geom_bond_atom_site_label_2',
        '_geom_bond_distance'
    )
    
    if not bonds:
        return [], []
    
    headers = ['Atom', 'Atom', 'Length / Å']
    rows = []
    
    for bond in bonds:
        atom1 = bond.get('_geom_bond_atom_site_label_1', '?')
        atom2 = bond.get('_geom_bond_atom_site_label_2', '?')
        distance = bond.get('_geom_bond_distance', '?')
        rows.append([atom1, atom2, distance])
    
    return headers, rows


def create_bond_angles_table(cif: CIFParser) -> Tuple[List[str], List[List[str]]]:
    """Create bond angles table."""
    angles = cif.extract_loop(
        '_geom_angle_atom_site_label_1',
        '_geom_angle_atom_site_label_2',
        '_geom_angle_atom_site_label_3',
        '_geom_angle'
    )
    
    if not angles:
        return [], []
    
    headers = ['Atom', 'Atom', 'Atom', 'Angle / °']
    rows = []
    
    for angle in angles:
        atom1 = angle.get('_geom_angle_atom_site_label_1', '?')
        atom2 = angle.get('_geom_angle_atom_site_label_2', '?')
        atom3 = angle.get('_geom_angle_atom_site_label_3', '?')
        angle_val = angle.get('_geom_angle', '?')
        rows.append([atom1, atom2, atom3, angle_val])
    
    return headers, rows


def create_torsion_angles_table(cif: CIFParser) -> Tuple[List[str], List[List[str]]]:
    """Create torsion angles table."""
    torsions = cif.extract_loop(
        '_geom_torsion_atom_site_label_1',
        '_geom_torsion_atom_site_label_2',
        '_geom_torsion_atom_site_label_3',
        '_geom_torsion_atom_site_label_4',
        '_geom_torsion'
    )
    
    if not torsions:
        return [], []
    
    headers = ['Atom', 'Atom', 'Atom', 'Atom', 'Angle / °']
    rows = []
    
    for torsion in torsions:
        atom1 = torsion.get('_geom_torsion_atom_site_label_1', '?')
        atom2 = torsion.get('_geom_torsion_atom_site_label_2', '?')
        atom3 = torsion.get('_geom_torsion_atom_site_label_3', '?')
        atom4 = torsion.get('_geom_torsion_atom_site_label_4', '?')
        angle = torsion.get('_geom_torsion', '?')
        rows.append([atom1, atom2, atom3, atom4, angle])
    
    return headers, rows


def create_hydrogen_atoms_table(cif: CIFParser) -> Tuple[List[str], List[List[str]]]:
    """Create hydrogen atom coordinates table."""
    atoms = cif.extract_loop(
        '_atom_site_label',
        '_atom_site_type_symbol',
        '_atom_site_fract_x',
        '_atom_site_fract_y',
        '_atom_site_fract_z',
        '_atom_site_U_iso_or_equiv'
    )
    
    if not atoms:
        return [], []
    
    headers = ['Atom', 'x', 'y', 'z', 'U(eq)']
    rows = []
    
    for atom in atoms:
        # Only include hydrogen atoms
        label = atom.get('_atom_site_label', '')
        if not label.startswith('H'):
            continue
        
        rows.append([
            label,
            atom.get('_atom_site_fract_x', '?'),
            atom.get('_atom_site_fract_y', '?'),
            atom.get('_atom_site_fract_z', '?'),
            atom.get('_atom_site_U_iso_or_equiv', '?')
        ])
    
    return headers, rows


def create_hydrogen_bonds_table(cif: CIFParser) -> Tuple[List[str], List[List[str]]]:
    """Create hydrogen bond information table."""
    hbonds = cif.extract_loop(
        '_geom_hbond_atom_site_label_D',
        '_geom_hbond_atom_site_label_H',
        '_geom_hbond_atom_site_label_A',
        '_geom_hbond_distance_DH',
        '_geom_hbond_distance_HA',
        '_geom_hbond_distance_DA',
        '_geom_hbond_angle_DHA'
    )
    
    if not hbonds:
        return [], []
    
    headers = ['D-H...A', 'd(D-H) / Å', 'd(H...A) / Å', 'd(D...A) / Å', 'D-H...A / °']
    rows = []
    
    for hbond in hbonds:
        d_atom = hbond.get('_geom_hbond_atom_site_label_D', '?')
        h_atom = hbond.get('_geom_hbond_atom_site_label_H', '?')
        a_atom = hbond.get('_geom_hbond_atom_site_label_A', '?')
        
        rows.append([
            f"{d_atom}-{h_atom}...{a_atom}",
            hbond.get('_geom_hbond_distance_DH', '?'),
            hbond.get('_geom_hbond_distance_HA', '?'),
            hbond.get('_geom_hbond_distance_DA', '?'),
            hbond.get('_geom_hbond_angle_DHA', '?')
        ])
    
    return headers, rows


def is_sohncke_space_group(space_group: str, space_group_number: Optional[str] = None) -> bool:
    """Check if a space group is a Sohncke space group (chiral, no inversion center).
    
    Sohncke space groups are the 65 space groups that can contain chiral molecules.
    These are the only space groups where absolute structure determination is relevant.
    
    Args:
        space_group: Space group symbol (Hermann-Mauguin notation)
        
    Returns:
        True if the space group is a Sohncke space group
    """
    # List of Sohncke space group numbers (1-230)
    sohncke_numbers = [
        1, 3, 4, 5, 16, 17, 18, 19, 20, 21, 22, 23, 24, 75, 76, 77, 78, 79, 80,
        89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 143, 144, 145, 146, 149, 150,
        151, 152, 153, 154, 155, 168, 169, 170, 171, 172, 173, 177, 178, 179,
        180, 181, 182, 195, 196, 197, 198, 199, 207, 208, 209, 210, 211, 212, 213
    ]
    
    # Common Sohncke space group symbols (full Hermann-Mauguin)
    sohncke_symbols = [
        'P1', 'P2', 'P21', 'C2', 'P222', 'P2221', 'P21212', 'P212121', 'C2221',
        'C222', 'F222', 'I222', 'I212121', 'P4', 'P41', 'P42', 'P43', 'I4', 'I41',
        'P422', 'P4212', 'P4122', 'P41212', 'P4222', 'P42212', 'P4322', 'P43212',
        'I422', 'I4122', 'P3', 'P31', 'P32', 'R3', 'P312', 'P321', 'P3112', 'P3121',
        'P3212', 'P3221', 'R32', 'P6', 'P61', 'P65', 'P62', 'P64', 'P63', 'P622',
        'P6122', 'P6522', 'P6222', 'P6422', 'P6322', 'P23', 'F23', 'I23', 'P213',
        'I213', 'P432', 'P4232', 'F432', 'F4132', 'I432', 'P4332', 'P4132', 'I4132'
    ]
    
    # First preference: explicit space-group number from CIF when present.
    if space_group_number not in (None, '?', '.', ''):
        try:
            return int(str(space_group_number).strip()) in sohncke_numbers
        except ValueError:
            pass

    # Clean up space-group symbols and support full HM forms such as "C 1 2 1".
    sg_clean = re.sub(r'\s+', '', space_group.strip())
    sg_tokens = [token for token in re.split(r'\s+', space_group.strip()) if token]
    sg_without_identity_tokens = ''.join(token for token in sg_tokens if token != '1')
    
    # Check against symbol list
    if sg_clean in sohncke_symbols or sg_without_identity_tokens in sohncke_symbols:
        return True
    
    # Try to extract space group number if present (e.g., "P 21 21 21" or "P212121 (19)")
    number_match = re.search(r'\((\d+)\)', space_group)
    if number_match:
        sg_number = int(number_match.group(1))
        return sg_number in sohncke_numbers
    
    return False


def collect_absolute_structure_from_cif(cif: CIFParser) -> Optional[List[Dict[str, str]]]:
    """Build absolute-structure data from CIF tags when Enantiomers logs are unavailable."""
    flack_value = cif.get_first([
        '_refine_ls_abs_structure_Flack',
        '_refine_ls_abs_structure_flack',
        '_refine_ls_abs_structure.flack',
    ])
    parsons_value = cif.get_first([
        '_refine_ls_abs_structure_Parsons',
        '_refine_ls_abs_structure_parsons',
        '_refine_ls_abs_structure.parsons',
    ])
    hooft_value = cif.get_first([
        '_refine_ls_abs_structure_Hooft',
        '_refine_ls_abs_structure_hooft',
        '_refine_ls_abs_structure.hooft',
    ])
    details = cif.get_first([
        '_refine_ls_abs_structure_details',
        '_refine_ls_abs_structure.details',
    ])

    if all(value in ('?', '.', '') for value in (flack_value, parsons_value, hooft_value, details)):
        return None

    lines = [
        '+++ Absolute structure from CIF +++',
        f'Flack parameter: {flack_value}',
        f'Parsons parameter: {parsons_value}',
        f'Hooft parameter: {hooft_value}',
    ]
    if details not in ('?', '.', ''):
        lines.append(f'Details: {details}')

    return [
        {
            'exp_name': 'CIF refinement',
            'z_score_raw': flack_value,
            'z_score_noise_adjusted': '?',
            'z_score_display': flack_value,
            'dR1': '?',
            'source_path': 'CIF tags',
            'full_block': '\n'.join(lines),
        }
    ]


def find_enantiomers_folders(
    root_dir: Path,
    exp_numbers: List[int],
    collection_stems_by_exp: Optional[Dict[int, List[str]]] = None,
) -> List[Tuple[int, Path]]:
    """Find all Enantiomers folders within experiment directories.
    
    Searches in: exp_#### > struct > olex2_exp_####* > Enantiomers
    
    Args:
        root_dir: Root directory containing exp_#### folders
        exp_numbers: List of experiment numbers to search
        
    Returns:
        List of tuples: (exp_number, path_to_enantiomers_folder)
    """
    enantiomers_folders = []
    
    for exp_num in exp_numbers:
        exp_folder = root_dir / f"exp_{exp_num}"
        
        if not exp_folder.exists():
            continue
        
        # Look in struct subfolder
        struct_folder = exp_folder / "struct"
        if not struct_folder.exists():
            continue
        
        olex2_folders: List[Path] = []
        preferred_stems = (collection_stems_by_exp or {}).get(exp_num, [])

        for stem in preferred_stems:
            direct_folder = struct_folder / f"olex2_{stem}"
            if direct_folder.is_dir():
                olex2_folders.append(direct_folder)
                continue

            olex2_folders.extend(path for path in struct_folder.rglob(f"olex2_{stem}") if path.is_dir())

        if not olex2_folders:
            # Fallback for pre-existing layouts where only the experiment number is available.
            olex2_folders = list(struct_folder.glob(f"olex2_exp_{exp_num}*"))

        seen_folders = set()
        unique_olex2_folders = []
        for olex2_folder in olex2_folders:
            normalized = str(olex2_folder.resolve())
            if normalized in seen_folders:
                continue
            seen_folders.add(normalized)
            unique_olex2_folders.append(olex2_folder)
        
        for olex2_folder in unique_olex2_folders:
            if not olex2_folder.is_dir():
                continue
            
            # Look for Enantiomers folder(s)
            enantiomers_dir = olex2_folder / "Enantiomers"
            if enantiomers_dir.exists() and enantiomers_dir.is_dir():
                enantiomers_folders.append((exp_num, enantiomers_dir))
    
    return enantiomers_folders


def parse_enantiomers_log(log_path: Path) -> Optional[Dict[str, str]]:
    """Parse an Enantiomers log.txt file and extract the last block.
    
    Args:
        log_path: Path to the log.txt file
        
    Returns:
        Dictionary with experiment name, Z-score values, dR1, and full block text,
        or None if parsing fails
    """
    if not log_path.exists():
        return None
    
    with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    
    # Find all blocks starting with "+++ Absolute Stereochemistry for exp_####...  +++"
    # The experiment name may have suffixes like exp_3794_s1e313
    block_pattern = re.compile(
        r'(\+\+\+ Absolute Stereochemistry for (exp_\d+\S*)\s+\+\+\+.*?)(?=\+\+\+ Absolute Stereochemistry|$)',
        re.DOTALL
    )
    
    blocks = list(block_pattern.finditer(content))
    
    if not blocks:
        return None
    
    # Get the last block
    last_block = blocks[-1]
    full_block = last_block.group(1).strip()
    exp_name = last_block.group(2)
    
    # Extract Z-score values from lines such as:
    # "ZScore: 13.05, 27.83 (noise adjusted)"
    z_score_raw = '?'
    z_score_noise_adjusted = '?'
    z_match = re.search(
        r'ZScore:\s*([-+]?\d+(?:\.\d+)?),\s*([-+]?\d+(?:\.\d+)?)\s*\((?:noise[- ]adjusted|adjusted noise|noise adjusted)\)',
        full_block,
        re.IGNORECASE,
    )
    if z_match:
        z_score_raw = z_match.group(1)
        z_score_noise_adjusted = z_match.group(2)

    z_score_display = z_score_raw
    if z_score_noise_adjusted not in ('?', '.', ''):
        z_score_display = f"{z_score_raw} ({z_score_noise_adjusted})"
    
    # Extract dR1 from "** Z=X.XX | dR1=Y.Y **"
    dR1 = '?'
    dr1_match = re.search(r'dR1=([\d.]+)', full_block)
    if dr1_match:
        dR1 = dr1_match.group(1)
    
    return {
        'exp_name': exp_name,
        'z_score_raw': z_score_raw,
        'z_score_noise_adjusted': z_score_noise_adjusted,
        'z_score_display': z_score_display,
        'dR1': dR1,
        'full_block': full_block
    }


def collect_enantiomers_data(
    root_dir: Path,
    exp_numbers: List[int],
    collection_stems_by_exp: Optional[Dict[int, List[str]]] = None,
) -> List[Dict[str, str]]:
    """Collect absolute structure data from all Enantiomers folders.
    
    Args:
        root_dir: Root directory containing exp_#### folders
        exp_numbers: List of experiment numbers to search
        
    Returns:
        List of dictionaries with parsed enantiomers data
    """
    all_data = []
    
    enantiomers_folders = find_enantiomers_folders(root_dir, exp_numbers, collection_stems_by_exp)
    
    for exp_num, enantiomers_path in enantiomers_folders:
        log_path = enantiomers_path / "log.txt"
        
        if not log_path.exists():
            print(f"  Warning: No log.txt found in {enantiomers_path}", file=sys.stderr)
            continue
        
        print(f"  Loading: {log_path.relative_to(root_dir)}")
        data = parse_enantiomers_log(log_path)
        
        if data:
            # Add source path for reference
            data['source_path'] = str(enantiomers_path.relative_to(root_dir))
            all_data.append(data)
        else:
            print(f"  Warning: Could not parse {log_path}", file=sys.stderr)
    
    return all_data


def write_enantiomers_sheet(ws, enantiomers_data: List[Dict[str, str]]):
    """Write the absolute structure determination data to a worksheet.
    
    Args:
        ws: openpyxl worksheet
        enantiomers_data: List of parsed enantiomers data dictionaries
    """
    if not enantiomers_data:
        ws['A1'] = "Absolute Structure Determination - No data available"
        ws['A1'].font = Font(italic=True)
        return
    
    header_font = Font(bold=True)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # Title
    ws['A1'] = "Absolute Structure Determination (Olex2 Enantiomers Analysis)"
    ws['A1'].font = Font(bold=True, size=14)
    
    # Summary table
    ws['A3'] = "Summary"
    ws['A3'].font = Font(bold=True, size=12)
    
    # Summary headers
    summary_headers = ['Experiment', 'Z-Score \nraw (noise-adjusted)', 'ΔR1 (%)', 'Source']
    for col_idx, header in enumerate(summary_headers, start=1):
        cell = ws.cell(row=4, column=col_idx, value=header)
        cell.font = header_font
        cell.border = border
        cell.alignment = Alignment(horizontal='center')
    
    # Summary data
    current_row = 5
    for data in enantiomers_data:
        ws.cell(row=current_row, column=1, value=data['exp_name']).border = border
        ws.cell(row=current_row, column=2, value=data.get('z_score_display', data.get('z_score_raw', '?'))).border = border
        ws.cell(row=current_row, column=3, value=data['dR1']).border = border
        ws.cell(row=current_row, column=4, value=data.get('source_path', '')).border = border
        
        for col_idx in range(1, 5):
            ws.cell(row=current_row, column=col_idx).alignment = Alignment(horizontal='center')
        
        current_row += 1
    
    # Set column widths for summary
    ws.column_dimensions['A'].width = 15
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 12
    ws.column_dimensions['D'].width = 50
    
    # Full block content
    current_row += 2
    ws.cell(row=current_row, column=1, value="Full Analysis Output").font = Font(bold=True, size=12)
    current_row += 1
    
    for data in enantiomers_data:
        current_row += 1
        # Source header
        ws.cell(row=current_row, column=1, value=f"Source: {data.get('source_path', data['exp_name'])}")
        ws.cell(row=current_row, column=1).font = Font(bold=True, italic=True)
        current_row += 1
        
        # Write full block content line by line
        for line in data['full_block'].split('\n'):
            ws.cell(row=current_row, column=1, value=line)
            ws.cell(row=current_row, column=1).font = Font(name='Consolas', size=10)
            current_row += 1
        
        current_row += 1  # Extra space between blocks


def create_merged_table(collections: List[Tuple[str, Dict[str, str]]]) -> Tuple[List[str], List[List[str]]]:
    """Create the merged collections table with cell parameters.
    
    Args:
        collections: List of tuples (filename, data_dict)
    """
    def collection_label(filename: str) -> str:
        file_path = Path(filename)

        for part in file_path.parts:
            if part.lower().startswith("exp_"):
                return part

        stem = file_path.stem
        if stem.lower().startswith("exp_"):
            return stem

        return filename

    headers = [""] + [collection_label(filename) for filename, _ in collections]
    
    rows = []
    params = [
        ("a / Å", '_cell_length_a'),
        ("b / Å", '_cell_length_b'),
        ("c / Å", '_cell_length_c'),
        ("α / °", '_cell_angle_alpha'),
        ("β / °", '_cell_angle_beta'),
        ("γ / °", '_cell_angle_gamma'),
        ("Volume / Å³", '_cell_volume'),
        ("h (min, max)", lambda d: f"{d.get('_diffrn_reflns_limit_h_min', '?')}, {d.get('_diffrn_reflns_limit_h_max', '?')}"),
        ("k (min, max)", lambda d: f"{d.get('_diffrn_reflns_limit_k_min', '?')}, {d.get('_diffrn_reflns_limit_k_max', '?')}"),
        ("l (min, max)", lambda d: f"{d.get('_diffrn_reflns_limit_l_min', '?')}, {d.get('_diffrn_reflns_limit_l_max', '?')}"),
    ]
    
    for label, key_or_func in params:
        row = [label]
        for filename, collection in collections:
            if callable(key_or_func):
                value = key_or_func(collection)
            else:
                value = collection.get(key_or_func, '?')
            row.append(value)
        rows.append(row)
    
    return headers, rows


def write_simple_sheet(ws, title: str, data: List[Tuple[str, str]]):
    """Write a simple two-column table to a worksheet."""
    header_font = Font(bold=True)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    ws['A1'] = title
    ws['A1'].font = Font(bold=True, size=14)
    ws.merge_cells('A1:B1')
    
    current_row = 3
    for label, value in data:
        ws.cell(row=current_row, column=1, value=label)
        ws.cell(row=current_row, column=2, value=value)
        ws.cell(row=current_row, column=1).font = header_font
        ws.cell(row=current_row, column=1).border = border
        ws.cell(row=current_row, column=2).border = border
        current_row += 1
    
    ws.column_dimensions['A'].width = 45
    ws.column_dimensions['B'].width = 50


def write_loop_sheet(ws, title: str, headers: List[str], rows: List[List[str]]):
    """Write a loop-based table to a worksheet."""
    if not headers or not rows:
        ws['A1'] = f"{title} - No data available"
        ws['A1'].font = Font(italic=True)
        return
    
    header_font = Font(bold=True)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    ws['A1'] = title
    ws['A1'].font = Font(bold=True, size=14)
    
    # Write headers
    current_row = 3
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=current_row, column=col_idx, value=header)
        cell.font = header_font
        cell.border = border
        cell.alignment = Alignment(horizontal='center')
    
    # Write data
    current_row += 1
    for row_data in rows:
        for col_idx, value in enumerate(row_data, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=value)
            cell.border = border
            cell.alignment = Alignment(horizontal='center')
        current_row += 1
    
    # Auto-size columns
    for col_idx in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = 15


def write_excel(output_path: Path, cif: CIFParser, main_table: List[Tuple[str, str]], 
                merged_table: Optional[Tuple[List[str], List[List[str]]]] = None,
                enantiomers_data: Optional[List[Dict[str, str]]] = None):
    """Write tables to Excel file with formatting."""
    wb = Workbook()
    
    # Sheet 1: Main crystallographic data
    ws_main = wb.active
    ws_main.title = "Crystal Data"
    write_simple_sheet(ws_main, "Crystallographic Data", main_table)
    
    # Add merged table to first sheet if present
    if merged_table:
        headers, rows = merged_table
        header_font = Font(bold=True)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        current_row = len(main_table) + 5
        ws_main.cell(row=current_row, column=1, value="Distinct Data Collections")
        ws_main.cell(row=current_row, column=1).font = Font(bold=True, size=14)
        
        current_row += 1
        for col_idx, header in enumerate(headers, start=1):
            cell = ws_main.cell(row=current_row, column=col_idx, value=header)
            cell.font = header_font
            cell.border = border
            cell.alignment = Alignment(horizontal='center')
        
        current_row += 1
        for row_data in rows:
            for col_idx, value in enumerate(row_data, start=1):
                cell = ws_main.cell(row=current_row, column=col_idx, value=value)
                cell.border = border
                if col_idx == 1:
                    cell.font = Font(bold=True)
                else:
                    cell.alignment = Alignment(horizontal='center')
            current_row += 1
        
        for col_idx in range(2, len(headers) + 1):
            ws_main.column_dimensions[get_column_letter(col_idx)].width = 15
    
    # Sheet 2: Alternative format
    ws_alt = wb.create_sheet(title="Alternative Format")
    alt_table = create_alternative_table(cif)
    write_simple_sheet(ws_alt, "Crystallographic Data (Alternative)", alt_table)
    
    # Sheet 3: Atomic coordinates
    ws_atoms = wb.create_sheet(title="Atomic Coordinates")
    atom_headers, atom_rows = create_atom_site_table(cif)
    write_loop_sheet(ws_atoms, 
                     "Fractional Atomic Coordinates (\u00d7104) and Equivalent Isotropic Displacement Parameters (\u00c52\u00d7103)",
                     atom_headers, atom_rows)
    
    # Sheet 4: Anisotropic displacement parameters
    ws_aniso = wb.create_sheet(title="Aniso Displacements")
    aniso_headers, aniso_rows = create_aniso_table(cif)
    write_loop_sheet(ws_aniso,
                     "Anisotropic Displacement Parameters (\u00c52\u00d7103)",
                     aniso_headers, aniso_rows)
    
    # Sheet 5: Bond lengths
    ws_bonds = wb.create_sheet(title="Bond Lengths")
    bond_headers, bond_rows = create_bond_lengths_table(cif)
    write_loop_sheet(ws_bonds, "Bond Lengths", bond_headers, bond_rows)
    
    # Sheet 6: Bond angles
    ws_angles = wb.create_sheet(title="Bond Angles")
    angle_headers, angle_rows = create_bond_angles_table(cif)
    write_loop_sheet(ws_angles, "Bond Angles", angle_headers, angle_rows)
    
    # Sheet 7: Torsion angles
    ws_torsion = wb.create_sheet(title="Torsion Angles")
    torsion_headers, torsion_rows = create_torsion_angles_table(cif)
    write_loop_sheet(ws_torsion, "Torsion Angles", torsion_headers, torsion_rows)
    
    # Sheet 8: Hydrogen atoms
    ws_hydrogen = wb.create_sheet(title="Hydrogen Atoms")
    h_headers, h_rows = create_hydrogen_atoms_table(cif)
    write_loop_sheet(ws_hydrogen,
                     "Hydrogen Atom Coordinates (\u00c5\u00d7104) and Isotropic Displacement Parameters (\u00c52\u00d7103)",
                     h_headers, h_rows)
    
    # Sheet 9: Hydrogen bonds
    ws_hbonds = wb.create_sheet(title="Hydrogen Bonds")
    hbond_headers, hbond_rows = create_hydrogen_bonds_table(cif)
    write_loop_sheet(ws_hbonds, "Hydrogen Bond Information", hbond_headers, hbond_rows)
    
    # Sheet 10: Absolute Structure (Enantiomers analysis)
    if enantiomers_data:
        ws_enantiomers = wb.create_sheet(title="Absolute Structure")
        write_enantiomers_sheet(ws_enantiomers, enantiomers_data)
    
    wb.save(output_path)
    print(f"Excel file saved to: {output_path}")
    print(f"  Generated {len(wb.sheetnames)} worksheets")


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description='Generate crystallographic tables from CIF files for reports',
        epilog='The script auto-detects merged datasets from "List of Runs" in the CIF.'
    )
    parser.add_argument('cif_file', type=Path, help='Input CIF file')
    parser.add_argument('--output', '-o', type=Path, help='Output Excel file (default: <cif_name>_table.xlsx)')
    parser.add_argument('--merged', '-m', action='store_true', 
                       help='Force treat as merged dataset (auto-detected by default)')
    parser.add_argument('--exp-root', type=Path, default=Path('.'),
                       help='Root directory containing exp_# folders (default: current directory)')
    parser.add_argument('--no-merged-table', action='store_true',
                       help='Skip generating the merged collections table')
    parser.add_argument('--all-enantiomers', action='store_true',
                       help='Search ALL exp_#### folders for Enantiomers data, not just those in the CIF filename')
    
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    
    args = parse_args(list(argv))
    
    # Check CIF file exists
    if not args.cif_file.exists():
        print(f"Error: CIF file not found: {args.cif_file}", file=sys.stderr)
        return 1
    
    # Parse CIF file
    print(f"Parsing CIF file: {args.cif_file}")
    cif = CIFParser(args.cif_file)
    
    # Create main table
    main_table = create_main_table(cif)
    
    # Check for merged dataset
    is_merged = args.merged or cif.has_merged_runs()
    merged_table = None
    collections: List[Tuple[str, Dict[str, str]]] = []
    exp_root = args.exp_root if args.exp_root.exists() else None
    exp_numbers = []
    
    if is_merged and not args.no_merged_table:
        print("\n" + "="*60)
        print("Detected merged dataset (contains 'List of Runs')")
        print("="*60)
        
        # Prompt user for root directory if not already provided
        exp_root = args.exp_root
        if exp_root == Path('.'):
            print("\nTo generate the 'Distinct Data Collections' table, please provide")
            print("the root directory containing exp_# folders with .cif_od files.")
            user_input = input("Enter root directory path for the merged or single dataset (or press Enter to skip): ").strip()
            
            if user_input:
                exp_root = Path(user_input)
                if not exp_root.exists():
                    print(f"Warning: Directory does not exist: {exp_root}", file=sys.stderr)
                    print("Skipping merged collections table.", file=sys.stderr)
                    exp_root = None
            else:
                print("Skipping merged collections table.")
                exp_root = None
        
        if exp_root:
            print(f"\nLooking for individual collections in: {exp_root}")
            
            # Find experiment numbers from CIF filename
            cif_stem = args.cif_file.stem
            exp_numbers = find_exp_folders(exp_root, cif_stem)
            
            if exp_numbers:
                print(f"Found {len(exp_numbers)} experiment folders: {exp_numbers}")
                collections = collect_merged_data(exp_root, exp_numbers)
            else:
                # No exp_### folders found, try loading all .cif_od files from root
                collections = collect_merged_data(exp_root, None)
            
            if collections:
                merged_table = create_merged_table(collections)
                print(f"Collected data from {len(collections)} individual collections")
            else:
                print("Warning: No .cif_od files found", file=sys.stderr)
                print(f"  Expected folders like: exp_971, exp_973, etc. in {exp_root}", file=sys.stderr)
    
    # Check if space group is chiral (Sohncke) - needed for absolute structure determination
    space_group = cif.get('_space_group_name_H-M_alt')
    space_group_number = cif.get('_space_group_IT_number')
    is_chiral = is_sohncke_space_group(space_group, space_group_number)
    
    # Collect enantiomers data for absolute structure determination
    enantiomers_data = None
    if is_chiral:
        if exp_root:
            print(f"\nSpace group {space_group} is chiral (Sohncke).")
            print("Looking for Enantiomers (absolute structure) data...")
            enantiomers_root = resolve_enantiomers_search_root(exp_root, is_merged)
            collection_stems_by_exp = build_collection_stems_by_exp(collections)
            
            # Determine which exp folders to search
            if args.all_enantiomers:
                enantiomers_exp_numbers = find_all_exp_folders(enantiomers_root)
                print(f"  Scanning ALL {len(enantiomers_exp_numbers)} exp_#### folders in {enantiomers_root}")
            elif exp_numbers:
                enantiomers_exp_numbers = exp_numbers
            else:
                # No exp_numbers from CIF filename, scan all
                enantiomers_exp_numbers = find_all_exp_folders(enantiomers_root)
                print(f"  Scanning ALL {len(enantiomers_exp_numbers)} exp_#### folders in {enantiomers_root}")
            
            if enantiomers_exp_numbers:
                enantiomers_data = collect_enantiomers_data(
                    enantiomers_root,
                    enantiomers_exp_numbers,
                    collection_stems_by_exp,
                )
                if enantiomers_data:
                    print(f"Collected absolute structure data from {len(enantiomers_data)} Enantiomers folder(s)")
                else:
                    print("  No Enantiomers data found.")
                    print("  (This is normal if absolute structure determination was not performed)")
            else:
                print("  No exp_#### folders found to search.")
        else:
            print(f"\n** Note: Space group {space_group} is chiral (Sohncke). **", file=sys.stderr)
            print("** Absolute structure determination may be relevant. **", file=sys.stderr)
            if is_merged:
                print("** Use --exp-root to include Enantiomers analysis in the output. **", file=sys.stderr)
            else:
                print("** Specify --exp-root to search for Enantiomers analysis data. **", file=sys.stderr)

        if not enantiomers_data:
            cif_abs_data = collect_absolute_structure_from_cif(cif)
            if cif_abs_data:
                enantiomers_data = cif_abs_data
                print("Using absolute-structure values from CIF tags.")
    
    # Determine output filename
    if args.output:
        output_path = args.output
    else:
        output_path = args.cif_file.parent / f"{args.cif_file.stem}_table.xlsx"
    
    # Write Excel file
    write_excel(output_path, cif, main_table, merged_table, enantiomers_data)
    
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
