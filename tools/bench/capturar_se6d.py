"""SE.6d: capturas do topo do tubulão, no edifício de exemplo da SE.6b2: a verificação na janela, as folhas de fundações e «Ferros em 3D».

xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturar_se6d.py <pasta de saída>

As bases têm 1,8 e 2,0 m; o IFC do edifício, com as barras dos tubulões, vai para a mesma pasta."""
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def main(saida: Path) -> None:
    sys.path.insert(0, str(RAIZ))
    from estructo.desenho import saida_folha as sf

    def folhas(projeto, ed, nome):
        novas = gf.gerar(ed, ("fundacoes",), [p.id for p in ed.pavimentos if p.nome == "Fundação"], projeto.criterios_pranchas)
        cm.aplicar(ed, novas.diferenca)
        ed.folhas.extend(novas.novas)
        for k, folha in enumerate(ed.folhas, 1):
            pdf = saida / f"{nome}-{k}.pdf"
            sf.exportar_pdf(projeto, ed, folha, pdf)
            subprocess.run(["pdftoppm", "-png", "-r", "130", "-singlefile", str(pdf), str(pdf.with_suffix(""))], check=True)
    saida.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtCore import QLocale
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import tubuloes_do_modelo as tm
    from estructo.bim import exportar_ifc as xi
    from estructo.colisao import colocacao as co
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import Criterio
    from estructo.modelo import comandos as cm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    from tests.test_tubulao_interacao_se6b2 import conjunto
    from tools.bench.capturar_se6b2 import projeto_exemplo
    aplicar_tema(app)

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)
    projeto = projeto_exemplo(bases=(1.8, 2.0))
    ed = projeto.edificios[0]
    projeto.criterios.append(Criterio("portico_molas_dos_blocos", 3.0, "edifício", ed.id))
    principal = JanelaPrincipal()
    principal.definir_projeto(projeto)
    janela = principal.abrir_interacao_solo()
    janela.botao_processar.click()
    print(janela.estado.text(), flush=True)
    janela.abas.setCurrentIndex(3)
    esperar(0.5)
    tabela = janela.tabela_armadura
    tabela.scrollToBottom()
    esperar(0.3)
    janela.grab().save(str(saida / "1-armadura.png"))
    if janela.modelo is not None:
        janela.gravar_relatorio(str(saida / "relatorio.pdf"))
    janela.close()
    res = dt.detalhar(projeto, ed, ("tubuloes",))
    cm.aplicar(ed, res.diferenca)
    print(*res.avisos, *(d.nome for d in ed.documentos), sep="\n", flush=True)
    folhas(projeto, ed, "folha")
    print(xi.exportar_edificio(ed, saida / "edificio.ifc", projeto, armaduras=True), flush=True)
    # um tubulão com 2000 kN num pilar de 40 × 40, em que a fretagem aproxima os estribos do topo
    ed, _t, projeto, m = conjunto({"PP": [(0.0, 2000.0)], "Variável": [(0.0, 0.0)]})
    ed.documentos.extend(tm.documentos(projeto, ed, m)[0])
    folhas(projeto, ed, "carregado")
    c = co.do_documento(ed.documentos[0])
    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=ed.documentos[0].nome, contatos=c.contatos, pecas=c.pecas)
    j.resize(1500, 950)
    j.show()
    esperar(2.0)
    j.isometrica()
    cam = j.vista.cena.camera = j.vista.renderer.camera()
    recuo = tuple(cam.alvo[k] + 1.45 * (cam.posicao[k] - cam.alvo[k]) for k in range(3))          # o «Enquadrar» corta a peça esbelta
    j.vista.cena.camera = replace(cam, posicao=recuo)
    j.vista.renderer.definir_camera(j.vista.cena.camera)
    j.vista.desenhar()
    esperar(1.0)
    j.screen().grabWindow(j.winId()).save(str(saida / "2-ferros-3d.png"))
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
