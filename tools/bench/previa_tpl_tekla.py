"""Desenha as listas `.tpl` do template do Tekla (TK.7) com dados de exemplo, para conferir larguras e textos sem abrir o Tekla.

    python tools/bench/previa_tpl_tekla.py saida.png             (listas da metálica)
    python tools/bench/previa_tpl_tekla.py saida.png concreto    (tabela de ferros, TK.7c)

É uma prévia nossa: as fórmulas não são calculadas, cada campo recebe um valor de exemplo.
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.desenho.fonte_romans import largura_do_texto, tracos_do_texto
from estructo.tekla import template_ferros as tf
from estructo.tekla import template_listas as tl

PX = 12                                  # por mm
T = {"T_QUANT": "6", "T_MARCA": "VG1", "T_PERFIL": "W200X15", "T_ACO": "ASTM A572 Gr. 50", "T_ESCALA": "1:10", "T_PESO": "78,86"}
PC = [["VG1-1", "6", "VIGA", "W200X15", "4722", "71,02", "426,12"]]
CH = [["TP1", "12", "150 x 135 x 9.5", "ASTM A36", "3,92", "47,04"]]
PF = [["A325", "19", "50", "A325N", "48"]]
EXEMPLO = {"TITULO": [T], **{f"{s}_LINHA": [{f"{s}_{i}": v for i, v in enumerate(q)} for q in linhas] for s, linhas in (("PC", PC), ("CH", CH), ("PF", PF))},
           "PC_TOTAL": [{"PC_SOMA": "426,12"}], "CH_TOTAL": [{"CH_SOMA": "47,04"}]}

FERROS = [["50A", "1", "10", "2", "225", "450"], ["50A", "2", "10", "3", "318", "954"], ["60A", "3", "5", "16", "127", "2032"]]
RESUMO = [["60A", "5", "20", "3"], ["50A", "10", "14", "9"]]
EXEMPLO |= {"ELEMENTO": [{"E_NOME": "V1"}], "FERROS": [{f"F_{i}": v for i, v in enumerate(q)} for q in FERROS],
            "RESUMO": [{f"R_{i}": v for i, v in enumerate(q)} for q in RESUMO],
            "PESO_TOTAL": [{"PT_ACO": "60A", "PT_PESO": "3"}, {"PT_ACO": "50A", "PT_PESO": "9"}]}


def blocos(texto: str, recuo: int):
    e = " " * recuo
    return re.findall(rf"^{e}(\w+) _tmp_\d+\n{e}\{{\n(.*?)\n{e}\}};", texto, re.MULTILINE | re.DOTALL)


def itens(corpo: str):
    """Os itens da linha; a dos parafusos fica dentro da linha da peça, que não tem altura."""
    dentro = blocos(corpo, 8)
    return blocos(dentro[0][1], 12) if dentro and dentro[0][0] == "row" else dentro


def main() -> None:
    textos = [tf.tabela()] if sys.argv[2:] == ["concreto"] else tl.listas().values()
    filas = [(re.findall(r'name = "((?!_)\w+)"', c)[0].replace("_PECA", "_LINHA"), max(map(float, re.findall(r"height = ([\d.]+)", c))), itens(c))
             for texto in textos for _t, c in blocos(texto, 4)]
    img = Image.new("L", (int((tl.LARGURA_MM + 10) * PX), int((sum(h * len(EXEMPLO.get(n, [0])) for n, h, _b in filas) + 20) * PX)), 255)
    d, y0 = ImageDraw.Draw(img), 5.0
    for nome, altura, partes in filas:
        for valores in EXEMPLO.get(nome, [{}]):
            y0 += altura

            def p(x, y, base=y0):
                return (x + 5) * PX, (base - y) * PX
            for tipo, c in partes:
                k = dict(re.findall(r"(\w+) = (.*);", c))
                if k.get("visibility") == "FALSE":
                    continue
                pena = round((0.59 if k.get("fontcolor", k.get("color")) == str(tl.TITULO) else 0.2) * PX)
                if tipo == "lineorarc":
                    d.line([p(float(k["x1"]), float(k["y1"])), p(float(k["x2"]), float(k["y2"]))], 0, pena)
                    continue
                if tipo == "text":
                    x, y, t = float(k["x1"]), float(k["y1"]), k["string"].strip('"')
                else:
                    x, y = map(float, k["location"].strip("()").split(","))
                    t = valores[k["name"].strip('"')]
                h = float(k["fontsize"])
                if tipo == "valuefield":                               # `x` é a esquerda do campo; o valor se alinha dentro dele
                    sobra = float(k["length"]) * h * tl.LETRA - largura_do_texto(t, h)
                    x += sobra * {"LEFT": 0, "CENTERED": 0.5, "RIGHT": 1}[k["justify"]]
                for traco in tracos_do_texto(t, h)[0]:
                    d.line([p(x + a, y + b) for a, b in traco], 0, pena)
    img.save(sys.argv[1])


if __name__ == "__main__":
    main()
