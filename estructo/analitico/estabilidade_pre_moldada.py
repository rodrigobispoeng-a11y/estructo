"""Estabilidade global do edifício pré-moldado (PRE.7, D-3610 a D-3612; NBR 9062:2017, 5.1.2, 5.4.3 e Anexo A). Sem Qt.

Como no TQS PREO: a peça pré-moldada leva o redutor de rigidez do Anexo A da NBR 9062 no ELU, e o que é moldado no local segue com
o da NBR 6118; a rigidez axial dos pilares não é majorada; o deslocamento horizontal é conferido pela tabela 7 da NBR 9062. O redutor
do pilar e os limites dependem do tipo da edificação (tabela 7), deduzido das lajes ou escolhido nos critérios. Nada disto é lido no
edifício moldado no local.
"""
from __future__ import annotations

import math

from estructo.analitico.estabilidade_limites import NBR_6118, LimitesDeslocamento
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo.elementos import ALVEOLAR
from estructo.modelo.pre_moldado import _criterio, e_misto, e_pre_moldado, fck_final_da_peca, segue_a_9062

AUTOMATICO = "Automático"
GALPAO, TERREO, MEZANINO, VARIOS = "Galpão", "Térreo com laje", "Um pavimento (mezanino)", "Vários pavimentos"
TIPOS = (AUTOMATICO, GALPAO, TERREO, MEZANINO, VARIOS)
# tabela 7: (topo, entre pisos), H/n e Hi/n; os valores de fábrica do TQS (D-2974 e D-3611)
LIMITES = {GALPAO: (400.0, 400.0), TERREO: (500.0, 500.0), MEZANINO: (500.0, 750.0), VARIOS: (1200.0, 750.0)}
ATE_4 = 4                               # pavimentos: até aqui o pilar de vários pavimentos leva 0,55; acima, 0,70
LAJES_DE_PECA = (ALVEOLAR, "Treliçada")
SO_PILARES = "PRE-23"
PEQUENA = 0.25                          # fração da maior laje: abaixo dela, o nível não conta como pavimento do pilar (D-3610)
INTEIRO = "gama_z_inteiro_acima"        # parâmetro do snapshot: acima dele os horizontais × γz, sem o 0,95 (5.1.2.12)
GAMA_Z_INTEIRO = 1.20


# --- tipo da edificação --------------------------------------------------------------------------------------------------
def pisos(edificio) -> list[bool]:
    """Os níveis acima do mais baixo, de baixo para cima, com as repetições: True no que tem laje. A laje no solo não conta."""
    from estructo.fundacoes import kv_nspt
    saida = []
    for p in sorted(edificio.pavimentos, key=lambda p: p.cota)[1:]:
        saida += [any(not kv_nspt.no_solo(laje) for laje in p.lajes)] * max(int(p.repeticoes), 1)
    return saida


def tipo_da_edificacao(edificio, criterios=()) -> str:
    """O tipo da tabela 7. Automático: sem laje, galpão; uma laje na cobertura do único nível, térreo com laje; uma laje com
    cobertura leve por cima, um pavimento; mais de uma, vários pavimentos."""
    dado = str(_criterio("pre_moldados_tipo_edificacao", edificio, criterios))
    if dado != AUTOMATICO:
        return dado
    niveis = pisos(edificio)
    com_laje = sum(niveis)
    if com_laje == 0:
        return GALPAO
    if com_laje > 1:
        return VARIOS
    return TERREO if niveis[-1] else MEZANINO


# --- rigidez no ELU ------------------------------------------------------------------------------------------------------
def pavimentos_do_pilar(edificio) -> int:
    """Os níveis com laje, com as repetições, sem os de laje pequena (caixa d'água, casa de máquinas): contar a mais daria um pilar
    mais rígido que o real."""
    from estructo.fundacoes import kv_nspt
    from estructo.geometria.poligonos import area
    niveis = [(max(int(p.repeticoes), 1), sum(area(x.contorno) for x in p.lajes if not kv_nspt.no_solo(x)))
              for p in sorted(edificio.pavimentos, key=lambda p: p.cota)[1:]]
    maior = max((a for _n, a in niveis), default=0.0)
    return sum(n for n, a in niveis if a > 0.0 and a >= PEQUENA * maior)


def redutor_dos_pilares(edificio, criterios=()) -> float:
    n = pavimentos_do_pilar(edificio)
    escolhido = str(_criterio("pre_moldados_tipo_edificacao", edificio, criterios))
    varios = n > 1 if escolhido == AUTOMATICO else escolhido == VARIOS
    chave = "ate_1" if not varios else "ate_4" if n <= ATE_4 else "mais_4"
    return float(_criterio(f"pre_moldados_inercia_pilares_{chave}", edificio, criterios))


def redutor_das_vigas(edificio, criterios=()) -> float:
    return float(_criterio("pre_moldados_inercia_vigas", edificio, criterios))


def redutores_das_lajes(edificio, pavimento_id: str, criterios=()) -> dict[str, float]:
    """{id: redutor} das lajes da planta feitas com peças pré-moldadas (painel alveolar ou vigota)."""
    if not e_pre_moldado(edificio):
        return {}
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    ids = [laje.id for laje in (pav.lajes if pav is not None else ()) if laje.tipo in LAJES_DE_PECA]
    return dict.fromkeys(ids, float(_criterio("pre_moldados_inercia_lajes", edificio, criterios))) if ids else {}


def redutores_das_vigas(edificio, pavimento_id: str, criterios=()) -> dict[str, float]:
    """{id: redutor} das vigas pré-moldadas da planta; as moldadas no local ficam com o da NBR 6118."""
    if not e_pre_moldado(edificio):
        return {}
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    ids = [v.id for v in (pav.vigas if pav is not None else ()) if e_peca(edificio, v, "Viga")]
    return dict.fromkeys(ids, redutor_das_vigas(edificio, criterios)) if ids else {}


def e_peca(edificio, elemento, tipo: str) -> bool:
    """`tipo` «Viga» ou «Pilar»: a peça pré-moldada, e não o que é moldado no local."""
    return fck_final_da_peca(edificio, elemento, tipo) is not None


def sem_majoracao_axial(edificio, criterios=()) -> bool:
    """O pré-moldado não tem o encurtamento dos pilares corrigido na obra: sem o MULAXI (D-3610)."""
    pilares = [p for p in edificio.pilares if not p.estaca_broca and not p.ficticio]
    if e_misto(edificio) and not (pilares and all(e_peca(edificio, p, "Pilar") for p in pilares)):
        return False                     # D-4611: com algum pilar moldado no local ou de aço, a majoração do edifício de concreto
    return e_pre_moldado(edificio) and not _criterio("pre_moldados_mulaxi", edificio, criterios)


# --- deslocamento e γz -----------------------------------------------------------------------------------------------------
def limites_de_deslocamento(edificio, criterios=()) -> LimitesDeslocamento:
    if not segue_a_9062(edificio) or _criterio("pre_moldados_alvenaria_encunhada", edificio, criterios):
        return NBR_6118
    tipo = tipo_da_edificacao(edificio, criterios)
    return LimitesDeslocamento(*LIMITES[tipo], f"NBR 9062, 5.4.3.3, tabela 7, {tipo.lower()}, sem alvenaria encunhada")


def usa_gama_z_inteiro(edificio, criterios=()) -> bool:
    return segue_a_9062(edificio) and bool(_criterio("pre_moldados_gama_z_inteiro", edificio, criterios))


def avisos_do_gama_z(projeto, edificio, gamas) -> list[str]:
    """Os avisos da NBR 9062 (5.1.2.12) pelo maior γz das combinações (`desaprumo.GamaZ`)."""
    if not segue_a_9062(edificio):
        return []
    pede = "a NBR 9062 (5.1.2.12 e Anexo A) pede a 2ª ordem com não linearidade geométrica e física, e os redutores de rigidez usados não valem mais"
    instaveis = [g for g in gamas if g.valor is None and any(a.startswith("S6-GAMA-Z-INSTAVEL") for a in g.avisos)]
    if instaveis:
        return [f"PRE7-GAMA-Z-ACENTUADO: estrutura instável na 2ª ordem ({instaveis[0].combinacao}); {pede}"]
    valores = [g for g in gamas if g.valor is not None]
    if not valores:
        return []
    pior = max(valores, key=lambda g: g.valor)
    valor = f"{pior.valor:.3f}".replace(".", ",")
    if pior.valor >= 1.30:
        return [f"PRE7-GAMA-Z-ACENTUADO: γz = {valor} ({pior.combinacao}); a partir de 1,30 {pede}"]
    if pior.valor > GAMA_Z_INTEIRO and not usa_gama_z_inteiro(edificio, projeto.criterios) \
            and _criterio("p_delta_aplicar", edificio, projeto.criterios) != "sempre":              # com o P-Δ não há 0,95·γz
        return [f"PRE7-GAMA-Z-INTEIRO: γz = {valor} ({pior.combinacao}); entre 1,20 e 1,30 a NBR 9062 (5.1.2.12) majora os horizontais "
                "pelo γz inteiro, e aqui vão × 0,95·γz; para seguir a norma, ligue o critério «γz inteiro»"]
    return []


# --- quem segura o edifício --------------------------------------------------------------------------------------------------
def _direcao(p, q) -> str:
    return "X" if abs(q[0] - p[0]) >= abs(q[1] - p[1]) else "Y"


def _preso_num_pilar(edificio, viga) -> bool:
    """A viga moldada no local passa por algum pilar sem estar articulada dos dois lados dele (de um, na ponta)."""
    rotulas = [float(a.get("s", 0.0)) for a in viga.articulacoes or () if float(a.get("flexao", 1.0)) <= 0.0]
    total = sum(math.dist(a, b) for a, b in zip(viga.pontos, viga.pontos[1:]))
    for p in edificio.pilares:
        meio = max((math.hypot(lc.b, lc.h) for lc in p.lances), default=0.0) / 2 + viga.b / 2
        antes = 0.0
        for a, b in zip(viga.pontos, viga.pontos[1:]):
            trecho = math.dist(a, b)
            k = 0.0 if trecho <= 0.0 else ((p.x - a[0]) * (b[0] - a[0]) + (p.y - a[1]) * (b[1] - a[1])) / trecho ** 2
            k = min(max(k, 0.0), 1.0)
            if math.dist((p.x, p.y), (a[0] + k * (b[0] - a[0]), a[1] + k * (b[1] - a[1]))) <= meio:
                s = antes + k * trecho
                lados = 1 if s <= meio or s >= total - meio else 2
                if sum(abs(x - s) <= meio for x in rotulas) < lados:
                    return True
            antes += trecho
    return False


def direcoes_com_portico(edificio, criterios=()) -> set[str]:
    """As direções («X», «Y») em que alguma viga transmite momento ao pilar e ajuda a segurar o edifício: a viga moldada no local presa
    num pilar, ou a pré-moldada com engaste na ligação com ele. A viga em diagonal conta na direção mais próxima. Só contam os
    níveis da metade de cima da altura: o baldrame trava a base, e o edifício continua seguro só pelos pilares."""
    achadas: set[str] = set()
    base = min((p.cota for p in edificio.pavimentos), default=0.0)
    def alto(p):
        return p.cota + (max(int(p.repeticoes), 1) - 1) * p.pe_direito - base
    metade = max((alto(p) for p in edificio.pavimentos), default=0.0) / 2.0
    for pav in edificio.pavimentos:
        if alto(pav) <= 0.0 or alto(pav) < metade:
            continue
        pre = lig.ligacoes(edificio, pav.id, 1, criterios)
        for v in pav.vigas:
            if len(v.pontos) < 2 or (direcao := _direcao(v.pontos[0], v.pontos[-1])) in achadas:
                continue
            if e_peca(edificio, v, "Viga"):
                # um engaste só numa ponta já faz a viga trabalhar com o pilar
                preso = any(a.get(lig.PILAR_DO_APOIO) and float(a.get("flexao", 0.0)) > 0.0 for a in pre.get(v.id, ()))
            else:
                preso = _preso_num_pilar(edificio, v)
            if preso:
                achadas.add(direcao)
        if len(achadas) == 2:
            break
    return achadas


def avisos(edificio, criterios=()) -> list[tuple[str, str]]:
    """PRE-23: sem viga que transmita momento, só os pilares engastados na fundação seguram o edifício."""
    if not e_pre_moldado(edificio) or not any(e_peca(edificio, p, "Pilar") for p in edificio.pilares):
        return []
    faltam = [d for d in ("X", "Y") if d not in direcoes_com_portico(edificio, criterios)]
    if not faltam:
        return []
    onde = "nas duas direções" if len(faltam) == 2 else f"na direção {faltam[0]}"
    soltos = sorted(p.nome for p in edificio.pilares if e_peca(edificio, p, "Pilar") and p.base_articulada_portico)
    texto = (f"{onde} nenhuma viga transmite momento aos pilares: a estabilidade depende só dos pilares engastados na fundação "
             "(NBR 9062, 5.1.2.3); confira o γz e o deslocamento no topo")
    if soltos:
        texto += "; base articulada em " + ", ".join(soltos[:8]) + (f" e mais {len(soltos) - 8}" if len(soltos) > 8 else "")
    return [(SO_PILARES, texto + ".")]
