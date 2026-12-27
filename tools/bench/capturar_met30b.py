"""Capturas da MET.30b (vistas, cortes e refazer do modelo no editor das peças metálicas): python tools/bench/capturar_met30b.py <pasta>."""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def capturar(pasta: str) -> None:
    from capturar_met25 import montar
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.desenho import simbolos_metalica as sm
    from estructo_ui.folha.editor_documento import janela_do_documento
    from estructo_ui.folha.editor_metalica import CORTE, SOLDA, VISTA, M
    from estructo_ui.janelas.desenho_metalica import JanelaCorte
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    p, e, _h, _v = montar()
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}

    def gravar(w, nome: str) -> None:
        for _ in range(8):
            app.processEvents()
        w.grab().save(os.path.join(pasta, f"met30b-{nome}.png"))

    def abrir(doc, edificio=e):
        w = janela_do_documento(doc, projeto=p, edificio=edificio)
        w.showNormal()
        w.resize(1760, 1000)
        for _ in range(8):
            app.processEvents()
        return w

    def fazer(w, nome: str, *pontos, **opcoes) -> None:
        assert w.vista.iniciar_ferramenta(nome, **opcoes), nome
        for q in pontos:
            w.vista.concluir_ferramenta() if q is None else w.vista.clicar_ponto(q)
        assert w.vista.ferramenta is None or None in pontos or nome.endswith("Texto"), nome
        w.vista.ativar_selecionar()

    def gravado(w):
        doc = copy.deepcopy(w.original)
        for c, v in w.campos_alterados().items():
            setattr(doc, c, copy.deepcopy(v))
        assert not dd.validar(doc), dd.validar(doc)[:3]
        return doc
    # 1. a viga com um corte pela alma, um corte ao lado da chapa de topo e a perspectiva
    w = abrir(docs["VG1"])
    doc, peca = w.vista.doc, w.peca_do_modelo()
    vistas = {v["nome"]: v["caixa"] for v in doc.aplicacao["projecoes"]}
    x0, y0, x1, _y1 = fl.caixa_ocupada(doc)
    a = vistas["alma"]
    meio = (a[1] + a[3]) / 2
    fazer(w, CORTE, (a[0] - 0.02, meio), (a[2] + 0.02, meio), (a[0], meio - 0.05), (x0 + 0.42, y0 - 0.3), peca=peca, escala=10)
    fazer(w, CORTE, (a[0] + 0.1, a[1] - 0.02), (a[0] + 0.1, a[3] + 0.02), (a[0], meio), (x0 + 1.2, y0 - 0.3), peca=peca, escala=5)
    fazer(w, VISTA, (x0 + 0.45, y0 - 0.82), peca=peca, escala=20, olhar="Isométrica SO")
    w.vista.selecionar([])
    w.vista.enquadrar()
    gravar(w, "1-cortes-e-3d-da-viga")
    # 2. o pilar editado à mão, e o mesmo desenho refeito depois de a chapa subir 30 cm e crescer 5 cm
    w = abrir(docs["PL3"])
    doc, peca = w.vista.doc, w.peca_do_modelo()
    x0, y0, x1, y1 = fl.caixa_ocupada(doc)
    m = next(v["caixa"] for v in doc.aplicacao["projecoes"] if v["nome"] == "mesa 0")
    c = max((x["caixa"] for x in doc.aplicacao["pecas_no_desenho"] if x["marca"] == "CH1" and m[0] - 1e-6 <= x["caixa"][0] and x["caixa"][2] <= m[2] + 1e-6),
            key=lambda q: q[2] - q[0])
    furos = sorted({tuple(round(z, 5) for z in o.primitiva.pontos[0]) for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"
                    and c[0] < o.primitiva.pontos[0][0] < c[2] and c[1] < o.primitiva.pontos[0][1] < c[3]}, key=lambda q: (q[1], q[0]))
    alto = (c[1] + c[3]) / 2 - 0.04
    fazer(w, M + "Cota vertical", (c[0], c[1]), furos[0], furos[2], (c[0], c[3]), None, (c[0] - 0.05, c[1]))
    fazer(w, M + "Marca de furos", furos[1], (c[2] + 0.12, furos[1][1] + 0.1))
    fazer(w, SOLDA, (c[2], c[1]), (c[2] + 0.1, c[1] - 0.05), espec=sm.solda(sm.lado("Filete", tamanho="6"), contorno=True), altura=2.5)
    fazer(w, M + "Texto", ((m[0] + m[2]) / 2, y0 - 0.06), texto="PINTAR SÓ DEPOIS DE SOLDAR", moldura="Retangular", altura=2.5)
    fazer(w, CORTE, (m[0] - 0.03, alto), (m[2] + 0.03, alto), (m[0], alto - 0.1), (x1 + 0.62, y1 - 0.45), peca=peca, escala=5)
    w.vista.selecionar([])
    w.vista.enquadrar()
    gravar(w, "2-pilar-editado")
    guardado = gravado(w)
    outro = copy.deepcopy(e)
    for ch in outro.chapas_metalicas[:3]:
        ch.origem, ch.contorno = (ch.origem[0], ch.origem[1], ch.origem[2] + 0.3), [(0, 0), (0.22, 0), (0.22, 0.45), (0, 0.45)]
    for pa in outro.parafusos_metalicos[:3]:
        pa.lugares = [(float(x), float(y), float(z) + 0.3) for x, y, z in pa.lugares]
    guardado.desatualizado = True
    w = abrir(guardado, outro)
    w.confirmar = lambda texto: print(texto) or True
    assert w.refazer_do_modelo()
    w.vista.enquadrar()
    gravar(w, "3-pilar-refeito")
    assert w.campos_alterados()["desatualizado"] is False
    # 4. as janelas
    j = w.janela_da_vista(w.peca_do_modelo(), {"escala": 10})
    j.olhar.setCurrentIndex(j.olhar.findData("Isométrica SO"))
    j.show()
    gravar(j, "4-criar-vista")
    j = JanelaCorte("E", 5)
    j.show()
    gravar(j, "5-criar-corte")


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    capturar(sys.argv[1])
