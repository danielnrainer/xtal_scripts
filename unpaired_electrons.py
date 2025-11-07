#!/usr/bin/env python3
"""
Unpaired Electrons Calculator for Elements and Oxidation States

This script calculates the number of unpaired electrons for elements in different
oxidation states, accounting for high-spin and low-spin configurations in transition
metal complexes.

Author: Daniel Rainer
Date: 2025-10-22
"""

from typing import Dict, Tuple, Optional, List


class UnpairedElectronsCalculator:
    """
    Calculator for determining unpaired electrons in atoms and ions.
    Handles both high-spin and low-spin configurations for d-block elements.
    """
    
    # Ground state electron configurations for neutral atoms
    ELECTRON_CONFIGS = {
        # s-block
        'H': '[He] 1s1', 'He': '1s2',
        'Li': '[He] 2s1', 'Be': '[He] 2s2',
        'Na': '[Ne] 3s1', 'Mg': '[Ne] 3s2',
        'K': '[Ar] 4s1', 'Ca': '[Ar] 4s2',
        'Rb': '[Kr] 5s1', 'Sr': '[Kr] 5s2',
        'Cs': '[Xe] 6s1', 'Ba': '[Xe] 6s2',
        'Fr': '[Rn] 7s1', 'Ra': '[Rn] 7s2',
        
        # p-block
        'B': '[He] 2s2 2p1', 'C': '[He] 2s2 2p2', 'N': '[He] 2s2 2p3',
        'O': '[He] 2s2 2p4', 'F': '[He] 2s2 2p5', 'Ne': '[He] 2s2 2p6',
        'Al': '[Ne] 3s2 3p1', 'Si': '[Ne] 3s2 3p2', 'P': '[Ne] 3s2 3p3',
        'S': '[Ne] 3s2 3p4', 'Cl': '[Ne] 3s2 3p5', 'Ar': '[Ne] 3s2 3p6',
        'Ga': '[Ar] 3d10 4s2 4p1', 'Ge': '[Ar] 3d10 4s2 4p2',
        'As': '[Ar] 3d10 4s2 4p3', 'Se': '[Ar] 3d10 4s2 4p4',
        'Br': '[Ar] 3d10 4s2 4p5', 'Kr': '[Ar] 3d10 4s2 4p6',
        'In': '[Kr] 4d10 5s2 5p1', 'Sn': '[Kr] 4d10 5s2 5p2',
        'Sb': '[Kr] 4d10 5s2 5p3', 'Te': '[Kr] 4d10 5s2 5p4',
        'I': '[Kr] 4d10 5s2 5p5', 'Xe': '[Kr] 4d10 5s2 5p6',
        'Tl': '[Xe] 4f14 5d10 6s2 6p1', 'Pb': '[Xe] 4f14 5d10 6s2 6p2',
        'Bi': '[Xe] 4f14 5d10 6s2 6p3', 'Po': '[Xe] 4f14 5d10 6s2 6p4',
        'At': '[Xe] 4f14 5d10 6s2 6p5', 'Rn': '[Xe] 4f14 5d10 6s2 6p6',
        'Nh': '[Rn] 5f14 6d10 7s2 7p1', 'Fl': '[Rn] 5f14 6d10 7s2 7p2',
        'Mc': '[Rn] 5f14 6d10 7s2 7p3', 'Lv': '[Rn] 5f14 6d10 7s2 7p4',
        'Ts': '[Rn] 5f14 6d10 7s2 7p5', 'Og': '[Rn] 5f14 6d10 7s2 7p6',
        
        # d-block (3d transition metals)
        'Sc': '[Ar] 3d1 4s2', 'Ti': '[Ar] 3d2 4s2', 'V': '[Ar] 3d3 4s2',
        'Cr': '[Ar] 3d5 4s1', 'Mn': '[Ar] 3d5 4s2', 'Fe': '[Ar] 3d6 4s2',
        'Co': '[Ar] 3d7 4s2', 'Ni': '[Ar] 3d8 4s2', 'Cu': '[Ar] 3d10 4s1',
        'Zn': '[Ar] 3d10 4s2',
        
        # d-block (4d transition metals)
        'Y': '[Kr] 4d1 5s2', 'Zr': '[Kr] 4d2 5s2', 'Nb': '[Kr] 4d4 5s1',
        'Mo': '[Kr] 4d5 5s1', 'Tc': '[Kr] 4d5 5s2', 'Ru': '[Kr] 4d7 5s1',
        'Rh': '[Kr] 4d8 5s1', 'Pd': '[Kr] 4d10', 'Ag': '[Kr] 4d10 5s1',
        'Cd': '[Kr] 4d10 5s2',
        
        # d-block (5d transition metals)
        'La': '[Xe] 5d1 6s2', 'Hf': '[Xe] 4f14 5d2 6s2', 'Ta': '[Xe] 4f14 5d3 6s2',
        'W': '[Xe] 4f14 5d4 6s2', 'Re': '[Xe] 4f14 5d5 6s2', 'Os': '[Xe] 4f14 5d6 6s2',
        'Ir': '[Xe] 4f14 5d7 6s2', 'Pt': '[Xe] 4f14 5d9 6s1', 'Au': '[Xe] 4f14 5d10 6s1',
        'Hg': '[Xe] 4f14 5d10 6s2',

        # d-block (6d transition metals)
        'Rf': '[Rn] 5f14 6d2 7s2', 'Db': '[Rn] 5f14 6d3 7s2', 'Sg': '[Rn] 5f14 6d4 7s2',
        'Bh': '[Rn] 5f14 6d5 7s2', 'Hs': '[Rn] 5f14 6d6 7s2', 'Mt': '[Rn] 5f14 6d7 7s2',
        'Ds': '[Rn] 5f14 6d9 7s1', 'Rg': '[Rn] 5f14 6d10 7s1', 'Cn': '[Rn] 5f14 6d10 7s2',
        
        # f-block (lanthanides)
        'Ce': '[Xe] 4f1 5d1 6s2', 'Pr': '[Xe] 4f3 6s2', 'Nd': '[Xe] 4f4 6s2',
        'Pm': '[Xe] 4f5 6s2', 'Sm': '[Xe] 4f6 6s2', 'Eu': '[Xe] 4f7 6s2',
        'Gd': '[Xe] 4f7 5d1 6s2', 'Tb': '[Xe] 4f9 6s2', 'Dy': '[Xe] 4f10 6s2',
        'Ho': '[Xe] 4f11 6s2', 'Er': '[Xe] 4f12 6s2', 'Tm': '[Xe] 4f13 6s2',
        'Yb': '[Xe] 4f14 6s2', 'Lu': '[Xe] 4f14 5d1 6s2',

        # f-block (actinides)
        'Ac': '[Rn] 6d1 7s2', 'Th': '[Rn] 6d2 7s2', 'Pa': '[Rn] 5f2 6d1 7s2',
        'U':  '[Rn] 5f3 6d1 7s2', 'Np': '[Rn] 5f4 6d1 7s2', 'Pu': '[Rn] 5f6 7s2',
        'Am': '[Rn] 5f7 7s2', 'Cm': '[Rn] 5f7 6d1 7s2', 'Bk': '[Rn] 5f9 7s2',
        'Cf': '[Rn] 5f10 7s2', 'Es': '[Rn] 5f11 7s2', 'Fm': '[Rn] 5f12 7s2',
        'Md': '[Rn] 5f13 7s2', 'No': '[Rn] 5f14 7s2', 'Lr': '[Rn] 5f14 7s2 7p1',
    }
    
    # All d-block transition metals (3d, 4d, 5d series)
    D_BLOCK_ELEMENTS = [
        # 3d series
        'Sc', 'Ti', 'V', 'Cr', 'Mn', 'Fe', 'Co', 'Ni', 'Cu', 'Zn',
        # 4d series
        'Y', 'Zr', 'Nb', 'Mo', 'Tc', 'Ru', 'Rh', 'Pd', 'Ag', 'Cd',
        # 5d series
        'La', 'Hf', 'Ta', 'W', 'Re', 'Os', 'Ir', 'Pt', 'Au', 'Hg',
        # 6d series
        'Rf', 'Db', 'Sg', 'Bh', 'Hs', 'Mt', 'Ds', 'Rg', 'Cn'
    ]
        
    def __init__(self):
        """Initialize the calculator."""
        pass
    
    def parse_valence_electrons(self, element: str, oxidation_state: int) -> Dict[str, int]:
        """
        Calculate the number of electrons in each valence orbital for a given element and oxidation state.
        
        Args:
            element: Element symbol (e.g., 'Fe', 'Mn', 'Ga', case-insensitive)
            oxidation_state: Oxidation state (e.g., 2, 3, -1)
            
        Returns:
            Dictionary with orbital type as key and electron count as value
            e.g., {'d': 6, 's': 0, 'p': 0} for Fe2+
        """
        # Normalize element symbol: capitalize first letter, lowercase rest
        element = element.capitalize()
        
        if element not in self.ELECTRON_CONFIGS:
            raise ValueError(f"Element {element} not in database")
        
        config = self.ELECTRON_CONFIGS[element]
        
        # Parse the configuration to get valence electrons
        d_electrons = 0
        s_electrons = 0
        p_electrons = 0
        f_electrons = 0
        
        # Extract electron counts from configuration
        parts = config.split()
        for part in parts:
            if not part.startswith('['):
                if 'd' in part:
                    d_electrons = int(part.split('d')[1])
                elif 's' in part:
                    s_electrons = int(part.split('s')[1])
                elif 'p' in part:
                    p_electrons = int(part.split('p')[1])
                elif 'f' in part:
                    f_electrons = int(part.split('f')[1])
        
        # For oxidation states, remove electrons from highest energy orbitals first
        # Order of removal: p > s > d > f (for typical cases)
        if oxidation_state > 0:
            electrons_to_remove = oxidation_state
            
            # Remove p electrons first
            if p_electrons >= electrons_to_remove:
                p_electrons -= electrons_to_remove
                electrons_to_remove = 0
            else:
                electrons_to_remove -= p_electrons
                p_electrons = 0
            
            # Then remove s electrons
            if electrons_to_remove > 0:
                if s_electrons >= electrons_to_remove:
                    s_electrons -= electrons_to_remove
                    electrons_to_remove = 0
                else:
                    electrons_to_remove -= s_electrons
                    s_electrons = 0
            
            # Then remove d electrons
            if electrons_to_remove > 0:
                if d_electrons >= electrons_to_remove:
                    d_electrons -= electrons_to_remove
                    electrons_to_remove = 0
                else:
                    electrons_to_remove -= d_electrons
                    d_electrons = 0
            
            # Finally remove f electrons (rare)
            if electrons_to_remove > 0:
                f_electrons = max(0, f_electrons - electrons_to_remove)
                
        elif oxidation_state < 0:
            # Add electrons to the appropriate orbital
            # For simplicity, add to d for transition metals, p for main group
            if d_electrons > 0 or element in self.D_BLOCK_ELEMENTS:
                d_electrons += abs(oxidation_state)
            else:
                p_electrons += abs(oxidation_state)
        
        return {
            'f': max(0, f_electrons),
            'd': max(0, d_electrons),
            's': max(0, s_electrons),
            'p': max(0, p_electrons)
        }
    
    def calculate_unpaired_from_config(self, config: Dict[str, int], 
                                       spin_state: Optional[str] = None) -> int:
        """
        Calculate total unpaired electrons from electron configuration.
        
        Args:
            config: Dictionary with orbital electron counts {'d': n, 's': m, 'p': k, 'f': l}
            spin_state: 'high' or 'low' for d-orbitals (only affects d4-d7)
            
        Returns:
            Total number of unpaired electrons
        """
        total_unpaired = 0
        
        # f electrons (7 orbitals, apply Hund's rule)
        f_electrons = config.get('f', 0)
        if f_electrons > 0:
            if f_electrons <= 7:
                total_unpaired += f_electrons
            else:
                total_unpaired += max(0, 14 - f_electrons)
        
        # d electrons (5 orbitals)
        d_electrons = config.get('d', 0)
        if d_electrons > 0:
            if spin_state == 'low':
                total_unpaired += self.calculate_unpaired_low_spin(d_electrons)
            else:  # high-spin or default
                total_unpaired += self.calculate_unpaired_high_spin(d_electrons)
        
        # s electrons (1 orbital, can have 0, 1, or 2 electrons)
        s_electrons = config.get('s', 0)
        if s_electrons == 1:
            total_unpaired += 1
        # If s_electrons == 0 or 2, no unpaired electrons
        
        # p electrons (3 orbitals)
        p_electrons = config.get('p', 0)
        if p_electrons > 0:
            total_unpaired += self.calculate_unpaired_p_electrons(p_electrons)
        
        return total_unpaired
    
    def calculate_unpaired_high_spin(self, d_electrons: int) -> int:
        """
        Calculate unpaired electrons in high-spin configuration.
        Uses Hund's rule: fill all orbitals singly before pairing.
        
        Args:
            d_electrons: Number of d electrons
            
        Returns:
            Number of unpaired electrons
        """
        if d_electrons <= 0:
            return 0
        if d_electrons > 10:
            return 0  # Fully filled or overfilled
        
        # High-spin: fill all 5 d orbitals singly first
        if d_electrons <= 5:
            return d_electrons
        else:
            # After 5, start pairing
            return 10 - d_electrons
    
    def calculate_unpaired_low_spin(self, d_electrons: int) -> int:
        """
        Calculate unpaired electrons in low-spin configuration.
        Pairs electrons in lower energy t2g orbitals first.
        
        Args:
            d_electrons: Number of d electrons
            
        Returns:
            Number of unpaired electrons
        """
        if d_electrons <= 0:
            return 0
        if d_electrons > 10:
            return 0
        
        # Low-spin (octahedral): t2g fills first (3 orbitals), then eg (2 orbitals)
        # t2g can hold 6 electrons, eg can hold 4
        if d_electrons <= 3:
            # d1, d2, d3: unpaired in t2g
            return d_electrons
        elif d_electrons <= 6:
            # d4, d5, d6: pairing in t2g
            unpaired_t2g = max(0, 6 - d_electrons)
            return unpaired_t2g
        elif d_electrons <= 8:
            # d7, d8: start filling eg
            unpaired_eg = d_electrons - 6
            return unpaired_eg
        else:
            # d9, d10: pairing in eg
            return max(0, 10 - d_electrons)
    
    def calculate_unpaired_p_electrons(self, p_electrons: int) -> int:
        """
        Calculate unpaired electrons in p orbitals.
        
        Args:
            p_electrons: Number of p electrons (0-6)
            
        Returns:
            Number of unpaired electrons
        """
        if p_electrons <= 0:
            return 0
        if p_electrons > 6:
            return 0
        
        # p orbitals: 3 orbitals, fill singly first
        if p_electrons <= 3:
            return p_electrons
        else:
            return 6 - p_electrons
    
    def get_unpaired_electrons(self, element: str, oxidation_state: int = 0,
                               spin_state: Optional[str] = None) -> Dict[str, int]:
        """
        Get the number of unpaired electrons for an element in a given oxidation state.
        
        Args:
            element: Element symbol (e.g., 'Fe', 'Mn', 'O', 'Ga', case-insensitive)
            oxidation_state: Oxidation state (default: 0 for neutral atom)
            spin_state: 'high', 'low', or None for automatic/both
            
        Returns:
            Dictionary with spin state as key and unpaired electrons as value
            For elements where spin state matters, may return both high and low
        """
        element = element.capitalize()
        
        if element not in self.ELECTRON_CONFIGS:
            raise ValueError(f"Element {element} not found in database")
        
        # Get the electron configuration for this oxidation state
        valence_config = self.parse_valence_electrons(element, oxidation_state)
        
        # Check if spin state matters (transition metals with d4-d7 configurations)
        spin_state_matters = (4 <= valence_config['d'] <= 7 and
                             valence_config['s'] == 0 and 
                             valence_config['p'] == 0)
        
        # If specific spin state requested
        if spin_state == 'high':
            unpaired = self.calculate_unpaired_from_config(valence_config, 'high')
            return {'high-spin': unpaired}
        elif spin_state == 'low':
            unpaired = self.calculate_unpaired_from_config(valence_config, 'low')
            return {'low-spin': unpaired}
        
        # If spin state matters and not specified, return both
        if spin_state_matters:
            high_spin = self.calculate_unpaired_from_config(valence_config, 'high')
            low_spin = self.calculate_unpaired_from_config(valence_config, 'low')
            
            if high_spin == low_spin:
                return {'default': high_spin}
            else:
                return {
                    'high-spin': high_spin,
                    'low-spin': low_spin
                }
        
        # Default case: use high-spin (Hund's rule)
        unpaired = self.calculate_unpaired_from_config(valence_config, 'high')
        return {'default': unpaired}
    
    def print_result(self, element: str, oxidation_state: int = 0,
                    spin_state: Optional[str] = None):
        """
        Print the unpaired electrons in a readable format.
        
        Args:
            element: Element symbol (case-insensitive)
            oxidation_state: Oxidation state
            spin_state: 'high', 'low', or None
        """
        # Normalize element symbol for display
        element_normalized = element.capitalize()
        
        result = self.get_unpaired_electrons(element, oxidation_state, spin_state)
        
        # Get valence configuration for display
        valence_config = self.parse_valence_electrons(element, oxidation_state)
        
        # Format oxidation state
        ox_str = f"{oxidation_state:+d}" if oxidation_state != 0 else "0"
        
        print(f"\n{element_normalized} (oxidation state {ox_str}):")
        
        # Build configuration string
        config_parts = []
        for orbital in ['f', 'd', 's', 'p']:
            count = valence_config.get(orbital, 0)
            if count > 0:
                config_parts.append(f"{orbital}{count}")
        
        if config_parts:
            print(f"  Valence configuration: {' '.join(config_parts)}")
        
        for state, unpaired in result.items():
            if state == 'default':
                print(f"  Unpaired electrons: {unpaired}")
            else:
                print(f"  {state.capitalize()}: {unpaired} unpaired electrons")


def main():
    """
    Main function with example usage and interactive mode.
    """
    calc = UnpairedElectronsCalculator()
    
    print("=" * 60)
    print("Unpaired Electrons Calculator")
    print("=" * 60)
    
    # Examples
    print("\n--- Common Examples ---")
    
    # Iron examples (common in crystallography)
    calc.print_result('Fe', 2)  # Fe2+ - high-spin vs low-spin
    calc.print_result('Fe', 3)  # Fe3+ - high-spin vs low-spin

    # Copper examples
    calc.print_result('Cu', 2)  # Cu2+ - d9
    
    print("\n" + "=" * 60)
    print("\nInteractive Mode")
    print("Enter 'quit' or 'exit' to stop")
    print("=" * 60)
    
    while True:
        try:
            print("\n")
            element = input("Enter element symbol (e.g., Fe, Mn, Cu): ").strip()
            
            if element.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break
            
            ox_state_str = input("Enter oxidation state, e.g., 2, -2, or 0 for neutral [default/0]: ").strip()
            ox_state = int(ox_state_str) if ox_state_str else 0
            
            # Check if spin state is relevant (for d-block elements)
            if element.capitalize() in calc.D_BLOCK_ELEMENTS:
                spin_input = input("Specify spin state? (high/low/both) [default/both]: ").strip().lower()
                if spin_input == 'high':
                    spin_state = 'high'
                elif spin_input == 'low':
                    spin_state = 'low'
                else:
                    spin_state = None
            else:
                spin_state = None
            
            calc.print_result(element, ox_state, spin_state)
            
        except KeyboardInterrupt:
            print("\n\nGoodbye!")
            break
        except ValueError as e:
            print(f"\nError: {e}")
            print("Please try again.")
        except Exception as e:
            print(f"\nUnexpected error: {e}")
            print("Please try again.")


if __name__ == "__main__":
    main()
