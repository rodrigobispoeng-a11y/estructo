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


def acelerar() -> None:
    """Põe as cópias rápidas no ezdxf deste processo (uma vez; as seguintes não fazem nada)."""
    from ezdxf.entities.lwpolyline import LWPolyline
    from ezdxf.entities.polygon import DXFPolygon
    DXFPolygon.copy_data = _copiar_hachura
    LWPolyline.copy_data = _copiar_polilinha
