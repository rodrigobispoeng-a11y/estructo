"""GR: monta as imagens lado a lado (TQS × Estructo) do desenho da grelha.

lado_a_lado_gr.py <imagem TQS> <captura do Estructo> <saída> [título do Estructo]

[título do TQS]: o padrão é o do GRE0004.DWG (GR.1/GR.2).

<imagem TQS>: a metade esquerda de um GR1-lado-a-lado-*.png (o GRE0004.DWG renderizado) ou uma captura do editor do TQS;
quando a imagem já é um lado a lado (título «TQS V26» à esquerda), usa só a metade esquerda. <captura do Estructo>: a
janela do desenho da grelha gravada por `capturar_gr1.py` (a barra de níveis do topo é cortada)."""
import sys

from PIL import Image, ImageDraw, ImageFont


def _fonte(tam):
    for nome in ("DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(nome, tam)
        except OSError:
            continue
    return ImageFont.load_default()


def montar(tqs: str, estructo: str, saida: str, titulo: str = "Estructo — Desenho da grelha (janela)",
           titulo_tqs: str = "TQS V26 — GRE0004.DWG (arquivo do TQS, cores da tela)") -> None:
    a = Image.open(tqs).convert("RGB")
    if a.width > 2 * a.height:                      # já é lado a lado: a metade esquerda, sem a faixa do título
        a = a.crop((0, 50, round(a.width * 0.48), a.height))
    b = Image.open(estructo).convert("RGB")
    b = b.crop((16, 47, b.width - 16, b.height - 16))
    b = b.resize((round(b.width * a.height / b.height), a.height))
    faixa = 50
    img = Image.new("RGB", (a.width + b.width + 20, a.height + faixa), (40, 40, 40))
    img.paste(a, (0, faixa))
    img.paste(b, (a.width + 20, faixa))
    d = ImageDraw.Draw(img)
    f = _fonte(26)
    d.text((10, 10), titulo_tqs, fill="white", font=f)
    d.text((a.width + 30, 10), titulo, fill="white", font=f)
    img.save(saida)


if __name__ == "__main__":
    montar(*sys.argv[1:6])
