"""GR.11/GR.12: junta a imagem do TQS (`gre_json_png.py`) e a vista do Estructo (`capturar_gr8.py`, «…-vista.png») com
a mesma janela do modelo, lado a lado com os títulos, na metade do tamanho.

lado_a_lado_vista.py <tqs.png> <estructo-vista.png> <saída.png> <título TQS> <título Estructo> [y0 y1 em fração]"""
import sys

from PIL import Image, ImageDraw, ImageFont


def montar(tqs, est, saida, t1, t2, y0=0.0, y1=1.0, escala=0.5):
    a, b = Image.open(tqs).convert("RGB"), Image.open(est).convert("RGB")
    h = min(a.height, b.height)
    caixa = (0, round(y0 * h), None, round(y1 * h))
    a = a.crop((0, caixa[1], a.width, caixa[3]))
    b = b.crop((0, caixa[1], b.width, caixa[3]))
    a = a.resize((round(a.width * escala), round(a.height * escala)))
    b = b.resize((round(b.width * escala), round(b.height * escala)))
    out = Image.new("RGB", (a.width + b.width + 20, a.height + 50), (255, 255, 255))
    out.paste(a, (0, 50))
    out.paste(b, (a.width + 20, 50))
    fonte = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
    d = ImageDraw.Draw(out)
    d.text((6, 12), t1, fill=(0, 0, 0), font=fonte)
    d.text((a.width + 26, 12), t2, fill=(0, 0, 0), font=fonte)
    out.save(saida)


if __name__ == "__main__":
    extra = list(map(float, sys.argv[6:8])) if len(sys.argv) >= 8 else [0.0, 1.0]
    montar(*sys.argv[1:6], *extra)
