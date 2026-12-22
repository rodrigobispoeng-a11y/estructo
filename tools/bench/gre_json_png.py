"""GR.3: desenha em PNG (fundo preto, cores da tela pela paleta do TQS, `desenho_grelha.rgb_na_tela`) um recorte de entidades
do GRE####.DWG do TQS lidas no notebook (lista JSON: ["L", nível, x1, y1, x2, y2], ["T", nível, x, y, h, ângulo°,
texto], ["I", nível, bloco, x, y, escx, escy, rot°]); para o lado do TQS das capturas lado a lado.

gre_json_png.py <json> <chave> <xmin> <ymin> <xmax> <ymax> <saída.png> [largura px]

O arquivo do TQS não entra no repositório: o JSON fica na pasta privada do projeto."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ezdxf.colors import aci2rgb
from PIL import Image, ImageDraw, ImageFont

RAIOS = [((0, 0), (0.35 * math.cos(k * math.pi / 4), 0.35 * math.sin(k * math.pi / 4))) for k in range(8)]
QUADRADO = [((-.5, -.5), (.5, -.5)), ((.5, -.5), (.5, .5)), ((.5, .5), (-.5, .5)), ((-.5, .5), (-.5, -.5))]
SETAS = [((0, 0), (1, 0)), ((1, 0), (.8333, -.0833)), ((1, 0), (.8333, .0833)),
         ((0, 0), (0, 1)), ((0, 1), (.0833, .8333)), ((0, 1), (-.0833, .8333))]
BLOCOS = {"$APOELA": (RAIOS + QUADRADO + SETAS, [], "1"), "$ELA": (RAIOS + QUADRADO + SETAS, [], None),
          "X": (RAIOS, [], "1"), "$CE": ([], [0.1, 0.25, 0.5], "234")}


TABELA: dict[int, int] = {}          # nível → cor da tabela do DWG («niveis_cor» do JSON)


def _cor(nivel: int):
    """A cor na tela (GR.6): a paleta do editor do TQS pela cor do nível (`desenho_grelha.rgb_na_tela`); nível fora
    da tabela do Estructo, pela cor da tabela do DWG na mesma paleta."""
    from estructo.analitico import desenho_grelha as dg
    if nivel in dg.NIVEIS:
        return dg.rgb_na_tela(nivel)
    cor = TABELA.get(nivel, 7)
    return dg.PALETA_TQS.get(cor) or tuple(aci2rgb(cor))


def desenhar(ents, caixa, saida, largura=1400):
    x0, y0, x1, y1 = caixa
    esc = largura / (x1 - x0)
    alt = round((y1 - y0) * esc)
    img = Image.new("RGB", (largura, alt), (0, 0, 0))
    d = ImageDraw.Draw(img)

    def px(x, y):
        return ((x - x0) * esc, (y1 - y) * esc)

    for e in ents:
        if e[0] == "L":
            d.line([px(e[2], e[3]), px(e[4], e[5])], fill=_cor(int(e[1])), width=2)
        elif e[0] == "I":
            linhas, circ, nivel = BLOCOS.get(e[2], ([], [], None))
            cor = _cor(int(nivel or e[1]))
            ex, ey, r = e[5], e[6], math.radians(e[7])
            c, s = math.cos(r), math.sin(r)

            def tr(q, ex=ex, ey=ey, x=e[3], y=e[4], c=c, s=s):
                a, b = ex * q[0], ey * q[1]
                return px(x + a * c - b * s, y + a * s + b * c)
            for a, b in linhas:
                d.line([tr(a), tr(b)], fill=cor, width=2)
            for raio in circ:
                (cx, cy) = px(e[3], e[4])
                d.ellipse([cx - ex * raio * esc, cy - ey * raio * esc, cx + ex * raio * esc, cy + ey * raio * esc],
                          outline=cor, width=2)
        elif e[0] == "T":
            h = e[4] * esc
            if h < 4:
                continue
            fonte = ImageFont.truetype("DejaVuSansMono.ttf", max(int(h * 1.35), 6))
            texto = e[6]
            w = round(len(texto) * h)
            camada = Image.new("RGBA", (w + 4, round(h * 1.6)), (0, 0, 0, 0))
            ImageDraw.Draw(camada).text((0, 0), texto, font=fonte, fill=_cor(int(e[1])))
            camada = camada.resize((w + 4, round(h * 1.6)))
            bx, by = px(e[2], e[3])
            topo = h * 1.35                       # o ponto de inserção é a base à esquerda do texto
            ang = round(e[5]) % 360
            if ang == 90:
                rot = camada.rotate(90, expand=True)
                img.paste(rot, (round(bx - topo), round(by - rot.height)), rot)
            elif ang == 180:                      # GR.11: o «S1M2» da rígida que volta para o apoio
                rot = camada.rotate(180, expand=True)
                img.paste(rot, (round(bx - rot.width), round(by - rot.height + topo)), rot)
            elif ang == 270:
                rot = camada.rotate(270, expand=True)
                img.paste(rot, (round(bx + topo - rot.width), round(by)), rot)
            else:
                img.paste(camada, (round(bx), round(by - topo)), camada)
    img.save(saida)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as arq:
        dados = json.load(arq)
    TABELA.update({int(k): v for k, v in dados.get("niveis_cor", {}).items()})
    desenhar(dados[sys.argv[2]], tuple(map(float, sys.argv[3:7])), sys.argv[7],
             int(sys.argv[8]) if len(sys.argv) > 8 else 1400)
