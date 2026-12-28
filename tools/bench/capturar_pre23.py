"""Capturas da PRE.23a: a laje π no edifício pré-moldado, na planta e no 3D, a janela, a prancha da peça, a montagem e o relatório.

Uso: xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_pre23.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio  # noqa: E402
from estructo.modelo import alveolares as al  # noqa: E402
from estructo.modelo import elementos as el  # noqa: E402
from estructo.modelo import pre_moldado as pm  # noqa: E402
from estructo.modelo.comandos import Historico  # noqa: E402

XS, YS = (0.0, 7.85, 15.70), (0.0, 9.0, 18.0)


def montar():
    """Dois vãos de 9 m vencidos pelos painéis de 250 × 50, sobre vigas com abas."""
    e = Edificio("Exemplo pré-moldado", pavimentos=[Pavimento("Fundação", 0.0, 5.0, "Fundação"), Pavimento("Piso 1", 5.0, 5.0, "Cobertura")],
                 tipo_estrutura=pm.PRE_MOLDADA)
    p = Projeto(obra=Obra("Exemplo pré-moldado", autores=["Exemplo"]))
    adicionar_edificio(p, e)
    fund, piso = e.pavimentos
    for n, (y, x) in enumerate(((y, x) for y in reversed(YS) for x in XS), 1):
        pilar = el.Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id, altura_fundacao=0.6)
        el.converter_pilar_antigo(e, pilar)
        el.sincronizar_lances(e, pilar)
        for lance in pilar.lances:
            lance.b = lance.h = 0.50
        e.pilares.append(pilar)
    eixos = [[(XS[0], y), (XS[-1], y)] for y in reversed(YS)] + [[(x, YS[0]), (x, YS[-1])] for x in XS]
    for k, pontos in enumerate(eixos, 1):
        piso.vigas.append(el.Viga(f"V{k}", b=0.60, h=1.00, pontos=pontos, capa_h=0.05, capa_b=0.60, capa_alma_h=0.55, capa_alma_b=0.20))
    cantos = [(x0, x1, y0, y1) for y0, y1 in ((YS[1], YS[2]), (YS[0], YS[1])) for x0, x1 in zip(XS, XS[1:])]
    for n, (x0, x1, y0, y1) in enumerate(cantos, 1):
        laje = el.Laje(f"L{n}", contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=0.16)
        laje.cargas = [el.CargaAplicada("Permanente", 1.5), el.CargaAplicada("Variável", 3.0)]
        piso.lajes.append(laje)
    h = Historico(p)
    secao = next(s for s in al.secoes_pi_genericas() if abs(s.altura - 0.50) < 1e-6)
    h.executar(al.distribuir_nas_lajes(e, [x.id for x in piso.lajes], secao, 0.05, 90.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18)))
    return p, e, h


def png(pdf: Path, saida: Path, dpi: int) -> None:
    subprocess.run(["pdftoppm", "-png", "-singlefile", "-r", str(dpi), str(pdf), str(saida.with_suffix(""))], check=True)


def desenhos(p, e, pasta: Path) -> None:
    from estructo.aplicacoes import detalhar
    from estructo.desenho import saida_folha
    docs, avisos = detalhar.gerar(p, e, ("pecas",))
    print("\n".join(avisos))
    tmp = Path(tempfile.mkdtemp())
    for doc in docs:
        nome = "5-montagem" if "Montagem" in doc.nome else "4-prancha-da-peca" if doc.nome == "LP1" else ""
        if nome:
            saida_folha.exportar_pdf_documento(doc, tmp / f"{nome}.pdf")
            png(tmp / f"{nome}.pdf", pasta / f"{nome}.png", 200)


def relatorio(p, e, pasta: Path) -> None:
    from PySide6.QtGui import QImage, QPainter, QTextDocument

    from estructo.relatorio_pecas import pagina
    doc = QTextDocument()
    doc.setHtml(pagina(SimpleNamespace(edificio=e, projeto=p, resultado=None, criterios=p.criterios)))
    doc.setTextWidth(1100)
    im = QImage(2200, int(doc.size().height() * 2) + 20, QImage.Format.Format_RGB32)
    im.fill(0xFFFFFFFF)
    q = QPainter(im)
    q.scale(2, 2)
    doc.drawContents(q)
    q.end()
    im.save(str(pasta / "6-relatorio.png"))


def main(pasta: Path) -> None:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import pecas_alveolares as pal
    from estructo_ui import paineis_planta
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    p, e, _h = montar()
    piso = e.pavimentos[1]
    print(pal.avisos(e))
    desenhos(p, e, pasta)
    relatorio(p, e, pasta)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(p)

    def girar(s: float) -> None:
        fim = time.time() + s
        while time.time() < fim:
            app.processEvents()
            time.sleep(0.01)

    def foto(w, nome: str) -> None:
        girar(0.6)
        w.screen().grabWindow(w.winId()).save(str(pasta / f"{nome}.png"))
        print(nome, flush=True)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(piso.id))
    girar(2.0)
    (vista,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = vista.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([600, 600])
    girar(1.0)
    planta.enquadrar()
    vista.orientar((0.6, -1, 0.6))
    girar(0.3)
    vista.enquadrar(None)
    foto(j, "1-planta-e-3d")
    j._selecionar_do_3d([piso.lajes[2].id])
    vista.orientar((0.5, -1, -0.5))
    girar(0.3)
    vista.enquadrar([x.id for x in piso.lajes])
    foto(j, "2-por-baixo-e-propriedades")

    def janela() -> None:
        w = j._dialogo_paineis
        foto(w, "3-janela")
        w.reject()
    QTimer.singleShot(1200, janela)
    j._selecionar_do_3d([])
    paineis_planta.abrir(j, True)
    girar(0.5)
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
