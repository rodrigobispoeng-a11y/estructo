"""P.6c9c1: cargas por metro que as peças apoiadas aplicam no topo do muro não integrado (S.7e2, D-360), por caso.

O muro não integrado é apoio só em Z das peças sobre ele (viga, pilar que nasce no topo, laje pela grelha):
`analitico.esforcos_muro.cargas_no_muro_isolado` dá a força e o momento em cada ponto do topo, por caso. O cálculo
isolado do muro é por metro, então essas cargas viram (D-381, decisão do Eng. Rodrigo em 15/11/2026):

- espraiamento a 45° até o engaste do fuste: cada força se espalha uniformemente na largura 2·Hf (Hf = altura do fuste
  acima da base), centrada no ponto, cortada nas pontas do muro e renormalizada (a força inteira fica no muro). A regra
  de 45° é a mesma da propagação de cargas verticais em paredes (TQS Alvest, docs.tqs.com.br id=3514);
- estrutura (fuste e base): o pico da carga por metro ao longo do muro e o maior e o menor momento por metro;
- estabilidade (corpo do muro inteiro): a média (total / comprimento).

Convenções do motor do MuroCalc: N > 0 para baixo (compressão no fuste); M > 0 traciona a face do aterro do fuste. O
momento de um ponto é a força vertical vezes a distância à superfície média do topo (positiva para o lado da frente:
a carga da frente gira o topo para fora e traciona o aterro) mais o momento do nó em torno do eixo do muro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo import muros as mu

__all__ = ["CargaTopo", "distribuir", "maximo", "minimo", "cargas_no_topo", "posicao_no_muro", "para_o_motor"]


@dataclass(frozen=True)
class CargaTopo:
    """Carga por metro no topo do muro, num caso: média (estabilidade) e pico com o maior e o menor momento (estrutura).
    N em kN/m (> 0 para baixo); M em kN·m/m (> 0 traciona a face do aterro)."""
    caso: str
    n_medio: float
    m_medio: float
    n_max: float
    m_max: float
    m_min: float
    n_min: float = 0.0                 # o menor por metro ao longo do muro (0 onde não chega carga; < 0 com tração)


def distribuir(forcas, comprimento: float, largura: float) -> list[tuple[float, float, float]]:
    """Densidade por metro, constante por partes em [0; comprimento], das forças [(s, F)] espalhadas uniformemente na
    `largura` centrada em s, cortadas nas pontas e renormalizadas (D-381). Devolve [(s0, s1, valor)]."""
    L = float(comprimento)
    intervalos = []
    for s, f in forcas:
        lo, hi = max(0.0, s - largura / 2.0), min(L, s + largura / 2.0)
        if hi - lo <= 1e-12:                     # ponto fora do muro (não acontece com s em [0; L] e largura > 0)
            lo, hi = max(0.0, min(s, L) - 1e-6), min(L, max(s, 0.0) + 1e-6)
        intervalos.append((lo, hi, f / (hi - lo)))
    cortes = sorted({0.0, L} | {x for lo, hi, _ in intervalos for x in (lo, hi)})
    saida = []
    for a, b in zip(cortes, cortes[1:]):
        if b - a <= 1e-12:
            continue
        meio = (a + b) / 2.0
        saida.append((a, b, sum(v for lo, hi, v in intervalos if lo <= meio <= hi)))
    return saida


def maximo(d) -> float:
    return max((v for _a, _b, v in d), default=0.0)


def minimo(d) -> float:
    return min((v for _a, _b, v in d), default=0.0)


def posicao_no_muro(muro, ponto) -> tuple[float, float, tuple[float, float]]:
    """(s, desvio, tangente) do ponto (x, y) na planta: s ao longo da linha do muro (m, da primeira ponta), desvio à
    esquerda da linha (m) e a tangente unitária do trecho mais próximo."""
    melhor = None
    s0 = 0.0
    for a, b in mu._trechos(muro.pontos):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        tx, ty = dx / L, dy / L
        u = min(max(((ponto[0] - a[0]) * tx + (ponto[1] - a[1]) * ty), 0.0), L)
        px, py = a[0] + u * tx, a[1] + u * ty
        d = math.dist((px, py), ponto[:2])
        if melhor is None or d < melhor[0] - 1e-12:
            esq = (ponto[0] - a[0]) * (-ty) + (ponto[1] - a[1]) * tx
            melhor = (d, s0 + u, esq, (tx, ty))
        s0 += L
    return melhor[1], melhor[2], melhor[3]


def _por_ponto(muro, cargas):
    """{(ocorrência, caso): [(s, N, M)]} das `CargaNoMuro` do muro, nas convenções do motor."""
    x_c = float(muro.ponta) + float(muro.espessura_topo) / 2.0           # superfície média do topo (L-INT e L-EXT)
    sinal = 1.0 if muro.lado_aterro == "Esquerdo" else -1.0
    saida: dict[tuple, list] = {}
    for c in cargas:
        if c.muro_id != muro.id:
            continue
        s, esq, (tx, ty) = posicao_no_muro(muro, c.ponto)
        x_sec = mu.x_referencia(muro) + sinal * esq                       # inverso de `muros.deslocamento_esquerda`
        n = -float(c.forca[2])
        m_eixo = float(c.momento[0]) * tx + float(c.momento[1]) * ty
        # M > 0 traciona o aterro: aterro à direita, o momento do nó em torno da tangente entra com o sinal trocado
        m = n * (x_c - x_sec) + sinal * m_eixo
        saida.setdefault((c.ocorrencia, c.caso), []).append((s, n, m))
    return saida


def _tem_apoio(projeto, edificio, muro) -> bool:
    """Alguma peça apoiada no muro (vínculo "apoio_muro_isolado" dele no pórtico ou na grelha de alguma planta), sem
    resolver nada."""
    from estructo.analitico import grelha, portico

    def do_muro(vinculos):
        return any(o.motivo == "apoio_muro_isolado" and o.elemento_id == muro.id for v in vinculos for o in v.origem)
    if do_muro(portico.gerar(projeto, edificio).vinculos):
        return True
    for inst in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        if not (pav.lajes or getattr(pav, "escadas", None)):
            continue
        for nivel in grelha.niveis_da_planta(edificio, pav.id, inst.indice):
            if do_muro(grelha.gerar(projeto, edificio, pav.id, inst.indice, nivel).vinculos):
                return True
    return False


def cargas_no_topo(projeto, edificio, muro) -> dict[str, CargaTopo]:
    """{caso: CargaTopo} das peças apoiadas no topo do muro não integrado (pórtico e grelha transferida, S.7e2). Com
    várias ocorrências do muro, a envoltória de cada valor, não concomitante (lado da estrutura). Sem peças apoiadas: {}. ValueError no muro integrado (as
    peças apoiadas já estão no modelo global, P.6c9b) ou se o pórtico não resolve."""
    from estructo.analitico import cargas, combinacoes as cm, esforcos_muro as esm, portico, transferencia
    if muro.integrado:
        raise ValueError(f"{muro.nome}: o muro é integrado ao pórtico; as peças apoiadas estão no modelo global")
    try:
        apoio = _tem_apoio(projeto, edificio, muro)
    except ValueError:
        raise
    except Exception as erro:              # falha ao gerar o pórtico ou a grelha: vira mensagem do cálculo
        raise ValueError(f"{muro.nome}: o modelo não se monta ({erro})") from erro
    if not apoio:                          # nada apoiado: não monta nem resolve o modelo
        return {}
    snap = cargas.carregar_portico(projeto, edificio, portico.gerar(projeto, edificio))
    if snap.erros:
        raise ValueError(f"{muro.nome}: o pórtico não resolve ({snap.erros[0]})")
    try:
        t = transferencia.transferir_edificio(projeto, edificio, snap, isolar=False)   # todas as grelhas
        res = cm.resolver_casos(t.portico)
    except Exception as erro:              # Bloqueado, Mecanismo do solver: vira mensagem do cálculo (como no integrado)
        raise ValueError(f"{muro.nome}: o modelo não resolve ({erro})") from erro
    lista = esm.cargas_no_muro_isolado(t.portico, res, t.cargas_muros)
    L = mu.comprimento(muro)
    largura = 2.0 * (float(muro.altura) - float(muro.altura_base))     # 45° até o engaste do fuste (D-381)
    por_caso: dict[str, CargaTopo] = {}
    for (_oc, caso), pts in sorted(_por_ponto(muro, lista).items()):
        dn = distribuir([(s, n) for s, n, _m in pts], L, largura)
        dm = distribuir([(s, m) for s, _n, m in pts], L, largura)
        nova = CargaTopo(caso, sum(n for _s, n, _m in pts) / L, sum(m for _s, _n, m in pts) / L, maximo(dn),
                         maximo(dm), minimo(dm), minimo(dn))
        velha = por_caso.get(caso)
        if velha is not None:
            nova = CargaTopo(caso, max(velha.n_medio, nova.n_medio), max(velha.m_medio, nova.m_medio, key=abs),
                             max(velha.n_max, nova.n_max), max(velha.m_max, nova.m_max), min(velha.m_min, nova.m_min),
                             min(velha.n_min, nova.n_min))
        por_caso[caso] = nova
    # os quatro extremos: a tração localizada no eixo do fuste tem n_max = 0 e M = 0, e só aparece no n_min (P.6c9d)
    return {k: v for k, v in por_caso.items() if any(abs(x) > 1e-12 for x in (v.n_max, v.n_min, v.m_max, v.m_min))}


def para_o_motor(cargas: dict[str, CargaTopo]) -> list[dict]:
    """P.6c9c3: as `CargaTopo` por caso no formato de `segment['cargas_topo']` do motor: média (N, M) para a
    estabilidade e extremos ao longo do muro (N_max, N_min, M_max, M_min) para o fuste e a base. Caso permanente pelo tipo do caso
    (`analitico.combinacoes.TIPO_DO_CASO`); os demais entram como variáveis (só onde desfavorecem)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    return [dict(nome=f"Peças apoiadas no topo ({c.caso})", N=c.n_medio, M=c.m_medio, N_max=c.n_max, N_min=c.n_min,
                 M_max=c.m_max, M_min=c.m_min, permanente=cm.TIPO_DO_CASO.get(c.caso) == cb.PERMANENTE)
            for c in sorted(cargas.values(), key=lambda c: c.caso)]
