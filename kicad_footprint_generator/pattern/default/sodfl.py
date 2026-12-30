from ..common import two_pin as tp


def build(pattern, element):
    housing = element['housing']
    housing['sodfl'] = True
    # Make SODFL behave like chip components (90° CCW rotation, pin 1 on left)
    housing['chip'] = True
    # SODFL is polarized (for pin 1 dot indicator)
    housing['polarized'] = True
    
    tp.build(pattern, element)

