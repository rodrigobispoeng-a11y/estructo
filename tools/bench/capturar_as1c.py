"""Capturas da AS.1c (parafusos lidos de um IFC no «Conferir modelo»): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_as1c.py <pasta>.

O pórtico sintético dos testes, com o que o arquivo dele traz de errado: parafusos curtos e a mesa do pilar sem furo. Grava também um GIF."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def modelo(pasta: Path):
    import ifc_metalico_sintetico as si

    from estructo.bim import leitura_aco_ifc as la
    from estructo.modelo import Projeto
    from estructo.modelo.emissao import CONTEUDO_METALICA, Folha
    si.gravar(pasta / "portico.ifc")
    e = la.edificio(str(pasta / "portico.ifc"), "Pórtico lido de IFC")[0]
    (pasta / "portico.ifc").unlink()
    [b] = e.detalhamentos_metalicos[0].parafusos
    x = next(q for q in b.lugares if q[1] < 0)
    b.lugares.append((x[0], x[1], x[2] + 50.0, *x[3:]))                # um a mais entre dois: furos próximos
    peca = next(p for p in e.detalhamentos_metalicos[0].pecas if p.elemento == "Viga")
    peca.partes[-1].faces = peca.partes[-1].faces[:-1]                 # uma chapa de topo com o sólido aberto
    e.folhas.append(Folha("Estrutura metálica", conteudo=CONTEUDO_METALICA))
    return Projeto(edificios=[e])


def main(pasta: str) -> None:
    from PIL import Image
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    quadros: list[Path] = []

    def foto(nome: str) -> None:
        quadros.append(saida / f"as1c-{nome}.png")
        app.primaryScreen().grabWindow(0).save(str(quadros[-1]))

    j = JanelaPrincipal()
    j.definir_projeto(modelo(saida))
    j.resize(1740, 960)
    j.move(0, 0)
    j.show()
    QTest.qWait(1500)
    e = j.projeto.edificios[0]
    original = j.perguntar_erros_do_aco

    def perguntar(texto: str) -> str:
        def fechar() -> None:
            foto("1-emitir")
            app.activeModalWidget().reject()
        QTimer.singleShot(1200, fechar)
        return original(texto)
    j.perguntar_erros_do_aco = perguntar
    j._conferir_aco_antes_de_emitir(e, {f.id for f in e.folhas})                   # noqa: SLF001
    j.hide()
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.move(0, 0)
    vista.acao_rotulos.setChecked(False)
    janela = vista.abrir_conferencia()
    print(janela.resumo.text())
    vistos = set()
    for c in janela.casos:
        if c.tipo in vistos:
            continue
        vistos.add(c.tipo)
        grupo = next(janela.arvore.topLevelItem(k) for k in range(janela.arvore.topLevelItemCount()) if janela.arvore.topLevelItem(k).text(0).startswith(c.tipo))
        print(c.tipo, "|", ", ".join(c.nomes), "|", c.texto)
        janela.arvore.setCurrentItem(grupo.child(0))
        QTest.qWait(1500)
        foto(f"{len(vistos) + 1}-caso")
    imagens = [Image.open(q).convert("RGB").resize((1320, 750)) for q in quadros[1:]]
    imagens[0].save(saida / "as1c.gif", save_all=True, append_images=imagens[1:], duration=2200, loop=0)


if __name__ == "__main__":
    main(sys.argv[1])
