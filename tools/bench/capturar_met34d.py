"""Capturas da MET.34d: xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met34d.py <pasta> [prancha].

A prévia no arco de tubo e o 3D da viga em tubo e do arco com os montantes; com `prancha`, as folhas do conjunto e do gabarito."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
GRANDE, PEQUENO, QUADRADO = "TC 141,30 × 3,75", "TC 88,90 × 2,65", "TQ 90 × 2,65"


def montar():
    """(projeto, edifício, peças): duas vigas em tubo do mezanino na terceira, um arco com três montantes e um tê soldado."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import elementos as el
    p, e = _galpao()
    mez = e.pavimentos[1]

    def barra(nome, a, b, perfil, **campos):
        x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil, **campos)
        e.barras_metalicas.append(x)
        return x

    def viga(nome, a, b, perfil, **campos):
        v = el.Viga(nome=nome, pontos=[a, b], perfil=perfil, **campos)
        mez.vigas.append(v)
        return v
    meio = (141.3 - 88.9) / 2000
    vigas = [viga("V11", (20.0, 20.0), (22.0, 20.0), GRANDE), viga("V12", (20.6, 20.0), (20.6, 21.2), PEQUENO, dfs=meio),
             viga("V13", (21.2, 20.0), (22.0, 21.0), PEQUENO, dfs=meio)]
    for v in vigas[1:]:
        v.apoios = [vigas[0].id]
    arco = barra("A1", (30.0, 0.0, 4.0), (33.0, 0.0, 4.0), GRANDE, flecha=0.4)
    r = (1.5 ** 2 + 0.4 ** 2) / 0.8
    montantes = [barra(f"M{k + 1}", (x, 0.0, 3.0), (x, 0.0, 4.4 - r + math.sqrt(r * r - (x - 31.5) ** 2)), PEQUENO) for k, x in enumerate((30.7, 31.5, 32.3))]
    te = [barra("B1", (40.0, 0.0, 3.0), (42.0, 0.0, 3.0), GRANDE), barra("B2", (41.0, 0.0, 3.0), (41.0, 0.0, 4.2), PEQUENO),
          barra("B3", (40.7, 0.0, 3.0), (39.9, 0.0, 3.9), PEQUENO)]
    return p, e, {"vigas": vigas, "arco": [arco, *montantes], "te": te}


def prancha(pasta: str) -> None:
    import tempfile

    from capturar_met34b import recortar
    from capturar_pre11d import png

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from estructo.modelo import pecas_soldadas as ps
    p, e, x = montar()
    ids = {b.id for b in x["te"]}
    recortar(e, [b.id for b in x["te"]])
    e.soldas_metalicas.append(ps.SoldaMetalica(principal=x["te"][0].id, secundarias=[b.id for b in x["te"][1:]]))
    itens = [i for i in md.inventario(md.montar(e)) if i.grupo in (md.GRUPO_CONJUNTOS, md.GRUPO_GABARITOS) and ids & i.elementos]
    cm.aplicar(e, ed.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset(i.nome for i in itens))).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        print(k, f.titulo, f.formato, g.nao_couberam)
        png(tmp, Path(pasta) / f"MET.34d-4-prancha-{k}.png", 110)


def main(pasta: str) -> None:
    """O 3D da janela principal, sombreado, com tudo cortado; antes, a prévia do recorte na vista de trabalho."""
    import os

    from capturar_met34b import recortar
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    app = QApplication([])
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, x = montar()
    v = JanelaVistaTrabalho(p, e, lambda _d: True)
    v.setWindowFlag(v.windowFlags().FramelessWindowHint)
    v.move(0, 0)
    v.resize(1740, 980)
    v.show()
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)
    v.usar(lgm.ENCONTRO)
    v._pecas_da_ligacao({b.id for b in x["arco"]}, True)  # noqa: SLF001
    QTest.qWait(80)
    c = v.quadro_3d._camera()  # noqa: SLF001
    c.giro, c.altura, c.alvo, c.escala = math.radians(65.0), math.radians(15.0), (31.5, 0.0, 3.9), 330.0
    v.quadro_3d.update()
    QTest.qWait(250)
    v.grab().save(str(saida / "MET.34d-1-previa-no-arco.png"))
    v.close()
    for chave in ("vigas", "arco", "te"):
        recortar(e, [b.id for b in x[chave]])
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
    (v3,) = [w for w in j.findChildren(Vista3D) if w.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([300, 1100])
    v3.definir_modo("edificio")
    girar()
    for nome, ids in (("2-viga-em-tubo-3d", {b.id for b in x["vigas"]}), ("3-montantes-no-arco-3d", {b.id for b in x["arco"]})):
        v3.enquadrar(ids)
        girar()
        j.screen().grabWindow(j.winId()).save(str(saida / f"MET.34d-{nome}.png"))
    os._exit(0)


if __name__ == "__main__":
    (prancha if "prancha" in sys.argv[2:] else main)(sys.argv[1])
