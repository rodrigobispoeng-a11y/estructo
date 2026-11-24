"""Critérios como objeto (PLANEJAMENTO 7.2), item C.7. Sem Qt.

Cada critério tem definição fixa no catálogo (padrão, faixa válida, unidade, item da norma,
escopos permitidos e resultados afetados). O projeto guarda só as sobrescritas
(`estructo.modelo.Criterio`: chave, valor, escopo, alvo). O valor efetivo segue a precedência
padrão → escritório → edifício → pavimento → elemento: o escopo mais específico que se aplica vence.

Padrões da NBR 6118. Conferidos em 07/11/2026 no texto da NBR 6118:2023 com a Emenda 1:2026 (DUVIDAS D-04):
os padrões do catálogo são os mesmos da 2014; a origem cita a edição do perfil.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

ESCOPOS = ("padrão", "escritório", "edifício", "pavimento", "elemento")
ESCOPOS_SOBRESCRITA = ESCOPOS[1:]


# P.8a (regra geral do Eng. Rodrigo, 13/11/2026; PLANEJAMENTO 7.2 [v0.17]): todo valor configurável é critério, e o
# critério tem tipo. "número" usa mínimo, máximo e grandeza; "escolha" e "lista" usam `opcoes`; "sim/não" é booleano;
# "texto", "cor" (#RRGGBB) e "fonte" são textos. Os de tipo diferente de número ignoram mínimo, máximo e grandeza.
TIPOS = ("número", "escolha", "sim/não", "lista", "texto", "cor", "fonte")
_COR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


@dataclass(frozen=True)
class DefinicaoCriterio:
    chave: str
    rotulo: str
    grupo: str
    padrao: object           # float no tipo número; str, bool ou tupla nos demais
    minimo: float
    maximo: float
    grandeza: str            # grandeza de estructo.unidades
    item: str                # só o número do item/tabela, nunca o texto da norma
    escopos: tuple[str, ...]
    afeta: tuple[str, ...]   # resultados invalidados quando o critério muda
    elementos: tuple[str, ...] = ()   # categorias da Central (CATEGORIAS) em que o critério aparece
    tipo: str = "número"
    opcoes: tuple = ()                # escolha: textos; lista: valores permitidos (vazia = qualquer número ou texto)

    def __post_init__(self) -> None:
        if self.tipo not in TIPOS:
            raise ValueError(f"tipo de critério desconhecido: {self.tipo}")

    def valido(self, valor) -> bool:
        t = self.tipo
        if t == "número":
            return _numero(valor) and self.minimo <= valor <= self.maximo
        if t == "escolha":
            return isinstance(valor, str) and valor in self.opcoes
        if t == "sim/não":
            return isinstance(valor, bool)
        if t == "lista":
            if not isinstance(valor, (list, tuple)) or not valor or len(set(valor)) != len(valor):
                return False
            if self.opcoes:
                return all(any(_iguais_item(x, o) for o in self.opcoes) for x in valor)
            return all(_numero(x) or (isinstance(x, str) and x.strip()) for x in valor)
        if t == "cor":
            return isinstance(valor, str) and bool(_COR.match(valor))
        return isinstance(valor, str) and bool(valor.strip())     # texto e fonte


def _iguais_item(a, b) -> bool:
    if _numero(a) and _numero(b):
        return math.isclose(a, b, rel_tol=0, abs_tol=1e-9)
    return type(a) is type(b) and a == b


def normalizar(definicao: DefinicaoCriterio, valor):
    """Valor na forma canônica: float no número, tupla na lista; os demais como estão."""
    if definicao.tipo == "número" and _numero(valor):
        return float(valor)
    if definicao.tipo == "lista" and isinstance(valor, (list, tuple)):
        return tuple(float(x) if _numero(x) else x for x in valor)
    return valor


def iguais(definicao: DefinicaoCriterio, a, b) -> bool:
    a, b = normalizar(definicao, a), normalizar(definicao, b)
    if definicao.tipo == "número":
        return _numero(a) and _numero(b) and math.isclose(a, b, rel_tol=0, abs_tol=1e-12)
    if definicao.tipo == "lista":
        return (isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b)
                and all(_iguais_item(x, y) for x, y in zip(a, b)))
    return type(a) is type(b) and a == b


def formatar_valor(definicao: DefinicaoCriterio, valor) -> str:
    """Texto do valor na tela (vírgula decimal; listas separadas por "; ")."""
    if definicao.tipo == "sim/não":
        return "sim" if valor is True else "não" if valor is False else str(valor)
    if definicao.tipo == "lista" and isinstance(valor, (list, tuple)):
        return "; ".join(_fmt_item(x) for x in valor)
    if definicao.tipo == "número" and _numero(valor):
        from estructo.unidades import formatar_numero
        return formatar_numero(valor, 3 if valor < 10 else 0)
    return str(valor)


def _fmt_item(x) -> str:
    if _numero(x):
        from estructo.unidades import formatar_numero
        texto = formatar_numero(float(x), 3)
        return texto.rstrip("0").rstrip(",") if "," in texto else texto
    return str(x)


def ler_valor(definicao: DefinicaoCriterio, texto: str):
    """Valor a partir do texto digitado na tela; ValueError quando não serve para o critério."""
    from estructo.unidades import ler_numero
    texto = str(texto).strip()
    t = definicao.tipo
    if t == "número":
        valor = ler_numero(texto)
    elif t == "sim/não":
        if texto.lower() not in ("sim", "não", "nao"):
            raise ValueError("responda sim ou não")
        valor = texto.lower() == "sim"
    elif t == "lista":
        partes = [x.strip() for x in texto.split(";") if x.strip()]
        numericas = not definicao.opcoes or all(_numero(o) for o in definicao.opcoes)
        valor = tuple(float(ler_numero(x)) if numericas else x for x in partes)
    else:
        valor = texto
    if not definicao.valido(valor):
        raise ValueError(mensagem_invalida(definicao))
    return normalizar(definicao, valor)


def faixa_texto(definicao: DefinicaoCriterio) -> str:
    """O que o critério aceita, para a coluna Faixa da Central."""
    t = definicao.tipo
    if t == "número":
        return f"{formatar_valor(definicao, definicao.minimo)} a {formatar_valor(definicao, definicao.maximo)}"
    if t in ("escolha", "lista") and definicao.opcoes:
        return ", ".join(_fmt_item(o) for o in definicao.opcoes)
    return {"sim/não": "sim ou não", "cor": "#RRGGBB", "fonte": "nome da fonte", "lista": "lista", "texto": "texto"}[t]


def mensagem_invalida(definicao: DefinicaoCriterio) -> str:
    t = definicao.tipo
    if t == "número":
        return f"{definicao.rotulo}: valor fora da faixa {definicao.minimo:g} a {definicao.maximo:g}."
    if t == "lista":
        return (f"{definicao.rotulo}: lista vazia, com repetição ou com valor fora de {faixa_texto(definicao)}.")
    return f"{definicao.rotulo}: valor inválido (aceita {faixa_texto(definicao)})."


_TODOS = ESCOPOS_SOBRESCRITA
_DIM = ("dimensionamento de vigas", "dimensionamento de pilares", "dimensionamento de lajes")
_GLOBAL = ("análise global (esforços)", "estabilidade global (γz)")
_GRELHA = ("análise global (esforços)", "dimensionamento de lajes", "verificação de flechas")
_BLOCOS = ("dimensionamento de blocos",)
_B_ESC = ("escritório", "edifício", "elemento")
# P.6c7c: o empuxo de terra é um caso permanente montado pela Análise (D-193) e entra no dimensionamento do muro
_MUROS = ("análise global (esforços)", "dimensionamento de muros")
_ESCADAS = ("verificação de conforto das escadas",)
_ENCH_ESC = ("escritório", "edifício", "pavimento", "elemento")   # P.14: por laje, se preciso

CATALOGO: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("gama_c", "γc (concreto, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM),
    DefinicaoCriterio("gama_s", "γs (aço, combinações normais)", "Coeficientes de ponderação",
                      1.15, 1.0, 1.5, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM),
    DefinicaoCriterio("gama_f", "γf (ações, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "11.7.1, tabela 11.1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    # S.4a (G06): γ das permanentes favoráveis e ψ da ação variável de edifício (regra de 13/11/2026: tudo nos critérios)
    DefinicaoCriterio("gama_g_favoravel", "γg (permanentes favoráveis)", "Coeficientes de ponderação",
                      1.0, 0.8, 1.4, "adimensional", "11.7.1, tabela 11.1; NBR 8681, tabela 1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("psi0_variavel", "ψ0 (carga variável de edifício)", "Coeficientes de ponderação",
                      0.5, 0.0, 1.0, "adimensional", "11.7.1, tabela 11.2", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("psi1_variavel", "ψ1 (carga variável de edifício)", "Coeficientes de ponderação",
                      0.4, 0.0, 1.0, "adimensional", "11.7.1, tabela 11.2", ("escritório", "edifício"),
                      ("combinações de ações",) + _GRELHA),
    DefinicaoCriterio("psi2_variavel", "ψ2 (carga variável de edifício)", "Coeficientes de ponderação",
                      0.3, 0.0, 1.0, "adimensional", "11.7.1, tabela 11.2", ("escritório", "edifício"),
                      ("combinações de ações",) + _GRELHA),
    # D-471: combinação última excepcional (impacto em pilar, D-465)
    DefinicaoCriterio("gama_g_excepcional", "γg (permanentes, combinação excepcional)", "Coeficientes de ponderação",
                      1.2, 1.0, 1.4, "adimensional", "11.7.1, tabela 11.1; NBR 8681, 5.1.3.3", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("gama_q_excepcional", "γq (variáveis, combinação excepcional)", "Coeficientes de ponderação",
                      1.0, 1.0, 1.4, "adimensional", "11.7.1, tabela 11.1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("psi_excepcional", "ψ das variáveis na combinação excepcional", "Coeficientes de ponderação",
                      "ψ0", 0.0, 0.0, "adimensional", "NBR 8681, 5.1.3.3 (ψ0 conservador; ψ2 se a ação é muito curta)",
                      ("escritório", "edifício"), ("combinações de ações",) + _GLOBAL + _DIM, tipo="escolha",
                      opcoes=("ψ0", "ψ2")),
    DefinicaoCriterio("analise_divisoes_barra", "Estações por barra nos esforços e envoltórias", "Análise global",
                      10.0, 1.0, 100.0, "adimensional", "opção de modelo (S.4a; vigas pediram 10)", ("escritório", "edifício"),
                      _GLOBAL),
    # S.4c: grelha com a rigidez fissurada (Branson); armadura sem detalhamento (hipótese conservadora, D-189)
    DefinicaoCriterio("grelha_nl_taxa_minima", "Grelha não linear: taxa de armadura das vigas sem detalhamento (face tracionada)",
                      "Análise global", 0.0015, 0.0005, 0.05, "adimensional", "17.3.5.2.1 (mínimo absoluto); D-189",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_taxa_minima_lajes", "Grelha não linear: taxa de armadura das lajes sem detalhamento",
                      "Análise global", 0.001, 0.0005, 0.05, "adimensional", "19.3.3.2 (0,67·0,15 %); D-189",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_distancia_armadura", "Grelha não linear: CG da armadura à face, sem detalhamento",
                      "Análise global", 0.04, 0.01, 0.20, "comprimento", "D-189", ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("inercia_pilares", "Redução de rigidez: pilares", "Análise global",
                      0.8, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("inercia_vigas", "Redução de rigidez: vigas", "Análise global",
                      0.4, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("inercia_lajes", "Redução de rigidez: lajes", "Análise global",
                      0.3, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("gama_z_nos_fixos", "Limite de γz para nós fixos", "Análise global",
                      1.1, 1.0, 1.3, "adimensional", "15.5.3", ("escritório", "edifício"),
                      ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    # S.6 (D-191): redução do desaprumo pelas prumadas, θa = θ1·√((1 + 1/n)/2) (11.3.3.4.1). Desligada no padrão
    # (θa = θ1): conservador e o exigido com lajes lisas ou cogumelo predominantes
    DefinicaoCriterio("analise_desaprumo_reducao_prumadas", "Desaprumo: reduzir θ1 pelo número de prumadas (1 sim, 0 não)",
                      "Análise global", 0.0, 0.0, 1.0, "adimensional", "11.3.3.4.1 (D-191)", ("escritório", "edifício"),
                      ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    DefinicaoCriterio("flecha_denominador", "Flecha limite: vão / n (aceitabilidade visual)", "Serviço",
                      250.0, 100.0, 1000.0, "adimensional", "13.3, tabela 13.3", _TODOS,
                      ("verificação de flechas",)),
    # Espaçamento da malha da grelha nas lajes maciças: 35 cm por padrão, como no TQS (Eng. Rodrigo, 08/11/2026,
    # DUVIDAS D-18; GRE_ESPACHORJP/GRE_ESPACVERJP no mapa de calibração). Cada tipo de laje terá o seu padrão;
    # nervuradas e treliçadas entram com o tipo de laje correspondente (funcionalidade "lajes_nervuradas").
    DefinicaoCriterio("grelha_espacamento_macica", "Grelha: espaçamento da malha (laje maciça)", "Modelo de grelha",
                      0.35, 0.10, 1.00, "comprimento", "critério de modelo (GRE_ESPACVERJP)",
                      ("escritório", "edifício", "pavimento"), ("análise global (esforços)", "dimensionamento de lajes", "verificação de flechas")),
    # K.2: critérios do pórtico espacial (Modelo IV), com os padrões do TQS V22 do mapa de calibração
    # (docs/validacao/parametros-calibracao.md, P1 a P6 e T2). Efeito a conferir nos CT-C1, CT-C2, CT-C3 e CT-C5.
    # Os de ligar e desligar valem 1 (sim) ou 0 (não).
    DefinicaoCriterio("portico_flexibilizar_ligacoes", "Pórtico: flexibilizar as ligações viga–pilar (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (P1)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_lepmol", "Pórtico: multiplicador da largura de apoio da mola (LEPMOL)",
                      "Pórtico espacial", 1.5, 0.1, 10.0, "adimensional",
                      "critério de modelo (P2)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_redmol", "Pórtico: divisor da mola da ligação (REDMOL)",
                      "Pórtico espacial", 1.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (P3)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_trecho_rigido", "Pórtico: trecho rígido nas ligações viga–pilar (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (P4)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_trecho_rigido_fracao_h", "Pórtico: trecho rígido até a face menos esta fração da altura da viga",
                      "Pórtico espacial", 0.3, 0.0, 1.0, "adimensional",
                      "critério de modelo (T2; método pela altura da viga, T1)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_fator_modulo", "Pórtico: multiplicador do módulo secante Ecs (Secante+10%)",
                      "Pórtico espacial", 1.1, 0.5, 2.0, "adimensional",
                      "critério de modelo (módulo do pórtico \"Secante+10%\", CT-D1 e Mod-Padrão, D-261)",
                      ("escritório", "edifício"), _GLOBAL),
    # 13/11/2026, regra do Eng. Rodrigo: toda opção de modelo vai aos critérios (antes constantes no código)
    DefinicaoCriterio("portico_mola_base_horizontal",
                      "Pórtico: mola horizontal padrão da base dos pilares, UX e UY, em kN/m (0 = restrito)",
                      "Pórtico espacial", 500000.0, 0.0, 1.0e9, "forca_por_comprimento",
                      "critério de modelo (coeficientes padrão de mola, 50 000 tf/m no modelo de E = Ecs/10, "
                      "em que 1 tf = 10 kN nas rigidezes, não 9,80665; P18, D-18, D-260)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_mola_base_torcao",
                      "Pórtico: mola de torção padrão da base dos pilares, RZ, em kN·m/rad (0 = restrito)",
                      "Pórtico espacial", 500000.0, 0.0, 1.0e9, "momento",
                      "critério de modelo (coeficientes padrão de mola, P18, D-18, D-260)",
                      ("escritório", "edifício"), _GLOBAL),
    # S.7b3 (D-193, ADR-0012, D-195): muro de arrimo integrado ao pórtico em cascas
    DefinicaoCriterio("muros_malha_tamanho", "Muro integrado: lado máximo das cascas do fuste e da base, em m",
                      "Pórtico espacial", 0.5, 0.05, 2.0, "comprimento",
                      "critério de modelo (ADR-0012: malha de 0,5 m em paredes de 20 a 40 cm)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_kv", "Muro integrado: coeficiente de reação vertical do solo sob a base, em kN/m³ "
                      "(0 = 40·3·σadm do muro, Bowles)", "Pórtico espacial", 0.0, 0.0, 1.0e7, "adimensional",
                      "Bowles, Foundation Analysis and Design, 5.ª ed., 1996, seção 9-6 (ks = 40·FS·qa; D-195)",
                      _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_kh_relativo", "Muro integrado: coeficiente de reação horizontal sob a base, em fração "
                      "do vertical", "Pórtico espacial", 1.0, 0.0, 10.0, "adimensional",
                      "critério de modelo (hipótese kh = kv, D-195)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_base_engastada", "Muro integrado: base engastada no topo da sapata em vez de sobre o "
                      "solo (1 sim; 0 sobre o solo, o padrão)", "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "D-193, item 3 (engaste só como opção explícita)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_empuxo_repouso_travado", "Muro integrado: empuxo em repouso (K0 = 1 − sen φ', Jaky) "
                      "com o topo travado pela laje (1 sim, o padrão; 0 ativo)", "Pórtico espacial", 1.0, 0.0, 1.0,
                      "adimensional", "Jaky (1944); item 8.50 do MuroCalc (S.7c)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("portico_p1_comprimento", "Pórtico: comprimento do trecho flexível na ponta da viga (P1), em m",
                      "Pórtico espacial", 0.10, 0.01, 1.0, "comprimento",
                      "critério de modelo (medido no CT-D1, D-188)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_p1_fator_inercia", "Pórtico: fator da inércia do trecho flexível P1",
                      "Pórtico espacial", 0.75, 0.01, 10.0, "adimensional",
                      "critério de modelo (medido no CT-D1, D-188)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_j_pilar_poligonal", "Pórtico: constante de torção dos pilares poligonais (L, U, polígono), em m⁴",
                      "Pórtico espacial", 1.0e-5, 1.0e-12, 1.0, "inercia",
                      "critério de modelo (torção do pilar poligonal desprezada, CT-D1-0, D-180)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_mulaxi", "Pórtico: multiplicador da rigidez axial dos pilares nos casos verticais (MULAXI; 1 desliga)",
                      "Pórtico espacial", 3.0, 1.0, 10.0, "adimensional",
                      "critério de modelo (P5)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_divisor_torcao_vigas", "Pórtico: divisor da inércia à torção das vigas",
                      "Pórtico espacial", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (P6)", ("escritório", "edifício", "pavimento"), _GLOBAL),
    # K.2b: seção T (P11, POR_INERVG = 0, considera) e diafragma pelas vigas (P16, "inércia lateral fixa = 10", lido como
    # multiplicador até o CT-C; DUVIDAS D-18 e D-53)
    DefinicaoCriterio("portico_secao_t", "Pórtico: mesa colaborante das lajes na inércia das vigas (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (P11); largura pelo item 14.6.2.2",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_diafragma_fator_iz",
                      "Pórtico: diafragma rígido, multiplicador da inércia lateral das vigas com laje (1 desliga)",
                      "Pórtico espacial", 10.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (P16)", ("escritório", "edifício"), _GLOBAL),
    # K.2d: diafragma por restrição cinemática (Q3 (a), MODELO-ANALITICO 6.2), alternativa declarada ao P16; D-61
    DefinicaoCriterio("portico_diafragma_mestre_escravo",
                      "Pórtico: diafragma rígido por nó mestre e escravos em UX, UY e RZ (1 sim, 0 não: inércia lateral)",
                      "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (alternativa Q3 (a) da especificação do modelo analítico; a outra opção é o P16)",
                      ("escritório", "edifício"), _GLOBAL),
    # K.3: critérios da grelha do pavimento (Modelo IV), com os padrões do TQS V22 do mapa de calibração
    # (docs/validacao/parametros-calibracao.md, G1, G2 e G7 a G9). Efeito a conferir nos CT-C1 e CT-C3.
    DefinicaoCriterio("grelha_divisor_torcao_lajes", "Grelha: divisor da inércia à torção das barras de laje",
                      "Modelo de grelha", 6.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (G1)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_divisor_torcao_vigas", "Grelha: divisor da inércia à torção das vigas",
                      "Modelo de grelha", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (G2)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_apoio_elastico_independente",
                      "Grelha: cada viga apoia no pilar numa mola própria (1 sim; 0 apoio simples comum)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G7)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_redmol", "Grelha: divisor da mola das vigas no pilar (REDMOL)",
                      "Modelo de grelha", 4.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (G8)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_lepmol", "Grelha: multiplicador da largura do pilar fictício (LEPMOL)",
                      "Modelo de grelha", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (G9)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_g11_fator_espessura",
                      "Grelha: comprimento máximo do pilar fictício do G11, em espessuras da barra de laje",
                      "Modelo de grelha", 1.5, 0.1, 10.0, "adimensional",
                      "critério de modelo (medido no CT-D1 e no Mod-Padrão, D-186)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_g11_divisor_rotacao", "Grelha: divisor da mola de rotação do G11 (apoio da laje no pilar)",
                      "Modelo de grelha", 4.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (apoio elástico independente da laje, G11, D-186; a conferir no CT-C4)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_g11_divisor_z", "Grelha: divisor da mola vertical do G11 (apoio da laje no pilar)",
                      "Modelo de grelha", 4.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (apoio elástico independente da laje, G11, D-186; a conferir no CT-C4)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_lance_fundacao",
                      "Grelha: lance fictício abaixo da planta em que o pilar nasce (molas G7), em m",
                      "Modelo de grelha", 1.0, 0.1, 20.0, "comprimento",
                      "critério de modelo (medido no .GRE do Mod-Padrão, S.3c-3, D-183)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("peso_especifico_concreto_armado", "Peso específico do concreto armado (peso próprio)",
                      "Cargas", 25.0, 20.0, 30.0, "peso_especifico", "NBR 6120:2019, tabela 1 (K.4a)",
                      ("escritório", "edifício"), ("análise global (esforços)", "dimensionamento de lajes",
                                                   "dimensionamento de vigas", "dimensionamento de pilares",
                                                   "dimensionamento de sapatas")),
    DefinicaoCriterio("grelha_plastifica_lajes_vigas", "Grelha: plastificar as barras de laje sobre as vigas (1 = sim)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G12)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # U.10e: opções do dimensionamento de pilares (regra do Eng. Rodrigo, 13/11/2026: toda opção configurável vai
    # para os critérios). Coeficientes do M1d,mín só podem subir (abaixo do valor da 11.3.3.4.3 não é permitido).
    DefinicaoCriterio("pilares_alfa_b_caso_d",
                      "Pilares: αb no caso d) com momentos abaixo do mínimo", "Pilares: 2ª ordem local",
                      "maior_extremo", 0.0, 0.0, "adimensional", "15.8.2 d) (D-227)", _TODOS,
                      ("dimensionamento de pilares",), tipo="escolha",
                      opcoes=("maior_extremo", "qualquer_extremo")),   # maior extremo (como o TQS) ou qualquer um
    DefinicaoCriterio("pilares_m1d_min_altera_mb",
                      "Pilares: M1d,mín altera o M_B no cálculo do αb",
                      "Pilares: 2ª ordem local", False, 0.0, 0.0, "adimensional", "15.8.2 e 11.3.3.4.3 (D-227)",
                      _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    DefinicaoCriterio("pilares_m1d_min_parcela_fixa",
                      "Pilares: M1d,mín = Nd·(a + b·h): parcela fixa a (m)", "Pilares: 2ª ordem local",
                      0.015, 0.015, 0.10, "comprimento", "11.3.3.4.3", _TODOS, ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_m1d_min_parcela_h",
                      "Pilares: M1d,mín = Nd·(a + b·h): coeficiente b da altura", "Pilares: 2ª ordem local",
                      0.03, 0.03, 0.20, "adimensional", "11.3.3.4.3", _TODOS, ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_gama_f_max_m0",
                      "Pilares: γf usado para tirar o N com γf = 1,0 do M0 da cortante quando ele não vem da "
                      "combinação", "Pilares: cortante", 1.5, 1.5, 2.0, "adimensional",
                      "17.4.2.2 e NBR 8681 (D-238)", _TODOS, ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_emenda_traspasse",
                      "Pilares: As,máx de 8 % conferido na emenda por traspasse, com 2·As",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional", "17.3.5.3.2",
                      _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    DefinicaoCriterio("pilares_tolerancia_vertice",
                      "Pilares: barra no vértice até k·√2·(c + φt + φℓ/2) do vértice: fator k",
                      "Pilares: armadura longitudinal", 1.25, 1.0, 3.0, "adimensional", "18.4.2.2 (D-237)",
                      _TODOS, ("dimensionamento de pilares",)),
    # φℓ ≥ 10 mm (18.4.2.1); vale a interseção com as `bitolas_disponiveis` do escritório (P.8a)
    DefinicaoCriterio("pilares_bitolas_longitudinais",
                      "Pilares: bitolas longitudinais para a busca do arranjo (mm)", "Pilares: armadura longitudinal",
                      (10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0), 0.0, 0.0, "adimensional",
                      "18.4.2.1 e NBR 7480 (D-228)", ("escritório", "edifício"), ("dimensionamento de pilares",),
                      tipo="lista", opcoes=(10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0)),
    # U.10b2b: cantos com bitola maior que as intermediárias (0 = todas as barras com a mesma bitola)
    DefinicaoCriterio("pilares_bitolas_mistas_saltos",
                      "Pilares: bitolas mistas no arranjo: cantos até n bitolas da lista acima das intermediárias "
                      "(0 = bitola única)", "Pilares: armadura longitudinal", 0, 0, 3, "adimensional",
                      "18.4.2.2 e critério de detalhamento (U.10b2b, D-228)", _TODOS, ("dimensionamento de pilares",)),
    # U.10b2n (D-228): uniformização da armadura longitudinal entre lances (`pilares.uniformizacao`)
    DefinicaoCriterio("pilares_lance_superior_nao_excede",
                      "Pilares: lance de cima nunca com bitola maior nem mais barras que o lance de baixo",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (Eng. Rodrigo, 15/11/2026; D-228)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # fatia 2 de pilares (19/11/2026, D-419): mesma distribuição das barras nas faces entre lances seguidos
    DefinicaoCriterio("pilares_mesma_distribuicao_lances",
                      "Pilares: lances seguidos com as mesmas barras ficam com a mesma distribuição nas faces",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-419)", _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    DefinicaoCriterio("pilares_selecao_bitolas_lances",
                      "Pilares: seleção das bitolas entre lances",
                      "Pilares: armadura longitudinal", "Por lance", 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-228)", _TODOS, ("dimensionamento de pilares",), tipo="escolha",
                      opcoes=("Por lance", "Intervalos de suavização", "Intervalo único")),
    DefinicaoCriterio("pilares_porcentagem_admissivel_lances",
                      "Pilares: porcentagem admissível de área a mais para uniformizar a bitola entre lances (%)",
                      "Pilares: armadura longitudinal", 10.0, 0.0, 100.0, "adimensional",
                      "critério de detalhamento (D-228)", _TODOS, ("dimensionamento de pilares",)),
    # U.13e3b (D-312): engarrafamento na seção que diminui; 0 = esperas sempre (padrão, CONSERVADOR)
    DefinicaoCriterio("pilares_engarrafamento_inclinacao",
                      "Pilares: engarrafamento na seção que diminui: inclinação máxima da dobra, horizontal/vertical "
                      "(0 = sem engarrafamento, esperas)", "Pilares: armadura longitudinal", 0.0, 0.0, 1.0 / 6.0,
                      "adimensional", "ACI 318-19 10.7.4 por analogia (D-312)", _TODOS,
                      ("dimensionamento de pilares",)),
    # padrão (Eng. Rodrigo, 19/11/2026 17h48-17h49 Cuiabá): arranque separado (barra curta saindo da fundação, traspasse
    # a partir do nível dela) e junto só a partir de um limite configurável: pé-direito do primeiro lance até 2,00 m
    # (P26 do modelo, 1,10 m, junto; fatia 2, 3,00 m, separado) e qualquer bitola (D-421)
    # U.13e3f (D-317): arranque junto com as barras do primeiro lance (escritório, prancha-modelo D-311) ou separado,
    # como o critério "Juntar armadura do arranque e primeiro lance" do TQS-Pilar (bitola mínima e pé-direito máximo)
    DefinicaoCriterio("pilares_juntar_arranque",
                      "Pilares: arranque junto com as barras do primeiro lance",
                      "Pilares: armadura longitudinal", "Pela bitola e pelo pé-direito", 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-311, D-317; padrão separado: Eng. Rodrigo, 19/11/2026)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Sempre junto ao primeiro lance", "Sempre separado", "Pela bitola e pelo pé-direito")),
    DefinicaoCriterio("pilares_juntar_arranque_bitola_min",
                      "Pilares: bitola mínima para juntar o arranque ao primeiro lance (mm)",
                      "Pilares: armadura longitudinal", 5.0, 5.0, 40.0, "adimensional",
                      "critério de detalhamento (D-317, D-421)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_juntar_arranque_pe_direito_max",
                      "Pilares: arranque junto ao primeiro lance até este pé-direito",
                      "Pilares: armadura longitudinal", 2.0, 0.5, 12.0, "comprimento",
                      "critério de detalhamento (D-317, D-421)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    # pedido do Eng. Rodrigo de 15/11/2026 13h10 Cuiabá (D-356): faixa de estribos constante no lance, sem trecho
    # adensado no traspasse; o espaçamento do lance já sai o menor entre o do lance e o da emenda (9.5.2.4)
    # tabela «Transpasse (para fck ≥ 30 MPa)» do escritório (Eng. Rodrigo, 19/11/2026, D-422): 40φ em todo traspasse
    DefinicaoCriterio("pilares_traspasse_escritorio",
                      "Pilares: traspasse pela tabela do escritório (40φ com fck ≥ 30 MPa) em vez do da norma",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério do escritório (D-422); a norma: 9.5.2.2 e 9.5.2.3", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="sim/não"),
    # D-309 (Eng. Rodrigo, 19/11/2026): sem lance acima, a barra morre no nível de cima menos o cobrimento
    DefinicaoCriterio("pilares_fim_no_topo",
                      "Pilares: barras do último lance terminam no nível de cima menos o cobrimento",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério do escritório (D-309); 7.4.7", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="sim/não"),
    # fatia 5 de pilares (20/11/2026), seção que muda entre lances (redução, rotação, deslocamento), três opções do
    # Eng. Rodrigo: (1) todas morrem e as de cima descem como esperas (D-312); (2) as de baixo dentro do estribo de
    # cima seguem e emendam, as outras morrem, engarrafamento até 5 cm (P45, prancha 011; padrão); (3) chumbadores se
    # a redução passa de 5 cm. Com rotação da seção, todas morrem e entram chumbadores em qualquer opção (PE44).
    DefinicaoCriterio("pilares_variacao_secao",
                      "Pilares: seção que muda entre lances (redução, rotação, deslocamento)",
                      "Pilares: armadura longitudinal", "Seguem as que cabem; as demais morrem", 0.0, 0.0,
                      "adimensional", "critério do escritório (P45 da prancha 011, PE44; D-312, D-424)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Todas morrem; as de cima descem como esperas", "Seguem as que cabem; as demais morrem",
                              "Chumbadores")),
    # fatia 6 de pilares (Eng. Rodrigo, 20/11/2026, exemplo «2x8 N3 ø 8 C/20 C=231» e «12x8 N4»): no pilar-parede
    # retangular (14.4.2.4), 2 estribos abertos em U por camada e grampo em toda barra que não é de canto (D-425)
    DefinicaoCriterio("pilares_estribo_parede",
                      "Pilares: estribo do pilar-parede (alongado)",
                      "Pilares: armadura transversal", "Aberto: 2 estribos em U", 0.0, 0.0,
                      "adimensional", "critério do escritório (exemplo de 20/11/2026; D-425)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Aberto: 2 estribos em U", "Fechado")),
    # grampos (Eng. Rodrigo, 20/11/2026, D-425): o que envolve o estribo segue a 18.2.4 (contenção até 20φt de uma
    # barra travada); o que não envolve vai em toda barra que não é de canto
    DefinicaoCriterio("pilares_grampos",
                      "Pilares: grampos das barras longitudinais",
                      "Pilares: armadura transversal", "Envolvendo o estribo: pela 18.2.4 (20φt)", 0.0, 0.0,
                      "adimensional", "NBR 6118, 18.2.4; critério do escritório (D-425)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Envolvendo o estribo: pela 18.2.4 (20φt)", "Sem envolver o estribo: em toda barra")),
    # fatia 7 de pilares (Eng. Rodrigo, 20/11/2026, D-426): tirante. Sem a combinação frequente, Nk = Nd / γf na
    # fissuração (17.3.3.3); traspasse de tração «majorado» pelo α0t (9.5.2.2, Tabela 9.4: 2,0 com mais de 50 %)
    DefinicaoCriterio("pilares_tirante_gama_f",
                      "Pilares: tirante sem combinação frequente: Nk = Nd / γf (fissuração)",
                      "Pilares: armadura longitudinal", 1.4, 1.0, 2.0, "adimensional",
                      "17.3.3.3; critério do escritório (D-426)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_tirante_alfa_0t",
                      "Pilares: tirante: coeficiente α0t do traspasse (majoração)",
                      "Pilares: armadura longitudinal", 2.0, 2.0, 4.0, "adimensional",
                      "9.5.2.2, Tabela 9.4; critério do escritório (D-426)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_estribos_traspasse",
                      "Pilares: estribos na região do traspasse",
                      "Pilares: armadura transversal", "Faixa constante no lance", 0.0, 0.0, "adimensional",
                      "9.5.2.4 e critério de detalhamento (D-356)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Faixa constante no lance", "Mais estribos no traspasse")),
    # modelo de detalhamento de pilares do escritório (DXF «DET-PILARES», pedidos do Eng. Rodrigo de 15/11/2026 14h41
    # a 14h56 Cuiabá): lance isolado ou prumada inteira; estribo rebatido embaixo ou ao lado da seção; escalas da seção
    # (1:25) e da vertical, entre níveis (1:35)
    # pedido do Eng. Rodrigo (19/11/2026, fatia de pilares): igualar no mesmo detalhe («P1=P2») os pilares com a mesma
    # seção, o mesmo pé-direito e a mesma armadura é uma opção, desligada por padrão (um detalhe por pilar)
    DefinicaoCriterio("pilares_igualar_iguais",
                      "Pilares: igualar no mesmo detalhe os pilares de mesma seção, pé-direito e armadura",
                      "Pilares: detalhamento", False, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (Eng. Rodrigo, 19/11/2026)", _TODOS, ("detalhamento de armaduras",),
                      tipo="sim/não"),
    DefinicaoCriterio("pilares_modelo_detalhamento",
                      "Pilares: modelo do detalhamento", "Pilares: detalhamento", "Prumada inteira", 0.0, 0.0,
                      "adimensional", "modelo do escritório (DET-PILARES, 15/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("Prumada inteira", "Lance isolado")),
    # pedido do Eng. Rodrigo (18/11/2026): as linhas dos estribos também dentro da viga (gabarito), em cinza claro; cor
    # e estilo de linha nos critérios de pranchas (saída da folha)
    DefinicaoCriterio("vigas_estribos_no_gabarito",
                      "Vigas: mostrar as linhas dos estribos dentro da viga (gabarito)", "Vigas: detalhamento", False,
                      0.0, 0.0, "adimensional", "critério de desenho (Eng. Rodrigo, 18/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="sim/não"),
    # W.6 (Eng. Rodrigo, 23/11/2026): a tabela de protensão da prancha (D-533)
    DefinicaoCriterio("protensao_ponta_protensao", "Protensão: ponta para protensão em cada ponta ativa",
                      "Vigas: protensão", 0.90, 0.0, 3.0, "comprimento",
                      "critério do escritório (Eng. Rodrigo, 23/11/2026; D-533)", ("escritório", "edifício"),
                      ("detalhamento de armaduras",)),
    DefinicaoCriterio("protensao_massa_cordoalha", "Protensão: massa linear da monocordoalha Ø12,7 (kgf/m)",
                      "Vigas: protensão", 0.890, 0.5, 2.0, "adimensional",
                      "critério do escritório (Eng. Rodrigo, 23/11/2026; D-533): engraxada e plastificada",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    # W (Eng. Rodrigo, 23/11/2026): parâmetros do cálculo da viga protendida (os campos do VigaCalc) na Central;
    # padrões = os do app (`protensao.processamento.parametros_da_viga`)
    *(DefinicaoCriterio(f"protensao_{k}", f"Protensão: {rot}", "Vigas: protensão", pad, lo, hi, g, item, _TODOS,
                        ("dimensionamento de vigas", "detalhamento de armaduras"))
      for k, rot, pad, lo, hi, g, item in (
          ("beta", "fração da carga permanente balanceada (β)", 0.80, 0.3, 1.2, "adimensional",
           "carga balanceada (Lin & Burns); padrão do VigaCalc"),
          ("a_inf", "distância mínima do cabo médio ao fundo (cm)", 4.0, 2.0, 20.0, "adimensional",
           "7.4.7.6; padrão do VigaCalc"),
          ("a_sup", "distância mínima do cabo médio ao topo (cm)", 4.0, 2.0, 20.0, "adimensional",
           "7.4.7.6; padrão do VigaCalc"),
          ("inflexao", "contracurva sobre os apoios internos (fração do vão)", 0.10, 0.0, 0.3, "adimensional",
           "traçado parabólico (Naaman); padrão do VigaCalc"),
          ("fckj", "fckj no ato da protensão (MPa)", 25.0, 15.0, 90.0, "adimensional", "17.2.4.3.2"),
          ("t0", "idade do concreto na protensão (dias)", 7.0, 1.0, 60.0, "adimensional", "8.2.11, 9.6.3.4"),
          ("umidade", "umidade relativa do ambiente (%)", 75.0, 40.0, 90.0, "adimensional", "8.2.11, tabela 8.2"),
          ("encunhamento", "acomodação das cunhas (mm)", 6.0, 0.0, 15.0, "adimensional", "9.6.3.3.2.3"),
          ("mu", "coeficiente de atrito μ (cordoalha engraxada)", 0.05, 0.0, 0.5, "adimensional",
           "9.6.3.3.2.2"),
          ("frac_g_ato", "fração da carga permanente no ato", 0.70, 0.0, 1.0, "adimensional",
           "17.2.4.3.2 (hipótese do VigaCalc; mínimo = peso próprio)"),
          ("comp_servico", "limite de compressão em serviço (fração de fck)", 0.60, 0.3, 0.7, "adimensional",
           "17.2.4.3 (hipótese do VigaCalc)"),
          ("reto_face", "trecho reto do cabo junto às ancoragens, da face", 0.50, 0.0, 2.0, "comprimento",
           "D69 do VigaCalc"),
          ("frac_fptk", "tensão na saída do macaco σpi (fração de fptk; limitada ao máximo da norma)", 0.70, 0.5,
           0.8, "adimensional", "9.6.1.2.1 (escritório: 0,70·fptk, alongamento de 6,5 a 6,7 mm/m; 23/11/2026)"),
      )),
    DefinicaoCriterio("protensao_ativa", "Protensão: ponta de protensão (ativa)", "Vigas: protensão", "Inicial",
                      0.0, 0.0, "adimensional", "padrão do VigaCalc", _TODOS,
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Inicial", "Final", "Ambas")),
    DefinicaoCriterio("protensao_nivel", "Protensão: nível de protensão", "Vigas: protensão", "Pela CAA",
                      0.0, 0.0, "adimensional", "tabela 13.4", _TODOS, ("dimensionamento de vigas",), tipo="escolha",
                      opcoes=("Pela CAA", "1", "2", "3")),
    # D-522 (Eng. Rodrigo, 23/11/2026): abertura para a agulha do vibrador no arranjo da seção, só na face de cima
    DefinicaoCriterio("vigas_diametro_vibrador",
                      "Vigas: diâmetro da agulha do vibrador (abertura livre entre as barras da face de cima)",
                      "Vigas: detalhamento", 45.0, 0.0, 100.0, "comprimento_armadura",
                      "18.3.2.2 (vibração); valor do escritório (Eng. Rodrigo, 23/11/2026, D-540); 0 = sem abertura",
                      _TODOS, ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_vibrador_todas_as_faces",
                      "Vigas: abertura do vibrador também na face de baixo", "Vigas: detalhamento", False,
                      0.0, 0.0, "adimensional", "D-540 (padrão: só a face de cima, por onde a agulha entra)", _TODOS,
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    DefinicaoCriterio("pilares_posicao_estribo",
                      "Pilares: estribo rebatido em relação à seção", "Pilares: detalhamento", "Abaixo da seção",
                      0.0, 0.0, "adimensional", "modelo do escritório (DET-PILARES, 15/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("Abaixo da seção", "Ao lado da seção")),
    DefinicaoCriterio("pilares_escala_secao",
                      "Pilares: escala da seção transversal (1:N)", "Pilares: detalhamento", "1:25", 0.0, 0.0,
                      "adimensional", "modelo do escritório (DET-PILARES, 15/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("1:20", "1:25", "1:35", "1:50")),
    DefinicaoCriterio("pilares_escala_elevacao",
                      "Pilares: escala da vertical, entre níveis (1:N)", "Pilares: detalhamento", "1:35", 0.0, 0.0,
                      "adimensional", "modelo do escritório (DET-PILARES, 15/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("1:25", "1:35", "1:50", "1:75")),
    # U.10c2: estribo do lance (φt ≥ 5 mm e ≤ bw/10 conferidos no motor; s arredondado para baixo no passo)
    # fatia 1 de lajes (21/11/2026): laje maciça em uma direção; hipóteses na D-440
    DefinicaoCriterio("lajes_lambda_uma_direcao",
                      "Lajes: λ = ly/lx acima do qual a laje é armada em uma direção", "Lajes: dimensionamento", 2.0,
                      1.0, 10.0, "adimensional", "Carvalho e Figueiredo Filho (2014), item 3.4 (D-440)", _TODOS,
                      ("dimensionamento de lajes",)),
    DefinicaoCriterio("lajes_bitolas",
                      "Lajes: bitolas para a escolha das barras (mm)", "Lajes: dimensionamento",
                      (5.0, 6.3, 8.0, 10.0, 12.5), 0.0, 0.0, "adimensional", "20.1 (φ ≤ h/8) e NBR 7480 (D-440)",
                      ("escritório", "edifício"), ("dimensionamento de lajes",), tipo="lista",
                      opcoes=(5.0, 6.3, 8.0, 10.0, 12.5, 16.0)),
    DefinicaoCriterio("lajes_espacamento_minimo",
                      "Lajes: espaçamento mínimo das barras", "Lajes: dimensionamento", 0.10, 0.05, 0.20,
                      "comprimento", "critério de projeto (D-440)", _TODOS, ("dimensionamento de lajes",)),
    DefinicaoCriterio("lajes_negativo_de_borda",
                      "Lajes: armadura negativa nas bordas sem continuidade", "Lajes: dimensionamento", True,
                      0.0, 0.0, "adimensional", "19.3.3.2 e Tabela 19.1", _TODOS, ("dimensionamento de lajes",),
                      tipo="sim/não"),
    DefinicaoCriterio("lajes_positivo_dobra_extremo",
                      "Lajes: dobrar as pontas dos positivos nos apoios extremos (h − 2c)", "Lajes: detalhamento",
                      True, 0.0, 0.0, "adimensional", "exemplo L_3_14 do TQS (D-440)", _TODOS,
                      ("detalhamento de armaduras",), tipo="sim/não"),
    DefinicaoCriterio("lajes_negativo_submultiplo_usina",
                      "Lajes: comprimento do negativo submúltiplo da barra de usina de 12 m (1200/n cm)",
                      "Lajes: detalhamento", True, 0.0, 0.0, "adimensional",
                      "critério do escritório (Eng. Rodrigo, 21/11/2026; D-441)", _TODOS,
                      ("detalhamento de armaduras",), tipo="sim/não"),
    DefinicaoCriterio("lajes_negativo_comprimento_minimo",
                      "Lajes: menor comprimento do negativo submúltiplo da barra de usina", "Lajes: detalhamento",
                      1.00, 0.50, 3.00, "comprimento", "critério do escritório (Eng. Rodrigo, 21/11/2026; D-441)",
                      _TODOS, ("detalhamento de armaduras",)),
    # fatia 5 de lajes (22/11/2026): laje treliçada; hipóteses nas D-445 a D-448
    DefinicaoCriterio("lajes_trelicas",
                      "Lajes treliçadas: catálogo de treliças (designação TR hh s d i)", "Lajes: dimensionamento",
                      ("TR08644", "TR08645", "TR12645", "TR12646", "TR16745", "TR16746", "TR20745", "TR20756",
                       "TR25856", "TR25858", "TR30856", "TR30858"), 0.0, 0.0, "adimensional",
                      "NBR 14862, designação das treliças (D-445)", ("escritório", "edifício"),
                      ("dimensionamento de lajes",), tipo="lista",
                      opcoes=("TR08644", "TR08645", "TR12645", "TR12646", "TR16745", "TR16746", "TR20745",
                              "TR20756", "TR25856", "TR25858", "TR30856", "TR30858")),
    DefinicaoCriterio("lajes_trelicada_bitolas_adicional",
                      "Lajes treliçadas: bitolas da armadura adicional da vigota (mm)", "Lajes: dimensionamento",
                      (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0), 0.0, 0.0, "adimensional",
                      "NBR 7480; exemplo L_3_10 do TQS (D-446)", ("escritório", "edifício"),
                      ("dimensionamento de lajes",), tipo="lista", opcoes=(5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0)),
    DefinicaoCriterio("lajes_trelicada_tela",
                      "Lajes treliçadas: tela soldada na capa", "Lajes: detalhamento", "Q61", 0.0, 0.0,
                      "adimensional", "prancha 016 do escritório: Q61 em todas as lajes nervuradas (D-448)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",), tipo="escolha",
                      opcoes=("Q61", "Q75", "Q92", "Q113", "Q138", "Nenhuma")),
    # fatia 6 de lajes (22/11/2026): laje nervurada bidirecional com cubetas; hipóteses na D-500
    DefinicaoCriterio("lajes_nervurada_bitolas",
                      "Lajes nervuradas: bitolas das barras das nervuras (mm)", "Lajes: dimensionamento",
                      (6.3, 8.0, 10.0, 12.5, 16.0, 20.0), 0.0, 0.0, "adimensional",
                      "NBR 7480; TQS docs id 3769 (tabela de configurações por nervura) (D-500)",
                      ("escritório", "edifício"), ("dimensionamento de lajes",), tipo="lista",
                      opcoes=(5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0)),
    DefinicaoCriterio("lajes_nervurada_barras_por_nervura",
                      "Lajes nervuradas: número máximo de barras positivas por nervura", "Lajes: dimensionamento",
                      2.0, 1.0, 4.0, "adimensional",
                      "TQS docs id 3898 e 54330581 («2 x 25 ... C/NERV») (D-500)", ("escritório", "edifício"),
                      ("dimensionamento de lajes",)),
    # Eng. Rodrigo, 22/11/2026 19h01 Cuiabá: cubeta com mais de 60 cm pede armadura de mesa, que pode ser tela soldada
    DefinicaoCriterio("lajes_nervurada_mesa_intereixo",
                      "Lajes nervuradas: cubeta (intereixo) acima do qual a capa leva armadura de mesa",
                      "Lajes: detalhamento", 0.60, 0.30, 1.50, "comprimento",
                      "critério do escritório (Eng. Rodrigo, 22/11/2026; D-500 item 11); NBR 6118 13.2.4.2",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    DefinicaoCriterio("lajes_nervurada_tela",
                      "Lajes nervuradas: tela soldada da armadura de mesa", "Lajes: detalhamento", "Automática",
                      0.0, 0.0, "adimensional",
                      "critério do escritório (Eng. Rodrigo, 22/11/2026 19h14: mesa à flexão, sugerida a menor tela "
                      "quadrada que atende; D-500 item 11)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",), tipo="escolha",
                      opcoes=("Automática", "Q61", "Q75", "Q92", "Q113", "Q138", "Q159", "Q196", "Q246", "Q283",
                              "Nenhuma")),
    # S.5 (Eng. Rodrigo, 22/11/2026 13h13 Cuiabá): reforço das aberturas da treliçada, no negativo
    DefinicaoCriterio("lajes_trelicada_reforco_bitola_minima",
                      "Lajes treliçadas: bitola mínima do reforço das aberturas (mm)", "Lajes: detalhamento",
                      12.5, 5.0, 16.0, "adimensional", "critério do escritório (Eng. Rodrigo, 22/11/2026; D-447)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    DefinicaoCriterio("lajes_trelicada_reforco_alem_da_face",
                      "Lajes treliçadas: comprimento mínimo do reforço além da face da abertura",
                      "Lajes: detalhamento", 0.50, 0.0, 2.00, "comprimento",
                      "critério do escritório (Eng. Rodrigo, 22/11/2026; D-447); vale o maior entre ele e ℓb",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    DefinicaoCriterio("lajes_negativo_dobra_viga",
                      "Lajes: menor dobra do negativo que entra na viga", "Lajes: detalhamento",
                      0.15, 0.0, 1.00, "comprimento", "critério do escritório (Eng. Rodrigo, 22/11/2026)",
                      _TODOS, ("detalhamento de armaduras",)),
    DefinicaoCriterio("lajes_negativo_continuidade_fracao",
                      "Lajes: negativo de continuidade além da face da viga, em fração do maior dos menores vãos",
                      "Lajes: detalhamento", 0.25, 0.10, 0.50, "adimensional",
                      "Carvalho e Figueiredo Filho (2014), item 3.11; hipótese da D-443", _TODOS,
                      ("detalhamento de armaduras",)),
    DefinicaoCriterio("lajes_faixas_pm1",
                      "Lajes: agrupamento das faixas positivas, %M1 (fração do momento máximo)",
                      "Lajes: dimensionamento", 0.90, 0.50, 1.00, "adimensional",
                      "TQS (docs.tqs.com.br id 3598), leitura da D-444", _TODOS, ("dimensionamento de lajes",)),
    DefinicaoCriterio("lajes_faixas_pm2",
                      "Lajes: agrupamento das faixas positivas, %M2 (tolerância acima de M̄)",
                      "Lajes: dimensionamento", 0.05, 0.0, 0.30, "adimensional",
                      "TQS (docs.tqs.com.br id 3598), leitura da D-444", _TODOS, ("dimensionamento de lajes",)),
    DefinicaoCriterio("lajes_faixas_demais",
                      "Lajes: Md das demais faixas positivas (fora da zona do máximo)", "Lajes: dimensionamento",
                      "M̄ (como o TQS)", 0.0, 0.0, "adimensional",
                      "TQS (docs.tqs.com.br id 3598); Eng. Rodrigo 22/11/2026: maior das demais não como regra geral "
                      "(D-444)", _TODOS, ("dimensionamento de lajes",), tipo="escolha",
                      opcoes=("M̄ (como o TQS)", "maior das demais")),
    DefinicaoCriterio("lajes_faixas_economia_minima",
                      "Lajes: economia mínima de aço para separar as demais faixas positivas (fração do aço da direção)",
                      "Lajes: dimensionamento", 0.10, 0.0, 1.0, "adimensional",
                      "Eng. Rodrigo 22/11/2026: faixas homogeneizadas sempre que possível (D-444)", _TODOS,
                      ("dimensionamento de lajes",)),
    DefinicaoCriterio("lajes_faixas_largura_minima",
                      "Lajes: largura mínima de uma faixa positiva separada", "Lajes: dimensionamento", 1.00, 0.0,
                      10.0, "comprimento", "Eng. Rodrigo 22/11/2026: faixas homogeneizadas sempre que possível (D-444)",
                      _TODOS, ("dimensionamento de lajes",)),
    DefinicaoCriterio("lajes_titulos_forma",
                      "Lajes: títulos de vigas e pilares nas plantas de armação", "Lajes: detalhamento", True, 0.0, 0.0,
                      "adimensional", "pedido do Eng. Rodrigo (21/11/2026)", _TODOS, ("detalhamento de armaduras",),
                      tipo="sim/não"),
    DefinicaoCriterio("lajes_escala_planta",
                      "Lajes: escala das plantas de armação (1:N)", "Lajes: detalhamento", "1:50", 0.0, 0.0,
                      "adimensional", "exemplo L_3_14 do TQS (D-440)", _TODOS, ("detalhamento de armaduras",),
                      tipo="escolha", opcoes=("1:25", "1:50", "1:75", "1:100")),
    # punção (P.6d, frente de punção, 22/11/2026): motor do CalcPunc; hipóteses na D-490
    DefinicaoCriterio("puncao_armadura",
                      "Punção: armadura de punção", "Lajes: punção", "Estribos fechados", 0.0, 0.0, "adimensional",
                      "19.5.3.3 e 20.4; padrão do CalcPunc: fechados com porta-estribos (D-490)", _TODOS,
                      ("dimensionamento de lajes", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Estribos fechados", "Pente", "Conectores tipo stud")),
    DefinicaoCriterio("puncao_bitola",
                      "Punção: bitola da armadura de punção (mm)", "Lajes: punção", 8.0, 5.0, 16.0, "adimensional",
                      "padrão do CalcPunc (D-490)", _TODOS, ("dimensionamento de lajes", "detalhamento de armaduras"),
                      ),
    DefinicaoCriterio("puncao_bitola_flexao",
                      "Punção: bitola da armadura negativa sobre o pilar, para a altura útil (mm)", "Lajes: punção",
                      10.0, 5.0, 25.0, "adimensional", "19.5.2.1; hipótese da D-490 (laje lisa ainda sem negativo "
                      "dimensionado)", _TODOS, ("dimensionamento de lajes",)),
    DefinicaoCriterio("puncao_rho_flexao",
                      "Punção: taxa ρ da armadura de flexão tracionada (%; 0 = a mínima da Tabela 17.3)",
                      "Lajes: punção", 0.0, 0.0, 2.0, "adimensional", "19.5.3.2; hipótese conservadora da D-490",
                      _TODOS, ("dimensionamento de lajes",)),
    DefinicaoCriterio("puncao_escala",
                      "Punção: escala do detalhe em planta (1:N)", "Lajes: punção", "1:15", 0.0, 0.0, "adimensional",
                      "Eng. Rodrigo, 22/11/2026: 1:15 (o CalcPunc usa 1:25; em 1:15 textos e cotas não cobrem as "
                      "faixas), uma escala só por edifício para a prancha não misturar escalas",
                      ("escritório", "edifício"), ("detalhamento de armaduras",), tipo="escolha",
                      opcoes=("1:10", "1:15", "1:20", "1:25", "1:50")),
    DefinicaoCriterio("pilares_bitolas_estribos",
                      "Pilares: bitolas de estribo para a escolha do estribo do lance (mm)",
                      "Pilares: armadura transversal", (5.0, 6.3, 8.0, 10.0), 0.0, 0.0, "adimensional",
                      "18.4.3 e NBR 7480 (U.10c2)", ("escritório", "edifício"), ("dimensionamento de pilares",),
                      tipo="lista", opcoes=(5.0, 6.3, 8.0, 10.0, 12.5)),
    DefinicaoCriterio("pilares_passo_espacamento_estribos",
                      "Pilares: passo de arredondamento do espaçamento dos estribos (para baixo)",
                      "Pilares: armadura transversal", 0.01, 0.005, 0.05, "comprimento",
                      "critério de detalhamento (U.10c2)", _TODOS, ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_mapa_cores_superficie",
                      "Visualizador do pilar: mapa de cores da superfície de interação 3D (por N)", "Aparência",
                      "Turbo", 0.0, 0.0, "adimensional", "critério de aparência (pedido do Eng. Rodrigo, 13/11/2026)",
                      ("escritório", "edifício"), (), tipo="escolha",
                      opcoes=("Estructo", "Viridis", "Turbo", "Inferno", "Cividis", "Magma")),
    DefinicaoCriterio("pilares_opacidade_superficie",
                      "Visualizador do pilar: opacidade da superfície de interação 3D na envoltória (1 = opaca)",
                      "Aparência", 0.6, 0.1, 1.0, "adimensional",
                      "critério de aparência (pedido do Eng. Rodrigo, 14/11/2026)", ("escritório", "edifício"), ()),
    DefinicaoCriterio("pilares_mapa_cores_tensoes",
                      "Visualizador do pilar: mapa de cores das tensões", "Aparência", "Estructo", 0.0, 0.0,
                      "adimensional", "critério de aparência (pedido do Eng. Rodrigo, 12/11/2026)",
                      ("escritório", "edifício"), (), tipo="escolha",
                      opcoes=("Estructo", "Viridis", "Turbo", "Inferno", "Cividis", "Magma")),
    DefinicaoCriterio("formas_viga_viga_distancia_maxima", "Viga × viga: distância máxima da ponta ao cruzamento",
                      "Formas", 0.50, 0.0, 5.0, "comprimento",
                      "critério de desenho de fôrmas (comando Viga x viga: 50 cm)",
                      ("escritório", "edifício"), ()),
    # thread «Interface e funções» (15/11/2026): Vigas › Retificar pelos eixos (hipótese D-392, item 1)
    DefinicaoCriterio("modelagem_retificar_tolerancia", "Retificar pelos eixos: distância máxima do vértice ao eixo",
                      "Modelagem", 0.10, 0.0, 1.0, "comprimento", "critério de modelagem (hipótese D-392)",
                      ("escritório", "edifício"), ()),
    # Lajes › Radier: espessura inicial da laje do radier (hipótese D-392, item 8; o usuário ajusta no painel)
    DefinicaoCriterio("modelagem_radier_espessura", "Radier: espessura inicial da laje", "Modelagem", 0.40, 0.10,
                      3.0, "comprimento", "critério de modelagem (hipótese D-392)", ("escritório", "edifício"), ()),
    DefinicaoCriterio("grelha_divisor_plastificacao", "Grelha: divisor da inércia à flexão do trecho plastificado",
                      "Modelo de grelha", 40.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (divisor 40, G12)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d2 (D-94): laje sobre pilar sem viga (G11, G13 e G14 do mapa de calibração, padrões do TQS V22)
    DefinicaoCriterio("grelha_apoio_laje_pilar_independente",
                      "Grelha: cada barra de laje que chega ao pilar apoia numa mola própria (1 sim; 0 nó comum no "
                      "centroide do pilar)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G11)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_plastifica_lajes_pilar",
                      "Grelha: plastificar as barras de laje dentro do pilar sem barras rígidas (1 = sim)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (pilar no meio da laje, G13)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_barras_rigidas_pilar", "Grelha: barras rígidas da laje dentro do pilar (1 = cria)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G14)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # Blocos sobre estacas (regra geral do Eng. Rodrigo, 13/11/2026: toda opção configurável vai para os critérios)
    DefinicaoCriterio("blocos_espacamento_min_d", "Blocos: espaçamento mínimo entre eixos de estacas (× D), para aviso",
                      "Blocos sobre estacas", 3.0, 2.0, 6.0, "adimensional",
                      "NBR 6122:2022 (estacas); FundaCalc/Nokkentved; decisão D-242", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_folga_borda", "Blocos: folga do eixo da estaca à borda além de D/2",
                      "Blocos sobre estacas", 0.15, 0.0, 1.0, "comprimento",
                      "FundaCalc/Nokkentved (distância à borda); D-242", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_eficiencia_grupo", "Blocos: verificar o grupo pela eficiência de Converse-Labarre",
                      "Blocos sobre estacas", True, 0.0, 0.0, "adimensional",
                      "Converse-Labarre (FundaCalc); decisão D-242", _B_ESC, _BLOCOS, tipo="sim/não"),
    DefinicaoCriterio("blocos_metodo_reacoes", "Blocos: método das reações nas estacas", "Blocos sobre estacas",
                      "Rígido 6 GL (R2)", 0.0, 0.0, "adimensional", "ADR-0010 (R1 Nokkentved, R2 Schiel, R3 grelha, R4 placa)", _B_ESC,
                      _BLOCOS, tipo="escolha", opcoes=("Rígido 6 GL (R2)", "Nokkentved (R1)", "Grelha sobre molas (R3)",
                                                    "Placa sobre molas (R4)")),
    DefinicaoCriterio("blocos_estacas_sem_tracao", "Blocos: estacas que não resistem à tração (R2, conjunto ativo)",
                      "Blocos sobre estacas", False, 0.0, 0.0, "adimensional", "Q.3b2a; D-243", _B_ESC, _BLOCOS,
                      tipo="sim/não"),
    DefinicaoCriterio("blocos_solucao_trelica", "Blocos: solução da treliça de bielas e tirantes",
                      "Blocos sobre estacas", "elástica", 0.0, 0.0, "adimensional",
                      "ADR-0010 (B3: elástica ou mínimo volume de aço)", _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("elástica", "mínimo aço")),
    DefinicaoCriterio("blocos_tirantes", "Blocos: tirantes inferiores entre as estacas", "Blocos sobre estacas",
                      "contorno", 0.0, 0.0, "adimensional", "ADR-0010 (B3: contorno, Delaunay ou todas)", _B_ESC,
                      _BLOCOS, tipo="escolha", opcoes=("contorno", "delaunay", "todas")),
    DefinicaoCriterio("blocos_momento_nao_absorvido", "Blocos: momento que as estacas não absorvem",
                      "Blocos sobre estacas", "travamento", 0.0, 0.0, "adimensional",
                      "D-210 e D-246 (1 e 2 estacas ou estacas alinhadas: o momento vai às vigas de travamento, cada "
                      "pilar com a sua contribuição ao momento; ou recusar o bloco)", _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("travamento", "recusar")),
    DefinicaoCriterio("blocos_folgas_3d", "Blocos: folgas do detalhe para as barras não se cruzarem (pele por fora "
                      "das malhas, camada de dentro após a dobra, superior por dentro da inferior)",
                      "Blocos sobre estacas", True, 0.0, 0.0, "adimensional",
                      "D-384 (Eng. Rodrigo, 23/11/2026: ligada como padrão); NBR 6118:2023 Tabela 9.1 e 18.3.2.2",
                      _B_ESC, _BLOCOS, tipo="sim/não"),
    DefinicaoCriterio("blocos_fator_horizontal", "Blocos: fator da carga admissível nas combinações com ação "
                      "horizontal", "Blocos sobre estacas", 1.0, 1.0, 1.3, "adimensional",
                      "hipótese conservadora até a D-201", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_beta_bielas", "Blocos: cota do nó superior da treliça (β·d acima do tirante)",
                      "Blocos sobre estacas", 0.85, 0.5, 1.0, "adimensional",
                      "Blévot (β = 1) e Montoya (β = 0,85); D-202", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_tg_min", "Blocos: tg θ mínima das bielas", "Blocos sobre estacas", 0.57, 0.57, 1.0,
                      "adimensional", "NBR 6118:2023, 22.3.1", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_tg_altura", "Blocos: tg θ alvo das bielas na altura automática", "Blocos sobre estacas",
                      0.57, 0.57, 2.0, "adimensional",
                      "D-247 (provisório até a rodada de testes): 0,57 é o limite da 22.3.1; 0,675 (34°, usual) "
                      "ou 1,0 (45°, Blévot) a critério do escritório", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_fracao_distribuicao", "Blocos: armadura de distribuição (fração da principal)",
                      "Blocos sobre estacas", 0.20, 0.20, 1.0, "adimensional",
                      "NBR 6118:2023, 22.7.4.1.2 (mínimo)", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_consumo_cimento", "Blocos: consumo de cimento para a armadura de pele (kg/m³)",
                      "Blocos sobre estacas", 400.0, 200.0, 600.0, "adimensional",
                      "Araújo (2012), seção 7; hipótese D-241", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_wk_pele", "Blocos: abertura de fissura da armadura de pele (mm)",
                      "Blocos sobre estacas", 0.2, 0.1, 0.4, "adimensional",
                      "Araújo (2012), seção 7; 13.4.2; hipótese D-241", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_phi_pele", "Blocos: bitola da armadura de pele (mm)", "Blocos sobre estacas",
                      10.0, 5.0, 20.0, "adimensional", "preferência do engenheiro", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_phi_tirante", "Blocos: bitola do tirante para a ancoragem (mm)", "Blocos sobre estacas",
                      20.0, 8.0, 40.0, "adimensional", "preferência do engenheiro (9.4.2.5)", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_phi_d_linha", "Blocos: bitola para a cota do tirante d' (mm)", "Blocos sobre estacas",
                      25.0, 8.0, 40.0, "adimensional", "D-202 (barras sobre as cabeças das estacas)", _B_ESC, _BLOCOS),
    # Q.9f1 (D-253, hipótese até a resposta): acima deste número de estacas o detalhe segue o arranjo de bloco maior
    # das pranchas 006/007 do escritório (planta com as barras inferiores desenhadas)
    DefinicaoCriterio("blocos_estacas_bloco_maior", "Blocos: desenho de bloco maior acima de quantas estacas",
                      "Blocos sobre estacas", 4.0, 1.0, 100.0, "adimensional", "D-253 (pranchas 006/007)", _B_ESC,
                      _BLOCOS),
    # Q.9g2 (D-254, D-255 hipótese até a resposta): o detalhe da estaca é o do FundaCalc, que pede o tipo e o
    # comprimento; a estaca do modelo ainda não os tem (o comprimento é opcional, só para a rigidez axial)
    DefinicaoCriterio("estacas_tipo", "Estacas: tipo das estacas moldadas no local (detalhe do FundaCalc)",
                      "Blocos sobre estacas", "Hélice contínua", 0.0, 0.0, "adimensional",
                      "D-255 (hipótese; NBR 6122:2022, tabela 4)", _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("Hélice contínua", "Escavada sem fluido estabilizante",
                              "Escavada com fluido estabilizante", "Estaca raiz", "Estaca Strauss",
                              "Estaca Franki (fuste apiloado)")),
    DefinicaoCriterio("estacas_comprimento", "Estacas: comprimento quando a estaca não o tem", "Blocos sobre estacas",
                      12.0, 1.0, 60.0, "comprimento", "D-255 (hipótese, só para o detalhe)", _B_ESC, _BLOCOS),
    # Muros de arrimo (P.6c7c; decisão do Eng. Rodrigo de 13/11/2026 na D-271: 20 kN/m³, mas configurável). Vale
    # quando o γsat do edifício e o do muro estão vazios (`estructo.modelo.empuxo`); só entra no cálculo com NA.
    # P.6i3d2 (D-278, hipótese): γ do solo de reaterro sobre a sapata, o padrão do SapataCalc (18 kN/m³); entra só na
    # pressão bruta no solo, centrado, com o fator do peso próprio da combinação
    DefinicaoCriterio("sapatas_gama_reaterro", "Sapatas: peso específico do reaterro", "Sapatas", 18.0, 10.0, 25.0,
                      "peso_especifico", "SapataCalc (γ do reaterro); D-278", _B_ESC, ("dimensionamento de sapatas",)),
    DefinicaoCriterio("muros_gama_sat", "Muros: γsat padrão do aterro", "Muros de arrimo", 20.0, 10.0, 30.0,
                      "peso_especifico", "Godoy (1972), areia medianamente compacta; D-271", _B_ESC, _MUROS),
    # D-450 (decisão do Eng. Rodrigo, 21/11/2026): sobrecarga mínima no aterro; abaixo dela, aviso na Central
    DefinicaoCriterio("muros_sobrecarga_minima", "Muros: sobrecarga mínima no aterro (abaixo dela, aviso)",
                      "Muros de arrimo", 20.0, 0.0, 100.0, "pressao", "Prática usual para aterro com tráfego; D-450",
                      _B_ESC, _MUROS),
    # P.6c8a: estabilidade do muro isolado (motor do MuroCalc), os padrões do `new_criteria` do app
    DefinicaoCriterio("muros_fs_tombamento", "Muros: FS mínimo ao tombamento", "Muros de arrimo", 2.0, 1.0, 5.0,
                      "adimensional", "NBR 11682:2009 (MuroCalc, D-07)", _B_ESC, _MUROS),
    DefinicaoCriterio("muros_fs_deslizamento", "Muros: FS mínimo ao deslizamento", "Muros de arrimo", 1.5, 1.0, 5.0,
                      "adimensional", "NBR 11682:2009 (MuroCalc, D-07)", _B_ESC, _MUROS),
    DefinicaoCriterio("muros_e_max", "Muros: e/B máximo da resultante na base (1/6 = base toda comprimida)",
                      "Muros de arrimo", 1.0 / 6.0, 0.0, 0.5, "adimensional",
                      "Hipótese conservadora do MuroCalc (D-02 do app)", _B_ESC, _MUROS),
    # K.10j (pedido do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): conforto da escada. O lançamento escolhe o número de
    # degraus que atende a estas faixas; fora delas, aviso. Blondel 2e + p de 63 a 65 cm (decisão da D-116); espelho e
    # piso pela NBR 9050:2020, item 6.8.2 (faixas como padrão; o código de obras local pode pedir outras).
    DefinicaoCriterio("escadas_blondel_min", "Escadas: conforto 2e + p mínimo", "Escadas", 0.63, 0.55, 0.70,
                      "comprimento", "Blondel; D-116 (decisão de 12/11/2026)", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_blondel_max", "Escadas: conforto 2e + p máximo", "Escadas", 0.65, 0.55, 0.70,
                      "comprimento", "Blondel; D-116 (decisão de 12/11/2026)", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_espelho_min", "Escadas: espelho mínimo", "Escadas", 0.16, 0.10, 0.25,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_espelho_max", "Escadas: espelho máximo", "Escadas", 0.18, 0.10, 0.25,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_piso_min", "Escadas: piso mínimo", "Escadas", 0.28, 0.20, 0.40,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_piso_max", "Escadas: piso máximo", "Escadas", 0.32, 0.20, 0.40,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    # K.10l (pedido de 13/11/2026 14h32 Cuiabá): a pisada do lançamento é sempre múltipla deste módulo; a sobra da
    # linha de subida vai para a primeira ou a última pisada
    DefinicaoCriterio("escadas_modulo_piso", "Escadas: módulo da pisada", "Escadas", 0.05, 0.005, 0.10,
                      "dimensao_secao", "decisão do Eng. Rodrigo de 13/11/2026 (K.10l)", _B_ESC, _ESCADAS),
    # K.3d4: a folga fixa de 2 cm (D-56/K.3) vira critério; vale também para a vizinha da mesa da seção T no pórtico
    DefinicaoCriterio("grelha_folga_laje_viga",
                      "Grelha: folga além da meia largura da viga em que a ponta da barra de laje ainda liga nela",
                      "Modelo de grelha", 0.02, 0.0, 0.20, "comprimento",
                      "critério de modelo (hipótese do K.3, a conferir no CT-C4)", ("escritório", "edifício", "pavimento"),
                      _GRELHA),
    # K.3d7a: inércia T das vigas na grelha (TQS: a seção da barra de viga do .GRE tem a inércia da seção T e a torção
    # da alma); mesa pela regra do pórtico, item 14.6.2.2 (D-53), com o critério próprio da grelha
    DefinicaoCriterio("grelha_secao_t", "Grelha: mesa colaborante das lajes na inércia das vigas (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (inércia T das vigas na grelha); largura pelo item 14.6.2.2",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d8b: torção das barras de nervura (o .GRE de nervurada do TQS traz 100 nas seções T das nervuras; o NERVURA.DAT
    # não tem o critério; D-99)
    DefinicaoCriterio("grelha_divisor_torcao_nervuras", "Grelha: divisor da inércia à torção das barras de nervura",
                      "Modelo de grelha", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (padrão usual da grelha de nervurada, D-99)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # S.5a (D-190): laje treliçada na grelha. Divisor de torção das vigotas: o especial da treliçada do NERVURA.DAT do
    # TQS (D-97/D-99); espaçamento das linhas transversais (só a capa): o mesmo padrão da malha da maciça, até o CT-D4
    DefinicaoCriterio("grelha_divisor_torcao_trelicadas", "Grelha: divisor da inércia à torção das vigotas da treliçada",
                      "Modelo de grelha", 200.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (divisor da treliçada; D-190)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_espacamento_trelicada", "Grelha: espaçamento das linhas transversais da treliçada (capa)",
                      "Modelo de grelha", 0.35, 0.10, 1.00, "comprimento",
                      "critério de modelo (hipótese: o da malha da maciça, a conferir no CT-D4; D-190)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # P.14 (pedido de 13/11/2026 16h27): distribuição de enchimentos (cubetas e blocos) por tipo de laje. Valores padrão
    # são hipóteses a conferir com o Eng. Rodrigo e com o "Distribuir formas" do TQS (D-320); critérios de modelagem,
    # não invalidam resultados até a redistribuição.
    *(DefinicaoCriterio(f"lajes_enchimento_afastamento_borda_{t}",
                        f"Enchimentos ({nome}): afastamento mínimo da pegada à borda da laje, às vigas e aos furos",
                        "Lajes: enchimentos", 0.0, 0.0, 2.0, "comprimento",
                        "critério de modelagem (hipótese D-320; região maciça junto das vigas)", _ENCH_ESC, ())
      for t, nome in (("nervurada", "nervurada"), ("trelicada", "treliçada"))),
    *(DefinicaoCriterio(f"lajes_enchimento_afastamento_pilar_{t}",
                        f"Enchimentos ({nome}): afastamento mínimo da pegada à face dos pilares",
                        "Lajes: enchimentos", 0.0, 0.0, 5.0, "comprimento",
                        "critério de modelagem (hipótese D-320; maciço sobre o pilar, negativos e punção)", _ENCH_ESC,
                        ())
      for t, nome in (("nervurada", "nervurada"), ("trelicada", "treliçada"))),
    *(DefinicaoCriterio(f"lajes_enchimento_alinhamento_{t}", f"Enchimentos ({nome}): alinhamento da malha na laje",
                        "Lajes: enchimentos", "centralizado", 0.0, 0.0, "adimensional",
                        "critério de modelagem (hipótese D-320)", _ENCH_ESC, (), tipo="escolha",
                        opcoes=("centralizado", "a partir do canto"))
      for t, nome in (("nervurada", "nervurada"), ("trelicada", "treliçada"))),
    DefinicaoCriterio("lajes_enchimento_folga_trelicada",
                      "Enchimentos (treliçada): folga entre blocos ao longo das vigotas", "Lajes: enchimentos",
                      0.0, 0.0, 0.5, "comprimento", "critério de modelagem (hipótese D-320)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_base_vigota", "Enchimentos (treliçada): largura da base da vigota",
                      "Lajes: enchimentos", 0.13, 0.05, 0.40, "comprimento",
                      "intereixo = largura inferior do bloco + base da vigota (D-96); padrão 13 × 3 cm do "
                      "Eng. Rodrigo, 13/11/2026 (D-320)", _ENCH_ESC, ()),
    # 22/11/2026 (Eng. Rodrigo, 15h01 e 15h21 Cuiabá): bloco de EPS padrão do escritório 40 × 100 cm e nervura de 9 cm
    # entre os blocos (em cima) sobre a sapata de 13 × 3 cm; 40 é a largura total do bloco (D-449 item 9)
    DefinicaoCriterio("lajes_enchimento_bloco_largura", "Enchimentos (treliçada): largura do bloco padrão do escritório",
                      "Lajes: enchimentos", 0.40, 0.10, 1.0, "comprimento",
                      "Eng. Rodrigo, 22/11/2026: EPS 40 × 100 cm (D-449)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_bloco_comprimento",
                      "Enchimentos (treliçada): comprimento do bloco padrão do escritório", "Lajes: enchimentos", 1.00,
                      0.10, 3.0, "comprimento", "Eng. Rodrigo, 22/11/2026: EPS 40 × 100 cm (D-449)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_nervura_vigota",
                      "Enchimentos (treliçada): largura da nervura entre os blocos (em cima da vigota)",
                      "Lajes: enchimentos", 0.09, 0.04, 0.40, "comprimento",
                      "Eng. Rodrigo, 22/11/2026: sapata 13 cm, nervura 9 cm (D-449)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_altura_vigota", "Enchimentos (treliçada): altura da base da vigota",
                      "Lajes: enchimentos", 0.03, 0.01, 0.15, "comprimento",
                      "padrão 13 × 3 cm do Eng. Rodrigo, 13/11/2026 (D-320)", _ENCH_ESC, ()),
    # P.14d (pedido de 13/11/2026 12h56 Cuiabá): nervuras transversais (de travamento) nas lajes unidirecionais
    # (treliçada e nervurada unidirecional): a primeira no meio do vão, depois a cada N blocos para os dois lados (pedido
    # das 12h58). A faixa da nervura fica maciça e os blocos encostam nela; as sobras ficam nas pontas.
    DefinicaoCriterio("lajes_enchimento_nervura_transversal_blocos",
                      "Enchimentos (unidirecional): nervura transversal a cada quantos blocos (0 = sem nervura)",
                      "Lajes: enchimentos", 0.0, 0.0, 50.0, "adimensional",
                      "Eng. Rodrigo, 13/11/2026: a primeira no meio da laje, depois a cada N blocos (D-320)", _ENCH_ESC,
                      ()),
    DefinicaoCriterio("lajes_enchimento_faixa_abertura",
                      "Enchimentos: largura da faixa maciça em volta das aberturas e shafts", "Lajes: enchimentos",
                      0.20, 0.20, 2.0, "comprimento",
                      "Eng. Rodrigo, 13/11/2026 14h27 e 14h32: faixa maciça obrigatória, de pelo menos 20 cm (D-320)",
                      _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_fracao_minima_abertura",
                      "Enchimentos: bloco ou cubeta cortado junto do shaft com menos que esta fração da medida inteira "
                      "é suprimido", "Lajes: enchimentos", 0.5, 0.0, 1.0, "adimensional",
                      "Eng. Rodrigo, 13/11/2026 14h35: menos da metade sai, maciço em volta da abertura (D-320)",
                      _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_nervura_abertura",
                      "Enchimentos (unidirecional): nervuras transversais nas faces das aberturas",
                      "Lajes: enchimentos", True, 0.0, 0.0, "adimensional",
                      "Eng. Rodrigo, 13/11/2026 13h06: armadura de reforço e de apoio das vigotas seccionadas (D-320)",
                      _ENCH_ESC, (), tipo="sim/não"),
    DefinicaoCriterio("lajes_enchimento_nervura_abertura_vigotas",
                      "Enchimentos (unidirecional): intereixos além da abertura que a nervura transversal alcança, de "
                      "cada lado", "Lajes: enchimentos", 1.0, 0.0, 10.0, "adimensional",
                      "Eng. Rodrigo, 13/11/2026: 1 fileira (D-320)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_nervura_transversal_largura",
                      "Enchimentos (unidirecional): largura da nervura transversal", "Lajes: enchimentos", 0.10, 0.04,
                      1.0, "comprimento", "Eng. Rodrigo, 13/11/2026 17h01: 10 cm, encostada no bloco (D-320)",
                      _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_capa_trelicada", "Enchimentos (treliçada): capa padrão", "Lajes: enchimentos",
                      0.04, 0.03, 0.30, "comprimento", "13.2.4.2 (mesa mínima de 4 cm)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_capa_nervurada", "Enchimentos (nervurada): capa padrão (item sem capa no "
                      "catálogo)", "Lajes: enchimentos", 0.05, 0.03, 0.30, "comprimento",
                      "13.2.4.2 (mesa mínima de 4 cm; 5 cm com tubulações embutidas)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_recorte_minimo",
                      "Enchimentos: menor lado de peça recortada (recorte livre, EPS)", "Lajes: enchimentos", 0.10,
                      0.02, 1.0, "comprimento", "Eng. Rodrigo, 13/11/2026: 10 cm (D-320)", _ENCH_ESC, ()),
    DefinicaoCriterio("lajes_enchimento_fabricantes_meia",
                      "Enchimentos: fabricantes do catálogo que fornecem meia cubeta", "Lajes: enchimentos",
                      ("Atex",), 0.0, 0.0, "adimensional",
                      "Eng. Rodrigo, 13/11/2026 (D-320): Atex tem meia cubeta; Impacto (PavPlus) não",
                      ("escritório",), (), tipo="lista"),
    DefinicaoCriterio("lajes_enchimento_pasta_tqs", "Enchimentos: pasta dos catálogos de fôrmas e enchimentos (FABNER.DAT e ENCHTRE.DAT)",
                      "Lajes: enchimentos", r"C:\TQSW\SUPORTE\FORMAS", 0.0, 0.0, "adimensional",
                      "catálogo da instalação do usuário (D-95, D-96); nunca copiado para o repositório",
                      ("escritório",), (), tipo="texto"),
    # K.3d8c: capitéis da nervurada (divisor de flexão das barras do capitel 1,6 e de torção das
    # barras internas e de bordo 6; D-97)
    DefinicaoCriterio("grelha_capitel_divisor_flexao", "Grelha: divisor da inércia à flexão das barras do capitel",
                      "Modelo de grelha", 1.6, 1.0, 100.0, "adimensional",
                      "critério de modelo (divisor de flexão das barras do capitel)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_capitel_divisor_torcao", "Grelha: divisor da inércia à torção das barras do capitel",
                      "Modelo de grelha", 6.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (divisor de torção das barras internas e de bordo do "
                      "capitel)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d6a: comprimento máximo das barras da grelha (1 m para vigas e lajes; D-97); a barra mais longa
    # é dividida em partes iguais (FOR0003M.GRE do Mod-Padrão); 0 desliga
    DefinicaoCriterio("grelha_barra_maxima", "Grelha: comprimento máximo das barras de viga e de laje (0 = sem limite)",
                      "Modelo de grelha", 1.0, 0.0, 10.0, "comprimento",
                      "critério de modelo (comprimento máximo de barra 1 m, D-97)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d6b (D-97, D-192): origem da malha (G5), distância mínima de barra de laje ao contorno e à face paralela de
    # viga (CRITGRE, 5 cm) e precisão para igualar nós (CRITGRE, 2 mm)
    DefinicaoCriterio("grelha_origem_x", "Grelha: origem da malha das lajes, x (G5)", "Modelo de grelha", 0.0,
                      -1000.0, 1000.0, "comprimento", "critério de modelo (G5, origem da malha; D-192)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_origem_y", "Grelha: origem da malha das lajes, y (G5)", "Modelo de grelha", 0.0,
                      -1000.0, 1000.0, "comprimento", "critério de modelo (G5, origem da malha; D-192)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_distancia_contorno", "Grelha: distância mínima da barra de laje ao contorno e à face "
                      "paralela de viga (0 = sem limite)", "Modelo de grelha", 0.05, 0.0, 0.30, "comprimento",
                      "critério de modelo (distância mínima ao contorno 5 cm, D-97)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_precisao_nos", "Grelha: precisão para igualar nós (0 = só coincidentes)",
                      "Modelo de grelha", 0.002, 0.0, 0.02, "comprimento",
                      "critério de modelo (precisão 2 mm, D-97)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
)
POR_CHAVE = {d.chave: d for d in CATALOGO}

# Central de critérios por elemento (pedido do Eng. Rodrigo em 08/11/2026, como a árvore do editor de critérios do
# TQS). Um critério aparece em todas as categorias que ele afeta. Categorias ainda sem critério no catálogo ficam
# na árvore, vazias, e recebem os critérios quando os motores correspondentes chegarem.
CATEGORIAS = ("Gerais", "Análise", "Vigas", "Pilares", "Lajes", "Fundações", "Formas", "Armações", "Desenho",
              "Plotagem",
              # P.8a (regra geral de 13/11/2026): categorias novas para tudo o que é configurável
              "Interface", "Aparência", "Modelagem", "Muros", "Escadas", "Layout", "Emissão", "Preferências do usuário")
# P.8a: a árvore da Central mostra as categorias dentro de grupos, nesta ordem. Toda categoria está em um só grupo.
GRUPOS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Projeto e norma", ("Gerais",)),
    ("Interface e aparência", ("Interface", "Aparência")),
    ("Modelagem e análise", ("Modelagem", "Análise")),
    ("Elementos", ("Vigas", "Pilares", "Lajes", "Fundações", "Muros", "Escadas")),
    ("Desenho e detalhamento", ("Formas", "Armações", "Desenho")),
    ("Layout e emissão", ("Layout", "Plotagem", "Emissão")),
    ("Preferências do usuário", ("Preferências do usuário",)),
)

# P.8a: bitolas que o detalhamento pode usar (preferência do escritório; na Central fica em Preferências do usuário e
# em Armações, com escopo escritório). Padrão: todos os diâmetros nominais de barras CA-50 da NBR 7480:2022 mais o fio
# de 5,0 mm do CA-60 (o muro, `muros.BITOLAS_MURO`, não usa o Ø5; o MuroCalc não tem o 22; o SapataCalc usa de 8 a 32).
# Opções: todas as bitolas nominais da NBR 7480 de barras e fios. Editável pelo escritório.
from estructo.desenho.ferros import BITOLAS as _BITOLAS_7480   # noqa: E402

CATALOGO = CATALOGO + (
    DefinicaoCriterio("bitolas_disponiveis", "Bitolas disponíveis para o detalhamento (mm)", "Detalhamento",
                      (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0), 0.0, 0.0, "adimensional",
                      "NBR 7480:2022 (diâmetros nominais)", ("escritório",), ("detalhamento de armaduras",),
                      tipo="lista", opcoes=tuple(sorted(set(_BITOLAS_7480["50A"]) | set(_BITOLAS_7480["60A"])))),
)
# P.9e: critérios de emissão do memorial (pela regra do P.8). Hipótese provisória até o modelo do Eng. Rodrigo (D-267):
# o formato fica isolado em `desenho/memorial_pdf.py`; estes valores só escolhem o que entra.
SECOES_MEMORIAL = ("Objeto e escopo", "Dados de entrada", "Armadura e detalhamento", "Avisos do detalhamento",
                   "Hipóteses e pendências")
CATALOGO = CATALOGO + (
    DefinicaoCriterio("memorial_nivel", "Memorial: nível de detalhe padrão", "Emissão do memorial", "Resumido",
                      0.0, 0.0, "adimensional", "critério de emissão (P.9e; hipótese provisória, D-267)",
                      ("escritório", "edifício"), (), tipo="escolha", opcoes=("Resumido", "Detalhado")),
    DefinicaoCriterio("memorial_agrupamento", "Memorial: agrupamento dos elementos", "Emissão do memorial",
                      "Por tipo de elemento", 0.0, 0.0, "adimensional",
                      "critério de emissão (P.9e; hipótese provisória, D-267)", ("escritório", "edifício"), (),
                      tipo="escolha", opcoes=("Por tipo de elemento", "Por pavimento")),
    DefinicaoCriterio("memorial_secoes", "Memorial detalhado: seções de cada elemento", "Emissão do memorial",
                      SECOES_MEMORIAL, 0.0, 0.0, "adimensional",
                      "critério de emissão (P.9e; hipótese provisória, D-267)", ("escritório", "edifício"), (),
                      tipo="lista", opcoes=SECOES_MEMORIAL),
    DefinicaoCriterio("memorial_formato", "Memorial: formato do arquivo", "Emissão do memorial", "PDF",
                      0.0, 0.0, "adimensional",
                      "critério de emissão (P.9e; exportação só em DXF e PDF, decisão de 14/11/2026)",
                      ("escritório", "edifício"), (), tipo="escolha", opcoes=("PDF",)),
)
_ELEMENTOS = {
    "gama_c": ("Gerais", "Vigas", "Pilares", "Lajes", "Fundações"),
    "gama_s": ("Gerais", "Vigas", "Pilares", "Lajes", "Fundações"),
    "gama_f": ("Gerais", "Análise"),
    "gama_g_favoravel": ("Gerais", "Análise"),
    "psi0_variavel": ("Gerais", "Análise"),
    "psi1_variavel": ("Gerais", "Análise"),
    "psi2_variavel": ("Gerais", "Análise"),
    "gama_g_excepcional": ("Gerais", "Análise"),
    "gama_q_excepcional": ("Gerais", "Análise"),
    "psi_excepcional": ("Gerais", "Análise"),
    "analise_divisoes_barra": ("Análise",),
    "grelha_nl_taxa_minima": ("Análise",),
    "grelha_nl_taxa_minima_lajes": ("Análise",),
    "grelha_nl_distancia_armadura": ("Análise",),
    "inercia_pilares": ("Análise", "Pilares"),
    "inercia_vigas": ("Análise", "Vigas"),
    "inercia_lajes": ("Análise", "Lajes"),
    "gama_z_nos_fixos": ("Análise",),
    "analise_desaprumo_reducao_prumadas": ("Análise",),
    "flecha_denominador": ("Vigas", "Lajes"),
    "grelha_espacamento_macica": ("Análise", "Lajes"),
    "portico_flexibilizar_ligacoes": ("Análise", "Vigas", "Pilares"),
    "portico_lepmol": ("Análise",),
    "portico_redmol": ("Análise",),
    "portico_trecho_rigido": ("Análise", "Vigas"),
    "portico_trecho_rigido_fracao_h": ("Análise", "Vigas"),
    "portico_mulaxi": ("Análise", "Pilares"),
    "portico_fator_modulo": ("Análise",),
    "muros_malha_tamanho": ("Análise", "Muros"),
    "muros_kv": ("Análise", "Muros", "Fundações"),
    "muros_kh_relativo": ("Análise", "Muros", "Fundações"),
    "muros_base_engastada": ("Análise", "Muros"),
    "muros_empuxo_repouso_travado": ("Análise", "Muros"),
    "portico_mola_base_horizontal": ("Análise", "Pilares", "Fundações"),
    "portico_mola_base_torcao": ("Análise", "Pilares", "Fundações"),
    "portico_p1_comprimento": ("Análise", "Vigas", "Pilares"),
    "portico_p1_fator_inercia": ("Análise", "Vigas", "Pilares"),
    "portico_j_pilar_poligonal": ("Análise", "Pilares"),
    "portico_divisor_torcao_vigas": ("Análise", "Vigas"),
    "portico_secao_t": ("Análise", "Vigas"),
    "portico_diafragma_fator_iz": ("Análise", "Vigas", "Lajes"),
    "portico_diafragma_mestre_escravo": ("Análise", "Lajes"),
    "grelha_divisor_torcao_lajes": ("Análise", "Lajes"),
    "grelha_divisor_torcao_vigas": ("Análise", "Vigas"),
    "grelha_apoio_elastico_independente": ("Análise", "Vigas", "Pilares"),
    "grelha_redmol": ("Análise",),
    "grelha_lepmol": ("Análise",),
    "grelha_g11_fator_espessura": ("Análise", "Lajes", "Pilares"),
    "grelha_g11_divisor_rotacao": ("Análise", "Lajes", "Pilares"),
    "grelha_g11_divisor_z": ("Análise", "Lajes", "Pilares"),
    "grelha_lance_fundacao": ("Análise", "Pilares", "Fundações"),
    "grelha_plastifica_lajes_vigas": ("Análise", "Lajes"),
    "grelha_divisor_plastificacao": ("Análise", "Lajes"),
    "grelha_apoio_laje_pilar_independente": ("Análise", "Lajes"),
    "grelha_plastifica_lajes_pilar": ("Análise", "Lajes"),
    "grelha_secao_t": ("Análise", "Vigas"),
    "grelha_divisor_torcao_nervuras": ("Análise", "Lajes"),
    **{k: ("Lajes", "Modelagem") for k in ("lajes_enchimento_afastamento_borda_nervurada",
                                           "lajes_enchimento_afastamento_borda_trelicada",
                                           "lajes_enchimento_afastamento_pilar_nervurada",
                                           "lajes_enchimento_afastamento_pilar_trelicada",
                                           "lajes_enchimento_alinhamento_nervurada",
                                           "lajes_enchimento_alinhamento_trelicada", "lajes_enchimento_folga_trelicada",
                                           "lajes_enchimento_base_vigota", "lajes_enchimento_capa_trelicada",
                                           "lajes_enchimento_capa_nervurada", "lajes_enchimento_pasta_tqs",
                                           "lajes_enchimento_recorte_minimo", "lajes_enchimento_fabricantes_meia",
                                           "lajes_enchimento_altura_vigota", "lajes_enchimento_nervura_transversal_blocos",
                                           "lajes_enchimento_nervura_abertura", "lajes_enchimento_faixa_abertura",
                                           "lajes_enchimento_fracao_minima_abertura",
                                           "lajes_enchimento_nervura_abertura_vigotas",
                                           "lajes_enchimento_nervura_transversal_largura",
                                           "lajes_enchimento_bloco_largura", "lajes_enchimento_bloco_comprimento",
                                           "lajes_enchimento_nervura_vigota")},
    "grelha_divisor_torcao_trelicadas": ("Análise", "Lajes"),
    "grelha_espacamento_trelicada": ("Análise", "Lajes"),
    "grelha_capitel_divisor_flexao": ("Análise", "Lajes"),
    "grelha_capitel_divisor_torcao": ("Análise", "Lajes"),
    "grelha_barra_maxima": ("Análise", "Vigas", "Lajes"),
    "grelha_origem_x": ("Análise", "Lajes"),
    "grelha_origem_y": ("Análise", "Lajes"),
    "grelha_distancia_contorno": ("Análise", "Lajes"),
    "grelha_precisao_nos": ("Análise", "Vigas", "Lajes"),
    "grelha_barras_rigidas_pilar": ("Análise", "Lajes"),
    "grelha_folga_laje_viga": ("Análise", "Lajes"),
    "formas_viga_viga_distancia_maxima": ("Formas", "Vigas"),   # J.15o
    "modelagem_retificar_tolerancia": ("Modelagem", "Vigas"),
    "modelagem_radier_espessura": ("Modelagem", "Lajes"),
    "pilares_mapa_cores_tensoes": ("Pilares", "Aparência"),
    "pilares_mapa_cores_superficie": ("Pilares", "Aparência"),
    "pilares_opacidade_superficie": ("Pilares", "Aparência"),
    "pilares_alfa_b_caso_d": ("Pilares",),
    "pilares_m1d_min_altera_mb": ("Pilares",),
    "pilares_m1d_min_parcela_fixa": ("Pilares",),
    "pilares_m1d_min_parcela_h": ("Pilares",),
    "pilares_gama_f_max_m0": ("Pilares",),
    "pilares_emenda_traspasse": ("Pilares",),
    "pilares_tolerancia_vertice": ("Pilares",),
    "pilares_bitolas_longitudinais": ("Pilares",),
    "pilares_bitolas_mistas_saltos": ("Pilares",),
    "pilares_lance_superior_nao_excede": ("Pilares",),
    "pilares_mesma_distribuicao_lances": ("Pilares",),
    "pilares_selecao_bitolas_lances": ("Pilares",),
    "pilares_porcentagem_admissivel_lances": ("Pilares",),
    "pilares_engarrafamento_inclinacao": ("Pilares",),
    "pilares_estribos_traspasse": ("Pilares",),
    "pilares_traspasse_escritorio": ("Pilares",),
    "pilares_fim_no_topo": ("Pilares",),
    "pilares_variacao_secao": ("Pilares",),
    "pilares_estribo_parede": ("Pilares",),
    "pilares_grampos": ("Pilares",),
    "pilares_tirante_gama_f": ("Pilares",),
    "pilares_tirante_alfa_0t": ("Pilares",),
    "pilares_juntar_arranque": ("Pilares",),
    "pilares_juntar_arranque_bitola_min": ("Pilares",),
    "pilares_juntar_arranque_pe_direito_max": ("Pilares",),
    **{c: ("Pilares",) for c in ("pilares_igualar_iguais", "pilares_modelo_detalhamento", "pilares_posicao_estribo", "pilares_escala_secao",
                                 "pilares_escala_elevacao")},
    "vigas_estribos_no_gabarito": ("Vigas",),
    "protensao_ponta_protensao": ("Vigas", "Armações"),
    **{f"protensao_{k}": ("Vigas",) for k in ("beta", "a_inf", "a_sup", "inflexao", "fckj", "t0", "umidade",
                                               "encunhamento", "mu", "frac_g_ato", "comp_servico", "reto_face",
                                               "ativa", "nivel", "frac_fptk")},
    "protensao_massa_cordoalha": ("Vigas", "Armações"),
    "vigas_diametro_vibrador": ("Vigas",),
    "vigas_vibrador_todas_as_faces": ("Vigas",),
    **{c: ("Lajes",) for c in ("lajes_lambda_uma_direcao", "lajes_bitolas", "lajes_espacamento_minimo",
                               "lajes_negativo_de_borda", "lajes_positivo_dobra_extremo", "lajes_escala_planta",
                               "lajes_negativo_submultiplo_usina", "lajes_negativo_comprimento_minimo",
                               "lajes_negativo_dobra_viga", "lajes_negativo_continuidade_fracao",
                               "lajes_titulos_forma", "lajes_faixas_pm1", "lajes_faixas_pm2", "lajes_faixas_demais",
                               "lajes_faixas_economia_minima", "lajes_faixas_largura_minima", "lajes_trelicas",
                               "lajes_trelicada_bitolas_adicional", "lajes_trelicada_tela",
                               "lajes_nervurada_bitolas", "lajes_nervurada_barras_por_nervura",
                               "lajes_nervurada_mesa_intereixo", "lajes_nervurada_tela",
                               "lajes_trelicada_reforco_bitola_minima", "lajes_trelicada_reforco_alem_da_face",
                               "puncao_armadura", "puncao_bitola", "puncao_bitola_flexao", "puncao_rho_flexao",
                               "puncao_escala")},
    "pilares_bitolas_estribos": ("Pilares",),
    "pilares_passo_espacamento_estribos": ("Pilares",),
    **{k: ("Fundações",) for k in ("blocos_espacamento_min_d", "blocos_folga_borda", "blocos_eficiencia_grupo",
                                   "blocos_fator_horizontal", "blocos_beta_bielas", "blocos_tg_min", "blocos_tg_altura",
                                   "blocos_fracao_distribuicao", "blocos_consumo_cimento", "blocos_wk_pele",
                                   "blocos_phi_pele", "blocos_phi_tirante", "blocos_phi_d_linha",
                                   "blocos_metodo_reacoes", "blocos_estacas_sem_tracao", "blocos_solucao_trelica",
                                   "blocos_tirantes", "blocos_momento_nao_absorvido", "estacas_tipo",
                                   "estacas_comprimento")},
    "bitolas_disponiveis": ("Armações", "Preferências do usuário"),   # P.8a
    "muros_gama_sat": ("Muros",),                                      # P.6c7c
    "muros_sobrecarga_minima": ("Muros",),                             # D-450
    **{c: ("Muros",) for c in ("muros_fs_tombamento", "muros_fs_deslizamento", "muros_e_max")},   # P.6c8a
    "sapatas_gama_reaterro": ("Fundações",),                           # P.6i3d2
    **{c: ("Emissão",) for c in ("memorial_nivel", "memorial_agrupamento", "memorial_secoes",
                                 "memorial_formato")},                # P.9e
    **{c: ("Escadas",) for c in ("escadas_blondel_min", "escadas_blondel_max", "escadas_espelho_min",
                                 "escadas_espelho_max", "escadas_piso_min", "escadas_piso_max",
                                 "escadas_modulo_piso")},   # K.10j, K.10l
}
CATALOGO = tuple(DefinicaoCriterio(**{**d.__dict__, "elementos": _ELEMENTOS.get(d.chave, ("Gerais",))})
                 for d in CATALOGO)
POR_CHAVE = {d.chave: d for d in CATALOGO}


def da_categoria(categoria: str) -> list[str]:
    """Chaves do catálogo que aparecem na categoria, na ordem do catálogo."""
    if categoria not in CATEGORIAS:
        raise ValueError(f"categoria desconhecida: {categoria}")
    return [d.chave for d in CATALOGO if categoria in d.elementos]


def do_grupo(grupo: str) -> list[str]:
    """Chaves do catálogo que aparecem em alguma categoria do grupo, sem repetição, na ordem do catálogo."""
    categorias = dict(GRUPOS).get(grupo)
    if categorias is None:
        raise ValueError(f"grupo desconhecido: {grupo}")
    return [d.chave for d in CATALOGO if set(d.elementos) & set(categorias)]


def comparar_com_padrao(sobrescritas, norma: str, edificio: str) -> dict[str, tuple]:
    """Para um edifício (id): chave → (valor padrão, valor efetivo no edifício), só onde os dois diferem."""
    diferentes = {}
    for d in CATALOGO:
        efetivo = valor_efetivo(d.chave, sobrescritas, norma, edificio=edificio).valor
        if not iguais(d, efetivo, d.padrao):
            diferentes[d.chave] = (d.padrao, efetivo)
    return diferentes

# Etapa do fluxo (ADR-0003, ACESSO-FERRAMENTAS 3.3) que produz cada resultado. Mudar um critério
# invalida diretamente as etapas dos resultados em `afeta`; o que vem depois (armaduras,
# documentação) segue pela invalidação por dependência (PLANEJAMENTO 8.3), quando houver cálculo.
ETAPA_DO_RESULTADO = {
    "combinações de ações": 3,
    "análise global (esforços)": 4,
    "estabilidade global (γz)": 4,
    "efeitos de 2ª ordem": 4,
    "dimensionamento de vigas": 5,
    "dimensionamento de pilares": 5,
    "dimensionamento de lajes": 5,
    "verificação de flechas": 5,
    "dimensionamento de blocos": 5,
    "dimensionamento de muros": 5,          # P.6c7c
    "dimensionamento de sapatas": 5,        # P.6i3d2
    "verificação de conforto das escadas": 5,   # K.10j: aviso na Central de avisos depois do processamento
    "detalhamento de armaduras": 6,
}


def etapas_invalidadas(chaves) -> list[int]:
    """Etapas que um novo cálculo precisa refazer quando os critérios `chaves` mudam, em ordem."""
    return sorted({ETAPA_DO_RESULTADO[r] for r in afetados(chaves)})


def origem_norma(definicao: DefinicaoCriterio, norma: str) -> str:
    if norma.startswith("NBR 6118:2014"):
        return f"padrão, NBR 6118:2014 {definicao.item}"
    return f"padrão, NBR 6118:2023 {definicao.item}"


@dataclass(frozen=True)
class ValorEfetivo:
    valor: object        # float no tipo número (P.8a: str, bool ou tupla nos demais)
    escopo: str          # um de ESCOPOS
    origem: str          # texto para a tela: de onde vem o valor
    sobrescrita: object | None = None


def _se_aplica(c, edificio: str | None, pavimento: str | None, elemento: str | None) -> bool:
    if c.escopo == "escritório":
        return True
    if c.escopo == "edifício":
        return edificio is not None and c.alvo == edificio
    if c.escopo == "pavimento":
        return pavimento is not None and c.alvo == pavimento
    if c.escopo == "elemento":
        return elemento is not None and c.alvo == elemento
    return False


def valor_efetivo(chave: str, sobrescritas, norma: str, *, edificio: str | None = None,
                  pavimento: str | None = None, elemento: str | None = None,
                  nomes: dict[str, str] | None = None) -> ValorEfetivo:
    """Valor de `chave` num ponto do edifício (ids de edifício, pavimento e elemento).

    `nomes` traduz ids em nomes para o texto de origem. Sobrescrita inválida é ignorada (a
    validação do projeto acusa)."""
    definicao = POR_CHAVE[chave]
    melhor = None
    for c in sobrescritas:
        if c.chave != chave or c.escopo not in definicao.escopos or not definicao.valido(c.valor):
            continue
        if _se_aplica(c, edificio, pavimento, elemento):
            if melhor is None or ESCOPOS.index(c.escopo) > ESCOPOS.index(melhor.escopo):
                melhor = c
    if melhor is None:
        return ValorEfetivo(definicao.padrao, "padrão", origem_norma(definicao, norma))
    alvo = (nomes or {}).get(melhor.alvo, melhor.alvo)
    texto = melhor.escopo + (f" ({alvo})" if alvo else "")
    if getattr(melhor, "autor", ""):
        texto += f", por {melhor.autor}"
    if getattr(melhor, "data", ""):
        texto += f" em {melhor.data}"
    return ValorEfetivo(normalizar(definicao, melhor.valor), melhor.escopo, texto, melhor)


def afetados(chaves) -> list[str]:
    """Resultados invalidados ao mudar os critérios `chaves`, sem repetição, na ordem do catálogo."""
    vistos: list[str] = []
    for d in CATALOGO:
        if d.chave in chaves:
            for r in d.afeta:
                if r not in vistos:
                    vistos.append(r)
    return vistos
