"""AS.10d (D-3719): as forças da escada helicoidal de aço nos pisos em que ela se apoia, como cargas concentradas do edifício. Sem Qt.

A escada não é barra do pórtico: resolve-se no modelo dela (`aco.helicoidal`), com γ = 1, e o pé e os dois lugares da ligação de cima viram cargas
concentradas, com o peso das peças e o que vai além dele no caso Permanente e todos os degraus carregados no Variável. Quem recebe se acha pela posição, como
a carga pontual (D-461). As forças de um lado só, do corrimão e das outras posições da sobrecarga giram em volta da escada e ficam nos avisos dela.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo.elementos import NATUREZAS_CARGA, CargaPontual

PERTO_DO_PISO = 0.35                     # m: entre o pé, ou a chegada, e a cota da planta
_RESOLVIDAS: dict[str, tuple] = {}       # as últimas escadas resolvidas, pelo que entra na conta


@dataclass
class Forcas:
    por_planta: dict[tuple[str, int], list[CargaPontual]] = field(default_factory=dict)          # (planta, ocorrência)
    nas_barras: dict[str, list[CargaPontual]] = field(default_factory=dict)                      # a barra de aço em que a chegada se liga
    fora: list[tuple[object, str]] = field(default_factory=list)                                 # (macro, o que nenhum elemento recebeu)


def macros(edificio) -> list:
    from estructo.modelo.conjuntos_metalicos import HELICOIDAL
    return [c for c in getattr(edificio, "conjuntos_metalicos", None) or () if c.tipo == HELICOIDAL]


def reacoes(c, edificio, peso: float) -> tuple[object, list[tuple[tuple[float, float], list[float], list[float]]]]:
    """(a escada resolvida, [(ponto em planta, permanente, variável)]) do pé e de cada lugar da ligação de cima: FX, FY, FZ, MX e MY no piso, como na
    `CargaPontual`. `peso`: kN de todas as peças."""
    from estructo.aco.helicoidal import Modelada
    from estructo.aco.marinheiro import resolver
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import macros_helicoidal as mh
    v = cj.conferir(c.tipo, c.parametros)
    s = mh.resolver(c, v, edificio)
    if s.piso is None:                                       # sem viga de frente, ninguém segura a chegada: o pé leva tudo
        v = {**v, "topo": cj.LIVRE}
    chave = repr((sorted(v.items()), s.H, s.piso and (s.piso.aco, s.piso.rumo, s.piso.eixo, s.piso.face, s.piso.chapa, s.piso.frente, s.piso.lugares), round(peso, 6)))
    if chave not in _RESOLVIDAS:
        x = Modelada(s, v)
        # o modelo vai de eixo a eixo: o peso dele se acerta pelo das peças
        real = peso / sum(x.m.peso.values())
        fixas = {n: (0.0, 0.0, -real * q - x.permanente.get(n, 0.0), 0.0, 0.0, 0.0) for n, q in x.m.peso.items()}
        moveis = {n: tuple(q) for n, q in x.casos()[0][2].items()}
        _f, r = resolver(x.m, [fixas, moveis])
        while len(_RESOLVIDAS) >= 32:
            _RESOLVIDAS.pop(next(iter(_RESOLVIDAS)))
        _RESOLVIDAS[chave] = [(x.m.nos[n], r[n]) for n in (x.pe, *x.na_viga)]
    saida = []
    for (x_, y_, _z), r in _RESOLVIDAS[chave]:
        ponto = s.O + x_ * s.rumo(0.0) + y_ * s.de_lado(0.0)
        cargas = []
        for f in r:                                          # o que a escada faz no apoio: o contrário da reação
            forca = -(f[0] * s.rumo(0.0) + f[1] * s.de_lado(0.0))
            # na escada horária os eixos do modelo são os da imagem no espelho, e o momento troca de sinal
            momento = -s.sentido * (f[3] * s.rumo(0.0) + f[4] * s.de_lado(0.0))
            cargas.append([float(q) if abs(q) > 1e-9 else 0.0 for q in (forca[0], forca[1], f[2], momento[0], momento[1])])
        saida.append(((float(ponto[0]), float(ponto[1])), *cargas))
    return s, saida


def forcas(edificio) -> Forcas:
    from estructo.cargas.guarda_corpos import peso_da_macro
    from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido
    saida, minhas = Forcas(), macros(edificio)
    if not minhas:
        return saida
    barras, chapas = {b.id: b for b in edificio.barras_metalicas}, {c.id: c for c in edificio.chapas_metalicas}
    for c in minhas:
        peso = peso_da_macro(c, barras, chapas)
        try:
            s, (pe, *chegada) = reacoes(c, edificio, peso)
        except ConjuntoInvalido:
            saida.fora.append((c, f"os {_br(peso)} kN dela e a sobrecarga; aplique a macro de novo"))
            continue
        z0 = float(s.O[2])
        _por(saida, c, edificio, [pe], z0, "o pé, com", "nem laje, nem viga, nem pilar embaixo dele")
        if chegada and s.piso.id in barras:
            saida.nas_barras.setdefault(s.piso.id, []).extend(_carga(c, x, "chegada") for x in chegada)
        elif chegada:
            _por(saida, c, edificio, chegada, z0 + s.H, "a chegada, com", "viga da planta", s.piso.id)
    return saida


def _br(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def _carga(c, x, onde: str) -> CargaPontual:
    ponto, permanente, variavel = x
    return CargaPontual(c.nome, c.id, [ponto], list(permanente), list(variavel), descricao=onde, revisao=c.revisao)


def _por(saida: Forcas, c, edificio, pontos, z: float, quem: str, falta: str, viga: str = "") -> None:
    """As cargas na planta que tem quem as receba na cota `z`; sem ela, em `fora`."""
    onde = next((k for k in _plantas(edificio, z, viga) if all(_recebe(edificio, *k, x[0]) for x in pontos)), None)
    if onde is None:
        p, q = (sum(x[k][2] for x in pontos) for k in (1, 2))
        saida.fora.append((c, f"{quem} {_br(p)} kN permanentes e {_br(q)} kN variáveis: não há {falta}"))
        return
    saida.por_planta.setdefault(onde, []).extend(_carga(c, x, "chegada" if viga else "pé") for x in pontos)


def _plantas(edificio, z: float, viga: str) -> list[tuple[str, int]]:
    com_ela = {p.id for p in edificio.pavimentos if not viga or any(x.id == viga for x in p.vigas)}
    perto = [(abs(i.cota - z), i.pavimento_id, i.indice) for i in edificio.instancias() if i.pavimento_id in com_ela and abs(i.cota - z) <= PERTO_DO_PISO]
    return [(p, k) for _d, p, k in sorted(perto)]


def _recebe(edificio, pavimento_id: str, ocorrencia: int, ponto) -> bool:
    """Se o ponto cai em algo que a grelha e o pórtico carregam: não no elemento de um nível auxiliar, no pilar que nasce na planta nem no fundo de piscina."""
    from estructo.analitico.cargas import _quem_recebe
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.elementos import lances_no_nivel
    from estructo.piscinas.cargas_edificio import lajes_das_piscinas
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    tipo, dono = _quem_recebe(edificio, pav, ponto, ocorrencia)
    if tipo is None:
        return False
    if tipo == "Pilar":
        return lances_no_nivel(edificio, next(p for p in edificio.pilares if p.id == dono), pavimento_id, ocorrencia)[0] is not None
    if dono in lajes_das_piscinas(pav):
        return False
    x = next(x for x in (pav.vigas if tipo == "Viga" else pav.lajes) if x.id == dono)
    return not getattr(pt.ler(x, pavimento_id, ocorrencia), "nivel_auxiliar", 0)


def totais(cargas) -> list[tuple[CargaPontual, str, float]]:
    """[(carga, natureza, kN para baixo)] somados por escada e lugar, para o somatório."""
    soma: dict = {}
    for c in cargas:
        for natureza in NATUREZAS_CARGA:
            k = (c.id, c.descricao, natureza)
            soma[k] = (c, soma.get(k, (c, 0.0))[1] + c.parcela(natureza)[2])
    return [(c, k[2], q) for k, (c, q) in soma.items() if abs(q) > 1e-12]
