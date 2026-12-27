"""Capturas da MET.34b (boca de lobo, girar e copiar em volta de um eixo): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met34b.py <pasta> [3d | prancha]."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar(caracol: bool = False):
    """Um nó de tubos (o banzo, o montante, a diagonal e um tubo quadrado) e o mastro com o primeiro degrau: (projeto, edifício, peças)."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import ajuste_de_pecas as aj
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    p, e = _galpao()

    def barra(nome, a, b, perfil):
        x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil)
        e.barras_metalicas.append(x)
        return x
    x = {"banzo": barra("B1", (20.0, 0.0, 3.0), (22.0, 0.0, 3.0), "TC 141,30 × 3,75"),
         "tubos": [barra("B2", (21.0, 0.0, 3.0), (21.0, 0.0, 4.2), "TC 88,90 × 2,65"), barra("B3", (21.0, 0.0, 3.0), (21.0, 1.1, 3.0), "TQ 90 × 2,65"),
                   barra("B4", (20.5, 0.0, 3.0), (19.8, 0.0, 3.9), "TC 88,90 × 2,65")],
         "mastro": barra("M1", (30.0, 0.0, 3.0), (30.0, 0.0, 6.6), "TC 141,30 × 3,75"), "degrau": barra("D9", (30.0, 0.0, 3.2), (31.0, 0.0, 3.2), "TC 88,90 × 2,65")}
    if caracol:
        cm.aplicar(e, aj.girar(e, [x["degrau"].id], aj.eixo_por_pontos((30.0, 0.0, 0.0), (30.0, 0.0, 1.0)), math.radians(30), 14, 0.2))
        for ids in ([x["banzo"].id, *(b.id for b in x["tubos"])], [x["mastro"].id, *(b.id for b in e.barras_metalicas if b.inicio[0] == 30.0 and b is not x["mastro"])]):
            recortar(e, ids)
    return p, e, x


def recortar(e, ids) -> None:
    from estructo.geometria.ligacoes_metalicas import candidatas
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    cm.aplicar(e, lgm.lancar(e, candidatas(e, lgm.ENCONTRO, ids)))


def principal(pasta: str) -> None:
    """O 3D da janela principal, sombreado: o nó e a escada em caracol."""
    import os

    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication([])
    aplicar_tema(app)
    p, e, x = montar(caracol=True)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(p)

    def girar(n=60):
        for _ in range(n):
            app.processEvents()
    j.trocar_etapa(2)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    girar()
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([300, 1100])
    v3.definir_modo("edificio")
    girar()
    os.makedirs(pasta, exist_ok=True)
    for nome, ids in (("2-boca-de-lobo-3d", {b.id for b in x["tubos"]}), ("5-escada-em-caracol-3d", {b.id for b in e.barras_metalicas if b.inicio[0] == 30.0})):
        v3.enquadrar(ids)
        girar()
        j.screen().grabWindow(j.winId()).save(os.path.join(pasta, f"MET.34b-{nome}.png"))
    os._exit(0)


def prancha(pasta: str) -> None:
    """As folhas da fabricação com os tubos cortados."""
    import tempfile

    from capturar_pre11d import png

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    p, e, _x = montar(caracol=True)
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        print(k, f.titulo, f.formato)
        png(tmp, Path(pasta) / f"MET.34b-folha-{k:02d}.png", 150)


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import ajuste as aju
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, x = montar()
    banzo, tubos, mastro, degrau = x["banzo"], x["tubos"], x["mastro"], x["degrau"]
    h = cm.Historico(p)

    def executar(dif) -> bool:
        h.executar(dif)
        v.aplicar(dif)
        return True
    v = JanelaVistaTrabalho(p, e, executar)
    v.setWindowFlag(v.windowFlags().FramelessWindowHint)
    v.move(0, 0)
    v.resize(1740, 980)
    v.show()
    v.usar(qd.SELECIONAR)
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)

    def olhar(ponto, escala, giro=60.0, altura=28.0) -> None:
        QTest.qWait(80)
        c = v.quadro_3d._camera()  # noqa: SLF001
        c.giro, c.altura, c.alvo, c.escala = math.radians(giro), math.radians(altura), ponto, escala
        v.quadro_3d.update()

    def foto(nome: str) -> None:
        QTest.qWait(250)
        v.grab().save(str(saida / f"MET.34b-{nome}.png"))
    # 1: a prévia da boca de lobo dos três tubos no banzo
    v.usar(lgm.ENCONTRO)
    v._pecas_da_ligacao({banzo.id, *(t.id for t in tubos)}, True)  # noqa: SLF001
    olhar((20.8, 0.2, 3.3), 560.0, 50.0, 25.0)
    foto("1-boca-de-lobo-previa")
    v.aplicar_ligacao()
    # 4: o degrau cortado no mastro, copiado em volta dele com avanço
    v.usar(lgm.ENCONTRO)
    v._pecas_da_ligacao({mastro.id, degrau.id}, True)  # noqa: SLF001
    v.aplicar_ligacao()
    v.definir_selecao({degrau.id})
    v.usar(aju.GIRAR)
    v.quadro.marcar((30.0, 0.0, 3.0))
    v.painel_ajuste.copias.setValue(14)
    v.painel_ajuste.angulo_do_giro.definir_valor(math.radians(30.0))
    v.painel_ajuste.avanco.definir_valor(0.2)
    v._campos_do_ajuste()  # noqa: SLF001
    olhar((30.0, 0.0, 4.8), 200.0, 50.0, 22.0)
    foto("4-copiar-em-volta-previa")
    v.aplicar_ajuste()
    # 6: o nó inteiro girado em torno do próprio banzo
    v.definir_selecao({t.id for t in tubos[:2]})
    v.usar(aju.GIRAR)
    v.painel_ajuste.copias.setValue(0)
    v.painel_ajuste.avanco.definir_valor(0.0)
    v.painel_ajuste.eixo.definir_valor(aju.EIXO_2)
    v._campos_do_ajuste()  # noqa: SLF001
    v.quadro.marcar((20.0, 0.0, 3.0))
    v.quadro.marcar((22.0, 0.0, 3.0))
    v.painel_ajuste.angulo_do_giro.definir_valor(math.radians(45.0))
    v._campos_do_ajuste()  # noqa: SLF001
    olhar((20.9, 0.0, 3.3), 480.0, 50.0, 25.0)
    foto("6-girar-em-pe")
    v.close()


if __name__ == "__main__":
    {"3d": principal, "prancha": prancha}.get(sys.argv[2] if len(sys.argv) > 2 else "", main)(sys.argv[1])
