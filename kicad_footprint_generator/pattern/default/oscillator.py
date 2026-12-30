from ..common import families


def build(pattern, element):
    """contacts in the corners; those with contacts on the walls are oscillator_side"""
    families.corner_contacts(pattern, element)
