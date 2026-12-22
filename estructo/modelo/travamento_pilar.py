"""Lance contínuo do pilar que atravessa um nível sem travamento (Eng. Rodrigo, 07/12/2026, cartão do EO.5: «Um lance
só, no modelo e no desenho», D-1360). Sem Qt; m.

O pilar que passa por uma planta sem viga nem laje que o prenda (03-HALL da OBRA-3: P1, P3, P4, P10…) não tem
ponto de travamento nesse nível: o comprimento de flambagem é a distância entre os eixos dos elementos que de fato o
vinculam (NBR 6118:2023, 15.6, ℓe), ou seja, a soma dos lances entre os dois níveis travados (Superior → Cobertura =
2,25 + 1,00 = 3,25 m). O TQS faz o mesmo: no PILAR\\<projeto>.DAT o lance sem viga no topo vem com altura de viga 0, e
o desenho do pilar sai com um lance só (P1 «Lances 1 - 4», SUPERIOR → COBERTURA 325).

Regras (`travado_no_nivel`), no nível da planta em que o lance de baixo chega e o de cima sai:
- travado se alguma viga da planta encosta no contorno do pilar nesse nível (a faixa da viga, com largura, alinhamento
  e excentricidade; cruza, encosta na face ou nasce dentro dele) ou se alguma laje da planta encosta nele (contorno da
  laje com borda ou interior em comum com o do pilar: a laje lisa e a laje apoiada no pilar travam);
- HIPÓTESE (D-1361): muro, cortina, parede e escada não contam como travamento (só viga e laje, como o TQS, que grava
  a altura da viga do pilar); seção diferente acima e abaixo do nível mantém os lances separados, porque o desenho
  e o dimensionamento pedem uma seção por lance.

`grupos_de_trechos` junta os `TrechoPilar` consecutivos separados por nível sem travamento. O critério
`pilares_unir_lances_sem_travamento` (Central de critérios, Pilares; edifício, planta ou elemento) liga e desliga.
"""
from __future__ import annotations

import itertools
import math

from estructo.geometria import poligonos as pg

CRITERIO = "pilares_unir_lances_sem_travamento"


def _contorno(pilar, pavimento_id: str, indice: int):
    """Contorno do pilar no nível da ocorrência: o do lance que chega a ela (topo do lance)."""
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo import pavimento_tipo as pt
    oc = pt.ler(pilar, pavimento_id, indice)
    lance = oc.lance(pavimento_id)
    if lance is None:
        return None
    c = contorno_do_pilar(oc, lance, topo=True)
    return c if len(c) >= 3 else None


def travado_no_nivel(edificio, pilar, pavimento_id: str, indice: int = 1) -> bool:
    """O pilar tem viga ou laje da planta encostada nele no nível da ocorrência `indice` (cabeçalho)."""
    from estructo.geometria.solidos import faixas_da_polilinha
    from estructo.modelo import pavimento_tipo as pt
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    contorno = _contorno(pilar, pavimento_id, indice)
    if pav is None or contorno is None:
        return True                       # sem como medir: fica como hoje (lances separados)
    for v in getattr(pav, "vigas", []):
        vg = pt.ler(v, pavimento_id, indice)
        if len(vg.pontos) < 2:
            continue
        for faixa in faixas_da_polilinha(vg.pontos, vg.b, vg.alinhamento, vg.excentricidade):
            if len(faixa) >= 3 and pg.se_sobrepoem(faixa, contorno):
                return True
    for laje in getattr(pav, "lajes", []):
        lj = pt.ler(laje, pavimento_id, indice)
        if getattr(lj, "sem_contorno", False) or len(lj.contorno) < 3:
            continue
        if pg.se_sobrepoem([tuple(p) for p in lj.contorno], contorno):
            return True
    return False


def _mesma_secao(pilar, a, b) -> bool:
    """O lance de baixo (trecho a) e o de cima (b) têm a mesma seção (b × h, polígono, abas e posição)."""
    from estructo.modelo import pavimento_tipo as pt
    la = pt.ler(pilar, a.topo.pavimento_id, a.topo.indice).lance(a.topo.pavimento_id)
    lb = pt.ler(pilar, b.topo.pavimento_id, b.topo.indice).lance(b.topo.pavimento_id)
    if la is None or lb is None:
        return False
    return (round(la.b, 6), round(la.h, 6), la.poligono, la.abas, round(la.dx_topo, 6), round(la.dy_topo, 6)) == \
        (round(lb.b, 6), round(lb.h, 6), lb.poligono, lb.abas, round(lb.dx, 6), round(lb.dy, 6))


def unir_ligado(projeto, edificio, pilar, pavimento_id: str = "") -> bool:
    """O critério `pilares_unir_lances_sem_travamento` no ponto do pilar (padrão: ligado)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or () if projeto is not None else ()
    try:
        return bool(cr.valor_efetivo(CRITERIO, crit, edificio.norma, edificio=edificio.id, pavimento=pavimento_id or None,
                                     elemento=pilar.id).valor)
    except (KeyError, ValueError, TypeError, AttributeError):
        return bool(cr.POR_CHAVE[CRITERIO].padrao)


def grupos_de_trechos(edificio, pilar, unir: bool = True) -> list[list]:
    """Os `TrechoPilar` do pilar (`elementos.trechos_do_pilar`, de baixo para cima) em grupos de lances contínuos: um
    grupo por lance físico do detalhe e do dimensionamento. Sem `unir`, um trecho por grupo (como antes)."""
    from estructo.modelo.elementos import trechos_do_pilar
    trechos = trechos_do_pilar(edificio, pilar)
    grupos: list[list] = []
    for t in trechos:
        if grupos and unir and _continua(edificio, pilar, grupos[-1][-1], t):
            grupos[-1].append(t)
        else:
            grupos.append([t])
    return grupos


def _continua(edificio, pilar, a, b) -> bool:
    nivel = a.topo
    return (not travado_no_nivel(edificio, pilar, nivel.pavimento_id, nivel.indice)) and _mesma_secao(pilar, a, b)


def chave_do_trecho(edificio, pilar, trecho) -> str:
    """Id do lance do trecho como nos `EsforcoPilar` (`analitico.combinacoes._barras_de_pilar`): a planta do topo, ou
    "planta#ocorrência" quando o pilar passa por mais de uma ocorrência dela."""
    from estructo.modelo.elementos import trechos_do_pilar
    pid = trecho.topo.pavimento_id
    n = sum(1 for t in trechos_do_pilar(edificio, pilar) if t.topo.pavimento_id == pid)
    return pid if n == 1 else f"{pid}#{trecho.topo.indice}"


def mapa_de_lances(edificio, pilar, unir: bool = True) -> dict[str, str]:
    """{id do lance de origem: id do lance contínuo} dos lances que se juntam (o contínuo é o lance de cima do grupo,
    D-590: guardado na planta a que ele chega). Vazio quando nada se junta."""
    saida = {}
    for g in grupos_de_trechos(edificio, pilar, unir):
        if len(g) < 2:
            continue
        alvo = chave_do_trecho(edificio, pilar, g[-1])
        for t in g[:-1]:
            saida[chave_do_trecho(edificio, pilar, t)] = alvo
    return saida


# --- D-1841 (C5, 11/12/2026): ℓe por direção da seção, como o TQS Pilar ----------------------------------------
# O TQS grava, por lance e por direção, a viga de travamento (PILAR\INICIA.LST: HVx/HVy e DFSx/DFSy) e o ℓe = FLAMB × PD
# é a distância entre os eixos dos elementos que travam o pilar NAQUELA direção; sem viga na direção (HV = 0) o nível
# não trava e o ℓe atravessa os pisos (P9 e P13 da OBRA-3 R02: λ = 138,9 nos três lances, ℓe = 7,62 m; P20: viga
# 88 cm acima do Superior, ℓe = 4,33 m no lance de baixo). A laje que encosta no pilar trava as duas direções, com o
# eixo no meio da espessura (P9 na Cobertura: HVy = 16, a espessura da L306).
CRITERIO_DIRECAO = "pilares_le_por_direcao"
_COS_45 = math.cos(math.radians(45.0))


def eixos_de_travamento(edificio, pilar, pavimento_id: str, indice: int, direcao: float,
                        laje_so_sem_viga: bool = False) -> list[float]:
    """Cotas (m) dos eixos dos elementos da planta que travam o pilar no nível da ocorrência, na direção `direcao`
    (rad, global; o deslocamento do pilar ao longo dela): vigas encostadas no contorno com o trecho a até 45° da
    direção (eixo = cota − dfs − h/2; dfs positivo para baixo) e lajes encostadas (eixo = cota − rebaixo − e/2).
    Vazio = o nível não trava nessa direção. Planta sem nenhuma viga nem laje (ainda não lançada, como nos modelos só
    de pilares) trava no próprio nível, como hoje (D-1841). `laje_so_sem_viga` (D-2432, critério
    `pilares_le_viga_antes_da_laje`): com viga na direção, a laje do nível não entra (o TQS grava UMA viga de
    travamento por direção, HVx/HVy do INICIA.LST, e a espessura da laje só onde não há viga)."""
    from estructo.geometria.solidos import faixas_da_polilinha
    from estructo.modelo import pavimento_tipo as pt
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    contorno = _contorno(pilar, pavimento_id, indice)
    if pav is None or contorno is None:
        return []
    cota = next((i.cota for i in edificio.instancias() if i.pavimento_id == pavimento_id and i.indice == indice),
                pav.cota)
    if not getattr(pav, "vigas", None) and not getattr(pav, "lajes", None):
        return [cota]
    ux, uy = math.cos(direcao), math.sin(direcao)
    eixos = []
    for v in getattr(pav, "vigas", []):
        vg = pt.ler(v, pavimento_id, indice)
        pts = [tuple(p) for p in vg.pontos]
        trechos = [(a, b) for a, b in itertools.pairwise(pts) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
        faixas = faixas_da_polilinha(vg.pontos, vg.b, vg.alinhamento, vg.excentricidade)
        for (a, b), faixa in zip(trechos, faixas):
            if len(faixa) < 3 or not pg.se_sobrepoem(faixa, contorno):
                continue
            c = math.hypot(b[0] - a[0], b[1] - a[1])
            if abs(((b[0] - a[0]) * ux + (b[1] - a[1]) * uy) / c) >= _COS_45 - 1e-9:
                eixos.append(cota - float(vg.dfs or 0.0) - vg.h / 2.0)
    if eixos and laje_so_sem_viga:
        return eixos
    for laje in getattr(pav, "lajes", []):
        lj = pt.ler(laje, pavimento_id, indice)
        if getattr(lj, "sem_contorno", False) or len(lj.contorno) < 3:
            continue
        if pg.se_sobrepoem([tuple(p) for p in lj.contorno], contorno):
            eixos.append(cota - float(lj.rebaixo or 0.0) - float(lj.espessura) / 2.0)
    return eixos


def comprimentos_por_direcao(edificio, pilar, lance_id: str, angulo_secao: float,
                             cota_base: float | None = None, laje_so_sem_viga: bool = False,
                             entre_eixos: bool = False) -> tuple[float, float] | None:
    """(ℓ ao longo do eixo x da seção, ℓ ao longo do eixo y), em m, do lance `lance_id` (id dos `EsforcoPilar`, com
    os lances contínuos da D-1360), com a seção girada de `angulo_secao` (rad) em relação aos eixos globais.

    Em cada direção o lance desce e sobe pelos níveis até achar um que trave nessa direção
    (`eixos_de_travamento`); o nascimento e a morte do pilar contam como travados (como hoje), no eixo dos elementos
    que houver lá na direção ou, sem eles, no próprio nível (o TQS: piso 0 com HV = 0 parte da cota da fundação). ℓ = a maior entre a
    distância dos eixos dos elementos de travamento (15.6: ℓ é a distância entre os eixos dos elementos que vinculam
    o pilar; o mais baixo embaixo e o mais alto em cima) e o comprimento do lance de piso a piso usado até aqui
    (HIPÓTESE CONSERVADORA, D-1841: o ℓ por direção só aumenta o ℓe, nunca o reduz). None = sem como
    achar o lance (fica o comprimento do lance). `cota_base` (a dos esforços): escolhe entre o lance contínuo da D-1360
    e o trecho sozinho, que têm o mesmo id, pelo que os esforços usaram. `laje_so_sem_viga`: ver
    `eixos_de_travamento` (D-2432). `entre_eixos` (D-2449, critério `pilares_le_entre_eixos`): ℓ = a distância entre os
    eixos mesmo quando é menor que o lance, como o TQS (1º lance: da cota da fundação ao eixo da viga de cima)."""
    from estructo.modelo.elementos import trechos_do_pilar
    trechos = trechos_do_pilar(edificio, pilar)
    if not trechos:
        return None
    candidatos = []
    for unir in (True, False):
        k = 0
        for g in grupos_de_trechos(edificio, pilar, unir):
            if chave_do_trecho(edificio, pilar, g[-1]) == lance_id:
                candidatos.append(((k, k + len(g) - 1), g[0].z0))
                break
            k += len(g)
    alvo = next((c for c, z0 in candidatos if cota_base is None or abs(z0 - cota_base) <= 1e-3),
                candidatos[0][0] if candidatos else None)
    if alvo is None:
        return None
    a0, b0 = alvo
    saida = []
    for direcao in (angulo_secao, angulo_secao + math.pi / 2.0):
        a = a0
        while True:
            nivel = trechos[a].base
            eixos = eixos_de_travamento(edificio, pilar, nivel.pavimento_id, nivel.indice, direcao, laje_so_sem_viga)
            if eixos or a == 0:              # no nascimento sem elemento na direção: o próprio nível
                z_bot = min(eixos) if eixos else trechos[0].z0
                break
            a -= 1
        b = b0
        while True:
            nivel = trechos[b].topo
            eixos = eixos_de_travamento(edificio, pilar, nivel.pavimento_id, nivel.indice, direcao, laje_so_sem_viga)
            if eixos or b == len(trechos) - 1:   # na morte sem elemento na direção: o próprio nível
                z_top = max(eixos) if eixos else trechos[-1].z1
                break
            b += 1
        piso_a_piso = trechos[b0].z1 - trechos[a0].z0
        ell = z_top - z_bot
        saida.append(ell if entre_eixos and ell > 0.0 else max(ell, piso_a_piso))
    return saida[0], saida[1]
