"""Q.5g B4: armadura inferior pela integração das tensões do modelo sólido (R5). Sem Qt; kN, m; armaduras em m².

Procedimento (D-651, hipóteses a confirmar):
- em cada direção, varredura das seções verticais nas linhas da malha do sólido (`solido.secao`); o tirante do fundo
  numa seção é a resultante das tensões normais de tração abaixo do centroide da seção, T = ∫ max(σn, 0) dA com
  z < z̄ (`Secao.tracao_inferior`; as tensões nos pontos de Gauss 3 × 3 das faces cortadas);
- a força de projeto da direção é a maior T da varredura, na largura toda do bloco e em cada faixa de influência de
  uma linha de estacas (limites no meio entre as linhas e na face do bloco), para comparar com o tirante da treliça
  daquela linha (B3) e com a armadura das seções do CEB-70 (B2, `flexivel`);
- As = T/fyd (NBR 6118:2023, 22.3.1: tirante com fyd).
As tensões do sólido são singulares na borda da placa do pilar e no disco das estacas: as seções a menos de h/4 dessas
bordas ficam fora da varredura (hipótese). Só compara: o projeto do bloco flexível continua pelas seções (Q.7).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco

FYD_GAMA_S = 1.15


@dataclass(frozen=True)
class TiranteIntegrado:
    eixo: str                        # direção das barras
    faixa: tuple[float, float] | None   # trecho da outra coordenada (None: largura toda)
    linha: float | None              # coordenada da linha de estacas da faixa
    posicao: float                   # m, seção da maior tração
    T: float                         # kN
    As: float                        # m²


def _linhas_de_estacas(bloco: Bloco, eixo: str) -> list[float]:
    b = 1 if eixo == "x" else 0
    return sorted({round((e.x, e.y)[b], 6) for e in bloco.estacas})


def faixas(bloco: Bloco, eixo: str) -> list[tuple[float, tuple[float, float]]]:
    """(linha, (t0, t1)) das faixas de influência das linhas de estacas paralelas a `eixo`."""
    b = 1 if eixo == "x" else 0
    lo, hi = min(q[b] for q in bloco.contorno), max(q[b] for q in bloco.contorno)
    ls = _linhas_de_estacas(bloco, eixo)
    cortes = [lo] + [(a + c) / 2 for a, c in zip(ls, ls[1:])] + [hi]
    return [(v, (cortes[k], cortes[k + 1])) for k, v in enumerate(ls)]


def _longe_das_bordas(bloco: Bloco, eixo: str, s: float) -> bool:
    a = 0 if eixo == "x" else 1
    folga = bloco.altura / 4
    for p in bloco.pilares:
        cs = [q[a] for q in p.contorno()]
        if min(abs(s - min(cs)), abs(s - max(cs))) < folga - 1e-9 or min(cs) < s < max(cs):
            return False
    for e in bloco.estacas:
        c, r = (e.x, e.y)[a], e.diametro / 2
        if abs(s - c) < r + folga - 1e-9:
            return False
    return True


def tirantes(r: so.ResultadoSolido, bloco: Bloco) -> list[TiranteIntegrado]:
    """A maior tração do fundo em cada direção, na largura toda e por faixa de linha de estacas."""
    fyd = bloco.fyk * 1000.0 / FYD_GAMA_S
    saida = []
    for eixo, linhas in (("x", r.malha.xs), ("y", r.malha.ys)):
        pos = [float(s) for s in linhas[1:-1] if _longe_das_bordas(bloco, eixo, float(s))]
        if not pos:
            continue
        for linha, fx in [(None, None)] + faixas(bloco, eixo):
            melhor = max(((so.secao(r, eixo, s, fx).tracao_inferior, s) for s in pos), default=(0.0, None))
            saida.append(TiranteIntegrado(eixo, fx, linha, melhor[1], melhor[0], melhor[0] / fyd))
    return saida
