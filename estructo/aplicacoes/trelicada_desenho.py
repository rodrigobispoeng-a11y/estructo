"""Fatia 5 de lajes (22/11/2026): planta de montagem das lajes treliçadas e as tabelas de vigotas e de enchimentos.
Sem Qt.

Arranjo pelos exemplos do TQS (`REF-TQS/DXF EXEMPLOS/L_3_11_Planta_de_montagem_de_trelicadas.DXF` e
`L_3_10_Tabela_de_vigotas_trelicadas.DXF`, fora do repositório; inventário em `privado/dxf-exemplos-tqs-inventario.txt`),
até chegar a prancha do escritório (D-449):

- planta de montagem: a forma do pavimento ao fundo (como as plantas de armação, `laje_desenho._forma`), cada vigota
  em planta com a largura da base, do apoio numa viga ao apoio na outra (LapE + Liv + LapD), o tipo dela («VT1A»)
  ao lado, paralelo à vigota, e os enchimentos (blocos) da laje em linha fina; nome e espessura da laje
  «L1» e «h=16» dentro do bloco do meio, entre duas vigotas;
- tabela de vigotas (colunas do L_3_10): Laje, Vigota, No, LapE, Liv, LapD, Ltot, Treliça, Unit, Total e a armadura
  adicional No, ø, DE, DD, Unit, Total (cm; Total = vigotas × barras × Unit);
- tabela de enchimentos: por laje, o enchimento, as medidas em planta e a quantidade (os cortados à parte).

Coordenadas: as do modelo (m), em 1:E; as tabelas em mm de papel × E.
"""
from __future__ import annotations

from collections import Counter

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.fonte_romans import largura_do_texto

N_VIGOTA, N_TIPO_VIGOTA, N_ENCHIMENTO, N_TABELA, N_TABELA_TEXTO = 245, 246, 248, 230, 231
NIVEIS_MONTAGEM = ld.NIVEIS + ((N_VIGOTA, "Vigotas treliçadas"), (N_TIPO_VIGOTA, "Tipos das vigotas"),
                               (N_ENCHIMENTO, "Enchimentos"))
NIVEIS_TABELA = ((N_TABELA, "Linhas da tabela"), (N_TABELA_TEXTO, "Textos da tabela"), (ld.N_TITULO, "Título"))
TIPO_MONTAGEM = TIPO_TABELA = "armadura_laje"     # o formato (montagem, tabela) fica em `aplicacao`
TEXTO_MM, TIPO_VIGOTA_MM, LINHA_MM = 2.0, 2.0, 4.5
TITULO_TABELA_MM = 2.5

# colunas da tabela de vigotas (L_3_10): (cabeçalho, unidade, largura em mm de papel)
COLUNAS_VIGOTAS = (("Laje", "", 12), ("Vigota", "", 14), ("No", "", 9), ("LapE", "cm", 10), ("Liv", "cm", 11),
                   ("LapD", "cm", 10), ("Ltot", "cm", 11), ("Treliça", "", 18), ("Unit", "cm", 11),
                   ("Total", "cm", 13), ("No", "", 8), ("%%c", "mm", 10), ("DE", "cm", 9), ("DD", "cm", 9),
                   ("Unit", "cm", 11), ("Total", "cm", 13))
GRUPOS_VIGOTAS = (("Dados", 0, 3), ("Vãos / Apoios", 3, 7), ("Armação Treliçada", 7, 10),
                  ("Armadura Adicional (1)", 10, 16))
NOTA_VIGOTAS = "(1) CA-50, uma por vigota salvo indicação, prolongada 10ø além de cada ponta da vigota"
COLUNAS_ENCHIMENTOS = (("Laje", 12), ("Enchimento", 30), ("Altura", 12), ("Largura", 14), ("Comprimento", 20),
                       ("Quant.", 12))


def _linha(nivel, a, b):
    return dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Linha", [tuple(a), tuple(b)]))


def _posicao_do_tipo(tr, cubetas, fracao: float = 0.25) -> float:
    """Coordenada ao longo das vigotas onde vai o tipo («VT1A», a um quarto do vão livre) ou o nome da laje (no meio):
    com enchimentos, no meio do bloco mais próximo dali, para o texto não cruzar as juntas dos blocos."""
    f0, f1 = tr.painel.faces(tr.direcao)
    alvo = f0 + (f1 - f0) * fracao
    k = 0 if tr.direcao == "x" else 1
    meios = [(min(q[k] for q in c.contorno) + max(q[k] for q in c.contorno)) / 2 for c in cubetas]
    return min(meios, key=lambda u: abs(u - alvo)) if meios else alvo


def _vigota_em_planta(objetos, tr, tipo, coord: float, base: float, mm: float, u_tipo: float) -> None:
    """A vigota como retângulo da base (largura `base`), de ponta a ponta, e o tipo ao lado, paralelo a ela, centrado
    em `u_tipo`."""
    p = tr.painel
    f0, f1 = p.faces(tr.direcao)
    a, b = f0 - tipo.lap_e / 100.0, f1 + tipo.lap_d / 100.0
    h = base / 2

    def pt(u, v):
        return (u, v) if tr.direcao == "x" else (v, u)

    cont = [pt(a, coord - h), pt(b, coord - h), pt(b, coord + h), pt(a, coord + h)]
    objetos.append(dd.ObjetoDesenho(nivel=N_VIGOTA, primitiva=Primitiva("Polilinha", cont, fechada=True)))
    larg = largura_do_texto(tipo.nome, TIPO_VIGOTA_MM) * mm
    meio = u_tipo - larg / 2
    # ao lado da vigota, 0,5 mm afastado da linha (texto nunca sobre a linha), em cima (x) ou à esquerda (y)
    if tr.direcao == "x":
        objetos.append(ld._texto(N_TIPO_VIGOTA, tipo.nome, (meio, coord + h + 0.5 * mm), TIPO_VIGOTA_MM))
    else:
        objetos.append(ld._texto(N_TIPO_VIGOTA, tipo.nome, (coord - h - 0.5 * mm, meio), TIPO_VIGOTA_MM, 90.0))


def documento_montagem(edificio, pavimento, processadas: list, escala: int = ld.E,
                       titulos_forma: bool = True) -> dd.DocumentoDesenho:
    """Planta de montagem das lajes treliçadas `processadas` (`LajeProcessada` com `trelicada`) do `pavimento`."""
    from estructo.modelo.enchimentos import base_da_vigota
    mm = escala / 1000.0
    objetos: list = []
    rotulos_viga: list = []
    ld._forma(objetos, edificio, pavimento.id, mm, titulos_forma, rotulos_viga)
    xs, ys = [], []
    for lp in processadas:
        tr, p = lp.trelicada, lp.painel
        xs += [p.x0, p.x1]
        ys += [p.y0, p.y1]
        laje = next((x for x in pavimento.lajes if x.id == lp.laje_id), None)
        base = base_da_vigota(laje.nervura.forma) if laje is not None and laje.nervura is not None else 0.12
        for c in lp.cubetas:
            objetos.append(dd.ObjetoDesenho(nivel=N_ENCHIMENTO, primitiva=Primitiva(
                "Polilinha", [tuple(q) for q in c.contorno], fechada=True)))
        u_tipo = _posicao_do_tipo(tr, lp.cubetas)
        for tipo in tr.tipos:
            for coord in tipo.coords:
                _vigota_em_planta(objetos, tr, tipo, coord, base, mm, u_tipo)
        # nome e, logo abaixo, a espessura, dentro do bloco do meio entre as duas vigotas do meio (o texto não cruza
        # as linhas das vigotas nem as juntas dos blocos)
        cs = sorted(v.coord for v in tr.vigotas)
        k = max(len(cs) // 2, 1)
        meio_t = (cs[k - 1] + cs[k]) / 2 if len(cs) > 1 else cs[0] + tr.secao.intereixo / 2
        meio_u = _posicao_do_tipo(tr, lp.cubetas, 0.5)
        s = tr.secao
        texto = f"h={round(s.h * 100)}"          # a composição (12+4) fica na tabela de vigotas e na forma
        w_nome, w_dim = largura_do_texto(lp.nome, ld.NOME_MM) * mm, largura_do_texto(texto, ld.DIM_MM) * mm
        alto = (ld.NOME_MM + 0.6 + ld.DIM_MM) * mm
        if tr.direcao == "x":
            y_dim = meio_t - alto / 2
            objetos.append(ld._texto(ld.N_NOME, lp.nome, (meio_u - w_nome / 2, y_dim + (ld.DIM_MM + 0.6) * mm),
                                     ld.NOME_MM))
            objetos.append(ld._texto(ld.N_NOME, texto, (meio_u - w_dim / 2, y_dim), ld.DIM_MM))
        else:
            x_dim = meio_t + alto / 2
            objetos.append(ld._texto(ld.N_NOME, lp.nome, (x_dim - (ld.DIM_MM + 0.6) * mm, meio_u - w_nome / 2),
                                     ld.NOME_MM, 90.0))
            objetos.append(ld._texto(ld.N_NOME, texto, (x_dim, meio_u - w_dim / 2), ld.DIM_MM, 90.0))
    ld._deslocar_titulos_das_vigas(objetos, rotulos_viga, [], escala, mm)
    nome = f"{pavimento.nome} - Planta de montagem das lajes treliçadas"
    if xs:
        y1 = max(ys)
        for o in objetos:
            if o.primitiva is not None:
                y1 = max([y1] + [q[1] for q in o.primitiva.pontos])
            elif o.anotacao is not None:
                y1 = max(y1, o.anotacao.pontos[0][1] + o.anotacao.altura_texto * mm)
        base_escala = y1 + ld.ESPACO_TITULO_MM * mm
        objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{escala})", (min(xs), base_escala), ld.ESCALA_MM))
        objetos.append(ld._texto(ld.N_TITULO, nome, (min(xs), base_escala + 2.2 * ld.ESCALA_MM * mm), ld.TITULO_MM))
    doc = dd.DocumentoDesenho(tipo=TIPO_MONTAGEM, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS_MONTAGEM], objetos=objetos)
    doc.aplicacao = {"tipo": ld.TIPO, "formato": "montagem", "escala": escala,
                     "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos]}
    return doc


def linhas_vigotas(processadas: list) -> list[tuple]:
    """As linhas da tabela de vigotas (valores já em texto), na ordem das lajes e dos tipos."""
    saida = []
    for lp in processadas:
        for i, t in enumerate(lp.trelicada.tipos):
            n, phi = t.adicional
            q = t.quantidade
            adic = (str(n), f"{phi:g}", str(t.prolongamento), str(t.prolongamento), str(t.adicional_unit),
                    str(q * n * t.adicional_unit)) if n else ("", "", "", "", "", "")
            saida.append((lp.nome if i == 0 else "", t.nome, str(q), str(t.lap_e), str(t.liv), str(t.lap_d),
                          str(t.ltot), t.trelica, str(t.ltot), str(q * t.ltot)) + adic)
    return saida


def linhas_enchimentos(processadas: list) -> list[tuple]:
    """Por laje: (laje, enchimento, altura, largura, comprimento, quantidade), em cm; os blocos cortados ficam em linhas
    próprias (medida em planta diferente)."""
    saida = []
    for lp in processadas:
        tr = lp.trelicada
        cont = Counter()
        for c in lp.cubetas:
            xs = [q[0] for q in c.contorno]
            ys = [q[1] for q in c.contorno]
            dx, dy = max(xs) - min(xs), max(ys) - min(ys)
            larg, comp = (dy, dx) if tr.direcao == "x" else (dx, dy)    # largura: transversal às vigotas
            cont[(c.forma or "", round(larg * 100, 1), round(comp * 100, 1))] += 1
        altura = round((tr.secao.h - tr.secao.hf) * 100, 1)
        for i, ((forma, larg, comp), q) in enumerate(sorted(cont.items(), key=lambda kv: (-kv[1], kv[0]))):
            saida.append((lp.nome if i == 0 else "", forma, f"{altura:g}", f"{larg:g}", f"{comp:g}", str(q)))
    return saida


def _tabela(objetos, titulo, grupos, colunas, unidades, linhas, origem, mm, nota="") -> None:
    """Tabela com bordas, título acima e (opcional) uma nota abaixo; `colunas` = [(texto, largura_mm)]."""
    x0, y0 = origem
    larguras = [w for _t, w in colunas]
    total = sum(larguras)
    xs = [x0]
    for w in larguras:
        xs.append(xs[-1] + w * mm)
    objetos.append(ld._texto(ld.N_TITULO, titulo, (x0, y0 + 1.5 * mm), TITULO_TABELA_MM))

    def centrado(texto, xa, xb, y_base, h=TEXTO_MM):
        if not texto:
            return
        w = largura_do_texto(texto.replace("%%c", "ø"), h) * mm
        objetos.append(ld._texto(N_TABELA_TEXTO, texto.replace("%%c", "ø"), ((xa + xb) / 2 - w / 2, y_base), h))

    y = y0
    cab = []
    if grupos:
        cab.append("grupos")
    cab.append("nomes")
    if unidades:
        cab.append("unidades")
    n_linhas = len(cab) + len(linhas)
    y_fim = y0 - n_linhas * LINHA_MM * mm
    objetos.append(_linha(N_TABELA, (x0, y0), (x0 + total * mm, y0)))
    objetos.append(_linha(N_TABELA, (x0, y_fim), (x0 + total * mm, y_fim)))
    k = 0
    for parte in cab:
        yb = y - LINHA_MM * mm
        base = yb + (LINHA_MM - TEXTO_MM) / 2 * mm
        if parte == "grupos":
            for texto, i, j in grupos:
                centrado(texto, xs[i], xs[j], base)
        elif parte == "nomes":
            for i, (t, _w) in enumerate(colunas):
                centrado(t, xs[i], xs[i + 1], base)
        else:
            for i, u in enumerate(unidades):
                centrado(u, xs[i], xs[i + 1], base)
        y = yb
        k += 1
        objetos.append(_linha(N_TABELA, (x0, y), (x0 + total * mm, y)))
    for linha in linhas:
        yb = y - LINHA_MM * mm
        for i, t in enumerate(linha):
            centrado(t, xs[i], xs[i + 1], yb + (LINHA_MM - TEXTO_MM) / 2 * mm)
        y = yb
    # verticais: as dos grupos atravessam tudo; as internas começam abaixo da linha dos grupos
    y_nomes = y0 - (LINHA_MM * mm if grupos else 0.0)
    bordas_grupo = {i for _t, i, _j in grupos} | {j for _t, _i, j in grupos} if grupos else set()
    for i, x in enumerate(xs):
        topo = y0 if (i in (0, len(xs) - 1) or i in bordas_grupo) else y_nomes
        objetos.append(_linha(N_TABELA, (x, topo), (x, y_fim)))
    if nota:
        objetos.append(ld._texto(N_TABELA_TEXTO, nota, (x0, y_fim - (1.5 + TEXTO_MM) * mm), TEXTO_MM))


def documento_tabelas(pavimento, processadas: list, escala: int = ld.E) -> dd.DocumentoDesenho:
    """A tabela de vigotas treliçadas e, abaixo, a de enchimentos das lajes `processadas` do `pavimento`."""
    mm = escala / 1000.0
    objetos: list = []
    lv = linhas_vigotas(processadas)
    _tabela(objetos, "Tabela de Vigotas Treliçadas", GRUPOS_VIGOTAS, [(t, w) for t, _u, w in COLUNAS_VIGOTAS],
            [u for _t, u, _w in COLUNAS_VIGOTAS], lv, (0.0, 0.0), mm, NOTA_VIGOTAS)
    le = linhas_enchimentos(processadas)
    if le:
        y = -((3 + len(lv)) * LINHA_MM + 2 * TEXTO_MM + 14.0) * mm
        _tabela(objetos, "Tabela de Enchimentos", (), list(COLUNAS_ENCHIMENTOS),
                ["", "", "cm", "cm", "cm", ""], le, (0.0, y), mm)
    nome = f"{pavimento.nome} - Tabela de vigotas treliçadas"
    doc = dd.DocumentoDesenho(tipo=TIPO_TABELA, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS_TABELA], objetos=objetos)
    doc.aplicacao = {"tipo": ld.TIPO, "formato": "tabela", "escala": escala,
                     "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos]}
    return doc
