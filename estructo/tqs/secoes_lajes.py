"""PRE.8: as seções de laje pré-moldada da instalação do TQS (FORMAS/SECOES/LAJES/<fabricante>/*.DWG). Sem Qt, só leitura.

Cada DWG (R10) traz uma poligonal no nível 0, em cm, que entra em cada alvéolo por uma fresta de 1 mm e volta por ela. Aqui a
fresta fecha e a poligonal vira o contorno e os alvéolos. Os arquivos nunca entram no repositório; formato em docs/inventario/TQS-CATALOGOS.md.
"""
from __future__ import annotations

import struct
from pathlib import Path

from shapely.geometry import Polygon

from estructo.modelo.alveolares import problemas_da_secao, tipo_da_secao
from estructo.modelo.elementos import LAJE_PI, SecaoPainel
from estructo.tqs import dwg_r10

SUBPASTA = Path("SECOES") / "LAJES"
VERTICE = 20
CM = 0.01
FRESTA_CM = 0.06               # meia largura: a fresta tem 1 mm


def ler_secao(dados: bytes, nome: str, fabricante: str = "") -> SecaoPainel:
    pontos = []
    for e in dwg_r10.entidades_r10(dwg_r10.conteudo(dados)):
        if e.tipo == VERTICE and e.nivel == 0:
            if len(e.registro) < 24:
                raise ValueError(f"{nome}: vértice cortado")
            pontos.append(struct.unpack_from("<2d", e.registro, 8))
    return secao_da_poligonal(pontos, nome, fabricante)


def secao_da_poligonal(pontos, nome: str, fabricante: str = "") -> SecaoPainel:
    """`pontos` em cm."""
    pontos = [(round(x, 4), round(y, 4)) for x, y in pontos]
    if len(pontos) < 4:
        raise ValueError(f"{nome}: sem a poligonal da seção")
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pontos, [*pontos[1:], pontos[0]]))) / 2
    # a fresta fecha engrossando e afinando a seção; as quinas ficam vivas
    cheia = Polygon(pontos).buffer(FRESTA_CM, join_style=2).buffer(-FRESTA_CM, join_style=2).simplify(0.01)
    if not isinstance(cheia, Polygon) or cheia.is_empty or abs(cheia.area - area) > 0.02 * area:
        raise ValueError(f"{nome}: a poligonal da seção não fecha ou se cruza")
    x0, y0, _x1, _y1 = cheia.bounds

    def metros(anel):
        return [(round((x - x0) * CM, 6), round((y - y0) * CM, 6)) for x, y in list(anel.coords)[:-1]]
    s = SecaoPainel(nome, fabricante, metros(cheia.exterior), [metros(a) for a in cheia.interiors])
    erros = problemas_da_secao(s)
    if erros:
        raise ValueError(f"{nome}: {'; '.join(erros)}")
    return s


def catalogo(pasta: str | Path, pi: bool = False) -> tuple[list[SecaoPainel], list[str]]:
    """As seções dos painéis alveolares da pasta das fôrmas do TQS, por fabricante e altura, e os avisos. Com `pi`, as dos
    painéis π (PRE.23). As outras sem alvéolos (telha, pré-laje) ficam fora."""
    raiz = Path(pasta) / SUBPASTA
    secoes, avisos = [], []
    try:
        arquivos = sorted(p for p in raiz.glob("*/*") if p.suffix.casefold() == ".dwg") if str(pasta).strip() else []
    except OSError:
        arquivos = []
    if not arquivos:
        return [], [f"nenhuma seção de painel em {raiz}"]
    for p in arquivos:
        try:
            s = ler_secao(p.read_bytes(), p.stem, p.parent.name)
        except (OSError, ValueError) as erro:
            avisos.append(str(erro))
            continue
        if tipo_da_secao(s) == LAJE_PI if pi else s.alveolos:
            secoes.append(s)
    return sorted(secoes, key=lambda s: (s.fabricante, s.altura, s.nome)), avisos
