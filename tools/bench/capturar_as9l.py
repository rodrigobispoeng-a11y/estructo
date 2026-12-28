"""AS.9l: contraflecha e viga escorada: o GIF do relatório que adota as sugeridas, a macro com a escora, a folha da peça e a planta.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9l.py <pasta de saída>"""
import os
import sys


def piso(**v):
    """Mezanino de 12 × 18 m: vigas principais a cada 9 m e secundárias articuladas de 9 m a cada 3 m, com pinos."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H, _galpao, _por
    p, e = _galpao(porticos=3)
    c = e.pavimentos[-1]
    for q in e.pilares:
        q.y *= 9.0 / 5.0
    for g in c.vigas:
        g.pontos = [(x, y * 9.0 / 5.0) for x, y in g.pontos]

    def articulada(L):
        return [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": L, "lado": "fim", "flexao": 0.0}]
    for y in (0.0, 9.0, 18.0):
        c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(0.0, y), (12.0, y)], perfil="W 610 × 140,0", articulacoes=articulada(12.0)))
    for y in (0.0, 9.0):
        for x in (3.0, 6.0, 9.0):
            c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(x, y), (x, y + 9.0)], perfil="W 360 × 32,9", articulacoes=articulada(9.0)))
    _por(e, cj.AREA, [(-0.2, -0.2, H), (12.2, -0.2, H), (12.2, 18.2, H), (-0.2, 18.2, H)], normal=(0.0, 0.0, 1.0), espessura="1,25 mm", conector_ao_longo=0.20,
         sentido=cj.HORIZONTAL_DA_VISTA, viga_mista=True, **v)
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from estructo import execucao_global as eg
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    quadros = []

    def foto(w, nome, tempo=0):
        for _ in range(60):
            app.processEvents()
        arquivo = os.path.join(saida, f"AS.9l-{nome}.png")
        w.screen().grabWindow(w.winId()).save(arquivo)
        if tempo:
            quadros.append((arquivo, tempo))
    projeto, ed = piso()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)

    def relatorio(nome):
        w = j.mostrar_relatorio_global(ed, eg.executar(projeto, ed, ("metalicas",)))
        w.resize(1480, 700)
        w.ir("perfis")
        w.navegador.find("Vigas mistas")
        b = w.navegador.verticalScrollBar()
        for _ in range(30):
            app.processEvents()
        b.setValue(b.value() + w.navegador.cursorRect().top() - 60)
        foto(w, nome, 3000)
        return w
    w = relatorio("relatorio-antes")
    assert j.acao_do_relatorio("contraflechas", "")
    w.close()
    viga = next(v for v in ed.pavimentos[-1].vigas if v.nome == "V6")
    j._selecionar_do_3d(frozenset([viga.id]))
    j.painel_propriedades.show()
    j.painel_propriedades.raise_()
    j.resizeDocks([j.painel_propriedades], [400], Qt.Orientation.Horizontal)
    foto(j, "propriedades", 3000)
    relatorio("relatorio-depois").close()
    fotos = [Image.open(a).convert("RGB") for a, _t in quadros]
    tela = (max(f.width for f in fotos), max(f.height for f in fotos))
    telas = []
    for f in fotos:
        q = Image.new("RGB", tela, "white")
        q.paste(f, ((tela[0] - f.width) // 2, (tela[1] - f.height) // 2))
        telas.append(q)
    telas[0].save(os.path.join(saida, "AS.9l-contraflecha.gif"), save_all=True, append_images=telas[1:], duration=[t for _a, t in quadros], loop=0)
    for d in md.documentos(ed, projeto.criterios)[0]:
        textos = " ".join(o.anotacao.texto for o in d.objetos if o.anotacao is not None and o.anotacao.texto)
        if "CONTRAFLECHA" in textos or " CF " in textos:
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, f"AS.9l-{d.nome.replace(' ', '-').replace('/', '-')}.pdf"))
            print(d.nome)
    ed.conjuntos_metalicos[0].parametros["vigas_escoradas"] = True
    relatorio("relatorio-escorada").close()
    v = j.abrir_macro_metalica(cj.AREA)
    v.resize(1750, 1000)
    v.abrir_vista(next(x for x in v.vistas if x.nome == "Cobertura"))
    v.abrir_macro(ed.conjuntos_metalicos[0].id)
    barra = v.painel.rolagem.verticalScrollBar()
    for _ in range(20):
        app.processEvents()
    barra.setValue(barra.maximum())
    foto(v, "macro")
    sys.stdout.flush()
    os._exit(0)
