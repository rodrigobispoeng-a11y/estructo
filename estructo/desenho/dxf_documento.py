"""DXF do documento de desenho (P.5, ADR-0007: os dados do Estructo são a fonte e o DXF é saída). Sem Qt; ezdxf (MIT).

Exportação por níveis: cada nível do documento vira uma camada do DXF com a cor do número dele (ACI 1 a 255, D-136).
O nome da camada sai da tabela de conversão do tipo do documento (`camadas.converter`, PLANEJAMENTO 13.5) quando ela
é dada; sem tabela, `N<número com 3 dígitos>-<nome do nível>` (hipótese D-148, até o arquivo único da F.5).

Unidade do arquivo: cm por padrão, como os desenhos de elemento do TQS (PADRAO-DESENHO-ARMACAO 9), ou mm ou m;
`$INSUNITS` diz qual. Textos em altura de papel × escala (2,0 mm a 1:50 = 10 cm). Os textos do ferro e das tabelas
usam o estilo "Romans" (romans.shx), com a âncora no meio da base, como na tela.

Identidade: cada entidade gravada leva em XDATA (aplicação "ESTRUCTO") só o id do objeto do documento. O objeto
inteiro vai em JSON num XRECORD por id do dicionário "ESTRUCTO_OBJETOS" (pedaços de até 250 caracteres; o XRECORD não
tem o limite de cerca de 16 KB do XDATA por entidade, revisão da P.5), e o cabeçalho do documento (tipo, nome,
escala, níveis, id, ordem dos objetos) num XRECORD "ESTRUCTO" do dicionário raiz. É o que a reabertura usa para refazer
ferros, tabelas e anotações sem perda (P.5b); a geometria do DXF é o desenho para o CAD.

O que entra no desenho do DXF: primitivas (LINE, LWPOLYLINE, CIRCLE, ARC); ferros pela representação da P.3d2 (eixo
com as dobras, faixa, marcadores e textos); tabela de ferros e resumo de aço (P.3g2); anotações Texto e Nota (TEXT),
Cota linear e Cota alinhada (DIMENSION) e Hachura (HATCH). As outras anotações (nível, inclinação, título, nuvem,
chamada, tag, cotas angular, de arco, de raio e de diâmetro) vão como um POINT no ponto de inserção, com o objeto em
XDATA, e ficam contadas no relatório (hipótese D-148).
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import estilos_cota as ec
from estructo.desenho import padroes_hachura as ph
from estructo.desenho.nuvem_revisao import pontos_dxf

FAIXA = " - faixa"               # sufixo da camada da linha da faixa de distribuição de um ferro (sai preta)
APLICACAO = "ESTRUCTO"
DICIONARIO_OBJETOS = "ESTRUCTO_OBJETOS"
ESTILO_ROMANS = "Romans"
# padrão da hachura do desenho → (padrão ISO do DXF, ângulo); «Sólida» é o preenchimento cheio e «Terra», o EARTH
# 16/11/2026 (Eng. Rodrigo, detalhe do muro): o contorno da seção e os ferros saem com 0,35 mm, como no CAD do
# escritório; 17/11/2026: vale para TODOS os detalhes de armadura (`armadura_*` e punção). Lineweight do DXF em
# centésimos de mm
ESPESSURA_GROSSA = 35
# 05/12/2026 (Eng. Rodrigo, estilo de plotagem): os ferros da camada FERRO (cor 160) de todos os detalhamentos de
# armaduras com 0,40 mm; o contorno e as barras/estribos na seção (FERROLONG) continuam com 0,35
ESPESSURA_FERRO = 40
# 05/12/2026 20h47 Cuiabá (Eng. Rodrigo): a linha de contorno das seções em corte com 0,20 mm (era 0,35 desde 17/11)
ESPESSURA_CONTORNO = 20
# 17/11/2026 (Eng. Rodrigo, corte da viga): a barra longitudinal cortada é um círculo com hachura sólida preta e contorno
# de 0,1 mm impresso (camada das barras cortadas, preta no PDF)
ESPESSURA_BARRA_CORTADA = 9          # 0,09 mm: a pena válida do DXF mais perto de 0,1 (o PDF imprime 0,10)
# pedido do Eng. Rodrigo (20/11/2026): na sapata (círculos vazados das barras cortadas) a linha é de 0,2 mm
ESPESSURA_BARRA_CORTADA_SAPATA = 20
ESPESSURA_FORMA_DE_FUNDO = 15         # 0,15 mm: vigas da forma ao fundo das plantas de lajes (Eng. Rodrigo, 21/11/2026)
NIVEIS_FORMA_DE_FUNDO = {"vigas (forma de fundo)"}
NIVEIS_CONTORNO = {"forma no corte", "forma", "pilar (seção)"}


def _e_detalhe(doc) -> bool:
    tipo = getattr(doc, "tipo", "") or ""
    return tipo.startswith("armadura_") or tipo == "puncao"


# MET.22d: os níveis das perspectivas da estrutura metálica, com a pena mais fina que o PDF imprime
PERSPECTIVA, ESPESSURA_DA_PERSPECTIVA = "(perspectiva)", 13


def espessura_do_nivel(doc, nome_nivel: str) -> int | None:
    """Lineweight do nível no DXF: 0,35 mm no contorno da seção e nos ferros (barras, armaduras, estribos) dos
    detalhes de armadura; None = o da camada (cotas, textos, tabelas, círculos e pontos das barras cortadas)."""
    if getattr(doc, "tipo", "") == "estrutura_metalica" and (nome_nivel or "").endswith(PERSPECTIVA):
        return ESPESSURA_DA_PERSPECTIVA
    if not _e_detalhe(doc):
        return None
    n = (nome_nivel or "").strip().lower()
    if "gabarito" in n:
        return None                                      # os estribos dentro da viga: linha fina (18/11/2026)
    if n in NIVEIS_FORMA_DE_FUNDO:
        return ESPESSURA_FORMA_DE_FUNDO
    if n in NIVEIS_CONTORNO:
        return ESPESSURA_CONTORNO
    if "cortad" in n:
        # nos blocos também (Eng. Rodrigo, 21/11/2026: o pilar sobre o bloco com as definições das sapatas)
        return ESPESSURA_BARRA_CORTADA_SAPATA if ("sapata" in n or "bloco" in n) else ESPESSURA_BARRA_CORTADA
    if any(k in n for k in ("ferro", "barra", "armadura", "estribo")) and not any(
            k in n for k in ("tabela", "cortad", "círculo", "texto")):
        # na seção ou arranque: FERROLONG (`saida_folha.categoria_do_nivel`), 0,35; o resto vai para a FERRO, 0,40
        return ESPESSURA_GROSSA if ("na seção" in n or "arranque" in n) else ESPESSURA_FERRO
    return None


FONTE_ROMANS = "romans.shx"
ARCO_NUVEM_MM = 6.0                            # a corda dos arcos da nuvem de revisão, como na tela
METROS_POR_UNIDADE = {"mm": 0.001, "cm": 0.01, "m": 1.0}
INSUNITS = {"mm": 4, "cm": 5, "m": 6}
PEDACO = 250                                   # caracteres por grupo 1000 do XDATA (o limite do DXF é 255)
_NAO_NOME = re.compile(r"[^A-Za-z0-9_\-$]+")


@dataclass
class RelatorioExportacao:
    entidades: Counter = field(default_factory=Counter)
    so_ponto: Counter = field(default_factory=Counter)       # anotações gravadas só como POINT

    def resumo(self) -> str:
        texto = "Gravados: " + ", ".join(f"{n} {t}" for t, n in sorted(self.entidades.items()))
        if self.so_ponto:
            texto += ". Só com o ponto: " + ", ".join(f"{n} {t}" for t, n in sorted(self.so_ponto.items()))
        return texto + "."


def nome_da_camada(doc: dd.DocumentoDesenho, numero: int, tabelas=None) -> str:
    """A camada do nível: pela tabela de conversão do tipo do documento, ou `N007-Ferros` (D-148)."""
    if tabelas:
        from estructo.desenho.camadas import converter
        nome = converter(tabelas, doc.tabela_camadas, numero)
        if nome:
            return _NAO_NOME.sub("_", nome.strip()) or f"N{numero:03d}"
    nivel = doc.nivel(numero)
    sufixo = _NAO_NOME.sub("_", nivel.nome.strip()).strip("_") if nivel else ""
    return f"N{numero:03d}" + (f"-{sufixo}" if sufixo else "")


def _pedacos(texto: str) -> list[str]:
    return [texto[k:k + PEDACO] for k in range(0, len(texto), PEDACO)] or [""]


def _json_objeto(o: dd.ObjetoDesenho) -> str:
    return json.dumps(asdict(o), ensure_ascii=False, separators=(",", ":"))


def exportar(doc: dd.DocumentoDesenho, caminho=None, unidade: str = "cm", tabelas=None, guardar_objetos: bool = True):
    """Grava o documento em DXF (R2018). Devolve (documento do ezdxf, relatório); com `caminho`, salva nele.
    `guardar_objetos` False (EM.17, 14/12/2026): sem o JSON de cada objeto no dicionário raiz (o que `abrir` lê para
    reabrir o DXF no Estructo); a folha só copia as entidades do espaço do modelo e não o usa."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    if unidade not in METROS_POR_UNIDADE:
        raise ValueError("unidade deve ser mm, cm ou m")
    erros = dd.validar(doc)
    if erros:
        raise dd.DocumentoInvalido("; ".join(erros))
    k = 1.0 / METROS_POR_UNIDADE[unidade]                     # unidades do DXF por metro
    papel = doc.escala / 1000.0 * k                           # unidades do DXF por mm de papel
    dxf = ezdxf.new("R2018", setup=True)
    dxf.header["$INSUNITS"] = INSUNITS[unidade]
    dxf.appids.add(APLICACAO)
    if ESTILO_ROMANS not in dxf.styles:
        dxf.styles.add(ESTILO_ROMANS, font=FONTE_ROMANS)
    camadas = {}
    nomes_niveis = {n.numero: n.nome for n in doc.niveis}
    for n in doc.niveis:
        nome = nome_da_camada(doc, n.numero, tabelas)
        if nome not in dxf.layers:
            dxf.layers.add(nome, color=n.numero)
        camadas[n.numero] = nome
    cabecalho = {"tipo": doc.tipo, "nome": doc.nome, "escala": doc.escala, "id": doc.id, "unidade": unidade,
                 "niveis": [asdict(n) for n in doc.niveis], "formato": dd.FORMATO, "versao_formato": dd.VERSAO_FORMATO,
                 "ordem": [o.id for o in doc.objetos]}
    xr = dxf.rootdict.add_xrecord(APLICACAO)
    xr.reset([(1, p) for p in _pedacos(json.dumps(cabecalho, ensure_ascii=False, separators=(",", ":")))])
    if guardar_objetos:
        guardados = dxf.rootdict.add_new_dict(DICIONARIO_OBJETOS)
        for o in doc.objetos:
            guardados.add_xrecord(o.id).reset([(1, p) for p in _pedacos(_json_objeto(o))])
    msp = dxf.modelspace()
    rel = RelatorioExportacao()

    def pt(p):
        return (float(p[0]) * k, float(p[1]) * k)

    for o in doc.objetos:
        atrib = {"layer": camadas[o.nivel]}
        atrib_texto = dict(atrib)                     # texto na pena da camada: a Romans é traço, engrossaria
        lw = espessura_do_nivel(doc, nomes_niveis.get(o.nivel, ""))
        if lw is not None:
            atrib["lineweight"] = lw
        novas = []

        def prim(p):
            if p.tipo == "Linha":
                novas.append(msp.add_line(pt(p.pontos[0]), pt(p.pontos[1]), dxfattribs=atrib))
            elif p.tipo == "Polilinha":
                novas.append(msp.add_lwpolyline([pt(q) for q in p.pontos], close=bool(p.fechada), dxfattribs=atrib))
            elif p.tipo == "Círculo":
                novas.append(msp.add_circle(pt(p.pontos[0]), p.raio * k, dxfattribs=atrib))
            elif p.tipo == "Arco":
                a0 = math.degrees(p.inicio)
                novas.append(msp.add_arc(pt(p.pontos[0]), p.raio * k, a0, a0 + math.degrees(p.varredura),
                                         dxfattribs=atrib))

        def texto_centrado(t):
            e = msp.add_text(t.texto, height=t.altura_texto * papel,
                             dxfattribs={**atrib_texto, "style": ESTILO_ROMANS, "rotation": math.degrees(t.angulo)})
            e.set_placement(pt(t.pontos[0]), align=TextEntityAlignment.CENTER)
            novas.append(e)

        if o.primitiva is not None:
            prim(o.primitiva)
        elif o.ferro is not None:
            from estructo.desenho.ferro_desenho import formato_dos_ferros, representacao
            rep = representacao(o.ferro, doc.escala, formato_dos_ferros(doc))
            for p in rep.eixo:
                prim(p)
            n_eixo = len(novas)
            for p in rep.faixa:
                prim(p)
            # a linha da faixa de distribuição vai para a camada «<nível> - faixa», preta (pedido do Eng. Rodrigo,
            # 15/11/2026): a folha (`saida_folha`) a tira da camada do ferro
            camada_faixa = camadas[o.nivel] + FAIXA
            if camada_faixa not in dxf.layers:
                dxf.layers.add(camada_faixa, color=7)
            for e in novas[n_eixo:]:
                e.dxf.layer = camada_faixa
                if lw is not None:
                    e.dxf.lineweight = -1            # a faixa fica na pena da camada, fina
            for t in rep.textos:
                texto_centrado(t)
        elif o.tabela is not None:
            from estructo.desenho.relacao_ferros import desenho_do_objeto
            rep = desenho_do_objeto(o.tabela, doc, doc.escala)
            for p in rep.linhas:
                prim(p)
            for t in rep.textos:
                texto_centrado(t)
        else:
            a = o.anotacao
            partes = cm.partes(doc, a)
            if partes is not None:                   # MET.30: solda, marca e cota de fabricação, com o traço da tela
                for q in partes.linhas:
                    novas.append(msp.add_lwpolyline([pt(z) for z in q], dxfattribs=atrib) if len(q) > 2 else
                                 msp.add_line(pt(q[0]), pt(q[1]), dxfattribs=atrib))
                for c, r in partes.circulos:
                    novas.append(msp.add_circle(pt(c), r * k, dxfattribs=atrib))
                for q in partes.cheios:
                    h = msp.add_hatch(color=256, dxfattribs=atrib)
                    h.paths.add_polyline_path([pt(z) for z in q], is_closed=True)
                    novas.append(h)
                for t, p, altura, alinhar, angulo in partes.textos:
                    e = msp.add_text(t, height=altura * papel, dxfattribs={**atrib_texto, "style": ESTILO_ROMANS, "rotation": math.degrees(angulo)})
                    e.set_placement(pt(p), align={"esquerda": TextEntityAlignment.LEFT, "direita": TextEntityAlignment.RIGHT}.get(
                        alinhar, TextEntityAlignment.CENTER))
                    novas.append(e)
            elif a.tipo == "Nuvem" and cm.da_metalica(doc) and len(a.pontos) == 2:
                novas.append(msp.add_lwpolyline([(x * k, y * k, i * k, f * k, b) for x, y, i, f, b in
                                                 pontos_dxf(a.pontos[0], a.pontos[1], ARCO_NUVEM_MM * doc.escala / 1000.0)],
                                                format="xyseb", close=True, dxfattribs=atrib))
            elif a.tipo in ("Texto", "Nota"):
                e = msp.add_text(a.texto.replace("\n", " "), height=a.altura_texto * papel,   # Romans (16/11/2026)
                                 dxfattribs={**atrib_texto, "style": ESTILO_ROMANS, "rotation": math.degrees(a.angulo)})
                e.set_placement(pt(a.pontos[0]), align=TextEntityAlignment.LEFT)
                novas.append(e)
            elif a.tipo == "Chamada" and len(a.pontos) >= 2 and math.dist(a.pontos[0], a.pontos[-1]) > 1e-9:
                # texto com chamada e TAG do ferro (23/11/2026): a linha, o patamar, a seta cheia na ponta e o texto;
                # na TAG do ferro (estilo «ferro») as linhas do texto centradas umas nas outras
                for prim_ in chamada_no_papel(a, doc.escala):
                    prim(prim_)
                    if prim_.fechada and (getattr(a, "terminacao", "") or "Seta cheia") == "Seta cheia":
                        novas.append(msp.add_solid([pt(q) for q in prim_.pontos], dxfattribs=atrib))  # seta cheia
                for texto_, (x_, y_), alinhar in textos_da_chamada(a, doc.escala):
                    e = msp.add_text(texto_, height=a.altura_texto * papel,
                                     dxfattribs={**atrib_texto, "style": ESTILO_ROMANS})
                    e.set_placement(pt((x_, y_)), align={"esquerda": TextEntityAlignment.LEFT,
                                                         "direita": TextEntityAlignment.RIGHT,
                                                         "centro": TextEntityAlignment.CENTER}[alinhar])
                    novas.append(e)
            elif a.tipo in ("Cota linear", "Cota alinhada") and len(a.pontos) == 3:
                p1, p2, pos = (pt(q) for q in a.pontos)
                # P.6h8d: a medida em cm, como as cotas do Estructo (`cotas.ParametrosCota`: cm, sem casas); o estilo
                # EZDXF supõe o desenho em m (DIMLFAC 100) e o documento sai em mm: 4,50 m saía «450000»
                # 06/12/2026: o resto do DIMSTYLE é o estilo de cota dos detalhes (`estilos_cota.DETALHE`, o da seção do
                # pilar): tique a 45°, chamadas e texto do lado de fora como na tela
                if a.tipo == "Cota alinhada":
                    direcao = None
                else:
                    direcao = (1.0, 0.0) if (a.orientacao or _orientacao(a.pontos)) == "horizontal" else (0.0, 1.0)
                abaixo = ec.texto_abaixo(p1, p2, pos, ec.DETALHE, direcao)
                sobre = {**ec.dimstyle(ec.DETALHE, papel, a.altura_texto, abaixo), "dimlfac": 100.0 / k}
                txt = a.texto or "<>"
                if a.tipo == "Cota alinhada":
                    dist = _distancia_assinada(p1, p2, pos)
                    dim = msp.add_aligned_dim(p1=p1, p2=p2, distance=dist, text=txt, dxfattribs=atrib,
                                              override=sobre)
                else:
                    orient = a.orientacao or _orientacao(a.pontos)
                    dim = msp.add_linear_dim(base=pos, p1=p1, p2=p2, angle=0 if orient == "horizontal" else 90,
                                             text=txt, dxfattribs=atrib, override=sobre)
                dim.render()
                if not txt.strip() and dim.dimension.dxf.get("text_midpoint") is None:
                    # P.6h8d: cota sem texto (a do modelo que não vale para o projeto): o ezdxf não grava o ponto do
                    # texto e a cópia da cota (bloco da vista na folha) falha sem ele
                    dim.dimension.dxf.text_midpoint = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, 0.0)
                novas.append(dim.dimension)
            elif a.tipo == "Hachura" and len(a.pontos) >= 3:
                if getattr(a, "fundo_hachura", ""):   # 22/11/2026 21h03: o fundo sólido, por baixo do padrão
                    fundo = msp.add_hatch(color=256, dxfattribs=atrib)
                    fundo.rgb = tuple(int(a.fundo_hachura[i:i + 2], 16) for i in (1, 3, 5))
                    fundo.transparency = 1.0 - max(0.0, min(1.0, float(a.opacidade_fundo)))
                    fundo.paths.add_polyline_path([pt(q) for q in a.pontos], is_closed=True)
                    fundo.set_solid_fill(rgb=fundo.rgb)
                    novas.append(fundo)
                h = msp.add_hatch(color=256, dxfattribs=atrib)
                if a.cor:                        # cor própria da hachura (#RRGGBB); vazia = a da camada
                    h.rgb = tuple(int(a.cor[i:i + 2], 16) for i in (1, 3, 5))
                h.paths.add_polyline_path([pt(q) for q in a.pontos], is_closed=True)
                if a.padrao_hachura in ph.PADROES_CAD and a.padrao_hachura != "Sólida":
                    # 22/11/2026 20h49: todos os padrões pela tabela do CAD (`padroes_hachura`), os mesmos da tela;
                    # Terra (Q.9g2) e Solo (muro) com as escalas de antes; os ISO do ezdxf estão em mm
                    nome, angulo, fator = ph.PADROES_CAD[a.padrao_hachura]
                    h.set_pattern_fill(nome, scale=fator * getattr(a, "escala_hachura", 1.0) * doc.escala * k / 1000.0,
                                       angle=angulo + getattr(a, "angulo_hachura", 0.0))
                borda = _borda_da_hachura(msp, a, atrib, [pt(q) for q in a.pontos])
                if borda is not None:
                    novas.append(borda)
                novas.append(h)
            else:
                novas.append(msp.add_point(pt(a.pontos[0]) if a.pontos else (0.0, 0.0), dxfattribs=atrib))
                rel.so_ponto[a.tipo] += 1
        for e in novas:
            e.set_xdata(APLICACAO, [(1000, "id"), (1000, o.id)])
            rel.entidades[e.dxftype()] += 1
    if caminho is not None:
        gravar_sem_lineweight(dxf, caminho)
    return dxf, rel


def gravar_sem_lineweight(dxf, caminho) -> None:
    """Grava o DXF sem o lineweight nas entidades (pedido do Eng. Rodrigo de 05/12/2026: no DXF a espessura é a da
    layer e do CTB). O documento em memória não muda: o PDF e a folha na tela leem dele as espessuras impressas."""
    tiradas = []
    for bloco in dxf.blocks:                              # o espaço do modelo, o do papel e os blocos
        for e in bloco:
            if e.dxf.hasattr("lineweight") and e.dxf.lineweight != -1:
                tiradas.append((e, e.dxf.lineweight))
                e.dxf.discard("lineweight")
    try:
        from estructo.desenho import blocos_fixos as bf
        with bf.gravacao_rapida(dxf):                     # EM.24: o carimbo e a tarja, iguais em todas as folhas
            dxf.saveas(str(Path(caminho)))
    finally:
        for e, lw in tiradas:
            e.dxf.lineweight = lw


TIPOS_DE_LINHA_BORDA = {"Tracejada": "DASHED", "Pontilhada": "DOT", "Traço-ponto": "DASHDOT"}


# texto com chamada e TAG do ferro no DXF (23/11/2026): a mesma geometria da tela (`anotacoes.CHAMADA_MM`), em mm de
# papel; a altura da linha de texto (1,6 × a altura das letras) é a usual da Romans
SETA_CHAMADA_MM, MEIA_LARGURA_SETA_MM, PATAMAR_MM, FOLGA_MM = 2.5, 0.6, 2.0, 1.0
ENTRELINHA = 1.6


def chamada_no_papel(a, escala: int) -> list:
    """As primitivas (m) da chamada `a`: a linha da ponta à quebra (passando pelas dobras, DT.2c), o patamar horizontal
    e a seta cheia na ponta, alinhada ao primeiro trecho."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    mm = escala / 1000.0
    pts = [tuple(map(float, q)) for q in a.pontos]
    (ax, ay), (bx, by) = pts[0], pts[-1]
    (p0, p1), _textos = geometria_da_chamada(a, mm)
    prims = [Primitiva("Linha", [p1, p0])]
    cx, cy = pts[1]
    comp = math.dist((ax, ay), (cx, cy))
    ux, uy = (ax - cx) / comp, (ay - cy) / comp           # do primeiro trecho para a ponta
    term = getattr(a, "terminacao", "Seta cheia") or "Seta cheia"
    inicio = (ax, ay)
    if term in ("Seta cheia", "Seta vazada"):
        c, w = _seta_da_chamada(a, mm)
        base = (ax - ux * c, ay - uy * c)
        prims.append(Primitiva("Polilinha", [(ax, ay), (base[0] - uy * w, base[1] + ux * w),
                                             (base[0] + uy * w, base[1] - ux * w)], fechada=True))
        if c < comp:
            inicio = base
    elif term == "Seta aberta":                         # DT.2c: as duas abas em V, a linha vai até a ponta
        c, w = _seta_da_chamada(a, mm)
        base = (ax - ux * c, ay - uy * c)
        prims.append(Primitiva("Polilinha", [(base[0] - uy * w, base[1] + ux * w), (ax, ay),
                                             (base[0] + uy * w, base[1] - ux * w)]))
    elif term == "Círculo":
        prims.append(Primitiva("Círculo", [(ax, ay)], raio=1.0 * mm))
    if len(pts) == 2:
        prims.insert(0, Primitiva("Linha", [inicio, (bx, by)]))
    else:
        prims.insert(0, Primitiva("Polilinha", [inicio, *pts[1:]]))
    return prims


def _seta_da_chamada(a, mm: float) -> tuple[float, float]:
    """(comprimento, meia largura) da seta da chamada: a padrão ou, com `tamanho_seta` (DT.2c), esse comprimento na
    mesma proporção."""
    t = float(getattr(a, "tamanho_seta", 0.0) or 0.0)
    if t <= 0:
        return SETA_CHAMADA_MM * mm, MEIA_LARGURA_SETA_MM * mm
    return t * mm, t * MEIA_LARGURA_SETA_MM / SETA_CHAMADA_MM * mm


def _lado_da_chamada(pts) -> float:
    """+1 com o texto à direita da quebra, -1 à esquerda: o lado para onde o último trecho anda (com dobras, DT.2c,
    o trecho da última dobra até a quebra; sem dobras, da ponta até a quebra)."""
    return 1.0 if pts[-1][0] >= pts[-2][0] else -1.0


def _ligacao(a) -> tuple[str, int]:
    """(modo, linha) da ligação do patamar com o texto (DT.2c): ("", 0) no meio do bloco; ("linha", k) no meio da
    linha k (1 = a de cima); ("sob", k) com o texto apoiado no patamar, que passa sob a linha k ao longo do texto."""
    v = str(getattr(a, "ligacao", "") or "")
    modo, _, k = v.partition(":")
    if modo in ("linha", "sob") and k.isdigit() and int(k) >= 1:
        return modo, int(k)
    return "", 0


def geometria_da_chamada(a, mm: float):
    """(patamar (início, fim), [(linha de texto, (x, y) da linha de base, alinhamento)]) da chamada `a`, com `mm` =
    unidades do modelo por mm de papel. Padrão: patamar de 2 mm e o texto 1 mm depois, as linhas em volta da altura do
    patamar, alinhadas pelo lado (TAG do ferro: centradas). DT.2c (07/12/2026, detalhes típicos do escritório iguais
    ao original): `alinhamento` «esquerda»/«direita»/«centro» fixa o alinhamento das linhas; `ligacao` «linha:k» põe o patamar
    no meio da linha k e «sob:k» apoia o texto no patamar (1 mm acima dele), que passa sob o texto inteiro."""
    from estructo.desenho.fonte_romans import largura_do_texto
    pts = [tuple(map(float, q)) for q in a.pontos]
    bx, by = pts[-1]
    lado = _lado_da_chamada(pts)
    linhas = (a.texto or "").split("\n")
    n = len(linhas)
    h = a.altura_texto * mm
    alt = ENTRELINHA * h
    larg = max(largura_do_texto(t, a.altura_texto) for t in linhas) * mm
    modo, k = _ligacao(a)
    k = min(k, n)
    if modo == "sob":
        x0 = bx + lado * FOLGA_MM * mm
        fim = bx + lado * (2 * FOLGA_MM * mm + larg)
        base_k = by + FOLGA_MM * mm
        bases = [base_k + (k - 1 - i) * alt if i < k else by - FOLGA_MM * mm - h - (i - k) * alt for i in range(n)]
    else:
        x0 = bx + lado * (PATAMAR_MM + FOLGA_MM) * mm
        fim = bx + lado * PATAMAR_MM * mm
        if modo == "linha":
            bases = [by - h / 2 - (i - (k - 1)) * alt for i in range(n)]
        else:
            bases = [by + (n - 1) / 2 * alt - i * alt - h / 2 for i in range(n)]
    alinhamento = str(getattr(a, "alinhamento", "") or "")
    esquerda = x0 if lado > 0 else x0 - larg
    if getattr(a, "estilo", "") == "ferro" and not alinhamento:
        x, alinhar = esquerda + larg / 2, "centro"
    elif alinhamento == "esquerda":
        x, alinhar = esquerda, "esquerda"
    elif alinhamento == "direita":
        x, alinhar = esquerda + larg, "direita"
    elif alinhamento == "centro":
        x, alinhar = esquerda + larg / 2, "centro"
    else:
        x, alinhar = x0, ("esquerda" if lado > 0 else "direita")
    return ((bx, by), (fim, by)), [(t, (x, bases[i]), alinhar) for i, t in enumerate(linhas)]


def textos_da_chamada(a, escala: int) -> list:
    """[(linha de texto, (x, y) em m, alinhamento)] da chamada `a` (`geometria_da_chamada`)."""
    return geometria_da_chamada(a, escala / 1000.0)[1]


def _borda_da_hachura(msp, a, atrib, pontos):
    """22/11/2026 21h04: a borda da hachura personalizada (cor, espessura ou estilo próprios) sai como polilinha
    fechada; a borda padrão (contínua, fina, na cor das linhas) e «Sem borda» não geram linha, como antes."""
    estilo = getattr(a, "borda_hachura", "Contínua")
    espessura = float(getattr(a, "espessura_borda_hachura", 0.0) or 0.0)
    cor = getattr(a, "cor_borda", "")
    if estilo == "Sem borda" or (estilo == "Contínua" and espessura <= 0 and not cor):
        return None
    from ezdxf.lldxf.const import VALID_DXF_LINEWEIGHTS
    linha = msp.add_lwpolyline(pontos, close=True, dxfattribs=dict(atrib))
    tinta = cor or a.cor
    if tinta:
        linha.rgb = tuple(int(tinta[i:i + 2], 16) for i in (1, 3, 5))
    if espessura > 0:
        linha.dxf.lineweight = min(VALID_DXF_LINEWEIGHTS, key=lambda v: abs(v - espessura * 100))
    if estilo in TIPOS_DE_LINHA_BORDA and TIPOS_DE_LINHA_BORDA[estilo] in msp.doc.linetypes:
        linha.dxf.linetype = TIPOS_DE_LINHA_BORDA[estilo]
    return linha


def _orientacao(pontos) -> str:
    """A da cota linear sem orientação gravada: a mesma regra da tela (`cotas.orientacao_linear`)."""
    from estructo.desenho.cotas import orientacao_linear
    return orientacao_linear(*(tuple(q) for q in pontos))


def _distancia_assinada(p1, p2, pos) -> float:
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    m = math.hypot(dx, dy) or 1.0
    # o ezdxf põe a linha de cota à esquerda de p1→p2 com distância positiva
    return ((pos[0] - p1[0]) * -dy + (pos[1] - p1[1]) * dx) / m


# --- reabertura (P.5b) ----------------------------------------------------------------------------------------------
@dataclass
class RelatorioAbertura:
    do_estructo: Counter = field(default_factory=Counter)      # objetos refeitos pelo XDATA, por espécie
    de_fora: Counter = field(default_factory=Counter)          # entidades sem XDATA, importadas como desenho simples
    ignorados: Counter = field(default_factory=Counter)
    camadas_novas: list = field(default_factory=list)          # camadas sem nível no documento: níveis criados

    def resumo(self) -> str:
        partes = [f"{n} {t}" for t, n in sorted(self.do_estructo.items())]
        texto = "Do Estructo: " + (", ".join(partes) if partes else "nada")
        if self.de_fora:
            texto += ". Desenho simples: " + ", ".join(f"{n} {t}" for t, n in sorted(self.de_fora.items()))
        if self.ignorados:
            texto += ". Fora: " + ", ".join(f"{n} {t}" for t, n in sorted(self.ignorados.items()))
        return texto + "."


def do_estructo(dxf) -> bool:
    """O DXF foi gravado pelo editor do Estructo (tem o cabeçalho no dicionário raiz)."""
    return APLICACAO in dxf.rootdict


def _ler_xdata(e) -> list[str] | None:
    try:
        if not e.has_xdata(APLICACAO):
            return None
        return [str(v) for _, v in e.get_xdata(APLICACAO)]
    except Exception:                                   # XDATA de outra forma: trata como entidade de fora
        return None


def abrir(origem, nome: str = "", escala: int | None = None) -> tuple[dd.DocumentoDesenho, RelatorioAbertura]:
    """Reabre um DXF como documento. O que o Estructo gravou volta como era, pelo dicionário "ESTRUCTO_OBJETOS": ferros,
    tabelas, anotações e primitivas, nos níveis e na ordem do documento; o JSON é a fonte, então uma entidade do
    Estructo mexida ou apagada no CAD volta como estava no Estructo (D-148). O que não tem XDATA (desenho feito no CAD, ou um DXF de
    fora inteiro) entra como desenho simples pelo importador da J.20b, nas coordenadas do arquivo, num nível por
    camada: o nível da camada com o mesmo nome, ou um nível novo com o nome da camada."""
    import ezdxf
    from estructo.desenho import importar_dxf_detalhe as imp
    dxf = origem if hasattr(origem, "modelspace") else ezdxf.readfile(str(Path(origem)))
    rel = RelatorioAbertura()
    cab = None
    if APLICACAO in dxf.rootdict:
        try:
            cab = json.loads("".join(str(v) for _, v in dxf.rootdict[APLICACAO].tags))
        except (ValueError, TypeError, AttributeError):
            cab = None
    unidade = (cab or {}).get("unidade") or imp.unidade_do_arquivo(dxf) or "cm"
    if unidade not in METROS_POR_UNIDADE:
        raise ValueError(f"unidade desconhecida: {unidade}")
    base = {"formato": dd.FORMATO, "versao_formato": dd.VERSAO_FORMATO, "tipo": "detalhe_tipico",
            "nome": nome, "escala": escala or 50, "niveis": [asdict(dd.NivelDesenho())], "objetos": []}
    if cab:
        base.update({k: cab[k] for k in ("tipo", "nome", "escala", "id", "niveis") if k in cab})
        if nome:
            base["nome"] = nome
    # objetos do Estructo, do dicionário, na ordem do documento; a entidade com o id em XDATA é desenho deles
    pedacos: dict[str, list] = {}
    if cab and DICIONARIO_OBJETOS in dxf.rootdict:
        guardados = dxf.rootdict[DICIONARIO_OBJETOS]
        for ident in cab.get("ordem", []):
            if ident in guardados:
                pedacos[ident] = [str(v) for _, v in guardados[ident].tags]
            else:
                rel.ignorados["objeto do Estructo sem registro"] += 1
    de_fora = []
    for e in dxf.modelspace():
        x = _ler_xdata(e)
        if x and len(x) >= 2 and x[0] == "id":
            if x[1] not in pedacos:
                rel.ignorados["entidade do Estructo sem objeto"] += 1
            continue
        de_fora.append(e)
    objetos = []
    for ident, partes in pedacos.items():
        try:
            dados = json.loads("".join(partes))
        except ValueError:
            rel.ignorados["objeto do Estructo ilegível"] += 1
            continue
        objetos.append(dados)
        especie = next((c for c in ("ferro", "tabela", "anotacao", "primitiva") if dados.get(c) is not None), "?")
        rel.do_estructo[especie] += 1
    base["objetos"] = objetos
    try:
        doc = dd.de_dict(base)
    except dd.DocumentoInvalido as erro:
        raise ValueError(f"o DXF tem objetos do Estructo inválidos: {erro}") from None
    # desenho simples: uma importação por camada, sem levar o canto para a origem
    por_camada: dict[str, list] = {}
    for e in de_fora:
        por_camada.setdefault(e.dxf.get("layer", "0"), []).append(e)
    nomes = {nome_da_camada(doc, n.numero): n.numero for n in doc.niveis}
    nomes.update({n.nome: n.numero for n in doc.niveis})
    for camada, ents in por_camada.items():
        det, r = imp.importar(dxf, nome=doc.nome or "DXF", categoria="Gerais", escala=doc.escala,
                              unidade=unidade, entidades=ents, no_canto=False)
        for t, n in r.importados.items():
            rel.de_fora[t] += n
        for t, n in r.ignorados.items():
            rel.ignorados[t] += n
        if not (det.primitivas or det.anotacoes):
            continue
        numero = nomes.get(camada)
        if numero is None:
            livres = [k for k in range(1, 256) if doc.nivel(k) is None]
            if not livres:
                raise ValueError("o DXF tem camadas demais para os 255 níveis do documento")
            numero = livres[0]
            doc.niveis.append(dd.NivelDesenho(numero, camada))
            nomes[camada] = numero
            rel.camadas_novas.append(camada)
        doc.objetos += [dd.ObjetoDesenho(numero, primitiva=p) for p in det.primitivas]
        doc.objetos += [dd.ObjetoDesenho(numero, anotacao=a) for a in det.anotacoes]
    erros = dd.validar(doc)
    if erros:
        raise ValueError("; ".join(erros))
    return doc, rel
