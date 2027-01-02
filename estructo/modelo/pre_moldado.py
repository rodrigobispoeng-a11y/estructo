"""Dados do edifício pré-moldado (PRE.3). Sem Qt.

O tipo de estrutura fica no edifício (`Edificio.tipo_estrutura`) e estes dados em `Edificio.pre_moldado`: valem para as
peças pré-moldadas; o que é moldado no local (capa, ligações, fundações) segue com os materiais e cobrimentos do
edifício. No edifício moldado no local ficam guardados e nada os lê.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.modelo.etapas_montagem import EtapaMontagem, RegiaoMontagem, ler_lista
from estructo.normas.durabilidade_6118 import Cobrimento
from estructo.normas.pre_moldados_9062 import (ELEMENTOS, FABRICACOES, FCK_MINIMO_TRANSITORIO, PRE_MOLDADO,
                                               cobrimento_minimo)

MOLDADA_NO_LOCAL, PRE_MOLDADA = "Concreto moldado no local", "Concreto pré-moldado"
METALICA = "Metálica"                  # MET.20a
MISTA = "Mista"                        # D-4611: concreto moldado no local, peças pré-moldadas e perfis de aço no mesmo edifício
TIPOS_ESTRUTURA = (MOLDADA_NO_LOCAL, PRE_MOLDADA, METALICA, MISTA)
COM_PRE_MOLDADO, COM_ACO = (PRE_MOLDADA, MISTA), (METALICA, MISTA)
FUNCIONALIDADE = "pre_moldados"
SAQUE, LEVANTAMENTO = "saque", "levantamento"
FASES = (SAQUE, LEVANTAMENTO)
NOME_FASE = {SAQUE: "saque e transporte", LEVANTAMENTO: "levantamento"}
PLURAL = {"viga": "vigas", "pilar": "pilares", "laje": "lajes"}


@dataclass
class ConcretoPeca:
    """Concreto de um tipo de peça (MPa). `fck_saque` e `fck_levantamento` None = fração do fck final (critérios)."""
    fck: float = 40.0
    fck_saque: float | None = None
    fck_levantamento: float | None = None
    fabricacao: str = PRE_MOLDADO


@dataclass
class PreMoldado:
    viga: ConcretoPeca = field(default_factory=ConcretoPeca)
    pilar: ConcretoPeca = field(default_factory=ConcretoPeca)
    laje: ConcretoPeca = field(default_factory=ConcretoPeca)
    ac_ate_045: bool = False              # relação água/cimento ≤ 0,45 (NBR 9062 9.2.1.1)
    cobrimentos: dict[str, float] = field(default_factory=dict)      # elemento → mm adotado; ausente = o mínimo
    justificativa_cobrimento: str = ""
    regioes: list[RegiaoMontagem] = field(default_factory=list)      # PRE.9: regiões e etapas de montagem (`modelo.etapas_montagem`)
    etapas: list[EtapaMontagem] = field(default_factory=list)

    def __post_init__(self) -> None:
        # arquivo e template guardam os concretos como dicionários; campo desconhecido = TypeError (arquivo inválido)
        for elemento in ELEMENTOS:
            valor = getattr(self, elemento)
            if isinstance(valor, dict):
                setattr(self, elemento, ConcretoPeca(**valor))
        self.regioes, self.etapas = ler_lista(self.regioes, RegiaoMontagem), ler_lista(self.etapas, EtapaMontagem)


def e_pre_moldado(edificio) -> bool:
    """O edifício aceita peças pré-moldadas: o pré-moldado e o misto. Quais vigas e pilares são peças, a marca de cada um diz."""
    return getattr(edificio, "tipo_estrutura", MOLDADA_NO_LOCAL) in COM_PRE_MOLDADO


def e_misto(edificio) -> bool:
    return getattr(edificio, "tipo_estrutura", MOLDADA_NO_LOCAL) == MISTA


def _vigas_e_pilares(edificio) -> list:
    return [*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas)]


def segue_a_9062(edificio) -> bool:
    """D-4611: as regras do edifício inteiro (deslocamento, γz inteiro) valem no pré-moldado e no misto com viga ou pilar pré-moldado."""
    return e_pre_moldado(edificio) and (not e_misto(edificio) or any(not x.moldada_no_local for x in _vigas_e_pilares(edificio)))


def nascer_no_local(edificio, elementos) -> None:
    """D-4611: a viga e o pilar que entram no misto, também os que vêm do TQS, do Tekla e do IFC, não são peça pré-moldada até alguém dizer."""
    if e_misto(edificio):
        for x in elementos:
            if hasattr(x, "moldada_no_local"):
                x.moldada_no_local = True


def preparar_misto(edificio, tipo_anterior: str) -> None:
    """D-4611: ao virar misto, nada muda de natureza: o que era concreto ou aço fica marcado «Moldada no local», e o pré-moldado mantém as
    marcas que tinha (só os perfis de aço dele deixam de ser peças)."""
    from estructo.modelo.barras_de_aco import de_aco
    if not e_misto(edificio) or tipo_anterior == MISTA:
        return
    for x in _vigas_e_pilares(edificio):
        if tipo_anterior != PRE_MOLDADA or de_aco(x):
            x.moldada_no_local = True


def e_metalico(edificio) -> bool:
    """MET.20a: vigas e pilares em perfil de aço; fundações e lajes seguem em concreto."""
    return getattr(edificio, "tipo_estrutura", MOLDADA_NO_LOCAL) in COM_ACO


def ligar_funcionalidade(projeto, edificio) -> bool:
    """O edifício pré-moldado liga a funcionalidade «Pré-moldados» do projeto. True quando ligou agora."""
    if not e_pre_moldado(edificio) or FUNCIONALIDADE in projeto.funcionalidades:
        return False
    projeto.funcionalidades = [*projeto.funcionalidades, FUNCIONALIDADE]
    return True


def sem_dados_inativos(dados: dict) -> dict:
    """Dados do edifício (`asdict`) para assinatura e hash: no moldado no local, sem os campos do pré-moldado (nada os
    lê, e o processamento gravado antes da PRE.3 continua valendo); no metálico fica o tipo de estrutura."""
    if not dados.get("familias_consolo"):            # P.12e1c: o edifício sem consolo fica com a assinatura que tinha
        dados = {k: v for k, v in dados.items() if k != "familias_consolo"}
    else:                                            # D-2972: o pino como o programa o cria não muda a assinatura de antes dele
        from estructo.modelo.consolos import sem_pino_padrao
        dados = {**dados, "familias_consolo": [sem_pino_padrao(f) for f in dados["familias_consolo"]]}
    if not dados.get("barras_metalicas"):            # MET.20c: idem, sem barra de aço solta
        dados = {k: v for k, v in dados.items() if k != "barras_metalicas"}
    else:                                            # MET.21h: o nome do grupo só organiza a edição; MET.32: idem à posição de fábrica e à barra reta (AS.4c)
        from estructo.modelo.barras_metalicas import CURVA, POSICAO
        fabrica = POSICAO | CURVA
        dados = {**dados, "barras_metalicas": [{k: v for k, v in b.items() if k != "grupo_perfil" and (v or k not in ("cargas_3d", "flambagem", "semirrigidas", "contraflecha"))
                                                and (k not in fabrica or v != fabrica[k])}
                                               for b in dados["barras_metalicas"]]}
    if not dados.get("nos_metalicos"):               # MET.20g
        dados = {k: v for k, v in dados.items() if k != "nos_metalicos"}
    if not dados.get("cargas_de_plano"):             # MET.35
        dados = {k: v for k, v in dados.items() if k != "cargas_de_plano"}
    if dados.get("tipo_estrutura") not in COM_ACO and "vento" in dados:      # MET.21c2: só o metálico leva vento às terças e às paredes
        dados = {**dados, "vento": {k: v for k, v in dados["vento"].items() if k not in ("cobertura", "cpi_max", "cpi_min", "paredes")}}
    if dados.get("tipo_estrutura") in COM_PRE_MOLDADO:
        pre = dados.get("pre_moldado")               # PRE.9: sem regiões nem etapas, a assinatura de antes delas
        return {**dados, "pre_moldado": {k: v for k, v in pre.items() if v or k not in ("regioes", "etapas")}} if isinstance(pre, dict) else dados
    fora = ("pre_moldado",) if dados.get("tipo_estrutura") == METALICA else ("tipo_estrutura", "pre_moldado")
    return {k: v for k, v in dados.items() if k not in fora}


def criterios_de_outro_tipo(tipo_estrutura: str | None) -> tuple[str, ...]:
    """Os prefixos dos critérios que só valem noutro tipo de estrutura."""
    return tuple(p for p, tipo in (("pre_moldados_", COM_PRE_MOLDADO), ("metalicas_", COM_ACO)) if tipo_estrutura not in tipo)


def criterios_lidos(edificio, criterios) -> list:
    """Critérios para assinatura e hash: sem os de outro tipo de estrutura, que a abertura do projeto acrescenta aos
    edifícios antigos (`completar_criterios_dos_edificios`) e que nada lê neles."""
    fora = criterios_de_outro_tipo(getattr(edificio, "tipo_estrutura", MOLDADA_NO_LOCAL))
    return [c for c in criterios if not c.chave.startswith(fora)]


def _criterio(chave: str, edificio, criterios):
    from estructo.criterios import valor_efetivo
    return valor_efetivo(chave, criterios, edificio.norma, edificio=edificio.id).valor


def fck_automatico(edificio, elemento: str, fase: str, criterios=()) -> float:
    """fck da fase pela fração do fck final (critérios), com o mínimo da NBR 9062 8.2.2.2 quando o critério o pede."""
    final = getattr(edificio.pre_moldado, elemento).fck
    # D-2925: a viga tem a fração do saque dela, como no TQS
    chave = "pre_moldados_fck_saque_viga" if (elemento, fase) == ("viga", SAQUE) else f"pre_moldados_fck_{fase}"
    valor = final * _criterio(chave, edificio, criterios)
    if _criterio("pre_moldados_fck_minimo_norma", edificio, criterios):
        valor = min(max(valor, FCK_MINIMO_TRANSITORIO), final)
    return valor


def fck_da_fase(edificio, elemento: str, fase: str, criterios=()) -> float:
    digitado = getattr(getattr(edificio.pre_moldado, elemento), f"fck_{fase}")
    return float(digitado) if digitado is not None else fck_automatico(edificio, elemento, fase, criterios)


def fck_final_da_peca(edificio, obj, tipo: str) -> float | None:
    """MPa, da viga ou do pilar pré-moldado (`tipo` «Viga» ou «Pilar»); None no que é moldado no local."""
    if tipo not in ("Viga", "Pilar") or not e_pre_moldado(edificio) or getattr(obj, "moldada_no_local", True):
        return None
    return float(getattr(edificio.pre_moldado, tipo.lower()).fck)


def fck_do_pilar(edificio, pilar, pavimento) -> float:
    """MPa: o da peça pré-moldada (PRE.6d, D-2920) ou, no moldado no local, o digitado no pilar ou o dos pilares do pavimento."""
    return fck_final_da_peca(edificio, pilar, "Pilar") or pilar.fck or edificio.fck_do_pavimento(pavimento, pilares=True)


def cobrimento_minimo_da_peca(edificio, elemento: str) -> Cobrimento:
    peca = getattr(edificio.pre_moldado, elemento)
    return cobrimento_minimo(edificio.caa_projeto, elemento, edificio.norma, peca.fabricacao, peca.fck,
                             edificio.pre_moldado.ac_ate_045)


def cobrimento_da_peca(edificio, elemento: str) -> float:
    """Cobrimento adotado na peça (mm): o digitado ou o mínimo da NBR 9062."""
    digitado = edificio.pre_moldado.cobrimentos.get(elemento)
    return float(digitado) if digitado is not None else cobrimento_minimo_da_peca(edificio, elemento).valor


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _mpa(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def validar(edificio) -> list[tuple[str, str]]:
    """Erros (campo, mensagem) dos dados do pré-moldado. Nos outros tipos só o tipo é conferido."""
    if edificio.tipo_estrutura not in TIPOS_ESTRUTURA:
        return [("tipo_estrutura", f"tipo de estrutura desconhecido ({edificio.tipo_estrutura}).")]
    dados = edificio.pre_moldado
    if not isinstance(dados, PreMoldado) or not all(isinstance(getattr(dados, e), ConcretoPeca) for e in ELEMENTOS):
        return [("pre_moldado", "dados de pré-moldado inválidos.")]
    if not e_pre_moldado(edificio):
        return []
    from estructo.modelo import etapas_montagem
    from estructo.normas.materiais_6118 import fck_em_faixa_indefinida
    erros = etapas_montagem.validar(edificio)
    for elemento in ELEMENTOS:
        peca, nome, base = getattr(dados, elemento), PLURAL[elemento], f"pre_moldado.{elemento}"
        if peca.fabricacao not in FABRICACOES:
            erros.append((f"{base}.fabricacao", f"fabricação de {nome} desconhecida ({peca.fabricacao})."))
        if not _numero(peca.fck) or not 20.0 <= peca.fck <= 90.0 or fck_em_faixa_indefinida(peca.fck, edificio.norma):
            erros.append((f"{base}.fck", f"fck final de {nome} (peças pré-moldadas) fora das classes C20 a C90."))
            continue
        for fase in FASES:
            valor = getattr(peca, f"fck_{fase}")
            if valor is None:
                continue
            if not _numero(valor) or valor <= 0:
                erros.append((f"{base}.fck_{fase}", f"fck de {NOME_FASE[fase]} de {nome} deve ser maior que zero."))
            elif valor > peca.fck:
                erros.append((f"{base}.fck_{fase}", f"fck de {NOME_FASE[fase]} de {nome} maior que o final "
                                                    f"({_mpa(valor)} > {_mpa(peca.fck)} MPa)."))
    if not isinstance(dados.cobrimentos, dict):
        return erros + [("pre_moldado.cobrimentos", "cobrimentos das peças pré-moldadas inválidos.")]
    for elemento, valor in dados.cobrimentos.items():
        if elemento not in ELEMENTOS:
            erros.append(("pre_moldado.cobrimentos", f"elemento pré-moldado desconhecido ({elemento})."))
        elif not _numero(valor) or valor <= 0:
            erros.append((f"pre_moldado.cobrimentos.{elemento}",
                          f"cobrimento de {PLURAL[elemento]} (peças pré-moldadas) deve ser maior que zero."))
    if dados.cobrimentos and not str(dados.justificativa_cobrimento).strip():
        erros.append(("pre_moldado.justificativa_cobrimento", "cobrimento digitado das peças pré-moldadas exige "
                                                              "justificativa."))
    return erros


def alertas(edificio, criterios=()) -> list[tuple[str, str, str]]:
    """(código, campo, mensagem) do que está aquém da norma sem impedir o uso (D-2781). Só com os dados válidos."""
    from estructo.normas.durabilidade_6118 import CLASSES_AGRESSIVIDADE, classe_minima
    if not e_pre_moldado(edificio) or validar(edificio) or edificio.caa not in CLASSES_AGRESSIVIDADE:
        return []
    saida = []
    minimo_caa = classe_minima(edificio.caa_projeto)
    for elemento in ELEMENTOS:
        nome, base = PLURAL[elemento], f"pre_moldado.{elemento}"
        peca = getattr(edificio.pre_moldado, elemento)
        if peca.fck < minimo_caa:
            saida.append((f"PRE-01-{elemento}", f"{base}.fck",
                          f"fck final de {nome} (peças pré-moldadas) abaixo de C{minimo_caa:g}, mínimo da CAA "
                          f"{edificio.caa_projeto} (NBR 6118 tabela 7.1)."))
        valores = {fase: fck_da_fase(edificio, elemento, fase, criterios) for fase in FASES}
        for fase, valor in valores.items():
            if valor < FCK_MINIMO_TRANSITORIO - 1e-9:
                saida.append((f"PRE-02-{elemento}-{fase}", f"{base}.fck_{fase}",
                              f"fck de {NOME_FASE[fase]} de {nome} = {_mpa(valor)} MPa, abaixo de "
                              f"{FCK_MINIMO_TRANSITORIO:g} MPa (NBR 9062 8.2.2.2)."))
        if valores[LEVANTAMENTO] < valores[SAQUE] - 1e-9:
            saida.append((f"PRE-03-{elemento}", f"{base}.fck_levantamento",
                          f"fck de levantamento de {nome} ({_mpa(valores[LEVANTAMENTO])} MPa) menor que o de saque "
                          f"({_mpa(valores[SAQUE])} MPa)."))
        minimo = cobrimento_minimo_da_peca(edificio, elemento).valor
        if cobrimento_da_peca(edificio, elemento) < minimo - 1e-9:
            saida.append((f"PRE-04-{elemento}", f"pre_moldado.cobrimentos.{elemento}",
                          f"cobrimento de {nome} (peças pré-moldadas) = {_mpa(cobrimento_da_peca(edificio, elemento))} "
                          f"mm, abaixo de {minimo:g} mm (NBR 9062 9.2.1.1)."))
    return saida


def avisos_da_central(projeto, edificio) -> list:
    from estructo.analitico import estabilidade_pre_moldada as estabilidade
    from estructo.avisos import AVISO, ERRO, ERRO_GRAVE, PRE_MOLDADOS, Aviso
    from estructo.modelo import apoios_pre_moldados as apoios
    from estructo.modelo import etapas_montagem
    from estructo.modelo import ligacao_calculada as ligacao
    from estructo.modelo import pecas_alveolares as alveolares
    from estructo.modelo import pecas_pre_moldadas as pecas
    criterios = getattr(projeto, "criterios", ()) or ()
    # PRE.4: as peças só na Central (lê os vãos de todas as vigas); a validação de cada comando fica com os dados
    linhas = [(c, m) for c, _campo, m in alertas(edificio, criterios)] + pecas.avisos(edificio, criterios) \
        + alveolares.avisos(edificio, criterios) + apoios.avisos(edificio, criterios) + ligacao.avisos(edificio, criterios) + estabilidade.avisos(edificio, criterios) \
        + etapas_montagem.avisos(edificio, criterios)
    impedem = (*apoios.IMPEDEM, pecas.BALANCO_SOLTO)
    return [Aviso(codigo, ERRO_GRAVE if codigo in impedem else ERRO if codigo in alveolares.NAO_ATENDEM else AVISO, mensagem, None,
                  PRE_MOLDADOS) for codigo, mensagem in linhas]
