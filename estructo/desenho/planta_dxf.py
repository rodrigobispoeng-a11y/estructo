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
from pathlib import Path

from estructo.desenho import camadas as cm
from estructo.desenho import config_dwg as cd

METROS_POR_UNIDADE = {"mm": 0.001, "cm": 0.01, "m": 1.0}
INSUNITS = {"mm": 4, "cm": 5, "m": 6}
ESTILO_TEXTO = "OpenGost"
FONTE_TEXTO = "OpenGostTypeA-Regular.ttf"
ESTILO_COTA = "Romans"
FONTE_COTA = "romans.shx"
TIPOS = ("linha", "hachura", "texto", "cota")
ORDEM_DOS_TIPOS = {"hachura": 0, "linha": 1, "texto": 2, "cota": 3}
# P.7l2: símbolo da cota do Estructo (`cotas.SIMBOLOS_COTA`) → bloco de seta do DXF (DIMBLK; "" = seta cheia)
DIMBLK = {"Tick arquitetônico": "ARCHTICK", "Oblíquo": "OBLIQUE", "Seta cheia": "", "Seta vazada": "CLOSEDBLANK",
          "Seta aberta": "OPEN", "Ponto": "DOT", "Ponto vazado": "DOTBLANK", "Nenhum": "NONE"}
UNIDADES_COTA = {"cm": 100.0, "m": 1.0, "mm": 1000.0}      # o mesmo de `cotas.UNIDADES_COTA`
OBJETOS_EM_BLOCO = ("Cubeta",)                             # P.7l2: cubetas e EPS vão como BLOCK + INSERT (TQS)
TOL_BLOCO = 1e-5                                           # m: peças com a mesma geometria a menos disso dividem o bloco
PADROES_HACHURA = ("SOLID", "ANSI31", "ANSI37")
ESPACAMENTO_HACHURA_MM = 2.0          # mm de papel entre as linhas da hachura inclinada
ESPACAMENTO_ANSI31 = 3.175            # unidades do acad.pat (1/8") entre as linhas do ANSI31 na escala 1

# Parte do esquema → nível do TQS na planta de fôrmas (numeração dos níveis do TQS-Formas, a do LAYERST.DAT de
# fôrmas). Hipótese DUVIDAS D-340: a correspondência foi montada pela planta de fôrmas de exemplo do TQS
# (F_2_2_Planta_de_formas.DXF, REF-TQS) e pelos nomes das camadas; partes sem nível (eixo e nós da viga, apoios,
# contorno da laje, bordo, muro) ficam na layer da configuração do DWG.
NIVEL_TQS: dict[tuple[str, str], int] = {
    ("Viga", "face"): 1, ("Viga", "titulo"): 8, ("Viga", "dimensao"): 11,
    ("Viga", "desnivel_negativo"): 60, ("Viga", "desnivel_positivo"): 60, ("Viga", "preenchimento"): 23,
    ("Pilar", "contorno"): 3, ("Pilar", "morre"): 4, ("Pilar", "preenchimento"): 6, ("Pilar", "hachura_continua"): 6,
    ("Pilar", "centro"): 242, ("Pilar", "titulo"): 9, ("Pilar", "dimensao"): 12,
    ("Laje", "titulo"): 10, ("Laje", "dimensao"): 13, ("Laje", "desnivel_negativo"): 60,
    ("Laje", "desnivel_positivo"): 60, ("Laje", "direcao"): 240,
    ("Abertura", "contorno"): 241, ("Abertura", "diagonais"): 241,
    ("Escada", "contorno"): 25, ("Escada", "degraus"): 25,
    ("Cubeta", "contorno"): 251, ("Cubeta", "interno"): 252, ("Cubeta", "enchimento"): 208,
    ("Bloco", "contorno"): 39, ("Bloco", "estacas"): 36,
    ("Furo de viga", "quadro"): 40, ("Furo de viga", "titulo"): 41,
    ("Eixo", "linha"): 205, ("Eixo", "bolha"): 205, ("Eixo", "texto"): 29,
    ("Corte", "linha"): 20, ("Corte", "texto"): 19,
    ("Cota", "linha"): 221, ("Cota", "simbolo"): 221, ("Cota", "texto"): 221,
    ("Nível", "simbolo"): 17, ("Nível", "texto"): 17,
    ("Texto", "texto"): 32,
}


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
    - cota (P.7l2): `pontos` com um anel (p1, p2, posição da linha de cota); `padrao` "linear" ou "alinhada";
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
    elemento_id: str = ""
    orientacao: str = ""


@dataclass(frozen=True)
class EstiloCota:
    """O estilo de cota do projeto (`EstiloPlanta.cota_*`), em mm de papel, para o DIMSTYLE do DXF."""
    simbolo: str = "Tick arquitetônico"
    simbolo_mm: float = 1.5
    texto_mm: float = 2.0
    afastamento_texto_mm: float = 0.8
    extensao_mm: float = 1.5
    afastamento_origem_mm: float = 1.0
    unidade: str = "cm"
    precisao: int = 0

    @classmethod
    def do_estilo(cls, estilo) -> "EstiloCota":
        return cls(estilo.cota_simbolo, float(estilo.cota_simbolo_mm), float(estilo.cota_texto_mm),
                   float(estilo.cota_afastamento_texto_mm), float(estilo.cota_extensao_mm),
                   float(estilo.cota_afastamento_origem_mm), estilo.cota_unidade, int(estilo.cota_precisao))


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


def config_com_layerst(cfg: cd.ConfigDwg, tabela: cm.TabelaCamadas | None) -> cd.ConfigDwg:
    """A configuração do DWG com o nome e a cor das layers do `LAYERST.DAT` de fôrmas nas partes que têm nível no
    TQS e regra na tabela; o tipo de linha e a espessura continuam os da configuração. Sem tabela, a mesma."""
    if tabela is None:
        return cfg
    if tabela.tipo != "formas":
        raise PlantaDxfInvalida("a planta de fôrmas usa a tabela de camadas de fôrmas")
    saida = cd.ConfigDwg({o: {p: cd.LayerDwg(c.layer, c.cor, c.tipo_linha, c.espessura_mm) for p, c in partes.items()}
                          for o, partes in cfg.partes.items()})
    for (objeto, parte), nivel in NIVEL_TQS.items():
        nome, cor = tabela.camada(nivel), tabela.cor(nivel)
        atual = saida.partes.get(objeto, {}).get(parte)
        if nome is None or atual is None:
            continue
        atual.layer = nome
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
                                                                                                    "alinhada")):
            erros.append(f"traço {k}: cota sem os três pontos ou de espécie {t.padrao!r}")
    return erros


def gravar(tracos, config: cd.ConfigDwg | None = None, caminho=None, unidade: str = "cm",
           escala: float = 50.0, estilo_cota: EstiloCota | None = None,
           blocos: bool = True) -> tuple[object, RelatorioPlantaDxf]:
    """Grava a planta em DXF (R2018). `escala`: denominador da escala da vista (1:N); `estilo_cota`: o das cotas
    (DIMENSION); `blocos`: cubetas e EPS como BLOCK + INSERT (como o TQS), senão polilinhas soltas. Devolve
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
            camada = dxf.layers.add(c.layer, color=c.cor if 1 <= c.cor <= 255 else 7, linetype=tipo)
            camada.dxf.lineweight = round(cd.lineweight(c.espessura_mm) * 100)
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
                  "dimlfac": UNIDADES_COTA.get(estilo_cota.unidade, 100.0) / k, "dimzin": 8}
    seta = DIMBLK.get(estilo_cota.simbolo, "ARCHTICK")
    if seta == "NONE":
        sobre_cota["dimasz"] = 0.0
    elif seta:
        sobre_cota["dimblk"] = seta
    if seta in ("ARCHTICK", "OBLIQUE"):
        sobre_cota["dimtsz"] = estilo_cota.simbolo_mm * papel

    tracos, insercoes = (_separar_blocos(dxf, tracos, layer_da, pt, rel) if blocos else (tracos, []))

    # ordem das entidades = ordem de desenho no CAD: hachuras atrás, depois as linhas e os textos por cima
    for t in sorted(tracos, key=lambda t: ORDEM_DOS_TIPOS[t.tipo]):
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
            h = msp.add_hatch(color=256, dxfattribs=atrib)
            if t.padrao == "SOLID":
                h.set_solid_fill(color=256)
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
            if t.padrao == "alinhada":
                from estructo.desenho.dxf_documento import _distancia_assinada
                dim = msp.add_aligned_dim(p1=p1, p2=p2, distance=_distancia_assinada(p1, p2, pos), text=texto,
                                          dxfattribs=atrib, override=dict(sobre_cota))
            else:
                from estructo.desenho.cotas import orientacao_linear
                orient = t.orientacao or orientacao_linear(*(tuple(q) for q in t.pontos[0]))
                dim = msp.add_linear_dim(base=pos, p1=p1, p2=p2, angle=0 if orient == "horizontal" else 90,
                                         text=texto, dxfattribs=atrib, override=dict(sobre_cota))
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
            novas.append(e)
        for e in novas:
            rel.entidades[e.dxftype()] += 1
            rel.por_layer[nome] += 1
    for nome_bloco, layer, ponto, rotacao in insercoes:          # as peças por cima da laje, como as linhas
        msp.add_blockref(nome_bloco, ponto, dxfattribs={"layer": layer, "rotation": rotacao})
        rel.entidades["INSERT"] += 1
        rel.por_layer[layer] += 1
        rel.blocos[nome_bloco] += 1
    if caminho is not None:
        dxf.saveas(str(Path(caminho)))
    return dxf, rel


def _girar(p, c: float, s_: float):
    return (p[0] * c - p[1] * s_, p[0] * s_ + p[1] * c)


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

        pecas = tuple(sorted((t.parte, t.fechada, tuple(tuple(local(p) for p in a) for a in t.pontos)) for t in grupo))
        nome = assinaturas.get(pecas)
        if nome is None:
            parte_pegada = next(t.parte for t in grupo if t.fechada)
            largura, altura = (max(xs) - min(xs)) * 100, (max(ys) - min(ys)) * 100
            base = f"{'EPS' if parte_pegada == 'enchimento' else 'CUBETA'}_{largura:.0f}X{altura:.0f}"
            nome, n = base, 1
            while nome in dxf.blocks:
                n += 1
                nome = f"{base}_{n}"
            bloco = dxf.blocks.new(nome)
            for parte, fechada, aneis in pecas:
                layer = layer_da(grupo[0].objeto, parte)
                for anel in aneis:
                    pts = [pt(q) for q in anel]
                    if len(pts) == 2 and not fechada:
                        bloco.add_line(pts[0], pts[1], dxfattribs={"layer": layer})
                    else:
                        bloco.add_lwpolyline(pts, close=fechada, dxfattribs={"layer": layer})
            assinaturas[pecas] = nome
        parte_pegada = next(t.parte for t in grupo if t.fechada)
        insercoes.append((nome, layer_da(grupo[0].objeto, parte_pegada), pt(centro), math.degrees(ang)))
    return resto, insercoes


def angulo_do_vetor(dx: float, dy: float) -> float:
    """Graus de −180 a 180 do vetor (ângulo de texto e de hachura)."""
    return math.degrees(math.atan2(dy, dx))
