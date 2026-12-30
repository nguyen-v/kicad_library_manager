from ..common import grid_array as grid_array_mod


def build(pattern, element):
    element['housing']['bga'] = True
    grid_array_mod.build(pattern, element)
