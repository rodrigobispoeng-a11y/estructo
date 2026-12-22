"""Cores da TELA dos editores de desenho e da prévia do detalhe (pedido do Eng. Rodrigo de 16/11/2026, com três
capturas de referência do escritório: viga V202, sapata S2 e pilar P3). Só a visualização: o DXF e o PDF da folha
seguem as camadas e as penas dos critérios.

Fundo preto e índices ACI:
- título do detalhe: vermelho (a linha da escala sob ele, branca); escala, títulos dos cortes, níveis e textos gerais: branco;
- linhas do gabarito (forma, contornos, estacas, lastro, marcas de corte): branco; eixos: azul;
- cotas e a faixa de distribuição dos estribos: verde; os comprimentos e a chamada da barra desenhada à parte
  (texto solto no nível das cotas): amarelo, menos no pilar; indicações e notas («PREVER ARRANQUES»): verde;
- ferro: ciano; ferro dentro do gabarito (estribos e grampos): magenta; textos dos ferros: amarelo;
- seção transversal: contorno branco, hachura sólida cinza e ferro em corte branco (viga); no pilar e na fundação,
  como nas capturas deles (P3 e P4 Lance 1): contorno branco (pontilhado no pilar), hachura marrom-escura e barras em corte vermelhas;
  no pilar, as chamadas das barras longitudinais e dos estribos na elevação («28 N1 ø 20 C=210») em verde;
- lastro (linhas e hachura) e hachura do terreno: vermelhos (sapata S2);
- fundações: o pilar com o contorno laranja; no bloco (B10) sem hachura, na sapata (S2) com a hachura marrom;
- muro de arrimo (referência de 16/11/2026): forma, cortina, bloco corrido e estacas brancos, sem hachura; barras
  cortadas vermelhas; ferro ciano, inclusive o de dentro da forma; textos dos ferros amarelos; a distribuição na cota
  e as chamadas verdes; marcas de nível amarelas.

A regra vai pelo nome do nível do documento (os detalhes do Estructo dão nomes estáveis) e pelo tipo do objeto.
"""
from __future__ import annotations

from estructo.desenho.estilos_cota import NOME_NIVEL_COTAS

VERMELHO, AMARELO, VERDE, CIANO, AZUL, MAGENTA, BRANCO = 1, 2, 3, 4, 5, 6, 7
CINZA_HACHURA = 251          # #505050: a hachura sólida da seção da viga
CINZA_SOLO = 8               # #808080: a hachura de solo do aterro do muro, como no DXF
MARROM_HACHURA = 28          # #260A00: a hachura do pilar (pilar e fundação)
LARANJA = 30                 # o contorno do pilar na planta da fundação
FUNDO = "#000000"

def _tem(nome: str, *chaves: str) -> bool:
    return any(k in nome for k in chaves)


def aci_na_tela(tipo_aplicacao: str, nome_nivel: str, objeto: str, texto: str = "") -> int:
    """Índice ACI do objeto na tela (0: não pinta, a hachura do pilar no bloco). `objeto`: "linha" (primitiva),
    "texto", "cota", "nivel" (anotação de nível), "hachura", "tabela" ou "ferro" (o traço da barra; a faixa e os
    textos do ferro: `cores_do_ferro`)."""
    n = (nome_nivel or "").strip().lower()
    tipo = (tipo_aplicacao or "").lower()
    if "igualado" in n or "fora do projeto" in n or "impossível dimensionar" in n or "não detalhada" in n \
            or "cabos não gerados" in n:
        return VERMELHO                                 # as tarjas «Elemento IGUALADO» (21/11/2026) e «IMPOSSÍVEL
                                                        # DIMENSIONAR» (07/12/2026)
    if n == NOME_NIVEL_COTAS.lower():
        return VERDE                                    # cotas no estilo dos detalhes: linha, tiques e texto (06/12/2026)
    if objeto == "hachura":
        if tipo == "muro" and _tem(n, "terreno", "aterro"):
            return CINZA_SOLO                           # a hachura de solo do aterro (16/11/2026)
        if _tem(n, "lastro", "magro", "terreno", "aterro"):
            return VERMELHO
        if tipo == "muro":
            return 0                                    # o muro sem hachura no concreto (referência do muro)
        if _tem(n, "pilar"):
            return 0 if tipo == "bloco" else MARROM_HACHURA        # 0: sem hachura (bloco)
        return CINZA_HACHURA
    if n in ("título", "titulo"):
        return BRANCO if "ESCALA" in texto.upper() else VERMELHO     # a escala sob o título é branca
    if objeto == "nivel" and tipo == "muro":
        return AMARELO                                  # as marcas «+200» e «0» do muro
    if objeto == "cota" or objeto == "nivel" and _tem(n, "cota"):
        return VERDE
    if objeto == "ferro":
        return MAGENTA if _tem(n, "estribo", "grampo") else CIANO
    if objeto == "tabela":
        return BRANCO
    if _tem(n, "cortad", "círculos das barras", "circulos das barras"):
        return BRANCO if tipo == "viga" else VERMELHO
    if objeto == "texto":
        if tipo == "muro" and "C/" in texto.upper() and "C=CORR" in texto.upper():
            return VERDE                                # a faixa do corrido do muro, como a distribuição na cota
        if _tem(n, "textos de armação", "textos de armacao", "rótulos", "rotulos"):
            return AMARELO
        if _tem(n, "indicações", "indicacoes", "notas"):
            return VERDE
        if _tem(n, "cota", "distribui"):
            if texto.strip().startswith("1:"):
                return BRANCO                           # a escala da vista («1:25»)
            # texto solto no nível das cotas: os comprimentos e a chamada da barra desenhada à parte (amarelos na
            # sapata S2 e no bloco B10); no pilar, as chamadas na elevação e na seção ficam verdes (P4 Lance 1);
            # texto sem número («PREVER ARRANQUES») é indicação, verde
            # «8 N2 C/12» na cota e a faixa do corrido do muro («17 N6 ø 6,3 C/12,5 C=CORR»): verdes
            distribuicao = "C/" in texto.upper() and ("C=" not in texto.upper() or "C=CORR" in texto.upper())
            if tipo not in ("pilar", "pilar_lance") and any(ch.isdigit() for ch in texto) and not distribuicao:
                return AMARELO
            return VERDE
        return BRANCO
    # linhas e polilinhas
    if _tem(n, "contorno"):
        # o gabarito, a forma do elemento, branco na tela (Eng. Rodrigo, 23/11/2026 12h42; antes saía verde pelo nome
        # «Contorno, cotas e textos» da viga); os traços da faixa nesse nível, verdes: `cor_da_linha_no_contorno`
        return BRANCO
    if _tem(n, "lastro", "magro"):
        return VERMELHO                                 # o lastro sob a sapata (S2)
    if _tem(n, "cota", "distribui"):
        return VERDE
    if _tem(n, "costela"):
        return CIANO                                    # a 2ª linha da armadura lateral, ciano e tracejada (22/11/2026)
    if _tem(n, "gabarito"):
        return CINZA_SOLO                               # os estribos dentro da viga, cinza (18/11/2026)
    if tipo in ("sapata", "bloco") and _tem(n, "estribo", "ferro", "barra", "armadura"):
        return CIANO                                    # sapatas e blocos: ferro ciano em tudo, cortes inclusive (24/11/2026)
    if _tem(n, "estribo", "grampo") or _tem(n, "na seção", "na secao") and tipo != "muro":
        return MAGENTA                                  # no muro, a barra dentro da forma fica ciano
    if _tem(n, "eixo") and not _tem(n, "estaca"):
        return AZUL
    if _tem(n, "arranque"):
        return BRANCO
    if _tem(n, "armadura", "ferro", "barra"):
        return CIANO
    if _tem(n, "pilar no corte"):
        return BRANCO                                   # o pilar no corte, branco como a forma (24/11/2026)
    if _tem(n, "pilar") and tipo not in ("pilar", "pilar_lance"):
        return LARANJA                                  # o pilar na planta da fundação (B10 e S2)
    return BRANCO


def texto_da_cota_na_tela(texto: str) -> int:
    """Cor do texto de uma cota na tela dos detalhes: verde como a linha (estilo de cota dos detalhes, Eng. Rodrigo,
    06/12/2026: «linha contínua, texto verde, tick inclinado a 45°»; antes a medida saía branca e só a distribuição
    na cota, «2x14 N1 C/15» do muro e «8 N2 C/12» da viga, verde)."""
    return VERDE


def cores_do_ferro(tipo_aplicacao: str, nome_nivel: str) -> tuple[int, int, int]:
    """(barra, faixa de distribuição, textos) do objeto ferro: ciano ou magenta, verde e amarelo."""
    return aci_na_tela(tipo_aplicacao, nome_nivel, "ferro"), VERDE, AMARELO


def pontilhado_na_tela(tipo_aplicacao: str, nome_nivel: str, objeto: str) -> bool:
    """O contorno da seção do pilar no detalhe do pilar sai pontilhado (P4 Lance 1, 16/11/2026)."""
    if objeto == "linha" and (tipo_aplicacao or "").lower() == "escada" and \
            "projeção dos degraus" in (nome_nivel or "").lower():
        return True                                     # D-543: degraus atrás da viga do balanço (23/11/2026)
    return (tipo_aplicacao or "").lower() in ("pilar", "pilar_lance") and objeto == "linha" and \
        "pilar" in (nome_nivel or "").lower()


def tracejado_na_tela(tipo_aplicacao: str, nome_nivel: str, objeto: str) -> bool:
    """A costela da armadura lateral da viga sai tracejada na tela, como na plotagem (pedido de 22/11/2026)."""
    return objeto == "linha" and "costela" in (nome_nivel or "").lower()


def so_na_prancha(tipo_aplicacao: str, nome_nivel: str, e_tabela: bool, inserida: bool = False) -> bool:
    """Objetos que a tela dos editores e a prévia não mostram, porque só saem na emissão da prancha: a tabela de
    ferros, o resumo e as notas ao lado do detalhe (pedido do Eng. Rodrigo de 16/11/2026, captura da S3, estendido
    no mesmo dia a todos os detalhes). Continuam no documento: a prancha usa as tabelas com «Relação por elemento»
    e as notas com «Notas de cada detalhe» (`folha.na_folha`). Vale para o detalhe de um elemento (com aplicação);
    no desenho livre, a tabela que o usuário insere pelo botão do editor continua na tela. A tabela que o usuário
    insere no detalhe de um elemento (`inserida`, fora dos objetos gerados pela aplicação) também aparece na tela, para
    ser vista e movida (pedido do Eng. Rodrigo, 23/11/2026)."""
    if not (tipo_aplicacao or "").strip():
        return False
    if e_tabela and inserida:
        return False
    return e_tabela or (nome_nivel or "").strip().lower().startswith("nota")


def traco_de_faixa(pontos, pontas_das_faixas, tolerancia: float) -> bool:
    """A linha (pontos, m) passa por uma ponta de faixa de distribuição (o traço de chamada da faixa, que fica verde
    mesmo no nível do contorno)."""
    import math
    pts = [tuple(map(float, q)) for q in pontos]
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        m2 = dx * dx + dy * dy
        for p in pontas_das_faixas:
            t = 0.0 if m2 <= 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / m2))
            if math.dist(p, (a[0] + t * dx, a[1] + t * dy)) <= tolerancia:
                return True
    return False


def _cruzam(a, b, c, d, tol: float) -> bool:
    """Os trechos ab e cd se tocam (com tolerância)."""
    import math

    def dist(p, q, r):
        dx, dy = r[0] - q[0], r[1] - q[1]
        m2 = dx * dx + dy * dy
        t = 0.0 if m2 <= 0 else max(0.0, min(1.0, ((p[0] - q[0]) * dx + (p[1] - q[1]) * dy) / m2))
        return math.dist(p, (q[0] + t * dx, q[1] + t * dy))

    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if lado(a, b, c) * lado(a, b, d) < 0 and lado(c, d, a) * lado(c, d, b) < 0:
        return True
    return min(dist(a, c, d), dist(b, c, d), dist(c, a, b), dist(d, a, b)) <= tol


def traco_de_cota(pontos, linhas_de_cota, tolerancia: float) -> bool:
    """A linha (tique ou chamada) cruza ou toca uma linha de cota (`linhas_de_cota`: listas de pontos): no nível do
    contorno, ela é parte da cota e fica verde."""
    pts = [tuple(map(float, q)) for q in pontos]
    for linha in linhas_de_cota:
        qs = [tuple(map(float, q)) for q in linha]
        for a, b in zip(pts, pts[1:]):
            for c, d in zip(qs, qs[1:]):
                if _cruzam(a, b, c, d, tolerancia):
                    return True
    return False
