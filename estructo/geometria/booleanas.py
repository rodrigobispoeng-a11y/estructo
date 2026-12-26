"""Operações booleanas entre sólidos de volumetria (N.5, ADR-0020): união, diferença e interseção. Sem Qt.

O kernel é o manifold3d (Apache-2.0), que trabalha com malhas fechadas e devolve malha fechada: caixa, extrusão e
varredura entram exatas; cilindro, cone e revolução entram como polígonos inscritos de n lados (D-2710). O resultado
fica no sistema local do composto (origem, ângulo e cota da base dele), para mover, girar e copiar sem recalcular.
Conferência independente do kernel: inclusão–exclusão, V(A∪B) = V(A) + V(B) − V(A∩B) e V(A−B) = V(A) − V(A∩B).
"""
from __future__ import annotations

from collections import OrderedDict

from estructo.geometria.volumetria import SEGMENTOS_PADRAO, malha, malha_da_varredura, volume_da_malha

SEGMENTOS_VOLUME = 384        # lados do círculo na conta do volume: erro de 1 − sen(2π/n)/(2π/n) = 0,0045 %
VOLUME_MINIMO = 1e-9          # m³ (1 mm³): menos que isto é resultado vazio
_CASAS = 9                    # m: vértices que coincidem até 1e-9 m são o mesmo ponto (costura da malha)
_LIMITE = 2048                # resultados guardados (uma treliça de perfis reais tem dezenas)

_memoria: OrderedDict[tuple, tuple] = OrderedDict()


def _forma(obj) -> tuple:
    """A forma do sólido no sistema local dele, como chave (não inclui a posição nem a aparência)."""
    if obj.tipo == "Composto":
        return ("Composto", obj.operacao, tuple(
            (tuple(o.origem), o.cota_base, o.angulo, _forma(o)) for o in obj.operandos))
    return (obj.tipo, obj.largura, obj.profundidade, obj.altura, obj.raio, obj.raio_topo, tuple(map(tuple, obj.contorno)),
            tuple(map(tuple, obj.perfil)), obj.angulo_revolucao, tuple(map(tuple, obj.caminho)),
            tuple(map(tuple, obj.secao)), obj.em_pe)


def _kernel():
    try:
        import manifold3d
    except ImportError as erro:
        raise ValueError("falta o módulo manifold3d; instale as dependências do requirements.txt") from erro
    return manifold3d


def _solido(vert, faces):
    """Malha do Estructo → `Manifold`: junta os vértices repetidos (o eixo da revolução) e tira os triângulos nulos."""
    m3 = _kernel()
    import numpy as np
    indice: dict[tuple, int] = {}
    pontos, novo = [], []
    for v in vert:
        chave = tuple(round(float(c), _CASAS) + 0.0 for c in v)
        if chave not in indice:
            indice[chave] = len(pontos)
            pontos.append(chave)
        novo.append(indice[chave])
    tris = [(novo[a], novo[b], novo[c]) for a, b, c in faces if len({novo[a], novo[b], novo[c]}) == 3]
    if not tris:
        raise ValueError("o sólido não tem volume")
    try:
        s = m3.Manifold(m3.Mesh64(np.array(pontos, dtype=np.float64), np.array(tris, dtype=np.uint64)))
    except m3.ManifoldError as erro:
        raise ValueError(f"o sólido não fecha para a operação ({erro})") from erro
    if s.status() != m3.Error.NoError:
        raise ValueError(f"o sólido não fecha para a operação ({s.status().name})")
    return s


solido_da_malha = _solido         # AS.1: a conferência do modelo de aço


def _resultado(obj, n: int):
    m3 = _kernel()
    if obj.tipo == "Varredura":                   # em pé: só a silhueta em planta sai daqui
        return _solido(*malha_da_varredura(obj))
    tipos = {"União": m3.OpType.Add, "Diferença": m3.OpType.Subtract, "Interseção": m3.OpType.Intersect}
    return m3.Manifold.batch_boolean([_solido(*malha(o, 0.0, n)) for o in obj.operandos], tipos[obj.operacao])


def malha_local(obj, n: int = SEGMENTOS_PADRAO) -> tuple[tuple, tuple]:
    """(vértices, triângulos) do composto no sistema local dele, com as faces para fora. ValueError se o resultado é
    vazio ou se um operando não fecha."""
    return _guardado(obj, n)[0]


def contornos_locais(obj, n: int = SEGMENTOS_PADRAO) -> list[list[tuple[float, float]]]:
    """Silhueta em planta no sistema local: o contorno de maior área primeiro, depois os outros e os furos."""
    return _guardado(obj, n)[1]


def _guardado(obj, n: int) -> tuple:
    chave = (n, _forma(obj))
    if chave in _memoria:
        _memoria.move_to_end(chave)
        return _memoria[chave]
    s = _resultado(obj, n)
    if s.is_empty() or s.volume() < VOLUME_MINIMO:
        raise ValueError("a operação não deixa nenhum sólido (os sólidos não se cruzam ou um apaga o outro)")
    m = s.to_mesh64()
    vert = tuple(tuple(float(c) for c in v[:3]) for v in m.vert_properties)
    faces = tuple(tuple(int(k) for k in t) for t in m.tri_verts)
    from estructo.geometria import poligonos as pg
    aneis = [[(float(x), float(y)) for x, y in a] for a in s.project().to_polygons()]
    aneis.sort(key=lambda a: -abs(pg.area_assinada(a)))
    _memoria[chave] = ((vert, faces), aneis)
    while len(_memoria) > _LIMITE:
        _memoria.popitem(last=False)
    return _memoria[chave]


def volume(obj) -> float:
    return volume_da_malha(*malha_local(obj, SEGMENTOS_VOLUME))
