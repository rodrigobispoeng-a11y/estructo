"""AS.6j: capturas em 3D da abertura na junta das peças e do piso que se refaz por causa de outra peça. Para o «antes», rodar num worktree do commit anterior.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6j.py <pasta de saída>"""
import copy
import os
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import Material, Projeto
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import ligacoes_modelo as lm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tests.test_abertura_poligonal_as6e import _com
    from tests.test_encontros_antigos_do_piso_as6h import _vigas_em_trechos
    from tests.test_macros_metalicas_met20d import _por
    from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _mezanino
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def ret(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def a_mostra(e, *fora):
        """Os ids do que aparece: tudo menos os pilares e as peças das macros cuja chave casa com `fora`."""
        saem = {i for c in e.conjuntos_metalicos for k, i in (*c.criadas.items(), *c.barras.items()) if any(re.search(x, k) for x in fora)}
        saem |= {p.id for p in e.pilares}
        listas = (e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, *(p.vigas for p in e.pavimentos))
        return {x.id for lista in listas for x in lista} - saem

    def junta():
        p, e = _mezanino()
        for k, y in enumerate((0.0, 4.0)):
            e.barras_metalicas.append(bm.BarraMetalica(f"BB{k}", inicio=(0.0, y, COTA - 0.10), fim=(6.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra"))
        c = _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE, rodape=100.0), ret(1.8, 0.4, 2.6, 0.998))
        alvo = bm.BarraMetalica("ALVO", inicio=(1.7, 0.95, COTA), fim=(2.7, 0.95, COTA), perfil=PERFIL, funcao="Barra")
        e.barras_metalicas.append(alvo)                              # só para a câmera chegar perto: não aparece
        return p, e, [alvo.id], (0.25, -0.8, 0.75), a_mostra(e) - {alvo.id}

    def requadro():
        e = _vigas_em_trechos(PERFIL, PERFIL)
        p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
        c = _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE), ret(1.8, 1.1, 2.5, 2.0))
        ids = list(c.barras.values())
        for b in e.barras_metalicas:
            if b.id in ids:
                b.perfil, b.inicio, b.fim = PERFIL, (*b.inicio[:2], COTA - 0.10), (*b.fim[:2], COTA - 0.10)
        entradas = []
        for b in e.barras_metalicas:
            if b.nome.startswith(("BB", "M")):
                n = copy.deepcopy(b)
                n.inicio, n.fim = ((*q[:2], q[2] + 0.12) for q in (b.inicio, b.fim))
                entradas.append(cm.Entrada(b.id, "BarraMetalica", "", antes=copy.deepcopy(b), depois=n))
        cm.aplicar(e, lm.ajustar_ligacoes(e, cm.Diferenca("Mover", e.id, (), tuple(entradas), ())))
        return p, e, ids, (0.5, -1.0, -0.25), a_mostra(e) - {i.id for i in e.barras_metalicas if i.nome.startswith("BB0")}

    def ponta():
        e = _vigas_em_trechos("W 200 × 46,1", PERFIL)
        p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
        _por(e, cj.GUARDA_CORPO, base=[b.id for b in e.barras_metalicas if b.nome.startswith("BB0")], diametro='1/2"', vao_poste=0.8)
        alvo = bm.BarraMetalica("ALVO", inicio=(1.3, 0.0, COTA), fim=(1.7, 0.0, COTA), perfil=PERFIL, funcao="Barra")
        e.barras_metalicas.append(alvo)
        return p, e, [alvo.id], (0.35, -0.8, 0.6), a_mostra(e) - {alvo.id}

    def furo():
        p, e = _mezanino()
        c = _com(e, _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, fixacao=cj.PARAFUSADO), ret(3.4, 1.2, 4.1, 1.8))
        por_id = {x.id: x for x in e.chapas_metalicas}
        q = next(por_id[i] for k, i in c.criadas.items() if k.startswith("PL") and i in por_id and abs(por_id[i].origem[1] - 2.0) < 0.02 and por_id[i].origem[0] < 1.0)
        q.furos = [(2.0 - q.origem[0], 2.3 - q.origem[1], 114.0), (2.3 - q.origem[0], 2.3 - q.origem[1], 60.0)]
        b = bm.BarraMetalica("VS", inicio=(1.5, 2.5, COTA - 0.10), fim=(3.0, 2.5, COTA - 0.10), perfil=PERFIL, funcao="Barra")
        e.barras_metalicas.append(b)
        vigas = {x.pontos[0][0]: x.id for x in e.pavimentos[1].vigas}
        cm.aplicar(e, lm.ajustar_ligacoes(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[x]], parametros={"diametro": '1/2"'}) for x in (1.5, 3.0)])))
        return p, e, [b.id], (0.3, -0.75, 0.9), a_mostra(e)
    casos = {"junta": junta, "requadro": requadro, "ponta": ponta, "furo": furo}
    for nome, caso in [(k, x) for k, x in casos.items() if k in (sys.argv[2:] or casos)]:
        projeto, ed, ids, de, mostra = caso()
        j = JanelaPrincipal()
        j.resize(1760, 1050)
        j.show()
        j.definir_projeto(projeto)
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        j.definir_arranjo("Planta e 3D")
        QTest.qWait(1500)                      # o 3D monta depois da planta
        (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
        divisor = v3.parentWidget()
        while not isinstance(divisor, QSplitter):
            divisor = divisor.parentWidget()
        v3.definir_modo("edificio")
        divisor.setSizes([60, 1300])
        QTest.qWait(1500)
        v3._concluir_recorte()  # noqa: SLF001
        v3.definir_fundo_escuro(False)
        v3.cena.isolar(mostra)
        v3.orientar(de)
        v3.enquadrar(ids)
        QTest.qWait(500)
        for _ in range(60):
            app.processEvents()
        v3.screen().grabWindow(v3.winId()).save(os.path.join(saida, f"AS.6j-{nome}.png"))
        j.hide()
