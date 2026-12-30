from ..common import families


def build(pattern, element):
    families.side_contacts(pattern, element, 'OSCSF' if element['housing'].get('variant') == 'side-flat' else 'OSCSC')
