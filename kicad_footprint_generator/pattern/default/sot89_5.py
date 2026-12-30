from ..common import families


def build(pattern, element):
    """the old name of the version with 5 leads, for forms that were saved with it"""
    element['housing']['leadCount'] = 5
    families.sot89(pattern, element)
