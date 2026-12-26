"""Estabilidade global do edifício pré-moldado (PRE.7, D-3610 a D-3612; NBR 9062:2017, 5.1.2, 5.4.3 e Anexo A). Sem Qt.

Como no TQS PREO: a peça pré-moldada leva o redutor de rigidez do Anexo A da NBR 9062 no ELU, e o que é moldado no local segue com
o da NBR 6118; a rigidez axial dos pilares não é majorada; o deslocamento horizontal é conferido pela tabela 7 da NBR 9062. O redutor
do pilar e os limites dependem do tipo da edificação (tabela 7), deduzido das lajes ou escolhido nos critérios. Nada disto é lido no
edifício moldado no local.
"""
from __future__ import annotations

from estructo.analitico.estabilidade_limites import NBR_6118, LimitesDeslocamento
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo.elementos import ALVEOLAR
from estructo.modelo.pre_moldado import _criterio, e_pre_moldado, fck_final_da_peca

AUTOMATICO = "Automático"
GALPAO, TERREO, MEZANINO, VARIOS = "Galpão", "Térreo com laje", "Um pavimento (mezanino)", "Vários pavimentos"
TIPOS = (AUTOMATICO, GALPAO, TERREO, MEZANINO, VARIOS)
# tabela 7: (topo, entre pisos), H/n e Hi/n; os valores de fábrica do TQS (D-2974 e D-3611)
LIMITES = {GALPAO: (400.0, 400.0), TERREO: (500.0, 500.0), MEZANINO: (500.0, 750.0), VARIOS: (1200.0, 750.0)}
ATE_4 = 4                               # pavimentos: até aqui o pilar de vários pavimentos leva 0,55; acima, 0,70
LAJES_DE_PECA = (ALVEOLAR, "Treliçada")
SO_PILARES = "PRE-23"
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
def redutor_dos_pilares(edificio, criterios=()) -> float:
    if tipo_da_edificacao(edificio, criterios) != VARIOS:
        chave = "ate_1"
    else:
        # o número só passa de 4 com os níveis que têm laje: contar a mais daria um pilar mais rígido
        chave = "ate_4" if sum(pisos(edificio)) <= ATE_4 else "mais_4"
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


def e_peca(edificio, elemento, tipo: str) -> bool:
    """`tipo` «Viga» ou «Pilar»: a peça pré-moldada, e não o que é moldado no local."""
    return fck_final_da_peca(edificio, elemento, tipo) is not None


def sem_majoracao_axial(edificio, criterios=()) -> bool:
    """O pré-moldado não tem o encurtamento dos pilares corrigido na obra: sem o MULAXI (D-3610)."""
    return e_pre_moldado(edificio) and not _criterio("pre_moldados_mulaxi", edificio, criterios)


# --- deslocamento e γz -----------------------------------------------------------------------------------------------------
def limites_de_deslocamento(edificio, criterios=()) -> LimitesDeslocamento:
    if not e_pre_moldado(edificio) or _criterio("pre_moldados_alvenaria_encunhada", edificio, criterios):
        return NBR_6118
    tipo = tipo_da_edificacao(edificio, criterios)
    return LimitesDeslocamento(*LIMITES[tipo], f"NBR 9062, 5.4.3.3, tabela 7, {tipo.lower()}, sem alvenaria encunhada")


def usa_gama_z_inteiro(edificio, criterios=()) -> bool:
    return e_pre_moldado(edificio) and bool(_criterio("pre_moldados_gama_z_inteiro", edificio, criterios))


def avisos_do_gama_z(projeto, edificio, gamas) -> list[str]:
    """Os avisos da NBR 9062 (5.1.2.12) pelo maior γz das combinações (`desaprumo.GamaZ`)."""
    if not e_pre_moldado(edificio):
        return []
    valores = [g for g in gamas if g.valor is not None]
    if not valores:
        return []
    pior = max(valores, key=lambda g: g.valor)
    valor = f"{pior.valor:.3f}".replace(".", ",")
    if pior.valor >= 1.30:
        return [f"PRE7-GAMA-Z-ACENTUADO: γz = {valor} ({pior.combinacao}); a partir de 1,30 a NBR 9062 (5.1.2.12 e Anexo A) pede a "
                "2ª ordem com não linearidade geométrica e física, e os redutores de rigidez usados não valem mais"]
    if pior.valor > GAMA_Z_INTEIRO and not usa_gama_z_inteiro(edificio, projeto.criterios):
        return [f"PRE7-GAMA-Z-INTEIRO: γz = {valor} ({pior.combinacao}); entre 1,20 e 1,30 a NBR 9062 (5.1.2.12) majora os horizontais "
                "pelo γz inteiro, e aqui vão × 0,95·γz; para seguir a norma, ligue o critério «γz inteiro»"]
    return []


# --- quem segura o edifício --------------------------------------------------------------------------------------------------
def _direcao(p, q) -> str:
    return "X" if abs(q[0] - p[0]) >= abs(q[1] - p[1]) else "Y"


def direcoes_com_portico(edificio, criterios=()) -> set[str]:
    """As direções («X», «Y») em que alguma viga transmite momento ao pilar e ajuda a segurar o edifício: a viga moldada no local, ou
    a pré-moldada com engaste na ligação com o pilar. A viga em diagonal conta na direção mais próxima."""
    achadas: set[str] = set()
    for pav in edificio.pavimentos:
        pre = lig.ligacoes(edificio, pav.id, 1, criterios)
        for v in pav.vigas:
            if len(v.pontos) < 2 or not (direcao := _direcao(v.pontos[0], v.pontos[-1])) or direcao in achadas:
                continue
            if e_peca(edificio, v, "Viga"):
                # um engaste só numa ponta já faz a viga trabalhar com o pilar
                if any(a.get(lig.PILAR_DO_APOIO) and float(a.get("flexao", 0.0)) > 0.0 for a in pre.get(v.id, ())):
                    achadas.add(direcao)
            else:
                achadas.add(direcao)
        if len(achadas) == 2:
            break
    return achadas


def avisos(edificio, criterios=()) -> list[tuple[str, str]]:
    """PRE-23: sem viga que transmita momento, só os pilares engastados na fundação seguram o edifício."""
    if not e_pre_moldado(edificio) or not any(e_peca(edificio, p, "Pilar") for p in edificio.pilares) \
            or not any(p.vigas for p in edificio.pavimentos):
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
