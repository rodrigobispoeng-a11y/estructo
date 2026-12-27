"""IU.8 (29/11/2026): avisos e pendências das janelas de entrada sem o código da dúvida.

As mensagens da validação (`estructo/`) citam a dúvida que registra a decisão («(D-450)», «; D-441)», «— D-31»). O
código fica na mensagem do domínio, que vai para a memória de cálculo; na tela de entrada só sai o texto
(IU.2: texto de tela sem D-xxx, Fase, G, item ou ADR)."""
from __future__ import annotations

import re

# AB.5b (06/12/2026): opções longas mostradas curtas nas listas do painel (cabem em 1366 px); o texto inteiro
# fica na dica da lista.
TEXTOS_CURTOS = {
    "Pilar, sapata, bloco, tubulão ou cortina": "Pilar ou fundação",
    "Todas as plantas com a mesma seção": "Todas as plantas",
}
TEXTOS_COMPLETOS = {curto: longo for longo, curto in TEXTOS_CURTOS.items()}


def curto(texto: str) -> str:
    return TEXTOS_CURTOS.get(texto, texto)

_CODIGO = r"D-\d{1,4}(?:\s+item\s+\d+|\s+[a-z](?=\s*:))?"
_ITEM = r"[A-Z]{1,2}\.\d+[a-z0-9]*"                       # item do roteiro que às vezes vem junto: «(D-204, Q.5d3)»
_LISTA = rf"(?:hipótese\s+)?{_CODIGO}(?:\s*(?:,|;|\be\b)\s*(?:{_CODIGO}|{_ITEM}))*"
# 1. parênteses só com códigos: «texto (D-211)» → «texto»
_SO_CODIGOS = re.compile(rf"\s*\(\s*{_LISTA}\s*\)")
# 2. códigos no fim de um parêntese: «(13.2.3, D-300)», «(a confirmar, D-199)», «(conservador — D-32)»
_FIM_PARENTESE = re.compile(rf"\s*(?:,|;|—|–|-)\s*{_LISTA}\s*(?=\))")
# 3. códigos no começo de um parêntese: «(D-82; detalhe)» → «(detalhe)»
_INICIO_PARENTESE = re.compile(rf"(?<=\()\s*{_LISTA}\s*(?:,|;|:|—)\s*")
# 4. códigos no fim da frase: «...com tráfego; D-450», «... — D-31.», «... — D-08.»
_FIM_FRASE = re.compile(rf"\s*(?:,|;|—|–)\s*{_LISTA}\s*(?=[.!?]?\s*$|[.!?]\s)")
# 5. «D-450: texto» no começo
_INICIO = re.compile(rf"^\s*{_LISTA}\s*[:—–-]\s*")
# 6. o que sobrar: «pela D-450», «conforme D-12» → tira só o código
_RESTO = re.compile(rf"\s*\b(?:pela|pelo|da|do|de|na|no|conforme|ver|vide)?\s*{_LISTA}\b")
_CODIGO_SOLTO = re.compile(r"\bD-\d{1,4}\b")


def sem_codigos(texto: str) -> str:
    """O texto sem os códigos de dúvida (D-xxx), arrumando os parênteses e a pontuação que sobram."""
    if not isinstance(texto, str) or not _CODIGO_SOLTO.search(texto):
        return texto
    novo = texto
    for padrao in (_SO_CODIGOS, _FIM_PARENTESE, _INICIO_PARENTESE, _INICIO):
        novo = padrao.sub("", novo)
    novo = _FIM_FRASE.sub("", novo)
    novo = _RESTO.sub("", novo)
    novo = re.sub(r"\(\s*\)", "", novo)
    novo = re.sub(r"\s+([,.;:)])", r"\1", novo)
    novo = re.sub(r"\(\s+", "(", novo)
    novo = re.sub(r"[ \t]{2,}", " ", novo)
    return novo.strip() if texto == texto.strip() else novo


def rotulo_na_unidade(rotulo: str, grandeza: str | None) -> str:
    """AB.5 (06/12/2026): o rótulo do catálogo cita a unidade interna («em kN/m», «kN·m/rad»), mas o campo mostra a de
    apresentação (tf/m, tf·m): troca a unidade interna pela da tela, inclusive como prefixo («kN·m/rad» → «tf·m/rad»)."""
    if not grandeza:
        return rotulo
    from estructo import unidades as un
    try:
        interna = un.grandeza(grandeza).interna
        tela = un.unidade_de_apresentacao(grandeza)
    except (KeyError, ValueError):
        return rotulo
    if not interna or interna == tela:
        return rotulo
    return re.sub(rf"(?<![\w·/]){re.escape(interna)}(?![\w²³·]|/(?!rad))", tela, rotulo)


_UNIDADES_INTERNAS = (("kN·m", "momento"), ("kN/m²", "pressao"), ("kN/m³", "peso_especifico"),
                      ("kN/m", "forca_por_comprimento"), ("kPa", "pressao"), ("kN", "forca"))
_VALOR_COM_UNIDADE = re.compile(r"(?<![\w,.])(-?\d+(?:\.\d{1,2}(?!\d)|(?:\.\d{3})*(?:,\d+)?))\s?(" +
                                "|".join(re.escape(u) for u, _g in _UNIDADES_INTERNAS) + r")(?![\w²³·/])")


def nas_unidades_da_tela(texto: str) -> str:
    """AB.5: aviso do núcleo de cálculo escrito em kN («Md = 400,00 kN·m maior que MRd») mostrado na unidade da tela
    (tf·m), com as mesmas casas. Só converte número seguido de unidade interna de força, momento ou pressão. Uma ou duas casas depois de um
    ponto são decimais («245.2 kN», como parte do núcleo escreve); três sem vírgula («1.500 kN») podem ser milhar ou decimais, e o
    texto fica como veio (antes a janela parava com erro)."""
    from estructo import unidades as un
    grandezas = dict(_UNIDADES_INTERNAS)

    def trocar(m: re.Match) -> str:
        numero, unidade = m.group(1), m.group(2)
        if re.fullmatch(r"-?\d+\.\d{1,2}", numero):
            numero = numero.replace(".", ",")
        g = grandezas[unidade]
        tela = un.unidade_de_apresentacao(g)
        if tela == unidade:
            return m.group(0)
        casas = max(len(numero.split(",")[1]) if "," in numero else 0, un.casas_de_apresentacao(g, 2))
        try:
            valor = un.de_interna(un.ler_numero(numero), g, tela)
        except ValueError:                             # «1.500»: 1,5 ou 1500?
            return m.group(0)
        return f"{un.formatar_numero(valor, casas)} {tela}"
    return _VALOR_COM_UNIDADE.sub(trocar, texto)
