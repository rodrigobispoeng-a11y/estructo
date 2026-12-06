"""Tabela de ferros e resumo de aço no modelo do escritório (pedido do Eng. Rodrigo, 14/11/2026 03h10 UTC). Sem Qt.

Módulo único de desenho da tabela para todos os elementos (vigas, lajes, pilares, fundações, escadas, muros,
contenções, protensão): as frentes montam os blocos (título do elemento e as linhas de `ferros.LinhaTabela`) e o
resumo (`ferros.Resumo`) e chamam `desenho`. O desenho reproduz o DXF de referência do escritório (tabela de ferros
de vigas do TQS, guardado só na pasta privada do projeto, nunca no repositório), com as medidas medidas nele,
convertidas para mm de papel:

- Tabela: largura 110 mm; colunas de 0 / 11,5 / 29,5 / 43,3 / 61,4 / 75,2 / 91,3 / 110 mm. Cabeçalho de 13,12 mm:
  AÇO, POS, BIT, QUANT e COMPRIMENTO (com UNIT e TOTAL embaixo, separados por uma linha a 4,38 mm do topo, só sob
  COMPRIMENTO), e as unidades mm, cm, cm. A primeira coluna (11,5 mm) só aparece nas linhas dos ferros: no cabeçalho
  AÇO ocupa 0–29,5.
- Cada elemento: linha cheia em cima, faixa do título de 4,38 mm com o nome na esquerda, linha embaixo do título da
  coluna 11,5 até o fim, e uma linha de 3,5 mm por posição, sem linha horizontal entre as posições.
- Resumo, 10 mm abaixo da tabela: título «RESUMO DE AÇO» (4,38 mm), cabeçalho de 8,75 mm (AÇO, BIT, COMPR, PESO e
  as unidades mm, m, kgf), colunas 0 / 27,2 / 43,3 / 76,65 / 110 mm, uma linha de 3,5 mm por aço e bitola e uma
  faixa de 4,38 mm por aço com «Peso Total <aço> = <peso> kgf».
- Textos em Romans: cabeçalho, títulos e totais com 2,5 mm; valores e unidades com 2,0 mm, com a bitola em ponto
  decimal (12.5) como no modelo.
- Alinhamento (pedido do Eng. Rodrigo, 21/11/2026, vale para todas as tabelas de ferro): todo texto de cabeçalho,
  unidade e valor centralizado na horizontal na sua coluna; «RESUMO DE AÇO» centralizado na largura da tabela; o nome
  do elemento começa junto da borda esquerda (0,96 mm), medido com a largura real da Romans (a estimativa por
  caractere era curta para maiúsculas e o nome saía da borda). Só as linhas «Peso Total» seguem o modelo.
"""
from __future__ import annotations

from estructo.desenho import ferros as fe
from estructo.desenho.relacao_ferros import DesenhoTabela

LARGURA_MM = 110.0
COLUNAS_MM = (0.0, 11.5, 29.5, 43.3, 61.4, 75.2, 91.3, 110.0)
COLUNAS_RESUMO_MM = (0.0, 27.2, 43.3, 76.65, 110.0)
CABECALHO_MM = 13.12
SUBLINHA_COMPRIMENTO_MM = 4.38
TITULO_MM = 4.38              # faixa do nome do elemento, do título do resumo e de cada «Peso Total»
LINHA_MM = 3.5
CABECALHO_RESUMO_MM = 8.75
SEPARACAO_RESUMO_MM = 10.0
TEXTO_GRANDE_MM = 2.5         # cabeçalho, títulos e totais
TEXTO_MM = 2.0                # valores e unidades
BASE_TITULO_MM = 3.44         # do topo da faixa até a base do texto de 2,5 mm
BASE_VALOR_MM = 2.75          # do topo da linha até a base do valor
BASE_BITOLA_MM = 2.69         # a bitola sai 0,06 mm acima dos outros valores no modelo
LARGURA_CARACTERE = 0.78      # Romans: avanço do caractere / altura (o mesmo de cotas.py), campos de largura fixa

# (texto, início e fim da coluna, base a partir do topo do cabeçalho, altura), em mm de papel; texto no meio da coluna
TEXTOS_CABECALHO = (("AÇO", 0.0, 29.5, 3.44, 2.5), ("POS", 29.5, 43.3, 3.44, 2.5), ("BIT", 43.3, 61.4, 3.44, 2.5),
                    ("QUANT", 61.4, 75.2, 3.44, 2.5), ("COMPRIMENTO", 75.2, 110.0, 3.44, 2.5),
                    ("UNIT", 75.2, 91.3, 7.81, 2.5), ("TOTAL", 91.3, 110.0, 7.81, 2.5), ("mm", 43.3, 61.4, 12.19, 2.0),
                    ("cm", 75.2, 91.3, 12.19, 2.0), ("cm", 91.3, 110.0, 12.19, 2.0))
TITULO_RESUMO = ("RESUMO DE AÇO", 0.0, 110.0, 3.44, 2.5)
TEXTOS_CABECALHO_RESUMO = (("AÇO", 0.0, 27.2, 3.44, 2.5), ("BIT", 27.2, 43.3, 3.44, 2.5),
                           ("COMPR", 43.3, 76.65, 3.40, 2.5), ("PESO", 76.65, 110.0, 3.40, 2.5),
                           ("mm", 27.2, 43.3, 8.18, 2.0), ("m", 43.3, 76.65, 7.71, 2.0),
                           ("kgf", 76.65, 110.0, 7.71, 2.0))
X_TITULO_ELEMENTO = 0.96          # mm: início do nome do elemento, junto da borda esquerda
X_PESO_TOTAL, X_PESO_TOTAL_VALOR = 2.93, 76.57


def _linha(pontos):
    from estructo.desenho.detalhes_tipicos import Primitiva
    return Primitiva("Linha", list(pontos))


def _texto_esquerda(textos, texto, x, y_base, altura, k=1.0):
    """Texto com a inserção à esquerda em x (o desenho guarda o meio da base); `k` leva mm de papel ao desenho."""
    from estructo.desenho.ferro_desenho import _texto
    textos.append(_texto(texto, (x + len(texto) * LARGURA_CARACTERE * altura / 2.0 * k, y_base), 0.0, altura))


def _centro(textos, texto, x_ini, x_fim, y_base, altura):
    """Texto centralizado entre x_ini e x_fim (o desenho guarda o meio da base, então a inserção é o meio)."""
    from estructo.desenho.ferro_desenho import _texto
    textos.append(_texto(str(texto), ((x_ini + x_fim) / 2.0, y_base), 0.0, altura))


def _texto_a_partir(textos, texto, x, y_base, altura, k=1.0):
    """Texto que começa em x, com a largura real da Romans (o desenho guarda o meio da base)."""
    from estructo.desenho.ferro_desenho import _texto
    from estructo.desenho.fonte_romans import largura_do_texto
    texto = str(texto)
    textos.append(_texto(texto, (x + largura_do_texto(texto, altura) / 2.0 * k, y_base), 0.0, altura))


def _campo(textos, valor, x, formato, y_base, altura, k=1.0):
    """Valor no campo de largura fixa: o fim do campo é x + n × avanço; o texto sem os espaços termina ali."""
    cheio = formato.format(valor)
    fim = x + len(cheio) * LARGURA_CARACTERE * altura * k
    visivel = cheio.strip()
    _texto_esquerda(textos, visivel, fim - len(visivel) * LARGURA_CARACTERE * altura * k, y_base, altura, k)


def altura_tabela_mm(blocos) -> float:
    return CABECALHO_MM + sum((TITULO_MM if titulo else 0.0) + LINHA_MM * len(linhas) for titulo, linhas in blocos)


def altura_resumo_mm(r: fe.Resumo) -> float:
    return TITULO_MM + CABECALHO_RESUMO_MM + LINHA_MM * len(r.linhas) + TITULO_MM * len(r.total_por_aco)


def _ordem_aco(r: fe.Resumo) -> list[str]:
    """Os aços na ordem em que aparecem no resumo (bitola crescente, como no modelo: 60A ø5 antes de 50A)."""
    vistos = []
    for l in r.linhas:
        if l.aco not in vistos:
            vistos.append(l.aco)
    return vistos


def linhas_resumo(r: fe.Resumo) -> list:
    """As linhas do resumo em bitola crescente e, na mesma bitola, por aço; a treliça (sem bitola, lajes treliçadas)
    primeiro, como no resumo da prancha 016 do escritório."""
    return sorted(r.linhas, key=lambda l: (bool(l.bitola), float(l.bitola) if l.bitola else 0.0, l.aco))


def desenho_tabela(blocos, origem, escala: float) -> DesenhoTabela:
    """A tabela de ferros: `blocos` é uma lista de (título do elemento, [ferros.LinhaTabela]); `origem` é o canto de
    cima à esquerda (m) e o desenho sai na escala 1:`escala` (1000 = mm de papel)."""
    k = escala / 1000.0
    x0, y0 = origem
    X = lambda x: x0 + x * k                       # noqa: E731
    Y = lambda y: y0 - y * k                       # noqa: E731
    linhas, textos = [], []
    xs = COLUNAS_MM
    # cabeçalho
    linhas.append(_linha([(X(0), Y(0)), (X(LARGURA_MM), Y(0))]))
    for x in (0.0, 29.5, 43.3, 61.4, 75.2, LARGURA_MM):
        linhas.append(_linha([(X(x), Y(0)), (X(x), Y(CABECALHO_MM))]))
    linhas.append(_linha([(X(75.2), Y(SUBLINHA_COMPRIMENTO_MM)), (X(LARGURA_MM), Y(SUBLINHA_COMPRIMENTO_MM))]))
    linhas.append(_linha([(X(91.3), Y(SUBLINHA_COMPRIMENTO_MM)), (X(91.3), Y(CABECALHO_MM))]))
    for texto, a, b, base, h in TEXTOS_CABECALHO:
        _centro(textos, texto, X(a), X(b), Y(base), h)
    y = CABECALHO_MM
    for titulo, posicoes in blocos:
        linhas.append(_linha([(X(0), Y(y)), (X(LARGURA_MM), Y(y))]))
        if titulo:
            for x in (0.0, LARGURA_MM):
                linhas.append(_linha([(X(x), Y(y)), (X(x), Y(y + TITULO_MM))]))
            _texto_a_partir(textos, titulo, X(X_TITULO_ELEMENTO), Y(y + BASE_TITULO_MM), TEXTO_GRANDE_MM, k)
            y += TITULO_MM
            linhas.append(_linha([(X(xs[1]), Y(y)), (X(LARGURA_MM), Y(y))]))
        for l in posicoes:
            for x in xs:
                linhas.append(_linha([(X(x), Y(y)), (X(x), Y(y + LINHA_MM))]))
            valores = (l.aco, l.pos, l.bitola, l.quantidade, l.comprimento_unit_cm, l.comprimento_total_cm)
            for j, v in enumerate(valores):
                base = BASE_BITOLA_MM if j == 2 else BASE_VALOR_MM
                _centro(textos, v, X(xs[j + 1]), X(xs[j + 2]), Y(y + base), TEXTO_MM)
            y += LINHA_MM
    linhas.append(_linha([(X(0), Y(y)), (X(LARGURA_MM), Y(y))]))
    return DesenhoTabela(linhas, textos)


def desenho_resumo(r: fe.Resumo, origem, escala: float) -> DesenhoTabela:
    """O resumo de aço com o canto de cima à esquerda em `origem` (m), na escala 1:`escala`. Comprimento em m e peso
    em kgf inteiros; o total de cada aço é a soma exata arredondada uma vez (`ferros.texto_resumo`)."""
    k = escala / 1000.0
    x0, y0 = origem
    X = lambda x: x0 + x * k                       # noqa: E731
    Y = lambda y: y0 - y * k                       # noqa: E731
    linhas, textos = [], []
    xs = COLUNAS_RESUMO_MM
    corpo = linhas_resumo(r)
    acos = _ordem_aco(fe.Resumo(tuple(corpo), r.total_por_aco, r.perdas))
    y_cab = TITULO_MM
    y_corpo = y_cab + CABECALHO_RESUMO_MM
    y_fim = y_corpo + LINHA_MM * len(corpo)
    fundo = y_fim + TITULO_MM * len(acos)
    for y in (0.0, y_cab, y_corpo, y_fim) + tuple(y_fim + TITULO_MM * (i + 1) for i in range(len(acos))):
        linhas.append(_linha([(X(0), Y(y)), (X(LARGURA_MM), Y(y))]))
    for x in (0.0, LARGURA_MM):
        linhas.append(_linha([(X(x), Y(0)), (X(x), Y(fundo))]))
    for x in xs[1:-1]:
        linhas.append(_linha([(X(x), Y(y_cab)), (X(x), Y(y_fim))]))
    texto, a, b, base, h = TITULO_RESUMO
    _centro(textos, texto, X(a), X(b), Y(base), h)
    for texto, a, b, base, h in TEXTOS_CABECALHO_RESUMO:
        _centro(textos, texto, X(a), X(b), Y(y_cab + base), h)
    for i, l in enumerate(corpo):
        y = y_corpo + LINHA_MM * i
        valores = (l.aco, l.bitola, round(l.comprimento_m), round(l.peso_kgf))
        for j, v in enumerate(valores):
            _centro(textos, v, X(xs[j]), X(xs[j + 1]), Y(y + (BASE_BITOLA_MM if j == 1 else BASE_VALOR_MM)), TEXTO_MM)
    for i, aco in enumerate(acos):
        y = y_fim + TITULO_MM * i + BASE_TITULO_MM
        _texto_esquerda(textos, f"Peso Total{aco:>11} =", X(X_PESO_TOTAL), Y(y), TEXTO_GRANDE_MM, k)
        _campo(textos, f"{round(r.total_por_aco[aco]):>8} kgf", X(X_PESO_TOTAL_VALOR), "{}", Y(y), TEXTO_GRANDE_MM, k)
    return DesenhoTabela(linhas, textos)


def desenho(blocos, resumo: fe.Resumo | None, origem, escala: float) -> DesenhoTabela:
    """Tabela de ferros e, 10 mm abaixo, o resumo de aço (sem blocos, só o resumo; sem resumo, só a tabela)."""
    saida = DesenhoTabela([], [])
    y = origem[1]
    if blocos:
        t = desenho_tabela(blocos, origem, escala)
        saida.linhas += t.linhas
        saida.textos += t.textos
        y -= (altura_tabela_mm(blocos) + SEPARACAO_RESUMO_MM) * escala / 1000.0
    if resumo is not None and resumo.linhas:
        t = desenho_resumo(resumo, (origem[0], y), escala)
        saida.linhas += t.linhas
        saida.textos += t.textos
    return saida


def dividir_em_colunas(blocos, altura_max_mm: float) -> list[list]:
    """Tabela dupla (pedido do Eng. Rodrigo, 05/12/2026, com o exemplo «P1 Lance 3 … P20 Lance 3»): os blocos em
    colunas, na ordem, cada coluna com o seu cabeçalho e no máximo `altura_max_mm` de altura; o elemento nunca se
    divide entre duas colunas (um elemento mais alto que a coluna fica sozinho nela)."""
    colunas: list[list] = [[]]
    for b in blocos:
        atual = colunas[-1]
        if atual and altura_tabela_mm(atual + [b]) > altura_max_mm + 1e-9:
            colunas.append([b])
        else:
            atual.append(b)
    return [c for c in colunas if c]


def desenho_em_colunas(colunas, resumo: fe.Resumo | None, origem, escala: float) -> DesenhoTabela:
    """As colunas da tabela lado a lado, encostadas (a borda de uma é a da outra, como no exemplo), a partir do canto
    de cima à esquerda `origem`, e o resumo 10 mm abaixo da coluna mais alta, centrado na largura de todas."""
    k = escala / 1000.0
    saida = DesenhoTabela([], [])
    for i, col in enumerate(colunas):
        t = desenho_tabela(col, (origem[0] + i * LARGURA_MM * k, origem[1]), escala)
        saida.linhas += t.linhas
        saida.textos += t.textos
    if resumo is not None and resumo.linhas:
        alto = max((altura_tabela_mm(c) for c in colunas), default=-SEPARACAO_RESUMO_MM)
        x = origem[0] + (len(colunas) - 1) * LARGURA_MM * k / 2.0
        t = desenho_resumo(resumo, (x, origem[1] - (alto + SEPARACAO_RESUMO_MM) * k), escala)
        saida.linhas += t.linhas
        saida.textos += t.textos
    return saida
