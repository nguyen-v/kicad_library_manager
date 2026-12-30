from ..common import families


def build(pattern, element):
    families.side_contacts(pattern, element, str(element['housing'].get('componentType', 'RESCAV')))
