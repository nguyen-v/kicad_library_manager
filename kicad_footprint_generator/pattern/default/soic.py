from ..common import dual as dual_mod


def build(pattern, element):
    housing = element['housing']
    housing.setdefault('pitch', 1.27)
    housing['soic'] = True
    housing['polarized'] = True
    dual_mod.build(pattern, element)
