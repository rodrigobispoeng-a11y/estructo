"""CB.1: capturas do carimbo editável (folha na tela com os campos manuais em vermelho, a janela dos dados do carimbo e
o mesmo carimbo no PDF, em preto). Uso: xvfb-run -a env QT_QPA_PLATFORM=xcb python tools/bench/captura_carimbo_cb1.py
PASTA"""
import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[2]))
from pathlib import Path


def main(pasta: str) -> None:
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.desenho import carimbo as cb
    from estructo.desenho import saida_folha as sf
    from estructo.modelo.pranchas import CriteriosPranchas
    from estructo_ui.folha.vista_folha import AbaFolha
    from estructo_ui.janelas.carimbo import JanelaCarimbo
    from tests.test_carimbo_p7b import _projeto
    destino = Path(pasta)
    destino.mkdir(parents=True, exist_ok=True)
    projeto, ed, hist = _projeto()
    projeto.obra.autores = ["Rodrigo de Almeida Bispo | Eng. Civil CREA 000000/D-MT"]
    projeto.obra.endereco = "Rua Exemplo, 100, Centro"
    projeto.criterios_pranchas = CriteriosPranchas(modelo_carimbo="Escritório")
    folha = next(f for f in ed.folhas if f.conteudo == "Armação de fundações")
    folha.carimbo_manual = {"cliente": "João da Silva e Maria Souza", "data": "19/12/2026",
                            "titulo": "Bloco B - Térreo\nDet. armadura das fundações"}
    aba = AbaFolha(projeto, ed, folha.id, hist.executar,
                   editar_carimbo=lambda fid, m: bool(setattr(ed, "folhas", cb.editar_carimbo(ed.folhas, fid, m))) or True)
    aba.resize(1500, 950)
    aba.show()
    app.processEvents()
    v = aba.vista
    x0, y0, x1, y1 = v.caixa_do_carimbo()
    v.canvas.fitInView(QRectF(x0 - 5, y0 - 5, x1 - x0 + 10, y1 - y0 + 10), Qt.AspectRatioMode.KeepAspectRatio)
    app.processEvents()
    aba.grab().save(str(destino / "cb-1-carimbo-tela.png"))
    auto = cb.dados_do_carimbo(projeto, ed, folha, projeto.criterios_pranchas, manuais=False)
    janela = JanelaCarimbo(auto, folha.carimbo_manual, folha.titulo,
                           campos=cb.campos_do_modelo(projeto.criterios_pranchas))
    janela.resize(700, 900)
    janela.show()
    app.processEvents()
    janela.grab().save(str(destino / "cb-1-janela-dados.png"))
    # o PDF (em preto) numa pasta temporária; o recorte do carimbo vai para as capturas
    import subprocess
    import tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "folha.pdf"
        sf.exportar_pdf(projeto, ed, folha, str(pdf), projeto.criterios_pranchas)
        subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(pdf), str(Path(tmp) / "pg")], check=True)
        im = Image.open(Path(tmp) / "pg.png")
        k = im.size[0] / 841.0                      # A1: 841 mm
        h = im.size[1]
        im.crop((int(640 * k), int(h - 290 * k), int(835 * k), int(h - 5 * k))).save(destino / "cb-1-carimbo-pdf.png")
    print("ok", destino)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/capturas")
