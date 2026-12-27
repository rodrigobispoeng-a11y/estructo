"""AS.4h: o galpão de altura variável da AS.4b com joelho, cumeeira e base no 3D, o painel da macro e as pranchas.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_as4h.py <pasta de saída> [3d | pranchas | constante]"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo(coluna: str = "", viga: str = "", macros: bool = True):
    from capturar_as4b import COLUNA, VIGA, galpao

    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    p, e = galpao()
    e.ligacoes_metalicas.clear()
    colunas = [b for b in e.barras_metalicas if b.perfil == COLUNA]
    vigas = [b for b in e.barras_metalicas if b.perfil == VIGA]
    for bs, perfil in ((colunas, coluna), (vigas, viga)):
        for b in bs:
            b.perfil = perfil or b.perfil
    h = cm.Historico(p)
    if macros:
        for tipo, bs, v in ((lgm.JOELHO, [*colunas, *vigas], {"misula": lgm.MISULA_EMBAIXO} if viga else {}), (lgm.CUMEEIRA, vigas, {}), (lgm.BASE, colunas, {})):
            fora = []
            h.executar(lgm.lancar(e, gl.candidatas(e, tipo, [b.id for b in bs], v), puladas=fora))
            print(tipo, sum(x.tipo == tipo for x in e.ligacoes_metalicas), fora)
    return p, e, colunas, vigas


def em_3d(saida: Path, coluna: str = "", viga: str = "", nome: str = "variavel") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    p, e, colunas, vigas = modelo(coluna, viga)
    j = JanelaPrincipal()
    j.definir_projeto(p)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d

    def foto(qual, ponto, escala, giro, altura):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = ponto, escala
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"as4h-{nome}-{qual}.png"))
    foto("portico", (9.0, 0.0, 3.4), 68.0, 262.0, 6.0)
    ficam = {b.id for b in (*colunas, *vigas)}               # de perto, sem as terças e os contraventamentos por cima
    vista.executor(cm.apagar(e, [b.id for b in e.barras_metalicas if b.id not in ficam]))
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada_3d("", False)  # noqa: SLF001
    foto("cumeeira", (9.0, 0.0, 6.7), 750.0, 235.0, 14.0)
    joelho = next(x for x in e.ligacoes_metalicas if x.tipo == lgm.JOELHO)
    vista._peca_clicada_3d(joelho.criadas["CH"], False)  # noqa: SLF001
    foto("joelho", (0.4, 0.0, 5.75), 600.0, 235.0, 14.0)
    vista.executor(cm.apagar(e, [joelho.id]))
    vista.usar(lgm.JOELHO)
    for i in joelho.pecas:
        vista._peca_clicada_3d(i, True)  # noqa: SLF001
    foto("criar", (0.4, 0.0, 5.75), 600.0, 235.0, 14.0)


def em_pranchas(saida: Path) -> None:
    from capturar_pre11d import png
    from PySide6.QtWidgets import QApplication

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    p, e, *_ = modelo()
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    f = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += f.novas
    cm.aplicar(e, f.diferenca)
    tmp = Path(tempfile.mkdtemp())
    for k, x in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, x, tmp / "f.pdf", p.criterios_pranchas)
        print(k, x.titulo, x.formato)
        png(tmp / "f.pdf", saida / f"as4h-folha-{k}.png", 130)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    qual = (sys.argv[2:] or ["3d"])[0]
    if qual == "constante":
        em_3d(pasta, "W 360 × 72,0", "W 360 × 51,0", "constante")
    else:
        {"3d": em_3d, "pranchas": em_pranchas}[qual](pasta)
