"""EM.24 (22/12/2026): as cópias das hachuras e das polilinhas do ezdxf sem o `deepcopy` genérico. Cada bloco inserido no
PDF copia as entidades dele antes de as levar ao papel, e o `deepcopy` visitava ponto por ponto da hachura (~5 % da
emissão). As cópias daqui são iguais e independentes da original, como as do ezdxf; o que não é conhecido (outro tipo de
aresta ou de caminho) continua no `deepcopy`. Sem Qt."""
from __future__ import annotations

from copy import deepcopy

_IMUTAVEIS = (int, float, str, bool, tuple, type(None))


def _copia_simples(o):
    """Cópia do objeto cujos atributos são imutáveis ou listas de imutáveis; None se houver outra coisa nele."""
    from ezdxf.math import Vec2, Vec3
    imutaveis = _IMUTAVEIS + (Vec2, Vec3)
    novo = object.__new__(type(o))
    for k, v in o.__dict__.items():
        if type(v) is list:
            if not all(isinstance(x, imutaveis) for x in v):
                return None
            v = v[:]
        elif not isinstance(v, imutaveis):
            return None
        novo.__dict__[k] = v
    return novo


def _caminho(p):
    from ezdxf.entities import boundary_paths as bp
    if type(p) is bp.PolylinePath:
        novo = _copia_simples(p)
    elif type(p) is bp.EdgePath:
        novo = object.__new__(bp.EdgePath)
        novo.__dict__.update(p.__dict__)
        novo.source_boundary_objects = list(p.source_boundary_objects)
        novo.edges = [_copia_simples(a) or deepcopy(a) for a in p.edges]
    else:
        novo = None
    return novo if novo is not None else deepcopy(p)


def _copiar_hachura(self, entity, copy_strategy=None) -> None:
    from ezdxf.entities.boundary_paths import BoundaryPaths
    if type(self.paths) is BoundaryPaths:
        entity.paths = BoundaryPaths([_caminho(p) for p in self.paths.paths])
    else:
        entity.paths = deepcopy(self.paths)
    entity.pattern = deepcopy(self.pattern)
    entity.gradient = deepcopy(self.gradient)
    entity.seeds = deepcopy(self.seeds)


def _copiar_polilinha(self, entity, copy_strategy=None) -> None:
    pontos = object.__new__(type(self.lwpoints))
    pontos.values = self.lwpoints.values.copy()
    entity.lwpoints = pontos


# EM.29 (23/12/2026): a polilinha levada ao papel e virada em caminho com as contas nos vetores do numpy, na mesma ordem
# das do ezdxf (os mesmos números, bit a bit). Ponto por ponto, levar a planta da GARAGEM da OBRA-7 (470 mil pontos) ao
# papel era metade do PDF dela. Fora do caso comum (plano XY, sem arcos no caminho), segue o ezdxf.
def _transformar_polilinha(original):
    def transform(self, m):
        from ezdxf.math import Vec3
        from ezdxf.math.transformtools import NonUniformScalingError, OCSTransform
        v = self.lwpoints.values
        ocs = OCSTransform(self.dxf.extrusion, m)
        if not len(v) or ocs.old_ocs.transform or ocs.new_ocs.transform:
            return original(self, m)
        if not ocs.scale_uniform and self.has_arc:
            raise NonUniformScalingError(
                "LWPOLYLINE containing arcs (bulges) does not support non uniform scaling")
        dxf, a = self.dxf, tuple(m)
        x, y, z = v[:, 0], v[:, 1], dxf.get_default("elevation")
        novos = v.copy()
        novos[:, 0] = x * a[0] + y * a[4] + z * a[8] + a[12]
        novos[:, 1] = x * a[1] + y * a[5] + z * a[9] + a[13]
        if v[:, 2:4].any():
            larguras: dict = {}
            novos[:, 2:4] = [[larguras[w] if w in larguras else larguras.setdefault(w, ocs.transform_width(w))
                              for w in par] for par in v[:, 2:4].tolist()]
        else:
            novos[:, 2:4] = 0.0
        self.lwpoints.values = novos
        dxf.elevation = m.transform(Vec3(x[0], y[0], z)).z
        if dxf.hasattr("const_width"):
            dxf.const_width = ocs.transform_width(dxf.const_width)
        if dxf.hasattr("thickness"):
            dxf.thickness = ocs.transform_thickness(dxf.thickness)
        dxf.extrusion = ocs.new_extrusion
        self.post_transform(m)
        return self
    transform.do_estructo = True
    return transform


def _caminho_da_polilinha(original):
    def caminho(polilinha, **k):
        from ezdxf.math import Vec3
        from ezdxf.path import Command, Path
        from ezdxf.path.tools import IS_CLOSE_TOL
        v = polilinha.lwpoints.values
        if len(v) < 2 or (abs(v[:, 4]) >= 1e-6).any():          # o ezdxf trata como reta o arco menor que isso
            return original(polilinha, **k)
        p = Path()
        p._vertices = Vec3.list(v[:, :2].tolist())
        p._commands = [Command.LINE_TO] * (len(v) - 1)
        p._start_index = list(range(1, len(v)))
        if polilinha.closed and not p.start.isclose(p.end, rel_tol=IS_CLOSE_TOL, abs_tol=0):
            p.line_to(p.start)
        ocs, elevacao = polilinha.ocs(), polilinha.dxf.elevation
        if ocs.transform or elevacao:
            p.to_wcs(ocs, elevacao)
        return p
    return caminho


def _tem_largura(polilinha) -> bool:
    if polilinha.dxf.hasattr("const_width"):
        return polilinha.dxf.const_width != 0.0
    return bool(polilinha.lwpoints.values[:, 2:4].any())


def acelerar() -> None:
    """Põe as cópias e as contas rápidas no ezdxf deste processo (uma vez; as seguintes não fazem nada)."""
    from ezdxf.entities.lwpolyline import LWPolyline
    from ezdxf.entities.polygon import DXFPolygon
    DXFPolygon.copy_data = _copiar_hachura
    LWPolyline.copy_data = _copiar_polilinha
    if not getattr(LWPolyline.transform, "do_estructo", False):
        from ezdxf.path.converter import make_path
        LWPolyline.transform = _transformar_polilinha(LWPolyline.transform)
        LWPolyline.has_arc = property(lambda self: bool(self.lwpoints.values[:, 4].any()))
        LWPolyline.has_width = property(_tem_largura)
        make_path.register(LWPolyline, _caminho_da_polilinha(make_path.dispatch(LWPolyline)))
