"""Saída da folha (P.7f): DXF multiescala e PDF vetorial. Sem Qt; ezdxf (MIT) e reportlab (BSD).

DXF em mm de papel ($INSUNITS = 4), no espaço do modelo, 1:1 com a folha impressa:
- camada FOLHA-MOLDURA: o contorno do papel e a moldura;
- camada FOLHA-CARIMBO: as linhas e os textos do carimbo (P.7b), textos à esquerda na base, em Romans;
- camada FOLHA-TABELA-ACO: a relação e o resumo do aço da folha (P.7d, modelo do escritório em `tabela_aco`);
- cada vista é um bloco com o documento (sem as tabelas de ferros dele: na prancha fica só a tabela geral) como sai do DXF do documento (`dxf_documento.exportar`, em mm do
  modelo: camadas por nível, ferros, tabelas, cotas, textos) e entra por um INSERT na escala 1/N, com o ponto
  `origem` do documento caindo em `posicao`. É o desenho multiescala: cada vista com a sua escala, os textos com a
  altura de papel. O recorte da vista vira um XCLIP do INSERT.
As áreas reservadas são guia de montagem e não saem no desenho.

PDF: o DXF da folha desenhado pelo `ezdxf.addons.drawing` (o mesmo desenho, sem rasterizar) numa página do tamanho
do papel, em preto, menos as barras (camada FERRO, cor 160) e a hachura do pilar (cor 253), na cor delas (a espessura
por cor da plotagem do escritório fica para quando chegar a tabela de penas).
Barras na camada `camada_ferro` com a cor `cor_ferro`, hachura do pilar com `cor_hachura_pilar` e contorno preto, e
as notas dos detalhes fora da folha (`notas_dos_detalhes`): pedidos de 14/11/2026, nos critérios.
"""
from __future__ import annotations

import math
import random
import re
from contextlib import nullcontext
from dataclasses import dataclass

from estructo.desenho import folha as fl

CAMADA_MOLDURA = "FOLHA-MOLDURA"
CAMADA_CARIMBO = "FOLHA-CARIMBO"
CAMADA_TABELA = "FOLHA-TABELA-ACO"
ESTILO_ROMANS = "Romans"
MM_POR_PONTO = 25.4 / 72.0
_NAO_NOME = re.compile(r"[^A-Za-z0-9_\-]+")


_SEM_COR_DE_FERRO = {"TEXT", "MTEXT", "DIMENSION", "INSERT", "POINT"}


def _e_nivel_de_ferro(nome: str) -> bool:
    """Nível das barras (Ferros, Barras na planta e no corte, Barras cortadas...), não o da tabela de ferros."""
    n = nome.strip().lower()
    return ("ferro" in n or "barra" in n or "armadura" in n) and "tabela" not in n and "gabarito" not in n


# 16/11/2026 (Eng. Rodrigo, aterro do muro): a hachura de solo (EARTH com cor própria RGB, cinza médio no DXF) sai
# cinza claro no PDF
COR_SOLO_PDF = "#BFBFBF"
ESPESSURA_BARRA_CORTADA_PDF = 0.20   # mm: contorno dos círculos das barras cortadas (20/11/2026)


def _e_hachura_de_solo(entity) -> bool:
    return (entity.dxftype() == "HATCH" and entity.dxf.hasattr("true_color") and not entity.dxf.get("solid_fill", 0)
            and (entity.dxf.get("pattern_name", "") or "").upper() == "EARTH")


def _e_nivel_de_pilar(nome: str) -> bool:
    """O pilar dos detalhes de fundação e, com a mesma hachura no PDF, o concreto da seção do muro de arrimo (pedido do
    Eng. Rodrigo de 16/11/2026: «a mesma hachura da seção dos pilares em sapatas»)."""
    n = nome.strip().lower()
    return n.startswith("pilar") or n == "hachura do concreto"


def categoria_do_nivel(nome: str) -> str:
    """Categoria do nível do detalhe no padrão do escritório (referência 004, D-348): «ferro», «arranques»,
    «barras_cortadas», «indicacao», «pilar», «titulos» ou «textos» (o resto: contornos, cotas, textos, tabelas)."""
    n = nome.strip().lower()
    if "gabarito" in n:
        return "estribos_gabarito"                      # os estribos dentro da viga (18/11/2026)
    if "enchimento" in n:
        # os blocos de EPS da armadura positiva da treliçada em cinza claro, como a camada BLOCOEPS (cor 9) da prancha
        # 015 do escritório (pedido do Eng. Rodrigo, 22/11/2026 10h44 Cuiabá)
        return "enchimentos"
    if "cortad" in n or "círculos das barras" in n:
        return "barras_cortadas"
    if "arranque" in n or "na seção" in n:
        # «na seção»: o estribo e os grampos cortados na seção do pilar, em FERROLONG como no modelo de pilares do
        # escritório (DXF «DET-PILARES», 15/11/2026)
        return "arranques"
    if _e_nivel_de_ferro(nome):
        return "ferro"
    # eixos: referência 005 (Q.9e1); «indicação»: o que a referência põe em INDICACAO por elemento (a forma e os títulos
    # dos cortes da escada, o «2X» dos detalhes iguais; P.7q); cabeça embutida da estaca: referência 005 (Q.9e5)
    if any(k in n for k in ("lastro", "magro", "terreno", "aterro", "eixos", "indica", "embutid")):
        return "indicacao"
    if _e_nivel_de_pilar(nome):
        return "pilar"
    if n in ("título", "titulo"):
        return "titulos"
    return "textos"


def camadas_do_escritorio(c) -> dict[str, tuple[str, int]]:
    """Categoria → (camada, cor ACI) dos critérios (pedido de 15/11/2026 01h38 Cuiabá, referência 004)."""
    return {"ferro": (c.camada_ferro, c.cor_ferro), "arranques": (c.camada_arranques, c.cor_arranques),
            "barras_cortadas": (c.camada_barras_cortadas, c.cor_barras_cortadas),
            "indicacao": (c.camada_indicacao, c.cor_indicacao), "hachura_pilar": (c.camada_hachura_pilar,
                                                                                  c.cor_hachura_pilar),
            "titulos": (c.camada_titulos, c.cor_titulos), "textos": (c.camada_textos, c.cor_textos),
            "estribos_gabarito": (c.camada_estribos_gabarito, c.cor_estribos_gabarito),
            "enchimentos": (c.camada_enchimentos, c.cor_enchimentos)}


def _adicionar_camadas(dxf, c) -> None:
    for camada, cor in camadas_do_escritorio(c).values():
        if camada in dxf.layers:
            dxf.layers.get(camada).dxf.color = cor
        else:
            dxf.layers.add(camada, color=cor)


def _e_faixa(e) -> bool:
    from estructo.desenho import dxf_documento as dx
    return e.dxf.get("layer", "0").endswith(dx.FAIXA)


def _no_padrao_do_escritorio(origem, doc, c, tabelas=None) -> None:
    """Cada entidade na camada da categoria do nível dela, com a cor da camada (BYLAYER), como na referência 004. A
    hachura do pilar vai para a camada HACHURA; o contorno do pilar, para a dos textos."""
    from estructo.desenho import dxf_documento as dx
    cats = {dx.nome_da_camada(doc, n.numero, tabelas): categoria_do_nivel(n.nome) for n in doc.niveis}
    mapa = camadas_do_escritorio(c)
    _adicionar_camadas(origem, c)
    for e in origem.modelspace():
        camada = e.dxf.get("layer", "0")
        texto = e.dxftype() in ("TEXT", "MTEXT", "DIMENSION")
        if camada == c.camada_ferro and not texto:
            continue                                    # as barras já foram para a camada do ferro
        cat = "ferro" if camada == c.camada_ferro else cats.get(camada, "textos")
        if _e_faixa(e):
            cat = "textos"                              # a linha da faixa sai preta (pedido de 15/11/2026)
        if cat == "pilar":
            cat = "hachura_pilar" if e.dxftype() == "HATCH" else "textos"
        elif texto and cat in ("ferro", "arranques", "barras_cortadas"):
            cat = "textos"                              # as chamadas das barras ficam em TEXTARM, como na referência
        e.dxf.layer = mapa[cat][0]
        if cat == "estribos_gabarito":
            _linha_dos_estribos_gabarito(origem, e, c, doc)
        if _e_hachura_de_solo(e):
            continue                                    # a hachura de solo fica cinza médio (16/11/2026)
        e.dxf.color = 256
        if e.dxf.hasattr("true_color"):
            e.dxf.discard("true_color")


LINHAS_DXF = {"Contínua": "CONTINUOUS", "Tracejada": "DASHED", "Traço-ponto": "DASHDOT"}
PADROES_LINHA_MM = {"DASHED": (4.0, 2.5, -1.5), "DASHDOT": (6.0, 3.0, -1.0, 0.0, -1.0)}   # traço e vão, mm de papel


def _linha_dos_estribos_gabarito(origem, e, c, doc) -> None:
    """Estilo de linha dos estribos dentro da viga pelos critérios (`linha_estribos_gabarito`, 18/11/2026)."""
    t = LINHAS_DXF.get(c.linha_estribos_gabarito, "CONTINUOUS")
    if t == "CONTINUOUS" or e.dxftype() in ("TEXT", "MTEXT", "HATCH", "SOLID"):
        return
    if t not in origem.linetypes:
        total, *padrao = PADROES_LINHA_MM[t]
        origem.linetypes.add(t, pattern=[total, *padrao])
    e.dxf.linetype = t
    e.dxf.ltscale = float(doc.escala)                    # o padrão é de papel: o bloco da vista entra em 1:N


def _cores_da_folha(origem, doc, criterios, tabelas=None) -> None:
    """Pedidos do Eng. Rodrigo de 14/11/2026 04h27 UTC, nos critérios: as barras (geometria dos níveis de ferro e os
    ferros do documento) na camada `camada_ferro` com a cor `cor_ferro` por camada; a hachura do pilar com a cor
    `cor_hachura_pilar` (ACI) e o contorno do pilar preto (ACI 7). Os textos do ferro ficam no nível deles."""
    from estructo.desenho import dxf_documento as dx
    from estructo.modelo.pranchas import CriteriosPranchas
    if _no_padrao_de_formas(origem, doc, tabelas):
        return                                              # DT.1: o detalhe típico padronizado, nas camadas da fôrma
    c = criterios or CriteriosPranchas()
    ferro = {dx.nome_da_camada(doc, n.numero, tabelas) for n in doc.niveis if _e_nivel_de_ferro(n.nome)
             and not (c.camadas_do_escritorio and categoria_do_nivel(n.nome) != "ferro")}
    pilar = {dx.nome_da_camada(doc, n.numero, tabelas) for n in doc.niveis if _e_nivel_de_pilar(n.nome)}
    ids_ferro = {o.id for o in doc.objetos if o.ferro is not None}
    if c.camada_ferro not in origem.layers:
        origem.layers.add(c.camada_ferro, color=c.cor_ferro)
    for e in origem.modelspace():
        tipo, camada = e.dxftype(), e.dxf.get("layer", "0")
        if camada in pilar:
            if tipo == "HATCH":
                if e.dxf.hasattr("true_color"):
                    e.dxf.discard("true_color")
                e.dxf.color = c.cor_hachura_pilar
            elif tipo not in _SEM_COR_DE_FERRO:
                e.dxf.color = 7
            continue
        if tipo in _SEM_COR_DE_FERRO:
            continue
        x = dx._ler_xdata(e)
        if _e_faixa(e):
            e.dxf.color = 7                                 # a linha da faixa, preta (pedido de 15/11/2026)
            if e.dxf.hasattr("true_color"):
                e.dxf.discard("true_color")
            continue
        if camada in ferro or (x and x[-1] in ids_ferro):
            e.dxf.layer = c.camada_ferro
            e.dxf.color = 256                               # pela camada
            if e.dxf.hasattr("true_color"):
                e.dxf.discard("true_color")
    if c.camadas_do_escritorio:
        _no_padrao_do_escritorio(origem, doc, c, tabelas)
    _tipos_de_linha(origem, doc, tabelas)
    if (doc.aplicacao or {}).get("formato") == "tqs":
        _como_o_modelo_de_pilares(origem, c)
    enchimentos = {dx.nome_da_camada(doc, n.numero, tabelas) for n in doc.niveis
                   if categoria_do_nivel(n.nome) == "enchimentos"} | {c.camada_enchimentos}
    _hachuras_por_baixo(origem, enchimentos)


def _como_o_modelo_de_pilares(origem, c) -> None:
    """O que o modelo de pilares do escritório (DXF «DET-PILARES», 15/11/2026) tem e o DXF genérico não: a hachura do
    pilar em SOLID (triângulos, como no modelo) e o ø dos textos como %%c."""
    from ezdxf.math import Vec2
    from ezdxf.math.triangulation import mapbox_earcut_2d
    msp = origem.modelspace()
    for e in list(msp):
        tipo = e.dxftype()
        if tipo == "TEXT" and "ø" in e.dxf.text:
            e.dxf.text = e.dxf.text.replace("ø", "%%c")
        elif tipo == "HATCH":
            camada, cor = e.dxf.layer, e.dxf.color
            for caminho in e.paths:
                vs = [Vec2(v[0], v[1]) for v in getattr(caminho, "vertices", [])]
                if len(vs) < 3:
                    continue
                for a, b, cc in mapbox_earcut_2d(vs):
                    msp.add_solid([a, b, cc, cc], dxfattribs={"layer": camada, "color": cor})
            msp.delete_entity(e)


def tipo_de_linha_do_nivel(nome: str) -> str | None:
    """P.7q: tipo de linha DXF pelo nome do nível, sem campo novo no documento: «(tracejada)» → DASHED, «(traço-ponto)»
    → DASHDOT (na referência 005, a estaca em planta e a cabeça embutida são tracejadas, os eixos em traço-ponto e a
    estaca abaixo do bloco, contínua). Sem a marca, a linha fica contínua (a da camada)."""
    n = nome.strip().lower()
    if "(traço longo-traço curto tqs)" in n:
        return LINHA_TQS_EIXO
    if "(tracejada longa tqs)" in n:
        return LINHA_TQS_LONGA
    if "(tracejada tqs)" in n:
        return LINHA_TQS
    if "(tracejad" in n:
        return LINHA_TRACEJADA
    if "(traço-ponto)" in n or "(traco-ponto)" in n:
        return "DASHDOT"
    return None


LINHA_TQS = "ESTILO_TQS_0002"
# a «costela» (pele) do exemplo V256 do escritório (18/11/2026): ESTILO_TQS_0001, 7 mm de traço e 3 mm de espaço
LINHA_TQS_LONGA = "ESTILO_TQS_0001"
LINHA_TQS_LONGA_PADRAO_MM = (10.0, 7.0, -3.0)
LINHA_TQS_PADRAO_MM = (4.0, 1.0, -3.0)
# as linhas auxiliares das faces dos apoios nas vigas (exemplo V255/V256, pedido do Eng. Rodrigo de 18/11/2026: traço
# longo-traço curto, na escala pequena do escritório): ESTILO_TQS_0003, 5 mm, vão 4, 1 mm, vão 5 (mm de papel)
LINHA_TQS_EIXO = "ESTILO_TQS_0003"
LINHA_TQS_EIXO_PADRAO_MM = (15.0, 5.0, -4.0, 1.0, -5.0)    # o tracejado do modelo de pilares: 1 mm de traço e 3 mm de espaço no papel


def _linha_tqs(origem) -> None:
    if LINHA_TQS not in origem.linetypes:
        total, *padrao = LINHA_TQS_PADRAO_MM
        origem.linetypes.add(LINHA_TQS, pattern=[total, *padrao], description=". . . . . . . .")


def _tipos_de_linha(origem, doc, tabelas=None) -> None:
    """Aplica `tipo_de_linha_do_nivel` às entidades do documento (pelo XDATA do objeto; sem ele, pela camada de
    origem, antes do padrão do escritório trocar a camada)."""
    from estructo.desenho import dxf_documento as dx
    por_numero = {n.numero: tipo_de_linha_do_nivel(n.nome) for n in doc.niveis}
    if not any(por_numero.values()):
        return
    nivel_do_objeto = {o.id: o.nivel for o in doc.objetos}
    if LINHA_TQS_LONGA in por_numero.values() and LINHA_TQS_LONGA not in origem.linetypes:
        total, *padrao = LINHA_TQS_LONGA_PADRAO_MM
        origem.linetypes.add(LINHA_TQS_LONGA, pattern=[total, *padrao], description="__ __ __")
    if LINHA_TQS in por_numero.values():
        _linha_tqs(origem)
    if LINHA_TQS_EIXO in por_numero.values() and LINHA_TQS_EIXO not in origem.linetypes:
        total, *padrao = LINHA_TQS_EIXO_PADRAO_MM
        origem.linetypes.add(LINHA_TQS_EIXO, pattern=[total, *padrao], description="____ _ ____ _")
    if LINHA_TRACEJADA in por_numero.values():
        _tracejada_de_papel(origem)
    for e in origem.modelspace():
        if e.dxftype() in ("TEXT", "MTEXT", "DIMENSION", "HATCH", "SOLID"):
            continue
        x = dx._ler_xdata(e)
        t = por_numero.get(nivel_do_objeto.get(x[-1])) if x else None
        if t is not None and t in origem.linetypes:
            e.dxf.linetype = t
            if t in (LINHA_TQS, LINHA_TQS_LONGA, LINHA_TQS_EIXO, LINHA_TRACEJADA):   # padrão de papel: a vista em 1:N
                e.dxf.ltscale = float(doc.escala)


# «(tracejada)» (estaca em planta e cabeça embutida, P.7q): padrão de papel próprio, no DXF com ltscale = escala da vista
# como os ESTILO_TQS. D-429 (21/11/2026, lado a lado com o BE25: «aumente a escala do pontilhado do círculo da estaca
# em planta»): ~12 traços na volta da estaca ø40 em 1:25, traço ~2,3 vezes o vão. O DASHED do ezdxf (1,27/0,25) saía
# como linha cheia no PDF e, com o nome DASHED, a folha final voltava ao padrão da tabela dela.
LINHA_TRACEJADA = "TRACEJADA"
TRACEJADA_PAPEL_MM = (8.0, 5.6, -2.4)


def _tracejada_de_papel(origem) -> None:
    if LINHA_TRACEJADA not in origem.linetypes:
        total, *padrao = TRACEJADA_PAPEL_MM
        origem.linetypes.add(LINHA_TRACEJADA, pattern=[total, *padrao], description="__ __ __")


# DT.2: os outros dois estilos da legenda de fôrmas do escritório (PADRÃO-PENAS), com o padrão do próprio TQS (a tabela
# de tipos de linha dos DXFs do TQS, em cm de papel): ESTILO_TQS_0004, traço-dois-pontos dos EIXOS (205), 5 mm de traço,
# vão 2, ponto, vão 2, ponto, vão 2; ESTILO_TQS_0005, a LINHA TRACEJADA (177), 3 mm de traço e 1 mm de vão. Antes do
# DT.2 os dois saíam contínuos na prancha (pendência do DT.1).
LINHA_TQS_EIXO2 = "ESTILO_TQS_0004"
LINHA_TQS_EIXO2_PADRAO_MM = (11.2, 5.0, -2.0, 0.1, -2.0, 0.1, -2.0)
LINHA_TQS_CURTA = "ESTILO_TQS_0005"
LINHA_TQS_CURTA_PADRAO_MM = (4.0, 3.0, -1.0)

# tipo de linha do TQS gravado na legenda → padrão de papel do Estructo
_PADROES_TQS_MM = {LINHA_TQS: LINHA_TQS_PADRAO_MM, LINHA_TQS_LONGA: LINHA_TQS_LONGA_PADRAO_MM,
                   LINHA_TQS_EIXO: LINHA_TQS_EIXO_PADRAO_MM, LINHA_TQS_EIXO2: LINHA_TQS_EIXO2_PADRAO_MM,
                   LINHA_TQS_CURTA: LINHA_TQS_CURTA_PADRAO_MM}


def _no_padrao_de_formas(origem, doc, tabelas=None) -> bool:
    """DT.1 (pedido do Eng. Rodrigo de 07/12/2026: os detalhes típicos «padronizados de acordo com as plantas de
    fôrmas»): o detalhe típico com os níveis do padrão de fôrmas vai, nível a nível, para a camada da planta de fôrmas
    do escritório (`padrao_tipicos.camada_do_nivel`: nome, cor ACI e tipo de linha da legenda gravada na biblioteca),
    cor e espessura pela camada, como no DXF de fôrmas do TQS. As camadas levam a marca `DESCRICAO_CAMADA`: o PDF
    imprime cada uma com a pena da cor dela no esquema de plotagem da fôrma (`penas_das_camadas`). Devolve False para
    os outros documentos, que seguem o padrão do escritório para detalhes de armadura."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho import padrao_tipicos as pt
    if not pt.e_padronizado(doc):
        return False
    camadas = dt.legenda_do_escritorio()
    de_para = {}
    for n in doc.niveis:
        nome, cor, tipo_linha = pt.camada_do_nivel(n.numero, camadas, tabelas)
        de_para[dx.nome_da_camada(doc, n.numero, tabelas)] = nome
        camada = origem.layers.get(nome) if nome in origem.layers else origem.layers.add(nome)
        camada.color = cor
        camada.description = pt.DESCRICAO_CAMADA
        padrao = _PADROES_TQS_MM.get(tipo_linha.upper())
        if padrao is not None:
            if tipo_linha.upper() not in origem.linetypes:
                total, *traco = padrao
                origem.linetypes.add(tipo_linha.upper(), pattern=[total, *traco])
            camada.dxf.linetype = tipo_linha.upper()
    for e in origem.modelspace():
        novo = de_para.get(e.dxf.get("layer", "0"))
        if novo is None:
            continue
        e.dxf.layer = novo
        e.dxf.color = 256
        if e.dxf.hasattr("true_color") and e.dxftype() not in ("HATCH", "SOLID"):
            e.dxf.discard("true_color")                 # DT.2c: a hachura com cor própria (sólido preto) fica
        if e.dxf.hasattr("lineweight"):
            e.dxf.lineweight = -1                           # pela camada
        tipo_linha = origem.layers.get(novo).dxf.linetype.upper()
        if e.dxftype() not in ("TEXT", "MTEXT", "HATCH", "SOLID") and tipo_linha in _PADROES_TQS_MM:
            e.dxf.linetype = tipo_linha                     # explícito: o PDF volta o ltscale a 1 (`desenhar_no_canvas`)
            e.dxf.ltscale = float(doc.escala)               # padrão de papel: a vista entra em 1:N
    return True


def _transparencias_das_camadas(origem, dxf) -> None:
    """D-1744: o Importer não leva a transparência da camada (XDATA); a da vista vai à folha."""
    for camada in origem.layers:
        if camada.transparency > 0 and camada.dxf.name in dxf.layers:
            dxf.layers.get(camada.dxf.name).transparency = camada.transparency


def penas_das_camadas(dxf) -> dict[str, tuple[str, float]]:
    """DT.1: camada marcada como detalhe típico no padrão de fôrmas → (cor #RRGGBB, espessura em mm) da pena da cor
    dela no esquema de plotagem padrão (a mesma conversão nível → pena da planta de fôrmas no Ctrl+P)."""
    from estructo.desenho import esquema_plotagem as ep
    from estructo.desenho import padrao_tipicos as pt
    esquema = None
    saida = {}
    for camada in dxf.layers:
        if camada.description != pt.DESCRICAO_CAMADA:
            continue
        esquema = esquema or ep.padrao()
        pena = esquema.pena_impressa(abs(int(camada.color)))
        saida[camada.dxf.name.upper()] = (pena.cor, float(pena.espessura_mm))
    return saida


def _hachuras_por_baixo(origem, enchimentos=frozenset()) -> None:
    """Pedido de 15/11/2026 02h15 Cuiabá: «a hachura do pilar não é recuada do contorno. É só a ordem da hachura que
    fica abaixo da linha do contorno». As hachuras vão para o começo do espaço do modelo, e o resto (contornos,
    linhas, textos) é desenhado por cima delas no DXF, no PDF e na tela, como na referência 004 (SOLID antes da
    polilinha). Pedido de 22/11/2026 13h01 Cuiabá: os blocos de EPS da treliçada (camadas de `enchimentos`) ficam
    logo acima das hachuras e abaixo de todo o resto (linhas inteiras, sem interrupção: textos e ferros por cima)."""
    lista = origem.modelspace().entity_space.entities

    def ordem(e):
        if e.dxftype() in ("HATCH", "SOLID"):
            return 0
        return 1 if e.dxf.get("layer", "0") in enchimentos else 2
    lista.sort(key=ordem)                                  # estável: a ordem de cada grupo fica


_CORES_PDF: dict = {}            # EM.18: #RRGGBB → cor do reportlab (a mesma a cada traço)


def cor_da_hachura(entity, criterios=None) -> str | None:
    """A cor de tela e de PDF da hachura do pilar (`cor_hachura_pilar_pdf`, a da referência 006); None nas outras."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    return c.cor_hachura_pilar_pdf if _e_hachura_do_pilar(entity, c.camada_hachura_pilar) else None


def dxf_da_vista(doc, criterios=None, tabelas=None, edificio=None, imagens: bool = True, dpi: int | None = None,
                 guardar_objetos: bool = True):
    """O DXF do documento como ele entra na folha (mm do modelo): sem o que a folha tira (`folha.na_folha`), com as
    barras na camada do ferro e a hachura do pilar na cor dos critérios. A aba da folha desenha este mesmo DXF
    (P.7c2), para a tela mostrar o que sai no DXF e no PDF."""
    from estructo.desenho import chamada_detalhe as ch
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho import planta_folha as plf
    if plf.e_desenho_da_tela(doc):              # 27/11/2026: a planta de fôrmas e o corte esquemático, prontos
        origem = plf.dxf_do_documento(doc)
        ch.marcas_no_dxf(origem, doc, edificio, criterios)      # 04/12/2026: as chamadas de detalhe da planta
        return origem
    no_papel = fl.na_folha(doc, criterios)
    origem, _ = dx.exportar(no_papel, unidade="mm", tabelas=tabelas, guardar_objetos=guardar_objetos)
    _cores_da_folha(origem, no_papel, criterios, tabelas)
    if ch.e_ampliado(doc):                      # 04/12/2026: o traçado vivo do original, recortado na região
        original = next((d for d in getattr(edificio, "documentos", []) if d.id == ch.origem_id(doc)), None)
        if original is not None:
            segs = ch.recorte_no_dxf(origem, original, ch.regiao(doc), doc.escala / float(original.escala),
                                     criterios, tabelas, k=float(doc.escala))
            ch.ruptura_no_dxf(origem, doc, segs, criterios)  # pedido de 04/12/2026 19h37: interrupção cinza médio
        ch.folha_no_titulo(origem, doc, edificio)
        return origem
    ch.marcas_no_dxf(origem, doc, edificio, criterios)
    from estructo.desenho import perspectivas_folha as pf
    if pf.e_perspectiva(no_papel):              # G.10: a moldura da figura vira a imagem renderizada
        pf.imagens_no_dxf(origem, no_papel, edificio, no_papel.escala, por_imagens=imagens, dpi=dpi,
                          criterios=criterios)
    return origem


def _e_hachura_do_pilar(entity, camada_hachura: str = "HACHURA") -> bool:
    """A hachura do pilar: na camada HACHURA (padrão do escritório) ou com cor ACI própria (camadas por nível)."""
    camada = (entity.dxf.get("layer", "") or "").upper()
    if entity.dxftype() == "SOLID":          # a hachura do modelo de pilares (DET-PILARES) é SOLID na HACHURA
        return camada == camada_hachura.upper()
    if entity.dxftype() != "HATCH" or entity.dxf.hasattr("true_color"):
        return False
    # EO.1 folha 002 (08/12/2026): a cor 7 (preto/branco) não é cor própria: a hachura do solo do corte esquemático
    # (cor 7 depois de `_cores_da_folha`) saía como a do pilar, branca no papel
    return camada == camada_hachura.upper() or entity.dxf.get("color", 256) not in (0, 7, 256)


def colorida(entity, camada_ferro: str, camada_hachura: str = "HACHURA") -> bool:
    """Sai com a cor dela no PDF e na tela: a barra (camada do ferro) e a hachura do pilar."""
    camada = (entity.dxf.get("layer", "") or "").upper()
    if camada == "INTERRUPCAO":                  # 04/12/2026: a linha de interrupção do ampliado, cinza médio
        return True
    return camada == camada_ferro.upper() or _e_hachura_do_pilar(entity, camada_hachura)


def _bloco_da_vista(dxf, v, doc, k: int, tabelas=None, criterios=None, edificio=None) -> str:
    from ezdxf.addons.importer import Importer

    from estructo.desenho import perspectivas_folha as pf
    # a IMAGE vai direto no papel (G.10); o edifício só para as chamadas de detalhe (04/12/2026)
    origem = dxf_da_vista(doc, criterios, tabelas, edificio=None if pf.e_perspectiva(doc) else edificio, imagens=False,
                          guardar_objetos=False)
    nome = f"VISTA_{k:02d}_{_NAO_NOME.sub('_', doc.nome).strip('_') or 'DOC'}"[:250]
    bloco = dxf.blocks.new(nome)
    # EM.17 (14/12/2026): o Importer copia a XDATA de cada entidade (deepcopy) e a descarta na cópia; ela sai antes
    # (o `origem` é feito agora e só serve a esta cópia): ~20 % da montagem da folha
    for layout in origem.layouts_and_blocks():
        for e in layout:
            e.xdata = None
    imp = Importer(origem, dxf)
    imp.import_entities(origem.modelspace(), target_layout=bloco)
    imp.finalize()
    _transparencias_das_camadas(origem, dxf)
    from estructo.desenho import chamada_detalhe as ch
    if ch.e_ampliado(doc):                       # 04/12/2026: o recorte do original não vem com o Importer
        ch.recortes_importados(origem.modelspace(), bloco)
    ch.ltscale_na_folha(origem, bloco)          # o $LTSCALE da planta (500) não vem para a folha (que tem 1)
    return nome


@dataclass
class Nuvem:
    caixa: tuple            # mm de papel, já com a folga em volta do detalhe
    numero: int             # a revisão (R01 → 1)
    triangulo: tuple = ()   # (x, y) do canto de baixo à esquerda do triângulo da revisão


# folga 6 mm (era 4): os arcos agora entram 2 mm no retângulo (formato do BricsCAD, 20/12/2026)
FOLGA_NUVEM_MM, ARCO_NUVEM_MM, LADO_TRIANGULO_MM, TEXTO_TRIANGULO_MM = 6.0, 8.0, 8.0, 3.0


def nuvens_da_revisao(edificio, folha, criterios=None) -> list[Nuvem]:
    """P.7p: na revisão R01 em diante, uma nuvem em volta de cada detalhe cujo elemento mudou nela (o nome do documento,
    ou um dos nomes de «B1=B3»). Só a revisão atual (hipótese D-351)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    revisoes = getattr(folha, "revisoes", [])
    if not c.nuvem_revisao or not revisoes or revisoes[-1].numero < 1:
        return []
    r = revisoes[-1]
    alterados = set(getattr(r, "elementos", []))
    if not alterados:
        return []
    from estructo.modelo.documentos_sob_demanda import por_id
    docs = por_id(edificio.documentos)     # EM.15: monta só os documentos pedidos
    m = fl.papel_da_folha(folha, c).moldura
    saida = []
    for v in fl.vistas_da_folha(edificio, folha.id):
        doc = docs.get(v.documento_id)
        if doc is None or not alterados & set(doc.nome.split("=")):
            continue
        cx = fl.caixa_no_papel(v, doc)
        if cx is None:
            continue
        f = FOLGA_NUVEM_MM                       # a folga em volta, sem passar da moldura
        caixa = (max(cx[0] - f, m[0] + 1.0), max(cx[1] - f, m[1] + 1.0), min(cx[2] + f, m[2] - 1.0),
                 min(cx[3] + f, m[3] - 1.0))
        # o triângulo centrado no canto de cima à esquerda da nuvem, como no TQS, sem sair da moldura
        lado, alto = LADO_TRIANGULO_MM, LADO_TRIANGULO_MM * math.sqrt(3) / 2
        tx = max(caixa[0] - lado / 2, m[0] + 0.5)
        ty = min(caixa[3] - alto / 3, m[3] - 0.5 - alto)
        saida.append(Nuvem(caixa, r.numero, (tx, ty)))
    return saida


def pontos_da_nuvem(caixa) -> list[tuple[float, float, float, float, float]]:
    """(x, y, largura inicial, largura final, bulge) da polilinha fechada: arcos de ~8 mm para dentro, no sentido
    horário, grossos no começo e finos no fim, como a REVCLOUD caligrafia do BricsCAD (Eng. Rodrigo, 20/12/2026)."""
    from estructo.desenho.nuvem_revisao import pontos_dxf
    x0, y0, x1, y1 = caixa
    return pontos_dxf((x0, y0), (x1, y1), ARCO_NUVEM_MM)


def _desenhar_nuvens(msp, dxf, nuvens, c) -> None:
    from ezdxf.enums import TextEntityAlignment
    if not nuvens:
        return
    if c.camada_nuvem not in dxf.layers:
        dxf.layers.add(c.camada_nuvem, color=c.cor_nuvem)
    for n in nuvens:
        msp.add_lwpolyline(pontos_da_nuvem(n.caixa), format="xyseb", close=True, dxfattribs={"layer": c.camada_nuvem})
        lado = LADO_TRIANGULO_MM
        x0, base = n.triangulo
        msp.add_lwpolyline([(x0, base), (x0 + lado, base), (x0 + lado / 2, base + lado * math.sqrt(3) / 2)],
                           close=True, dxfattribs={"layer": c.camada_nuvem})
        t = msp.add_text(str(n.numero), height=TEXTO_TRIANGULO_MM,
                         dxfattribs={"layer": c.camada_nuvem, "style": ESTILO_ROMANS})
        t.set_placement((x0 + lado / 2, base + lado * 0.3), align=TextEntityAlignment.MIDDLE_CENTER)


def dxf_da_folha(projeto, edificio, folha, criterios=None, tabelas=None, escala: str | None = None):
    """O documento do ezdxf com a folha montada, em mm de papel. `escala`: o texto da escala no carimbo, quando a
    folha não tem vistas (a planta de fôrmas, «1:50»)."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    from estructo.desenho import carimbo as cb
    from estructo.desenho import relacao_prancha as rp
    p = fl.papel_da_folha(folha, criterios)
    dxf = ezdxf.new("R2018", setup=True)
    dxf.header["$INSUNITS"] = 4
    dxf.appids.add("ESTRUCTO")
    if ESTILO_ROMANS not in dxf.styles:
        dxf.styles.add(ESTILO_ROMANS, font="romans.shx")
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    moldura, carimbo, tabela = camadas_da_folha(c)
    for nome in {moldura, carimbo, tabela}:
        dxf.layers.add(nome, color=c.cor_textos if c.camadas_do_escritorio else 7)
    if c.camada_ferro not in dxf.layers:
        dxf.layers.add(c.camada_ferro, color=c.cor_ferro)
    if c.camadas_do_escritorio:
        _adicionar_camadas(dxf, c)
        dxf.styles.get("Standard").dxf.font = "romans.shx"      # STANDARD em ROMANS.SHX, como na referência
    msp = dxf.modelspace()

    def retangulo(r, camada):
        msp.add_lwpolyline([(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])], close=True,
                           dxfattribs={"layer": camada})

    retangulo((0.0, 0.0, p.largura, p.altura), moldura)
    # na referência 004 a moldura é a linha vermelha (INDICACAO) e a borda do papel fica em TEXTARM
    retangulo(p.moldura, c.camada_indicacao if c.camadas_do_escritorio else moldura)
    dados = cb.dados_do_carimbo(projeto, edificio, folha, criterios)
    if escala and "escala" not in dados.get("manuais", ()):     # CB.1: a escala escrita à mão fica
        dados["escala"] = escala
    for e in cb.desenhar(p, dados, criterios):
        if e.tipo == "linha":
            msp.add_line(e.pontos[0], e.pontos[1], dxfattribs={"layer": carimbo})
        elif e.tipo == "faixa":             # P.7m5: SOLID na camada 22, como na referência 004
            if c.camada_faixa not in dxf.layers:
                dxf.layers.add(c.camada_faixa, color=c.cor_faixa)
            a, b, cc, d = e.pontos
            msp.add_solid([a, b, d, cc], dxfattribs={"layer": c.camada_faixa})
        elif e.texto:
            t = msp.add_text(e.texto, height=e.altura, dxfattribs={"layer": carimbo, "style": ESTILO_ROMANS})
            t.set_placement(e.pontos[0], align=TextEntityAlignment.LEFT)
    from estructo.desenho import template_escritorio as te
    if te.disponivel(c):                     # 07/12/2026: o carimbo do template particular do escritório
        te.inserir_carimbo_no_dxf(dxf, p)
    from estructo.desenho import tarja_liberacao as tl
    if tl.vai_na_folha(folha, c):            # 25/11/2026: a tarja «projeto não liberado» sobre o carimbo
        tl.inserir_no_dxf(dxf, p, c)
    relacao = rp.desenho(edificio, folha, criterios)
    if relacao is not None:
        for l in relacao.linhas:
            msp.add_line(l.pontos[0], l.pontos[-1], dxfattribs={"layer": tabela})
        for t in relacao.textos:
            e = msp.add_text(t.texto, height=t.altura_texto, dxfattribs={"layer": tabela,
                                                                         "style": ESTILO_ROMANS})
            e.set_placement(t.pontos[0], align=TextEntityAlignment.CENTER)
    from estructo.modelo.documentos_sob_demanda import por_id
    docs = por_id(edificio.documentos)     # EM.15: monta só os documentos pedidos
    # 25/11/2026: a vista inteira do lado de fora do papel não sai (o detalhe típico que não coube)
    for k, v in enumerate(fl.vistas_impressas(edificio, folha, criterios), 1):
        doc = docs.get(v.documento_id)
        if doc is None:
            continue
        nome = _bloco_da_vista(dxf, v, doc, k, tabelas, criterios, edificio)
        s = 1.0 / v.escala                                  # mm do modelo → mm de papel
        ins = msp.add_blockref(nome, (v.posicao[0] - v.origem[0] * 1000.0 * s, v.posicao[1] - v.origem[1] * 1000.0 * s),
                               dxfattribs={"xscale": s, "yscale": s, "layer": moldura})
        if v.recorte:
            from ezdxf import xclip
            x0, y0, x1, y1 = (c * 1000.0 for c in v.recorte)     # m do documento → unidades do bloco (mm)
            xclip.XClip(ins).set_block_clipping_path([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        from estructo.desenho import perspectivas_folha as pf
        if pf.e_perspectiva(doc):               # G.10: as imagens das perspectivas no papel, no lugar das molduras
            kp = 1000.0 / v.escala
            pf.imagens_no_dxf(dxf, doc, edificio, v.escala, kp, v.posicao[0] - v.origem[0] * kp,
                              v.posicao[1] - v.origem[1] * kp, msp=msp, tirar_molduras=False, camada=moldura,
                              criterios=criterios)
    _desenhar_nuvens(msp, dxf, nuvens_da_revisao(edificio, folha, c), c)        # P.7p
    if c.camadas_do_escritorio:
        _sem_camadas_vazias(dxf)
    return dxf


def _sem_camadas_vazias(dxf) -> None:
    """Tira as camadas que nenhuma entidade usa (as N2xx que vieram na importação das vistas), para a tabela de
    camadas ficar só com as da referência."""
    usadas = {"0", "Defpoints"}
    for e in dxf.modelspace():
        usadas.add(e.dxf.get("layer", "0"))
    for bloco in dxf.blocks:
        for e in bloco:
            usadas.add(e.dxf.get("layer", "0"))
    for camada in [l.dxf.name for l in dxf.layers]:
        if camada not in usadas:
            dxf.layers.remove(camada)


def _criterios(criterios):
    from estructo.modelo.pranchas import CriteriosPranchas
    return criterios or CriteriosPranchas()


def camadas_da_folha(c) -> tuple[str, str, str]:
    """(moldura, carimbo, tabela de aço): no padrão do escritório, todas na camada dos textos (TEXTARM, referência
    004, pedido de 15/11/2026 «inclusive a folha e o carimbo»)."""
    if c.camadas_do_escritorio:
        return (c.camada_textos,) * 3
    return CAMADA_MOLDURA, CAMADA_CARIMBO, CAMADA_TABELA


def exportar_dxf(projeto, edificio, folha, caminho, criterios=None, tabelas=None, montada=None):
    """`montada`: a folha já montada por `dxf_da_folha` (EM.7, 11/12/2026: a emissão monta uma vez para o DXF e o
    PDF); ela volta como estava (as imagens apontando para os PNGs de origem), para o PDF ler dela."""
    from pathlib import Path

    from estructo.desenho import perspectivas_folha as pf
    dxf = montada if montada is not None else dxf_da_folha(projeto, edificio, folha, criterios, tabelas)
    origens = [(d, d.dxf.filename) for d in dxf.objects.query("IMAGEDEF")] if montada is not None else []
    caminho = Path(caminho)
    try:
        pf.copiar_imagens(dxf, caminho.parent, caminho.stem)     # G.10: os PNGs ao lado do DXF, pelo nome
        from estructo.desenho import dxf_documento as dx
        from estructo.modelo.pranchas import CriteriosPranchas
        # LY.2 (20/12/2026, Eng. Rodrigo: «faça o mesmo para as layers de fundações, vigas, pilares, lajes»): a tabela de
        # layers das pranchas de armação do escritório, só no arquivo (o documento do PDF não muda)
        from estructo.desenho import layers_escritorio as le
        com_tabela = (criterios or CriteriosPranchas()).camadas_do_escritorio
        with le.tabela_do_modelo(dxf, "armaduras") if com_tabela else nullcontext():
            dx.gravar_sem_lineweight(dxf, caminho)           # 05/12/2026: espessura pela layer e pelo CTB
    finally:
        for d, nome in origens:
            d.dxf.filename = nome
    return dxf


from ezdxf.addons.drawing.backend import BackendInterface  # noqa: E402


# Pedido do Eng. Rodrigo (17/11/2026, fatia da viga): a linha azul do ferro impressa mais grossa. Medido no PDF da 028
# (pdfplumber): ferro com 0,381 mm; o nosso saía com 0,35 mm. A cor fica a da ACI 160 (teste P.7f).
ESPESSURA_FERRO_PDF = 0.40          # mm no papel (05/12/2026, Eng. Rodrigo: ferros cor 160 com 0,4 mm; era 0,38)
# comparação lado a lado com a 028 e o exemplo V255 do escritório (pedido de 18/11/2026), medida no PDF (pdfplumber):
# título 1,68 pt (0,59 mm), barras na elevação e estribo na seção (FERROLONG) 0,84 pt (0,30 mm), o resto (textos,
# cotas, contornos sem pena própria) 0,60 pt (0,21 mm)
# 05/12/2026 (Eng. Rodrigo, estilo de plotagem de todos os detalhamentos de armaduras): textos e cotas com 0,20 mm
ESPESSURA_TITULO_PDF, ESPESSURA_FERROLONG_PDF, ESPESSURA_PADRAO_PDF = 0.59, 0.30, 0.20


def espessura_impressa_mm(lineweight_mm: float, categoria: str = "") -> float:
    """A espessura impressa (mm de papel) de um traço com o lineweight do DXF, pela categoria do nível
    (`categoria_do_nivel`: «ferro», «titulos», «arranques»...): a regra do PDF da folha, usada também pelo modo de
    plotagem (Ctrl+P) do editor dos detalhes, para a tela sair como o papel."""
    lw = float(lineweight_mm)
    # 0,09 do DXF: contorno da barra cortada; impresso com 0,2 mm (antes 0,1: o Eng. Rodrigo pediu o contorno dos
    # círculos da seção do pilar mais grosso, 20/11/2026, fatia 5)
    lw = ESPESSURA_BARRA_CORTADA_PDF if 0.08 < lw < 0.11 else max(lw, 0.13)
    if categoria == "ferro" and lw >= 0.35:          # a barra sai como na 028 impressa
        return ESPESSURA_FERRO_PDF
    if categoria == "titulos":
        return ESPESSURA_TITULO_PDF
    if categoria == "arranques" and lw < 0.35:
        return ESPESSURA_FERROLONG_PDF
    if abs(lw - 0.25) < 0.005:                       # pena padrão do DXF (sem lineweight próprio): textos e cotas
        return ESPESSURA_PADRAO_PDF
    return lw


def espessura_impressa_do_nivel(doc, nome_nivel: str) -> float:
    """A espessura impressa dos traços de um nível do detalhe (mm de papel), como no PDF."""
    from estructo.desenho import dxf_documento as dx
    lw = dx.espessura_do_nivel(doc, nome_nivel)
    return espessura_impressa_mm(lw / 100.0 if lw is not None else 0.25, categoria_do_nivel(nome_nivel))



COR_RAMPA_PLANTA_PDF, TRANSPARENCIA_RAMPA_PLANTA_PDF = "#FF8000", 60    # 13/12/2026: rampa laranja (ACI 30), 60 %


def clarear(cor: str, transparencia: float) -> str:
    """A cor #RRGGBB vista sobre o papel branco com `transparencia` % (0 = cheia, 100 = branco)."""
    t = max(0.0, min(100.0, float(transparencia))) / 100.0
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(v * (1 - t) + 255 * t):02X}" for v in (r, g, b))

class _FundoReportLab(BackendInterface):
    """Backend do `ezdxf.addons.drawing` que desenha num canvas do reportlab (unidades do DXF em mm)."""

    def __init__(self, canvas, k: float, camada_ferro: str = "FERRO", cinzas: bool = False,
                 cor_pilar: str = "#EBF2F2") -> None:
        self.c = canvas
        self.cor_pilar = cor_pilar                          # a hachura do pilar (pedido de 15/11/2026)
        self.camada_faixa, self.cor_faixa = "22", "#A9A9A9"
        self.camada_estribos_gabarito, self.cor_estribos_gabarito = "ESTRIBOGAB", "#C0C0C0"
        self.camada_enchimentos, self.cor_enchimentos = "BLOCOEPS", "#C0C0C0"
        self.cor_enchimentos_planta = "#C0C0C0"
        self.cor_arquitetura_planta = COR_FUNDO_PLANTA_PDF
        self.cor_pilar_morre_planta = "#727272"
        self.camadas_pilar_morre = {"PILAR-PREENCHIMENTO"}
        self.cor_corte_rebatido_planta = "#CCCCCC"
        self.espessura_corte_secao = 0.381
        self.cor_protendida_planta, self.cor_listras_protendida_planta = "#FFF6CC", "#FFA040"
        self.transparencia_protendida_planta = 20    # D-1742b (CriteriosPranchas)
        self.cor_desnivel_planta, self.transparencia_desnivel_planta = "#C0C0C0", 50     # D-1744
        self.camada_nao_liberado = "NAOLIBERADO"            # a tarja do escritório, na cor do desenho (25/11/2026)
        self.camada_titulos, self.camada_arranques, self._camada = "TITULOS", "FERROLONG", ""
        self._cor_propria = None
        self._e_ferro = False
        self.k = k                                          # pontos por mm
        self.camada_ferro = camada_ferro.upper()
        self.cinzas = cinzas                                # planta: a hachura em tom de cinza (desnível) fica cinza
        self._colorida = False
        self.penas_camadas: dict[str, tuple[str, float]] = {}   # DT.1: camadas dos detalhes típicos padronizados
        self._pena = None

    # a interface do ezdxf.addons.drawing.backend.BackendInterface
    def configure(self, config) -> None:
        self.config = config

    def enter_entity(self, entity, properties) -> None:
        # só as barras (camada do ferro) e a hachura do pilar saem com cor; o resto em preto (pedido de 14/11/2026)
        camada = (properties.layer or "").upper()
        self._e_imagem = entity.dxftype() == "IMAGE"     # G.10: a borda da imagem não sai (IMAGEFRAME 0)
        self._e_ferro = camada == self.camada_ferro
        self._camada = camada
        self._pena = self.penas_camadas.get(camada)
        # DT.2c: a hachura com cor própria (o sólido preto dos típicos) fica na cor dela, com a espessura da pena
        self._cor_entidade = (properties.color[:7] if self._pena is not None and entity.dxftype() in ("HATCH", "SOLID")
                              and entity.dxf.hasattr("true_color") else None)
        # (a hachura do pilar é a única com cor ACI própria: as outras ficam pela camada)
        self._colorida = camada in (self.camada_ferro, self.camada_nao_liberado.upper()) or colorida(
            entity, self.camada_ferro) or (
            # 07/12/2026: o logotipo e as faixas do template do escritório saem nas cores dele
            camada.startswith("TPL-") and entity.dxftype() in ("HATCH", "SOLID")) or (
            self.cinzas and entity.dxftype() == "HATCH" and _e_cinza(properties.color))
        self._cor_propria = self.cor_pilar if (not self.cinzas and cor_da_hachura(entity) is not None) else None
        if _e_hachura_de_solo(entity) or (entity.dxftype() == "HATCH" and not entity.dxf.get("solid_fill", 0)
                                          and camada in ("CORTE-TERRENO", "CORTE-HACHURA")):
            self._cor_propria = COR_SOLO_PDF     # EO.1 002: o solo do corte esquemático cinza, como a entrega
        if entity.dxftype() == "SOLID" and camada == self.camada_faixa.upper():
            self._cor_propria = self.cor_faixa                  # a faixa «PROJETO ESTRUTURAL» (P.7m5)
        if camada == self.camada_estribos_gabarito.upper():
            self._cor_propria = self.cor_estribos_gabarito      # os estribos dentro da viga (18/11/2026)
        if camada == self.camada_enchimentos.upper():
            self._cor_propria = self.cor_enchimentos            # os blocos de EPS da treliçada (22/11/2026)
        if self.cinzas and camada.startswith("CUBETA-ENCHIMENTO"):
            # na planta de fôrmas, o EPS (saía preto) em cinza claro, longe da areia da arquitetura (OBRA-3 R02, folha
            # 012; Eng. Rodrigo, 09/12/2026)
            self._cor_propria = self.cor_enchimentos_planta
            if camada.endswith("_SOBRE_HACHURA"):
                # D-1747 (Eng. Rodrigo, 11/12/2026): o EPS sobre a hachura de desnível um pouco mais escuro
                self._cor_propria = COR_EPS_SOBRE_HACHURA_PDF
        if self.cinzas and camada in self.camadas_pilar_morre and entity.dxftype() == "HATCH" \
                and entity.dxf.get("solid_fill", 0):
            # o pilar que morre em cinza escuro, não preto (Eng. Rodrigo, 10/12/2026, folha 023 da OBRA-3 R02); também com
            # a layer renomeada pelo LAYERST ou pelas configurações (20/12/2026: na obra real saía preto)
            self._cor_propria = self.cor_pilar_morre_planta
        if entity.dxftype() == "HATCH" and entity.dxf.get("solid_fill", 0) and entity.dxf.hasattr("true_color") \
                and properties.color[:7].upper() == "#FFFFFF":
            # o pilar que nasce sobre pilar que morre ou viga com desnível: hachura sólida branca (Eng. Rodrigo,
            # 10/12/2026, P101 da 014 da OBRA-3 R02); sem isto saía preta
            self._cor_propria = "#FFFFFF"
        if camada == "CORTE-NIVEL":
            # os níveis do corte do edifício em vermelho, como a 031/032 da entrega (OBRA-3 R02, 10/12/2026)
            self._cor_propria = COR_COTA_PLANTA_PDF
        if self.cinzas and camada == "CORTE-SECAO" and entity.dxftype() == "HATCH":
            self._cor_propria = self.cor_corte_rebatido_planta   # a seção rebatida cinza, como a entrega 021
        if self.cinzas and camada in ("VIGA-PROTENDIDA", "VIGA-PROTENDIDA_LISTRAS"):
            # a viga protendida: fundo amarelo e listras laranja, clareados pela transparência (Eng. Rodrigo,
            # 09/12/2026, folha 012 da OBRA-3 R02; D-1337)
            cor = self.cor_protendida_planta if camada == "VIGA-PROTENDIDA" else self.cor_listras_protendida_planta
            self._cor_propria = clarear(cor, self.transparencia_protendida_planta)
        if self.cinzas and camada == "LAJE-RAMPA" and entity.dxftype() == "HATCH":
            # 13/12/2026 (Eng. Rodrigo, estilo de plotagem): a rampa em laranja (ACI 30) com 60 % de transparência
            self._cor_propria = clarear(COR_RAMPA_PLANTA_PDF, TRANSPARENCIA_RAMPA_PLANTA_PDF)
        if self.cinzas and "-DESNIVEL_" in camada and entity.dxftype() == "HATCH":
            # D-1744 (Eng. Rodrigo, 11/12/2026: «adicione transparência na hachura de desnível (50%) cor 9»): a
            # hachura de desnível da laje e da viga na cor 9, clareada pela transparência
            self._cor_propria = clarear(self.cor_desnivel_planta, self.transparencia_desnivel_planta)
        if self.cinzas and "COTA" in camada:
            # EO.3 (Eng. Rodrigo, cartão de 07/12/2026): as cotas das plantas de fôrmas e de locação em vermelho no
            # PDF, como na entrega do escritório (os detalhes de armadura continuam em preto)
            self._cor_propria = COR_COTA_PLANTA_PDF
        self._largura_propria = None
        if self.cinzas and camada == "EIXO-LINHA":
            # as linhas dos eixos principais em azul (as bolhas seguem pretas), como a camada EIXOS do TQS (002 da
            # entrega), com a pena grossa dela: com 0,18 mm metade das linhas afinava ou sumia na tela conforme a
            # posição (07/12/2026 22h40 Cuiabá, Rodrigo: «linhas de eixos que ainda parecem estar em escalas diferentes»)
            self._cor_propria = COR_EIXO_PLANTA_PDF
            self._largura_propria = ESPESSURA_EIXO_PLANTA_PDF
        if self.cinzas and camada == "DESENHO-BORDA_CORTE":
            # o contorno do corte rebatido com a pena da seção dos cortes (SECVIGA da entrega, 0,381 mm), não a fina
            # (OBRA-3 R02 folha 023, 10/12/2026, lado a lado com a entrega 021)
            self._largura_propria = self.espessura_corte_secao
        if self.cinzas and "VIZINHO" in camada:
            # EO.3 (07/12/2026, D-1322): a arquitetura ao fundo (e o pavimento vizinho) em cinza, como a máscara de
            # arquitetura das folhas de fôrmas do escritório (nível 153 impresso em cinza)
            self._cor_propria = self.cor_arquitetura_planta     # areia (Eng. Rodrigo, 09/12/2026)

    def exit_entity(self, entity) -> None:
        pass

    def set_background(self, color) -> None:
        pass

    def clear(self) -> None:
        pass

    def finalize(self) -> None:
        pass

    def cor_e_largura(self, properties) -> tuple[str, float]:
        """A cor (#RRGGBB) e a espessura impressa (mm de papel) do traço da entidade em curso: a regra do PDF da folha,
        usada também pela tela do editor de folhas (Eng. Rodrigo, 13/12/2026: «na edição das folhas, os desenhos devem
        apresentar a mesma cor e espessura de linhas de como irá sair no PDF»)."""
        if self._pena is not None:                          # DT.1: a pena da camada da fôrma
            return getattr(self, "_cor_entidade", None) or self._pena[0], self._pena[1]
        cor = self._cor_propria or (properties.color[:7] if self._colorida else "#000000")
        categoria = ("ferro" if self._e_ferro else "titulos" if self._camada == self.camada_titulos
                     else "arranques" if self._camada == self.camada_arranques else "")
        return cor, (getattr(self, "_largura_propria", None)
                     or espessura_impressa_mm(float(properties.lineweight), categoria))

    def _caneta(self, properties) -> None:
        cor, largura = self.cor_e_largura(properties)
        obj = _CORES_PDF.get(cor)
        if obj is None:                 # EM.18 (14/12/2026): a cor lida uma vez (o texto do PDF é o mesmo)
            from reportlab.lib.colors import HexColor
            obj = _CORES_PDF[cor] = HexColor(cor)
        self.c.setStrokeColor(obj)
        self.c.setFillColor(obj)
        self.c.setLineWidth(largura * self.k)

    def draw_point(self, pos, properties) -> None:
        self._caneta(properties)
        self.c.circle(pos.x * self.k, pos.y * self.k, 0.1 * self.k, stroke=0, fill=1)

    def draw_line(self, start, end, properties) -> None:
        self._caneta(properties)
        self.c.line(start.x * self.k, start.y * self.k, end.x * self.k, end.y * self.k)

    def draw_solid_lines(self, lines, properties) -> None:
        if getattr(self, "_e_imagem", False):
            return
        self._caneta(properties)
        for a, b in lines:
            self.c.line(a.x * self.k, a.y * self.k, b.x * self.k, b.y * self.k)

    def _caminho(self, paths):
        from reportlab.lib.rl_accel import fp_str
        cam = self.c.beginPath()
        codigo, k = cam._code, self.k
        for path in paths:
            for sub in (path.sub_paths() if path.has_sub_paths else [path]):
                pts = list(sub.flattening(0.01))
                if not pts:
                    continue
                # EM.18: os mesmos «x y l» de `lineTo`, montados sem uma chamada por vértice
                cam.moveTo(pts[0].x * k, pts[0].y * k)
                codigo.extend(["%s l" % fp_str(q.x * k, q.y * k) for q in pts[1:]])
                if sub.is_closed:
                    cam.close()
        return cam

    def _desenhar_caminho(self, paths, stroke: int, fill: int, modo: int | None = None) -> None:
        """O caminho no canvas: o texto do núcleo Rust (EM.24, igual ao de `_caminho`, que é a referência e a reserva)."""
        from estructo.geometria import nucleo
        n = nucleo.modulo()
        texto = None
        if n is not None and hasattr(n, "caminho_pdf") and all(type(p).__name__ == "NumpyPath2d" for p in paths):
            texto = n.caminho_pdf([(p._vertices.tobytes(), p._commands.tobytes()) for p in paths], self.k, 0.01)
        if texto is None:
            self.c.drawPath(self._caminho(paths), stroke=stroke, fill=fill, fillMode=modo)
            return
        self.c._code.append(texto)
        self.c._strokeAndFill(stroke, fill, self.c._fillMode if modo is None else modo)

    def draw_path(self, path, properties) -> None:
        self._caneta(properties)
        self._desenhar_caminho([path], 1, 0)

    def draw_filled_paths(self, paths, properties) -> None:
        self._caneta(properties)
        self._desenhar_caminho(list(paths), 0, 1, 0)

    def draw_filled_polygon(self, points, properties) -> None:
        self._caneta(properties)
        pts = list(points.vertices())
        if len(pts) < 3:
            return
        cam = self.c.beginPath()
        cam.moveTo(pts[0].x * self.k, pts[0].y * self.k)
        for q in pts[1:]:
            cam.lineTo(q.x * self.k, q.y * self.k)
        cam.close()
        self.c.drawPath(cam, stroke=0, fill=1)

    def draw_image(self, image_data, properties) -> None:
        """G.10: a imagem da perspectiva (pixels RGBA do ezdxf e a matriz pixel → mundo, y do pixel para baixo)."""
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        img = image_data.image
        altura_px, largura_px = img.shape[0], img.shape[1]
        m = image_data.transform
        a = m.transform((0.0, float(altura_px), 0.0))           # canto de baixo, à esquerda
        b = m.transform((float(largura_px), 0.0, 0.0))          # canto de cima, à direita
        x0, y0, x1, y1 = min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y)
        pil = Image.fromarray(img).convert("RGB")
        self.c.drawImage(ImageReader(pil), x0 * self.k, y0 * self.k, (x1 - x0) * self.k, (y1 - y0) * self.k)


def exportar_pdf(projeto, edificio, folha, caminho, criterios=None, tabelas=None, montada=None):
    """PDF vetorial de uma página do tamanho do papel: em preto, menos as barras e a hachura do pilar, na cor delas.
    `montada`: a folha já montada por `dxf_da_folha` (EM.7)."""
    dxf = montada if montada is not None else dxf_da_folha(projeto, edificio, folha, criterios, tabelas)
    # 07/12/2026: a folha de planta (fôrmas, locação, cargas) com a planta como desenho da folha (desde 27/11) mantém
    # a retícula cinza da planta (desnível, faces da sapata), como a planta emitida sozinha (P.7l3)
    from estructo.desenho.emitir import CONTEUDOS_DE_PLANTA
    # EO.2: nos cortes do edifício a hachura do que é cortado sai cinza, como na entrega real (OBRA-3, folha 031)
    _pdf_do_dxf(dxf, folha, caminho, criterios, cinzas=folha.conteudo in CONTEUDOS_DE_PLANTA + ("Cortes",))
    return dxf


# (07/12/2026 21h Rodrigo: o pavimento vizinho e a arquitetura em cinza-claro; as cotas na cor 12, como no TQS; os
# eixos principais em azul, como a camada EIXOS do TQS, cor 170)
COR_FUNDO_PLANTA_PDF = "#DCC9A6"      # areia (critério cor_arquitetura_planta_pdf; era cinza #CCCCCC até 09/12/2026)
COR_EPS_SOBRE_HACHURA_PDF = "#A0A0A0"      # D-1747: o EPS sobre a hachura de desnível (o EPS solto é #C0C0C0)
COR_COTA_PLANTA_PDF = "#A50000"       # ACI 12
COR_EIXO_PLANTA_PDF = "#0000FF"       # ACI 170
ESPESSURA_EIXO_PLANTA_PDF = 0.38      # mm de papel (a 002 da entrega do TQS: 0,381 mm)


def _e_cinza(cor: str) -> bool:
    """«#rrggbb» com r = g = b: a retícula da plotagem (ACI 8, 9, 250–255), que na planta é o desnível."""
    cor = (cor or "")[:7]
    # EO.1 folha 002 (08/12/2026): o branco (ACI 7 resolvido no fundo claro) não é retícula: a hachura do solo e do
    # pavimento do corte esquemático saía branca no papel branco (sumia do PDF)
    return len(cor) == 7 and cor[1:3] == cor[3:5] == cor[5:7] and cor.lower() != "#ffffff"


def _pdf_do_dxf(dxf, folha, caminho, criterios=None, cinzas: bool = False) -> None:
    p = fl.papel_da_folha(folha, criterios)
    _desenhar_pdf(dxf, caminho, p.largura, p.altura, f"{folha.titulo} ({folha.formato})", criterios, cinzas)


MARGEM_PDF_DOCUMENTO = 10.0        # mm de papel em volta do desenho no PDF do documento


def exportar_pdf_documento(doc, caminho, criterios=None, tabelas=None, margem: float = MARGEM_PDF_DOCUMENTO):
    """PDF de um documento só (menu Arquivo do editor de armaduras, 23/11/2026): o mesmo DXF da vista na folha
    (`dxf_da_vista`, mm do modelo) levado ao papel na escala do documento (1/escala), numa página do tamanho do
    desenho mais a margem, com as cores e espessuras da folha. Devolve (largura, altura) da página em mm."""
    dxf = dxf_da_vista(doc, criterios, tabelas)
    largura, altura = no_papel(dxf, float(doc.escala or 1), margem)
    _desenhar_pdf(dxf, caminho, largura, altura, f"{doc.nome} (1:{doc.escala})", criterios)
    return largura, altura


def no_papel(dxf, escala: float, margem: float = 0.0) -> tuple[float, float]:
    """Leva o DXF (mm do modelo) ao papel na escala 1:`escala`, como a folha (o padrão das linhas também), com o canto
    de baixo à esquerda em (margem, margem). Devolve (largura, altura) em mm de papel, com a margem dos dois lados."""
    from estructo.desenho.caixa_ezdxf import bbox
    from ezdxf.math import Matrix44
    msp = dxf.modelspace()
    esc = float(escala or 1)
    m = Matrix44.scale(1.0 / esc, 1.0 / esc, 1.0)
    for e in list(msp):
        try:
            e.transform(m)
        except (NotImplementedError, AttributeError):        # o que não se transforma não vai para o papel
            msp.delete_entity(e)
            continue
        if e.dxf.hasattr("ltscale"):
            e.dxf.ltscale = e.dxf.ltscale / esc               # o padrão da linha no papel, como na folha
    caixa = bbox.extents(msp)
    if not caixa.has_data:
        raise ValueError("o desenho está vazio")
    dx, dy = margem - caixa.extmin.x, margem - caixa.extmin.y
    for e in msp:
        e.translate(dx, dy, 0.0)
    largura = caixa.size.x + 2.0 * margem
    altura = caixa.size.y + 2.0 * margem
    return largura, altura


def _desenhar_pdf(dxf, caminho, largura: float, altura: float, titulo: str, criterios=None,
                  cinzas: bool = False) -> None:
    from reportlab.pdfgen.canvas import Canvas

    from estructo.desenho import template_escritorio as te
    te.fontes_substitutas(dxf)          # 07/12/2026: sem a Swiss 721 Cn na máquina, a Arial estreitada no lugar
    k = 1.0 / MM_POR_PONTO
    c = Canvas(str(caminho), pagesize=(largura * k, altura * k))
    c.setTitle(titulo)
    c.setCreator("Estructo")
    desenhar_no_canvas(c, dxf, criterios, cinzas)
    c.showPage()
    _comprimir_paginas(c)
    c.save()


# EM.30 (24/12/2026): o desenho da garagem da OBRA-7 são 15 MB de texto no PDF, e comprimi-lo no nível padrão (6) levava
# 1,2 s; no 4 leva 0,3 s com 10 % a mais. Sem o ASCII85 do reportlab (que só serve a meio de transporte de 7 bits e aumenta
# o arquivo em 25 %), o PDF ainda sai ~10 % menor que antes. O conteúdo da página é o mesmo.
NIVEL_COMPRESSAO_PDF = 4


class _Comprimir:
    pdfname = "FlateDecode"

    def encode(self, texto):
        import zlib
        return zlib.compress(texto.encode("utf-8") if isinstance(texto, str) else texto, NIVEL_COMPRESSAO_PDF)


def _comprimir_paginas(canvas) -> None:
    """O conteúdo de cada página já com o filtro dela, no lugar do padrão do reportlab (`PDFPage.check_format`)."""
    from reportlab.pdfbase.pdfdoc import PDFStream
    for pagina in canvas._doc.Pages.pages:
        if pagina.stream and not pagina.Contents:
            pagina.Contents = PDFStream(content=pagina.stream, filters=[_Comprimir()])


SEMENTE_HACHURA_PDF = 6118          # EM.8: o sorteio do ezdxf nas hachuras com padrão, o mesmo em toda emissão


def _configurar(fundo, cr, dxf):
    """As cores e penas dos critérios de pranchas no fundo da impressão (PDF e tela do editor de folhas)."""
    fundo.camada_faixa, fundo.cor_faixa = cr.camada_faixa, cr.cor_faixa_pdf
    fundo.camada_estribos_gabarito = cr.camada_estribos_gabarito
    fundo.camada_titulos, fundo.camada_arranques = cr.camada_titulos.upper(), cr.camada_arranques.upper()
    fundo.cor_estribos_gabarito = cr.cor_estribos_gabarito_pdf
    fundo.camada_enchimentos, fundo.cor_enchimentos = cr.camada_enchimentos, cr.cor_enchimentos_pdf
    fundo.cor_enchimentos_planta = cr.cor_enchimentos_planta_pdf
    fundo.cor_pilar_morre_planta = cr.cor_pilar_morre_planta_pdf
    from estructo.desenho.planta_dxf import camada_pilar_morre
    if dxf is not None and camada_pilar_morre(dxf):
        fundo.camadas_pilar_morre = {"PILAR-PREENCHIMENTO", camada_pilar_morre(dxf).upper()}
    fundo.cor_corte_rebatido_planta = cr.cor_corte_rebatido_planta_pdf
    fundo.espessura_corte_secao = cr.espessura_corte_secao
    fundo.cor_arquitetura_planta = cr.cor_arquitetura_planta_pdf
    fundo.cor_protendida_planta = cr.cor_protendida_planta_pdf
    fundo.cor_listras_protendida_planta = cr.cor_listras_protendida_planta_pdf
    fundo.transparencia_protendida_planta = cr.transparencia_protendida_planta_pdf
    fundo.cor_desnivel_planta = cr.cor_desnivel_planta_pdf
    fundo.transparencia_desnivel_planta = cr.transparencia_desnivel_planta_pdf
    fundo.camada_nao_liberado = cr.camada_nao_liberado
    fundo.penas_camadas = penas_das_camadas(dxf)
    return fundo


def regra_da_impressao(dxf, criterios=None, cinzas: bool = False) -> _FundoReportLab:
    """A regra de cores e espessuras do PDF da folha, sem canvas: `enter_entity` a cada entidade do desenho e
    `cor_e_largura` dá a cor e a pena impressa (mm de papel). A tela do editor de folhas desenha com ela (13/12/2026)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    cr = criterios or CriteriosPranchas()
    return _configurar(_FundoReportLab(None, 1.0, cr.camada_ferro, cinzas, cr.cor_hachura_pilar_pdf), cr, dxf)


def desenhar_no_canvas(c, dxf, criterios=None, cinzas: bool = False) -> None:
    """O DXF (mm de papel) desenhado no canvas do reportlab com as cores e espessuras da folha: o mesmo desenho do
    PDF da folha (U.15e, 30/11/2026: o corte esquemático do memorial sai por aqui, igual ao da prancha)."""
    from ezdxf.addons.drawing import RenderContext
    from ezdxf.addons.drawing.config import ColorPolicy, Configuration

    from estructo.desenho import copias_ezdxf
    from estructo.desenho.fonte_romans import registrar_no_ezdxf
    from estructo.modelo.pranchas import CriteriosPranchas
    copias_ezdxf.acelerar()                # EM.24
    registrar_no_ezdxf()                   # os textos romans.shx com os traços da Romans do Estructo (16/11/2026)
    k = 1.0 / MM_POR_PONTO
    c.setLineCap(1)
    c.setLineJoin(1)
    cr = criterios or CriteriosPranchas()
    fundo = _configurar(_FundoReportLab(c, k, cr.camada_ferro, cinzas, cr.cor_hachura_pilar_pdf), cr, dxf)
    config = Configuration(color_policy=ColorPolicy.COLOR)
    # o padrão das linhas do escritório (ESTILO_TQS_*) é de papel e no DXF vai com ltscale = escala da vista, para o CAD
    # (que aplica o ltscale nas coordenadas do bloco); o desenho do ezdxf aplica o padrão já no papel: durante o PDF o
    # ltscale volta a 1 (o traço de 1 mm saía como linha cheia, 18/11/2026)
    # LY.3 (20/12/2026, Eng. Rodrigo: «os eixos não estão saindo pontilhados no PDF como deveriam»): na folha da planta
    # o $LTSCALE é o da planta (500), e o ezdxf o aplica no papel: o eixo (EIXO_PRINCIPAL, 20,32 mm de papel por ciclo)
    # e a face oculta (ESTILO_TQS_0001 da planta) vinham pela layer com 500 × o padrão (um ciclo de 10 m: linha cheia).
    # O padrão de papel vale também pela layer, e o ltscale da entidade desfaz o $LTSCALE: o ciclo fica o do papel
    from estructo.desenho import planta_dxf as pd
    global_lt = float(dxf.header.get("$LTSCALE", 1.0)) or 1.0
    de_papel = {n.dxf.name.upper() for n in dxf.linetypes
                if n.dxf.name.upper().startswith(("ESTILO_TQS", "CHAMADA_"))
                or n.dxf.name in (LINHA_TRACEJADA, pd.LINHA_EIXO_PRINCIPAL)}
    trocados = []
    for bloco in dxf.blocks:
        for e in bloco:
            tipo = e.dxf.get("linetype", "BYLAYER")
            if tipo.upper() == "BYLAYER":
                camada = dxf.layers.get(e.dxf.get("layer", "0")) if e.dxf.get("layer", "0") in dxf.layers else None
                tipo = camada.dxf.get("linetype", "CONTINUOUS") if camada is not None else "CONTINUOUS"
            alvo = 1.0 / global_lt
            if tipo.upper() in de_papel and abs(e.dxf.get("ltscale", 1.0) - alvo) > 1e-12:
                trocados.append((e, e.dxf.get("ltscale", 1.0)))
                e.dxf.ltscale = alvo
    # EM.8 (11/12/2026): o ezdxf desloca a origem das linhas da hachura com padrão de um valor sorteado
    # (`hatching._jiggle_factor`, para a linha não passar exatamente num canto do contorno); com o sorteio global, o
    # mesmo desenho saía com as linhas da hachura em outro lugar (milésimos de ponto) a cada emissão. O sorteio passa a
    # vir de um gerador com semente fixa durante o PDF: o deslocamento continua, o mesmo em toda emissão
    from ezdxf.render import hatching
    sorteio = hatching.random
    hatching.random = random.Random(SEMENTE_HACHURA_PDF)
    try:
        # EM.24: o carimbo e a tarja, iguais em todas as folhas, desenhados uma vez por processo
        from estructo.desenho import blocos_fixos as bf
        regra = (k, repr(sorted((n, sorted(v) if isinstance(v, (set, frozenset)) else v)
                                for n, v in vars(fundo).items() if n != "c")))
        bf.desenhista(c, dxf, regra)(RenderContext(dxf), fundo, config=config).draw_layout(
            dxf.modelspace(), finalize=True)
    finally:
        hatching.random = sorteio
        for e, v in trocados:
            e.dxf.ltscale = v


# P.7l2: a planta de fôrmas na folha (PDF). Unidades do DXF da planta ($INSUNITS) → mm do modelo.
MM_POR_UNIDADE = {4: 1.0, 5: 10.0, 6: 1000.0}
BLOCO_PLANTA = "PLANTA_FORMAS"


class PlantaNaoCabe(ValueError):
    pass


def areas_livres(faixas, reservas) -> list[tuple]:
    """Os retângulos máximos das faixas livres fora das áreas reservadas (notas, corte, detalhes típicos): cada
    reserva que corta um retângulo o troca pelos pedaços à esquerda, à direita, abaixo e acima dela; no fim saem os
    contidos em outro."""
    rets = [tuple(f) for f in faixas]
    for r in reservas:
        novos = []
        for q in rets:
            if r[0] >= q[2] or r[2] <= q[0] or r[1] >= q[3] or r[3] <= q[1]:
                novos.append(q)
                continue
            for p in ((q[0], q[1], r[0], q[3]), (r[2], q[1], q[2], q[3]), (q[0], q[1], q[2], r[1]),
                      (q[0], r[3], q[2], q[3])):
                if p[2] - p[0] > 1e-9 and p[3] - p[1] > 1e-9:
                    novos.append(p)
        rets = novos
    unicos = list(dict.fromkeys(rets))
    return [q for q in unicos if not any(o != q and o[0] <= q[0] and o[1] <= q[1] and o[2] >= q[2] and o[3] >= q[3]
                                         for o in unicos)]


def escala_da_planta(largura_mm: float, altura_mm: float, papel, escala: float, criterios=None) -> tuple[int, tuple]:
    """A escala 1:N em que a planta (largura × altura em mm do modelo) cabe numa das faixas livres do papel, com o
    afastamento da moldura dos critérios: a da vista (`escala`) se couber; senão a usual seguinte que caiba, se os
    critérios permitem reduzir a escala (`permitir_reducao_escala`). As áreas reservadas da folha ficam livres.
    Devolve (N, retângulo escolhido: o de maior área entre os que cabem)."""
    from estructo.desenho.montagem import ESCALAS_USUAIS
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    a = c.afastamento_moldura
    faixas = [(f[0] + a, f[1] + a, f[2] - a, f[3] - a)
              for f in areas_livres(papel.faixas_livres, (papel.reservas or {}).values())]
    n0 = float(escala)
    candidatas = [n0] + ([float(e) for e in ESCALAS_USUAIS if e > n0] if c.permitir_reducao_escala else [])
    for n in candidatas:
        w, h = largura_mm / n, altura_mm / n
        cabe = [f for f in faixas if w <= f[2] - f[0] + 1e-9 and h <= f[3] - f[1] + 1e-9]
        if cabe:
            return (int(n) if float(n).is_integer() else n), max(cabe, key=lambda f: (f[2] - f[0]) * (f[3] - f[1]))
    raise PlantaNaoCabe(f"a planta 1:{n0:g} ({largura_mm / n0:.0f} × {altura_mm / n0:.0f} mm) não cabe na folha "
                        f"{papel.formato}; troque o formato da folha"
                        + ("" if c.permitir_reducao_escala else " ou permita reduzir a escala nos critérios"))


CAMADAS_TABELA = ("NOTA-CAIXA", "NOTA-TEXTO")       # o «CONSUMO PREVISTO DE MATERIAIS» (quantitativos_planta)


def tabela_embaixo(planta, escala: float) -> bool:
    """T.10f (OBRA-2, 02-COBERTURA: 1015 × 508 mm na 1:50, a A0 não comporta): a tabela de consumo, que a planta traz à
    direita (`quantitativos_planta.tabela_ao_lado`), vai para baixo do desenho, alinhada pela direita e à mesma
    distância de papel (`AFASTAMENTO_MM`). Devolve se havia tabela para mover."""
    from estructo.desenho.caixa_ezdxf import bbox
    from estructo.desenho.quantitativos_planta import AFASTAMENTO_MM
    msp = planta.modelspace()
    tabela = [e for e in msp if e.dxf.layer.upper() in CAMADAS_TABELA]
    resto = [e for e in msp if e.dxf.layer.upper() not in CAMADAS_TABELA]
    if not tabela or not resto:
        return False
    ct, cr = bbox.extents(tabela, fast=True), bbox.extents(resto, fast=True)
    if not ct.has_data or not cr.has_data:
        return False
    mm = MM_POR_UNIDADE.get(int(planta.header.get("$INSUNITS", 5)), 10.0)
    afast = AFASTAMENTO_MM * float(escala) / mm                 # mm de papel → unidades da planta
    dx, dy = cr.extmax.x - ct.extmax.x, (cr.extmin.y - afast) - ct.extmax.y
    for e in tabela:
        e.translate(dx, dy, 0.0)
    return True


def dxf_da_folha_planta(projeto, edificio, folha, planta, escala: float, criterios=None):
    """A folha com a planta de fôrmas (o DXF da P.7l1, `planta`) num bloco inserido na escala 1:N, centrado na faixa
    livre em que coube. Devolve (documento, N)."""
    from estructo.desenho.caixa_ezdxf import bbox
    from ezdxf.addons.importer import Importer
    p = fl.papel_da_folha(folha, criterios)
    mm = MM_POR_UNIDADE.get(int(planta.header.get("$INSUNITS", 5)), 10.0)
    caixa = bbox.extents(planta.modelspace(), fast=True)
    if not caixa.has_data:
        raise ValueError("a planta do pavimento está vazia")
    largura, altura = caixa.size.x * mm, caixa.size.y * mm
    import dataclasses
    from estructo.modelo.pranchas import CriteriosPranchas
    sem_reducao = dataclasses.replace(criterios or CriteriosPranchas(), permitir_reducao_escala=False)
    try:                                        # na escala da vista com a tabela ao lado; senão, com ela embaixo
        n, faixa = escala_da_planta(largura, altura, p, escala, sem_reducao)
    except PlantaNaoCabe:
        if tabela_embaixo(planta, escala):
            caixa = bbox.extents(planta.modelspace(), fast=True)
            largura, altura = caixa.size.x * mm, caixa.size.y * mm
        n, faixa = escala_da_planta(largura, altura, p, escala, criterios)
    dxf = dxf_da_folha(projeto, edificio, folha, criterios, escala=f"1:{n}")
    bloco = dxf.blocks.new(BLOCO_PLANTA)
    imp = Importer(planta, dxf)
    imp.import_entities(planta.modelspace(), target_layout=bloco)
    imp.finalize()
    from estructo.desenho.planta_dxf import VAR_PILAR_MORRE, camada_pilar_morre
    if camada_pilar_morre(planta):          # a layer do pilar que morre segue para o PDF (20/12/2026)
        dxf.header.custom_vars.replace(VAR_PILAR_MORRE, camada_pilar_morre(planta)) \
            if dxf.header.custom_vars.has_tag(VAR_PILAR_MORRE) else \
            dxf.header.custom_vars.append(VAR_PILAR_MORRE, camada_pilar_morre(planta))
    s = mm / n                                              # unidades da planta → mm de papel
    cx, cy = (faixa[0] + faixa[2]) / 2.0, (faixa[1] + faixa[3]) / 2.0
    dxf.modelspace().add_blockref(BLOCO_PLANTA, (cx - caixa.center.x * s, cy - caixa.center.y * s),
                                  dxfattribs={"xscale": s, "yscale": s, "layer": camadas_da_folha(_criterios(criterios))[0]})
    # tracejados: o mesmo comprimento no papel que a planta teria na escala da vista
    dxf.header["$LTSCALE"] = float(planta.header.get("$LTSCALE", 1.0)) * n / float(escala)
    return dxf, n


def exportar_pdf_planta(projeto, edificio, folha, planta, escala: float, caminho, criterios=None) -> int:
    """P.7l2: o PDF da folha de fôrmas, com a planta do pavimento (DXF da P.7l1) na escala da vista. Em preto, menos
    as hachuras em tom de cinza (o desnível, ACI 9), que ficam cinza como na tela. Devolve N."""
    dxf, n = dxf_da_folha_planta(projeto, edificio, folha, planta, escala, criterios)
    _pdf_do_dxf(dxf, folha, caminho, criterios, cinzas=True)
    return n
