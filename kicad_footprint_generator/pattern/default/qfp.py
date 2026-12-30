from ..common import quad as quad_mod


def build(pattern, element):
    element['housing']['qfp'] = True
    quad_mod.build(pattern, element)
