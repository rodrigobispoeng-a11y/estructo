"""DXF da planta de fôrmas (P.7l1, pedido do coordenador em 14/11/2026: a planta do pavimento como sai nas fôrmas,
com as layers do TQS). Sem Qt; ezdxf (MIT).

A planta chega como uma lista de `Traco`: o que a vista desenha no estado fôrmas (Ctrl+P), já em metros do modelo,
cada traço com o objeto e a parte do esquema de plotagem (`esquema_plotagem.PARTES`) de onde saiu. Quem monta a lista
é a interface (`estructo_ui.planta.exportar_dxf`), que lê a cena da planta; este módulo só grava o DXF, então o
arquivo mostra o mesmo desenho da tela, com as mesmas posições de título, hachuras e cotas.

Layers: a configuração do DWG do edifício (`config_dwg`, J.14d) diz, para cada parte, o nome da layer, a cor, o tipo
de linha e a espessura. Com o `LAYERST.DAT` de fôrmas importado (Preferências › Camadas; fica por usuário, fora do
repositório), as partes que têm nível no TQS (`NIVEL_TQS`) passam a usar o nome e a cor da regra desse nível, como
na planta de fôrmas do TQS (hipótese DUVIDAS D-340 para a correspondência parte → nível). As entidades vão com cor,
tipo de linha e espessura BYLAYER; parte sem configuração vai para a layer `OBJETO-PARTE`, cor 7.

Unidade do arquivo: cm por padrão (a planta de fôrmas do TQS é em cm), ou mm ou m; `$INSUNITS` diz qual. Textos em
altura de papel × escala; `$LTSCALE` = denominador da escala × (unidades do DXF por cm), como o TQS grava (LTSCALE 50
na planta 1:50 em cm). Textos no estilo "OpenGost" (fonte padrão do desenho, OpenGost Type A) e cotas em "Romans"
(pedidos de 11/11/2026 21h22 e 21h31). Hachura: sólida, ou o padrão ANSI31/ANSI37 do acad.pat para as hachuras
inclinadas e cruzadas, com o espaçamento de 2 mm de papel.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

from estructo.desenho import camadas as cm
from estructo.desenho import config_dwg as cd
from estructo.desenho import estilos_cota as ec

METROS_POR_UNIDADE = {"mm": 0.001, "cm": 0.01, "m": 1.0}
INSUNITS = {"mm": 4, "cm": 5, "m": 6}
ESTILO_TEXTO = "Romans"             # pedido de 16/11/2026: todos os textos em Romans
FONTE_TEXTO = "romans.shx"
ESTILO_COTA = "Romans"
FONTE_COTA = "romans.shx"
TIPOS = ("linha", "hachura", "texto", "cota")
ORDEM_DOS_TIPOS = {"hachura": 0, "linha": 1, "texto": 2, "cota": 3}


def _ordem_de_desenho(t) -> tuple[int, int, int]:
    """Arquitetura ao fundo (objeto «Vizinho») primeiro, depois a estrutura por tipo (`ORDEM_DOS_TIPOS`), e as cotas
    (objeto «Cota» ou traço «cota») por último. Entre as hachuras, as sólidas atrás das de linhas (09/12/2026: as
    listras laranja da viga protendida sobre o fundo amarelo)."""
    listras = int(t.tipo == "hachura" and t.padrao != "SOLID")
    if t.parte == PARTE_FUNDO_NASCE or (t.objeto, t.parte) == ("Corte", "secao"):
        # D-1748: o branco do pilar que nasce e a seção do corte rebatido por cima de todas as hachuras (listras da
        # protendida incluídas; 11/12/2026 01h59 UTC: «resquício de hachura da protendida sobre o corte rebatido»)
        listras = 2
    if t.objeto == "Vizinho":
        return (0, ORDEM_DOS_TIPOS[t.tipo], listras)
    if t.objeto == "Cota" or t.tipo == "cota":
        return (2, ORDEM_DOS_TIPOS[t.tipo], listras)
    return (1, ORDEM_DOS_TIPOS[t.tipo], listras)
# P.7l2: símbolo da cota do Estructo (`cotas.SIMBOLOS_COTA`) → bloco de seta do DXF (DIMBLK; "" = seta cheia)
DIMBLK = ec.BLOCO_DXF          # ponto único: `estilos_cota` (06/12/2026)
UNIDADES_COTA = {"cm": 100.0, "m": 1.0, "mm": 1000.0}      # o mesmo de `cotas.UNIDADES_COTA`
OBJETOS_EM_BLOCO = ("Cubeta",)                             # P.7l2: cubetas e EPS vão como BLOCK + INSERT (TQS)
# D-1747 (Eng. Rodrigo, 11/12/2026: «os EPS em laje com hachura: deixe a linha com uma cor um pouco mais escura»): o EPS
# sobre a hachura de desnível vai numa camada própria (a do EPS com este sufixo), na cor 8 (a do EPS é a 9)
SUFIXO_EPS_SOBRE_HACHURA, COR_EPS_SOBRE_HACHURA = "_SOBRE_HACHURA", 8
TOL_BLOCO = 1e-5                                           # m: peças com a mesma geometria a menos disso dividem o bloco
PADROES_HACHURA = ("SOLID", "ANSI31", "ANSI37")
# Eng. Rodrigo, 10/12/2026: hachura sólida branca do pilar que nasce sobre pilar que morre ou viga com desnível (cor
# verdadeira branca: tapa o cinza no CAD e no papel; a layer é a do pilar com esta parte)
PARTE_FUNDO_NASCE = "fundo_nasce"
BRANCO_RGB = (255, 255, 255)
ESPACAMENTO_HACHURA_MM = 2.0          # mm de papel entre as linhas da hachura inclinada
ESPACAMENTO_ANSI31 = 3.175            # unidades do acad.pat (1/8") entre as linhas do ANSI31 na escala 1

# Parte do esquema → nível do TQS: o padrão está em `config_dwg.NIVEL_TQS_PADRAO` e cada parte o leva na
# configuração do DWG (`LayerDwg.nivel_tqs`, editável; D-340 confirmada em 14/11/2026).
NIVEL_TQS = cd.NIVEL_TQS_PADRAO


class PlantaDxfInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Traco:
    """Um pedaço do desenho da planta, em metros do modelo (y para cima).

    - linha: `pontos` com uma ou mais polilinhas (`fechada` diz se cada uma fecha);
    - hachura: `pontos` com os anéis da região (o primeiro é o de fora); `padrao` em `PADROES_HACHURA`; `angulo` em
      graus do padrão;
    - texto: `pontos` com um anel de um ponto, o canto esquerdo da linha de base; `altura` das maiúsculas em m do
      modelo; `angulo` em graus, anti-horário;
    - cota (P.7l2): `pontos` com um anel (p1, p2, posição da linha de cota); `padrao` "linear", "alinhada" ou
      "acumulada" (21/11/2026: linear com seta alongada só em p2);
      `orientacao` "horizontal", "vertical" ou "" (decidida pela posição, como na tela); `texto` "" = a medida.
    """
    objeto: str
    parte: str
    tipo: str
    pontos: tuple[tuple[tuple[float, float], ...], ...]
    fechada: bool = False
    texto: str = ""
    altura: float = 0.0
    angulo: float = 0.0
    padrao: str = "SOLID"
    cor: int | None = None                 # hachura: nível ACI próprio (bolha do eixo, 251); None = da layer
    espessura_mm: float | None = None      # texto: traço impresso próprio (títulos 0,3 / dimensões 0,2, 21/11/2026)
    elemento_id: str = ""
    orientacao: str = ""
    deslocamento: float = 0.0              # cota: texto deslocado ao longo da linha, m do modelo (CA.1)


@dataclass(frozen=True)
class EstiloCota:
    """O estilo de cota do projeto (`EstiloPlanta.cota_*`), em mm de papel, para o DIMSTYLE do DXF. Sem estilo do
    projeto, o padrão da planta de fôrmas (`estilos_cota.FORMA`; antes o texto ficava a 0,8 mm da linha aqui e a 1 mm
    na tela)."""
    simbolo: str = ec.FORMA.simbolo
    simbolo_mm: float = ec.FORMA.simbolo_mm
    texto_mm: float = ec.FORMA.texto_mm
    afastamento_texto_mm: float = ec.FORMA.afastamento_texto_mm
    extensao_mm: float = ec.FORMA.extensao_mm
    afastamento_origem_mm: float = ec.FORMA.afastamento_origem_mm
    unidade: str = ec.FORMA.unidade
    precisao: int = ec.FORMA.precisao
    casa_se_fracionaria: bool = ec.FORMA.casa_se_fracionaria

    @classmethod
    def do_estilo(cls, estilo) -> "EstiloCota":
        return cls(estilo.cota_simbolo, float(estilo.cota_simbolo_mm), float(estilo.cota_texto_mm),
                   float(estilo.cota_afastamento_texto_mm), float(estilo.cota_extensao_mm),
                   float(estilo.cota_afastamento_origem_mm), estilo.cota_unidade, int(estilo.cota_precisao),
                   bool(getattr(estilo, "cota_casa_se_fracionaria", False)))


@dataclass
class RelatorioPlantaDxf:
    entidades: Counter = field(default_factory=Counter)
    por_layer: Counter = field(default_factory=Counter)
    sem_configuracao: set = field(default_factory=set)       # (objeto, parte) que foram para OBJETO-PARTE
    blocos: Counter = field(default_factory=Counter)         # nome do bloco → inserções

    def resumo(self) -> str:
        total = sum(self.entidades.values())
        partes = ", ".join(f"{n} {t}" for t, n in sorted(self.entidades.items()))
        return f"{total} entidades em {len(self.por_layer)} layers ({partes})"


def _casas_no_dxf(t, estilo_cota) -> int:
    """As casas da cota no DIMDEC dela (o DIMZIN 8 do estilo tira os zeros): uma a mais quando a medida pede
    (`cotas.casas_da_medida`, Eng. Rodrigo, 06/12/2026: 158,5 e 19 na mesma planta)."""
    import math as _m

    from estructo.desenho.cotas import UNIDADES_COTA, casas_da_medida, orientacao_linear
    a, b, pos = (tuple(q) for q in t.pontos[0])
    if t.padrao == "alinhada":
        medida = _m.dist(a, b)
    else:
        o = t.orientacao or orientacao_linear(a, b, pos)
        medida = abs(b[0] - a[0]) if o == "horizontal" else abs(b[1] - a[1])
    return casas_da_medida(medida * UNIDADES_COTA.get(estilo_cota.unidade, 100.0), estilo_cota.precisao,
                           estilo_cota.casa_se_fracionaria)


def config_com_layerst(cfg: cd.ConfigDwg, tabela: cm.TabelaCamadas | None) -> cd.ConfigDwg:
    """A configuração do DWG com o nome e a cor das layers do `LAYERST.DAT` de fôrmas nas partes que têm nível no
    TQS e regra na tabela; o tipo de linha e a espessura continuam os da configuração. Sem tabela, a mesma."""
    if tabela is None:
        return cfg
    if tabela.tipo != "formas":
        raise PlantaDxfInvalida("a planta de fôrmas usa a tabela de camadas de fôrmas")
    saida = cd.ConfigDwg({o: {p: cd.LayerDwg(c.layer, c.cor, c.tipo_linha, c.espessura_mm, c.nivel_tqs)
                              for p, c in partes.items()} for o, partes in cfg.partes.items()})
    for atual in (c for partes in saida.partes.values() for c in partes.values()):
        nome = tabela.camada(atual.nivel_tqs) if atual.nivel_tqs else None
        if nome is None:
            continue
        atual.layer = nome
        cor = tabela.cor(atual.nivel_tqs)
        if cor is not None and 1 <= cor <= 255:
            atual.cor = cor
    return saida


def validar(tracos) -> list[str]:
    erros = []
    for k, t in enumerate(tracos):
        if t.tipo not in TIPOS:
            erros.append(f"traço {k}: tipo {t.tipo!r} (um de {TIPOS})")
        elif t.tipo == "texto" and (not t.pontos or not t.pontos[0] or t.altura <= 0):
            erros.append(f"traço {k}: texto sem ponto ou sem altura")
        elif t.tipo == "hachura" and (t.padrao not in PADROES_HACHURA or not t.pontos or len(t.pontos[0]) < 3):
            erros.append(f"traço {k}: hachura sem região de 3 pontos ou padrão {t.padrao!r}")
        elif t.tipo == "linha" and not any(len(p) >= 2 for p in t.pontos):
            erros.append(f"traço {k}: linha sem dois pontos")
        elif t.tipo == "cota" and (len(t.pontos) != 1 or len(t.pontos[0]) != 3 or t.padrao not in ("linear",
                                                                                                    "alinhada",
                                                                                                    "acumulada")):
            erros.append(f"traço {k}: cota sem os três pontos ou de espécie {t.padrao!r}")
    return erros


LINHA_EIXO_PRINCIPAL = "EIXO_PRINCIPAL"
# 07/12/2026 (Eng. Rodrigo, «no TQS é traço longo e dois traços curtos»): o ESTILO_TQS_0004 da entrega (- .. - ..),
# medido no PDF da 002: traço 5,08 mm, vão 4,06, traço 1,02, vão 4,06, traço 1,02, vão 5,08 (mm de papel)
PADRAO_EIXO_PRINCIPAL = (20.32, 5.08, -4.064, 1.016, -4.064, 1.016, -5.08)
# 10/12/2026 (OBRA-3 R02 folha 023, Eng. Rodrigo: «as vigas totalmente invertidas devem aparecer tracejadas»): a face
# oculta da viga com o tipo da camada VIGAINV do TQS (ESTILO_TQS_0001: 0,7/−0,3 cm × LTSCALE 50 = 7 mm de traço e 3 mm
# de vão no papel; na entrega 021, 7,45/2,84 mm). O DASHED do ezdxf (1,27/0,25) saía como linha cheia no PDF.
LINHA_VIGA_OCULTA = "ESTILO_TQS_0001"
PADRAO_VIGA_OCULTA = (10.0, 7.0, -3.0)


VAR_PILAR_MORRE = "ESTRUCTO_PILAR_MORRE"       # variável do cabeçalho: a layer do preenchimento do pilar que morre


def camada_pilar_morre(dxf) -> str | None:
    """A layer do preenchimento do pilar que morre gravada no cabeçalho (`VAR_PILAR_MORRE`), se houver."""
    try:
        return dxf.header.custom_vars.get(VAR_PILAR_MORRE)
    except Exception:  # noqa: BLE001 (documento sem cabeçalho de variáveis)
        return None


def gravar(tracos, config: cd.ConfigDwg | None = None, caminho=None, unidade: str = "cm",
           escala: float = 50.0, estilo_cota: EstiloCota | None = None,
           blocos: bool = True, layers_escritorio: bool = False) -> tuple[object, RelatorioPlantaDxf]:
    """Grava a planta em DXF (R2018). `escala`: denominador da escala da vista (1:N); `estilo_cota`: o das cotas
    (DIMENSION); `blocos`: cubetas e EPS como BLOCK + INSERT (como o TQS), senão polilinhas soltas; `layers_escritorio`
    (20/12/2026): o arquivo nas layers do modelo do escritório (`layers_escritorio.aplicar`), só no que o usuário
    recebe: o PDF e a tela leem o DXF com as layers internas. Devolve
    (documento do ezdxf, relatório); com `caminho`, salva nele."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    if unidade not in METROS_POR_UNIDADE:
        raise PlantaDxfInvalida("unidade deve ser mm, cm ou m")
    if not escala or escala <= 0:
        raise PlantaDxfInvalida("escala deve ser positiva")
    tracos = list(tracos)
    erros = validar(tracos)
    if erros:
        raise PlantaDxfInvalida("; ".join(erros))
    config = config or cd.padrao()
    k = 1.0 / METROS_POR_UNIDADE[unidade]                     # unidades do DXF por metro
    papel = escala / 1000.0 * k                               # unidades do DXF por mm de papel
    dxf = ezdxf.new("R2018", setup=True)                      # setup: tipos de linha do acad.lin e estilos padrão
    dxf.header["$INSUNITS"] = INSUNITS[unidade]
    dxf.header["$LTSCALE"] = escala * k / 100.0               # 50 na planta 1:50 em cm, como o TQS
    dxf.header["$LWDISPLAY"] = 1
    # 20/12/2026: a layer do preenchimento do pilar que morre (renomeada pelo LAYERST ou pelas configurações) vai no
    # arquivo, para o PDF da folha pintá-la de cinza escuro pelo nome que ela tem (saía preta com o LAYERST)
    morre = config.partes.get("Pilar", {}).get("preenchimento")
    if morre is not None:
        dxf.header.custom_vars.append(VAR_PILAR_MORRE, morre.layer)
    if ESTILO_TEXTO not in dxf.styles:
        dxf.styles.add(ESTILO_TEXTO, font=FONTE_TEXTO)
    if ESTILO_COTA not in dxf.styles:
        dxf.styles.add(ESTILO_COTA, font=FONTE_COTA)
    msp = dxf.modelspace()
    rel = RelatorioPlantaDxf()
    layers: dict[tuple[str, str], str] = {}

    def layer_da(objeto: str, parte: str) -> str:
        chave = (objeto, parte)
        if chave in layers:
            return layers[chave]
        c = config.partes.get(objeto, {}).get(parte)
        if c is None:
            rel.sem_configuracao.add(chave)
            c = cd.LayerDwg(cd.nome_padrao(objeto, parte), 7, "CONTINUOUS", 0.18)
        if c.layer not in dxf.layers:
            tipo = c.tipo_linha if c.tipo_linha in dxf.linetypes else "CONTINUOUS"
            if (objeto, parte) == ("Eixo", "linha") and tipo == "DASHDOT":
                # 07/12/2026 (Eng. Rodrigo, «como na versão do TQS»): o eixo principal com o traço longo da camada
                # EIXOS do TQS (ESTILO_TQS_0004: traço longo e dois curtos)
                tipo = LINHA_EIXO_PRINCIPAL
                if tipo not in dxf.linetypes:
                    dxf.linetypes.add(tipo, pattern=list(PADRAO_EIXO_PRINCIPAL), description="____ __ __ ____ __ __")
            elif (objeto, parte) in (("Viga", "oculta"), ("Bloco", "contorno")) and tipo == "DASHED":
                # D-1603: o bloco tracejado da planta das estacas com o mesmo traço (o DASHED do ezdxf saía cheio)
                tipo = LINHA_VIGA_OCULTA
                if tipo not in dxf.linetypes:
                    dxf.linetypes.add(tipo, pattern=list(PADRAO_VIGA_OCULTA), description="__ __ __")
            camada = dxf.layers.add(c.layer, color=c.cor if 1 <= c.cor <= 255 else 7, linetype=tipo)
            camada.dxf.lineweight = round(cd.lineweight(c.espessura_mm) * 100)
            if str(parte).startswith("desnivel"):
                # D-1744 (Eng. Rodrigo, 11/12/2026): a hachura de desnível com 50 % de transparência também no CAD
                camada.transparency = 0.5
            elif (objeto, parte) == ("Laje", "rampa"):
                # 13/12/2026 (Eng. Rodrigo): a hachura laranja da rampa com 60 % de transparência também no CAD
                camada.transparency = 0.6
        layers[chave] = c.layer
        return c.layer

    def pt(p):
        return (float(p[0]) * k, float(p[1]) * k)

    estilo_cota = estilo_cota or EstiloCota()
    sobre_cota = {"dimtxt": estilo_cota.texto_mm * papel, "dimasz": estilo_cota.simbolo_mm * papel,
                  "dimexe": estilo_cota.extensao_mm * papel, "dimexo": estilo_cota.afastamento_origem_mm * papel,
                  "dimgap": estilo_cota.afastamento_texto_mm * papel, "dimtxsty": ESTILO_COTA,
                  "dimdec": int(estilo_cota.precisao), "dimtad": 1, "dimtih": 0, "dimtoh": 0,
                  # a medida no DXF é em unidades do arquivo; DIMLFAC leva à unidade da cota (cm por padrão)
                  "dimlfac": UNIDADES_COTA.get(estilo_cota.unidade, 100.0) / k, "dimzin": 8,
                  "dimdsep": ord(",")}       # vírgula decimal (NBR 10126), como na tela
    seta = DIMBLK.get(estilo_cota.simbolo, "ARCHTICK")
    if seta == "NONE":
        sobre_cota["dimasz"] = 0.0
    elif seta:
        sobre_cota["dimblk"] = seta
    if seta in ("ARCHTICK", "OBLIQUE"):
        # o traço do tique com DIMTSZ vai de −DIMTSZ a +DIMTSZ nos dois eixos (diagonal 2·√2·DIMTSZ): para o traço a 45°
        # ter `simbolo_mm` no papel, como na tela (`estilos_cota`), DIMTSZ = simbolo / (2·√2). Antes saía 2,8× maior
        # (Eng. Rodrigo, 06/12/2026: «o tick da cota parece bem grande»)
        sobre_cota["dimtsz"] = estilo_cota.simbolo_mm / (2 * math.sqrt(2)) * papel

    tracos, insercoes = (_separar_blocos(dxf, tracos, layer_da, pt, rel) if blocos else (tracos, []))

    # ordem das entidades = ordem de desenho no CAD: hachuras atrás, depois as linhas e os textos por cima
    # (Eng. Rodrigo, 09/12/2026, folha 010 da OBRA-3 R02): a referência da arquitetura («Vizinho») sempre por baixo
    # de tudo e as cotas sempre por cima de todas as camadas
    # (Eng. Rodrigo, 09/12/2026, folha 012 da OBRA-3 R02): as peças (EPS das treliçadas, cubetas) logo acima da
    # arquitetura e abaixo das linhas das vigas, dos pilares e das cotas; D-1746: e acima das hachuras da estrutura
    def pecas():
        for nome_bloco, layer, ponto, rotacao in insercoes:
            msp.add_blockref(nome_bloco, ponto, dxfattribs={"layer": layer, "rotation": rotacao})
            rel.entidades["INSERT"] += 1
            rel.por_layer[layer] += 1
            rel.blocos[nome_bloco] += 1
        insercoes.clear()
    for t in sorted(tracos, key=_ordem_de_desenho):
        # D-1746 (Eng. Rodrigo, 11/12/2026, Cobertura da OBRA-2: «Quero ver os EPS sobre a hachura»): as peças vão
        # acima das hachuras da estrutura (desnível das lajes) e abaixo das linhas
        if insercoes and _ordem_de_desenho(t) >= (1, ORDEM_DOS_TIPOS["linha"], 0):
            pecas()
        nome = layer_da(t.objeto, t.parte)
        atrib = {"layer": nome}
        novas = []
        if t.tipo == "linha":
            for anel in t.pontos:
                if len(anel) < 2:
                    continue
                if len(anel) == 2 and not t.fechada:
                    novas.append(msp.add_line(pt(anel[0]), pt(anel[1]), dxfattribs=atrib))
                else:
                    novas.append(msp.add_lwpolyline([pt(q) for q in anel], close=t.fechada, dxfattribs=atrib))
        elif t.tipo == "hachura":
            h = msp.add_hatch(color=t.cor or 256, dxfattribs=atrib)
            if t.parte == PARTE_FUNDO_NASCE:
                h.set_solid_fill(color=7, rgb=BRANCO_RGB)
            elif t.padrao == "SOLID":
                h.set_solid_fill(color=t.cor or 256)
            else:
                h.set_pattern_fill(t.padrao, color=256, angle=t.angulo,
                                   scale=ESPACAMENTO_HACHURA_MM * papel / ESPACAMENTO_ANSI31)
            for anel in t.pontos:
                if len(anel) >= 3:
                    h.paths.add_polyline_path([pt(q) for q in anel], is_closed=True)
            novas.append(h)
        elif t.tipo == "cota":
            p1, p2, pos = (pt(q) for q in t.pontos[0])
            texto = t.texto or "<>"
            sobre_esta = {**sobre_cota, "dimdec": _casas_no_dxf(t, estilo_cota)}
            if t.padrao == "alinhada":
                from estructo.desenho.dxf_documento import _distancia_assinada
                dim = msp.add_aligned_dim(p1=p1, p2=p2, distance=_distancia_assinada(p1, p2, pos), text=texto,
                                          dxfattribs=atrib, override=sobre_esta)
            else:
                from estructo.desenho.cotas import orientacao_linear
                orient = t.orientacao or orientacao_linear(*(tuple(q) for q in t.pontos[0]))
                sobre = dict(sobre_esta)
                if t.padrao == "acumulada":                 # 21/11/2026: seta alongada só no eixo medido (p2)
                    sobre.pop("dimtsz", None)
                    sobre.update(dimsah=1, dimblk1="NONE", dimblk2="OPEN30", dimasz=3 * estilo_cota.simbolo_mm * papel)
                # OBRA-3 R02 folha 010 (09/12/2026): o ezdxf põe o texto do lado esquerdo do sentido p1 → p2; a cota
                # medida da direita para a esquerda (as da fôrma do TQS na corrente de baixo) saía com o texto embaixo
                # da linha. Os pontos em ordem crescente: o texto sempre em cima (vertical: à esquerda), como a entrega
                k_ = 0 if orient == "horizontal" else 1
                if p2[k_] < p1[k_]:
                    p1, p2 = p2, p1
                local = None
                if getattr(t, "deslocamento", 0.0):
                    # CA.1: o texto deslocado ao longo da linha (cotagem automática), do mesmo lado de sempre (em cima;
                    # na vertical, à esquerda), com o meio do texto a dimgap + meia altura da linha
                    meio = (p1[k_] + p2[k_]) / 2 + t.deslocamento * k
                    fora = (estilo_cota.afastamento_texto_mm + estilo_cota.texto_mm / 2) * papel
                    local = (meio, pos[1] + fora) if k_ == 0 else (pos[0] - fora, meio)
                dim = msp.add_linear_dim(base=pos, p1=p1, p2=p2, angle=0 if orient == "horizontal" else 90,
                                         text=texto, location=local, dxfattribs=atrib, override=sobre)
            dim.render()
            # as linhas do bloco da cota nascem na layer 0 com cor BYBLOCK; vão para a layer da cota, BYLAYER (como
            # as cotas da planta de fôrmas do TQS, tudo na COTAS), para a cor e a pena seguirem a layer em qualquer CAD
            for e in dxf.blocks.get(dim.dimension.dxf.geometry):
                if e.dxf.layer == "0":
                    e.dxf.layer = nome
                    e.dxf.color = 256
            novas.append(dim.dimension)
        else:
            estilo = ESTILO_COTA if t.objeto == "Cota" else ESTILO_TEXTO
            e = msp.add_text(t.texto.replace("\n", " "), height=t.altura * k,
                             dxfattribs={**atrib, "style": estilo, "rotation": float(t.angulo)})
            e.set_placement(pt(t.pontos[0][0]), align=TextEntityAlignment.LEFT)
            if t.espessura_mm:
                e.dxf.lineweight = round(cd.lineweight(t.espessura_mm) * 100)
            novas.append(e)
        for e in novas:
            rel.entidades[e.dxftype()] += 1
            rel.por_layer[nome] += 1
    pecas()                                                       # só arquitetura (ou nada) antes delas
    if layers_escritorio:
        from estructo.desenho import layers_escritorio as le
        le.aplicar(dxf, config)
    if caminho is not None:
        from estructo.desenho import dxf_documento as dx
        dx.gravar_sem_lineweight(dxf, caminho)          # 05/12/2026: espessura pela layer e pelo CTB
    return dxf, rel


def _girar(p, c: float, s_: float):
    return (p[0] * c - p[1] * s_, p[0] * s_ + p[1] * c)


def _dentro(p, anel) -> bool:
    """Ponto no polígono (raio para a direita)."""
    x, y = p
    dentro = False
    for (x0, y0), (x1, y1) in zip(anel, anel[1:] + anel[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            dentro = not dentro
    return dentro


def _sobre_hachura(p, regioes) -> bool:
    """D-1747: o ponto cai numa hachura de desnível da laje (dentro do anel de fora e fora dos furos)."""
    return any(_dentro(p, list(aneis[0])) and not any(_dentro(p, list(a)) for a in aneis[1:]) for aneis in regioes)


def _layer_sobre_hachura(dxf, layer: str) -> str:
    nome = f"{layer}{SUFIXO_EPS_SOBRE_HACHURA}"
    if nome not in dxf.layers:
        base = dxf.layers.get(layer)
        nova = dxf.layers.add(nome, color=COR_EPS_SOBRE_HACHURA, linetype=base.dxf.linetype)
        nova.dxf.lineweight = base.dxf.lineweight
    return nome


def _separar_blocos(dxf, tracos, layer_da, pt, rel):
    """P.7l2: as linhas de cada cubeta (objeto em `OBJETOS_EM_BLOCO`, agrupadas pelo `elemento_id`) viram um bloco
    na origem e uma inserção (como as cubetas da planta de fôrmas do TQS, INSERT de um bloco por tamanho). Origem do
    bloco: o centro da caixa da pegada (o primeiro anel fechado), girado para a primeira aresta dela ficar na
    horizontal; peças iguais (a menos de `TOL_BLOCO`) dividem o bloco. Dentro do bloco cada linha fica na layer da
    parte dela (pegada e face menor); a inserção vai na layer da pegada. Devolve (os outros traços, inserções)."""
    grupos: dict[str, list[Traco]] = {}
    resto: list[Traco] = []
    for t in tracos:
        if t.objeto in OBJETOS_EM_BLOCO and t.tipo == "linha" and t.elemento_id:
            grupos.setdefault(t.elemento_id, []).append(t)
        else:
            resto.append(t)
    regioes = [t.pontos for t in resto if t.objeto == "Laje" and t.tipo == "hachura"
               and str(t.parte).startswith("desnivel") and t.pontos and len(t.pontos[0]) >= 3]
    assinaturas: dict[tuple, str] = {}
    insercoes = []
    for ident, grupo in grupos.items():
        pegada = next((a for t in grupo if t.fechada for a in t.pontos if len(a) >= 3), None)
        if pegada is None:
            resto += grupo
            continue
        (x0, y0), (x1, y1) = pegada[0], pegada[1]
        ang = math.atan2(y1 - y0, x1 - x0)
        c, s_ = math.cos(-ang), math.sin(-ang)
        locais = [_girar(p, c, s_) for p in pegada]
        xs, ys = [p[0] for p in locais], [p[1] for p in locais]
        centro_local = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        centro = _girar(centro_local, math.cos(ang), math.sin(ang))

        def local(p):
            q = _girar((p[0] - centro[0], p[1] - centro[1]), c, s_)
            return (round(q[0] / TOL_BLOCO) * TOL_BLOCO, round(q[1] / TOL_BLOCO) * TOL_BLOCO)

        escura = bool(regioes) and _sobre_hachura(centro, regioes)
        pecas = tuple(sorted((t.parte, t.fechada, tuple(tuple(local(p) for p in a) for a in t.pontos)) for t in grupo))
        nome = assinaturas.get((pecas, escura))
        if nome is None:
            parte_pegada = next(t.parte for t in grupo if t.fechada)
            largura, altura = (max(xs) - min(xs)) * 100, (max(ys) - min(ys)) * 100
            eps = parte_pegada in ("enchimento", "enchimento_trelicada")
            base = f"{'EPS' if eps else 'CUBETA'}_{largura:.0f}X{altura:.0f}"
            nome, n = base, 1
            while nome in dxf.blocks:
                n += 1
                nome = f"{base}_{n}"
            bloco = dxf.blocks.new(nome)
            for parte, fechada, aneis in pecas:
                layer = layer_da(grupo[0].objeto, parte)
                if escura:
                    layer = _layer_sobre_hachura(dxf, layer)
                for anel in aneis:
                    pts = [pt(q) for q in anel]
                    if len(pts) == 2 and not fechada:
                        bloco.add_line(pts[0], pts[1], dxfattribs={"layer": layer})
                    else:
                        bloco.add_lwpolyline(pts, close=fechada, dxfattribs={"layer": layer})
            assinaturas[(pecas, escura)] = nome
        parte_pegada = next(t.parte for t in grupo if t.fechada)
        layer = layer_da(grupo[0].objeto, parte_pegada)
        insercoes.append((nome, _layer_sobre_hachura(dxf, layer) if escura else layer, pt(centro),
                          math.degrees(ang)))
    return resto, insercoes


def angulo_do_vetor(dx: float, dy: float) -> float:
    """Graus de −180 a 180 do vetor (ângulo de texto e de hachura)."""
    return math.degrees(math.atan2(dy, dx))
