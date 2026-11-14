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
TIPOS = ("linha", "hachura", "texto")
ORDEM_DOS_TIPOS = {"hachura": 0, "linha": 1, "texto": 2}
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
      modelo; `angulo` em graus, anti-horário.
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


@dataclass
class RelatorioPlantaDxf:
    entidades: Counter = field(default_factory=Counter)
    por_layer: Counter = field(default_factory=Counter)
    sem_configuracao: set = field(default_factory=set)       # (objeto, parte) que foram para OBJETO-PARTE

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
    return erros


def gravar(tracos, config: cd.ConfigDwg | None = None, caminho=None, unidade: str = "cm",
           escala: float = 50.0) -> tuple[object, RelatorioPlantaDxf]:
    """Grava a planta em DXF (R2018). `escala`: denominador da escala da vista (1:N). Devolve (documento do ezdxf,
    relatório); com `caminho`, salva nele."""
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
        else:
            estilo = ESTILO_COTA if t.objeto == "Cota" else ESTILO_TEXTO
            e = msp.add_text(t.texto.replace("\n", " "), height=t.altura * k,
                             dxfattribs={**atrib, "style": estilo, "rotation": float(t.angulo)})
            e.set_placement(pt(t.pontos[0][0]), align=TextEntityAlignment.LEFT)
            novas.append(e)
        for e in novas:
            rel.entidades[e.dxftype()] += 1
            rel.por_layer[nome] += 1
    if caminho is not None:
        dxf.saveas(str(Path(caminho)))
    return dxf, rel


def angulo_do_vetor(dx: float, dy: float) -> float:
    """Graus de −180 a 180 do vetor (ângulo de texto e de hachura)."""
    return math.degrees(math.atan2(dy, dx))
