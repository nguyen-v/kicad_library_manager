"""Export a coloured STEP assembly with one definition per distinct piece."""
from __future__ import annotations

import math
from pathlib import Path
import re

COLOURS = {
    'aluminium': '#c0c2c4',
    'amber glass': '#a4561f',
    'black plastic': '#232426',
    'bright metal': '#d2d1c7',
    'ceramic': '#614537',
    'chip': '#28292b',
    'chip carrier': '#1d5433',
    'clear resin': '#dfdcc6',
    'copper': '#b87333',
    'dark ceramic': '#4a434a',
    'ferrite': '#404348',
    'gold': '#dbbc7e',
    'green plastic': '#509961',
    'lacquer': '#6f9fb5',
    'laminate': '#a88f57',
    'marking': '#c9cac6',
    'matte black': '#151618',
    'matte metal': '#bcbbb3',
    'phosphor': '#dcc34f',
    'solder': '#c6c8c9',
    'steel': '#b5b4af',
    'white ceramic': '#dedbd0',
    'white plastic': '#e4e3cf',
    'yellow plastic': '#e1bc27',
}


def rgb(name):
    return tuple(value / 255 for value in bytes.fromhex(COLOURS[name][1:]))


class Piece:
    """places: (x, y, turn in degrees); one shape at many places keeps the file small"""

    def __init__(self, name, shape, colour, places=((0, 0, 0),)):
        self.name, self.shape, self.colour, self.places = name, _bare(shape), rgb(colour), list(places)


def _bare(shape):
    """what OpenCascade itself knows: of a build123d shape its one body, or all of them"""
    if not hasattr(shape, 'wrapped'):
        return shape
    bodies = shape.solids()
    if not bodies:
        raise ValueError('a piece of the model has no body')
    baked = [_here(b.wrapped) for b in bodies]
    if len(baked) == 1:
        return baked[0]
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    all_of_them, build = TopoDS_Compound(), BRep_Builder()
    build.MakeCompound(all_of_them)
    for b in baked:
        build.Add(all_of_them, b)
    return all_of_them


def _here(body):
    """the same body with its place in its own points: the STEP writer forgets the colour of one that was only moved"""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.TopLoc import TopLoc_Location
    at = body.Location()
    return body if at.IsIdentity() else BRepBuilderAPI_Transform(body.Located(TopLoc_Location()), at.Transformation(), True).Shape()


def place(x, y, turn=0.0):
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    from OCP.TopLoc import TopLoc_Location
    a, b = gp_Trsf(), gp_Trsf()
    a.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(turn))
    b.SetTranslation(gp_Vec(x, y, 0))
    return TopLoc_Location(b.Multiplied(a))


def save(pieces: list[Piece], name: str, path: Path) -> None:
    from OCP.Interface import Interface_Static
    from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_AsIs
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFDoc import XCAFDoc_ColorSurf, XCAFDoc_DocumentTool
    doc = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    shapes, colours = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    whole = shapes.NewShape()
    TDataStd_Name.Set_s(whole, TCollection_ExtendedString(name))
    for p in pieces:
        label = shapes.AddShape(p.shape, False)
        TDataStd_Name.Set_s(label, TCollection_ExtendedString(p.name))
        colours.SetColor(label, Quantity_Color(*p.colour, Quantity_TOC_sRGB), XCAFDoc_ColorSurf)
        for at in p.places:
            shapes.AddComponent(whole, label, place(*at))
    shapes.UpdateAssemblies()
    _quiet()
    w = STEPCAFControl_Writer()
    Interface_Static.SetCVal_s('write.step.schema', 'AP214IS')
    Interface_Static.SetCVal_s('write.step.product.name', name)
    w.SetColorMode(True)
    w.SetNameMode(True)
    w.Transfer(doc, STEPControl_AsIs)
    from OCP.IFSelect import IFSelect_RetDone
    if w.Write(str(path)) != IFSelect_RetDone:
        raise ValueError("OpenCascade could not write the STEP file")
    text = path.read_text('utf-8')              # the same numbers give the same file: no date in it
    path.write_text(re.sub(r"(FILE_NAME\s*\(\s*'[^']*'\s*,\s*)'[^']*'", r"\g<1>'2000-01-01T00:00:00'", text, count=1), 'utf-8')


def _quiet():
    from OCP.Message import Message, Message_Gravity
    for p in Message.DefaultMessenger_s().Printers():
        p.SetTraceLevel(Message_Gravity.Message_Fail)
