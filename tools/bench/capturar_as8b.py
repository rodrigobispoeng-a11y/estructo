"""Capturas da AS.8b (cores, Propriedades, pranchas e parafusos por lote): QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=xcb
xvfb-run -a -s "-screen 0 3600x2100x24" python tools/bench/capturar_as8b.py <pasta> [números]."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """O galpão com três lotes em duas fases; a V1 da cobertura fica com um vão em cada lote e a V2 dela, sem lote."""
    from capturar_met21b import galpao

    from estructo.aplicacoes import listas_aco as li
    from estructo.modelo import comandos as cm
    p, e = galpao()
    h = cm.Historico(p)
    todas = li.pecas(e, p.criterios)
    alto = max(e.pavimentos, key=lambda x: x.cota).nome
    v1 = sorted((x for x in todas if x.nome == "V1" and x.pavimento == alto), key=lambda x: x.centro)
    for quais, lote, fase in (([x for x in todas if x.funcao == "Pilar"], "Lote 1", "Fase 1"), ([x for x in todas if x.funcao == "Viga" and x.pavimento != alto], "Lote 2", "Fase 1"),
                              (v1[:1], "Lote 2", "Fase 2"), (v1[1:], "Lote 3", "Fase 2"), ([x for x in todas if x.funcao not in ("Pilar", "Viga")], "Lote 3", "Fase 2")):
        if quais:
            h.executar(li.definir(e, quais, todas, lote=lote, fase=fase))
    return p, e, h


def lista(p, e, saida: Path, nome: str) -> None:
    """A lista de material numa folha."""
    from capturar_pre11d import png

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import folha as fl
    from estructo.desenho import saida_folha
    from estructo.modelo import emissao as em
    docs, _avisos = md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset({md.LISTA})))
    a = em.Folha("Lista", em.CONTEUDO_METALICA, "A1", "")
    e.folhas.append(a)
    x = 30.0
    for d in docs:
        e.documentos.append(d)
        v = fl.VistaFolha(folha_id=a.id, documento_id=d.id, nome=d.nome, escala=d.escala, posicao=(0.0, 0.0))
        c = fl.caixa_no_papel(v, d)
        v.posicao = (x - c[0], 575.0 - c[3])
        x += c[2] - c[0] + 14.0
        e.vistas_folha.append(v)
    with tempfile.TemporaryDirectory() as t:
        saida_folha.exportar_pdf(p, e, a, Path(t) / "f.pdf", p.criterios_pranchas)
        png(Path(t) / "f.pdf", saida / nome, 160)


def main(pasta: str, quais: str = "123456") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, _h = modelo()
    for x in (x for pav in e.pavimentos for x in pav.vigas):
        x.cargas = []                                        # a faixa da carga cobre a viga na planta
    if "6" in quais:
        lista(*modelo()[:2], saida, "AS.8b-6-lista-de-material.png")
    j = JanelaPrincipal()
    j.setWindowFlag(j.windowFlags().FramelessWindowHint)
    j.move(0, 0)
    j.resize(1680, 940)
    j.show()
    j.definir_projeto(p)
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())

    def foto(w, n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(1500)
            app.primaryScreen().grabWindow(0, w.x(), w.y(), w.width(), w.height()).save(str(saida / f"AS.8b-{n}-{nome}.png"))
    if set("12") & set(quais):
        v = j.vista_principal.vista3d
        for _ in range(300):
            if not v.cena.carga_pendente() and v.cena.por_elemento:
                break
            QTest.qWait(100)
        j.colorir_por("lote")
        v.vista_padrao("iso")
        foto(j, "1", "3d-por-lote")
        from estructo_ui.navegador import alvo_do_item
        j.abrir_editor(alvo_do_item(("pavimento", e.id, e.pavimentos[1].id), j._rotulos))  # noqa: SLF001
        QTest.qWait(1500)
        j._selecionar_do_3d({e.pavimentos[1].vigas[0].id})  # noqa: SLF001
        foto(j, "2", "planta-e-propriedades")
    t = j.abrir_nos_e_barras()
    t.setWindowFlag(t.windowFlags().FramelessWindowHint)
    t.show()
    t.move(0, 0)
    t.resize(1680, 940)
    t.usar("selecionar")
    t.caixa_nomes.setChecked(False)
    t.acao_rotulos.setChecked(False)
    t.colorir_por("lote")
    t.quadro_3d.enquadrar()
    foto(t, "3", "vista-de-trabalho-por-lote")
    t.colorir_por("fase")
    pilares = [q.id for q in e.pilares[:2]]
    t.definir_selecao(pilares)
    t.elementoClicado.emit(pilares[0], True)
    foto(t, "4", "por-fase-e-propriedades")
    janela = t.abrir_listas_do_aco()
    janela.resize(1180, 600)
    janela.escolher([])
    janela.botao_cores.menu().popup(janela.botao_cores.mapToGlobal(janela.botao_cores.rect().topLeft()))
    if "5" in quais:
        QTest.qWait(500)
        app.primaryScreen().grabWindow(0, janela.x(), janela.y(), janela.width(), janela.height() + 90).save(str(saida / "AS.8b-5-listas-colorir.png"))
    janela.botao_cores.menu().close()
    janela.pedir_caminho = lambda _n: str(saida / "lista-de-material-exemplo.xlsx")
    janela.gravar()
    for w in (janela, t, j):
        w.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
