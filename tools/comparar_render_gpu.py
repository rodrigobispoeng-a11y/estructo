"""Compara o render do Mitsuba no processador e na placa NVIDIA (com e sem o removedor de ruído do OptiX), no
edifício-exemplo 3D, na vista padrão da janela 3D. Grava cada imagem, o tempo e uma folha lado a lado.

Uso (Windows, na pasta do repositório): .venv\\Scripts\\python tools\\comparar_render_gpu.py [pasta_saida]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

# (rótulo, motor, removedor de ruído, amostras, superamostragem)
CASOS = (
    # no Windows sem LLVM o processador roda na escalar (um núcleo): 16 amostras sem superamostragem; a «Boa» leva
    # cerca de 64 vezes esse tempo (16× as amostras e 4× os pixels)
    ("1 Processador, 16 amostras (antes)", "cpu", False, 16, 1),
    ("2 Placa NVIDIA, Boa, sem remover ruído", "gpu", False, 256, 2),
    ("3 Placa NVIDIA, Boa, com remover ruído", "gpu", True, 256, 2),
    ("4 Placa NVIDIA, Rascunho, sem remover ruído", "gpu", False, 64, 1),
    ("5 Placa NVIDIA, Rascunho, com remover ruído", "gpu", True, 64, 1),
)


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    casos = [c for c in CASOS if not ("--sem-processador" in sys.argv and c[1] == "cpu")]
    saida = Path(args[0]) if args else RAIZ / "docs" / "capturas"
    saida.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import arquivo
    from estructo.render import raytracing as rt
    from estructo_ui.vista3d.janela import JanelaVista3D
    from estructo_ui.vista3d.renderizar import camera_do_vtk, malhas_dos_prismas

    app = QApplication.instance() or QApplication(sys.argv)
    projeto = arquivo.abrir(str(RAIZ / "exemplos" / ("Edificio-exemplo-3D" + arquivo.EXTENSAO)))
    j = JanelaVista3D(projeto.edificios[0], selecao_propria=True)
    j.resize(1000, 700)
    j.show()
    app.processEvents()
    j.vista_padrao(None)
    j.vista.desenhar_agora()
    malhas = malhas_dos_prismas(j.vista.cena.mostrados())
    print("placa NVIDIA:", rt.ha_placa_nvidia(), "| variante auto:", rt.escolher_variante("auto"))
    linhas = []
    imagens = []
    for rotulo, motor, ruido, spp, k in casos:
        op = rt.OpcoesRender(largura=1920, altura=1080, amostras=spp, passadas=8, preset="externo_branco",
                             superamostragem=k, motor=motor, remover_ruido=ruido)
        cam = camera_do_vtk(j.vista.renderer.camera(), op.largura, op.altura)
        usada = []
        t0 = time.perf_counter()
        img = rt.renderizar(malhas, cam, op, informar=usada.append)
        dt = time.perf_counter() - t0
        nome = "render-gpu-" + rotulo.split()[0] + ".png"
        Image.fromarray(img).save(saida / nome)
        linha = f"{rotulo}: {dt:.1f} s ({usada[0]}, {spp} amostras, {k}x)"
        if motor == "cpu":
            linha += f"; Boa estimada em {dt * (256 / spp) * 4 / 60:.0f} min"
        print(linha, flush=True)
        linhas.append(linha)
        imagens.append((linha, Image.fromarray(img)))
    # folha 2 × 3 com o rótulo e o tempo em cima de cada imagem
    w, h = 960, 540
    folha = Image.new("RGB", (2 * w, 3 * (h + 40)), "white")
    d = ImageDraw.Draw(folha)
    try:
        fonte = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        fonte = ImageFont.load_default()
    for i, (linha, im) in enumerate(imagens):
        x, y = (i % 2) * w, (i // 2) * (h + 40)
        d.text((x + 10, y + 8), linha, fill="black", font=fonte)
        folha.paste(im.resize((w, h), Image.LANCZOS), (x, y + 40))
    folha.save(saida / "render-gpu-comparacao.png")
    # recorte 1:1 do alto do edifício (o ruído aparece no tamanho real): Rascunho sem e com removedor, Boa com
    escolhidos = [i for i, c in enumerate(casos) if c[1] == "gpu" and (c[3] == 64 or c[2])][:3]
    rec = Image.new("RGB", (len(escolhidos) * 640, 400 + 40), "white")
    d = ImageDraw.Draw(rec)
    for i, n in enumerate(escolhidos):
        im = imagens[n][1]
        cx, cy = im.width // 2, im.height // 3
        rec.paste(im.crop((cx - 320, cy - 200, cx + 320, cy + 200)), (i * 640, 40))
        d.text((i * 640 + 10, 8), casos[n][0], fill="black", font=fonte)
    rec.save(saida / "render-gpu-recorte-1para1.png")
    (saida / "render-gpu-tempos.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    j.close()


if __name__ == "__main__":
    main()
