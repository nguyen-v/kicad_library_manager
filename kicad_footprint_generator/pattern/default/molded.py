from ..common import two_pin as tp


def build(pattern, element):
    housing = element['housing']
    housing['molded'] = True
    # Make molded components behave like chip components (90° CCW rotation, pin 1 on left)
    housing['chip'] = True
    
    housing['polarized'] = housing.get('componentType', 'diode') in ('capacitor_polarized', 'diode', 'led')
    tp.build(pattern, element)

