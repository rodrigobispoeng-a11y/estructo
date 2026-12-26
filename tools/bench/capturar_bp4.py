"""BP.4a: parafusos, eletrodos e chumbadores do escritório na Central, as janelas de cada um e a calculadora com eles. Nomes e valores fictícios.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3400x2300x24" python tools/bench/capturar_bp4.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from PySide6.QtWidgets import QApplication

    from estructo.aco import ancoragem as an
    from estructo.aco import biblioteca as bb
    from estructo.aco import ligacao_tipos as lt
    from estructo.aco import meios_proprios as mp
    from estructo_ui.janelas import central_materiais as cm
    from estructo_ui.janelas import central_perfis as cp
    from estructo_ui.janelas.calculadora_ligacao_metalica import CHUMBADORES, CalculadoraLigacaoMetalica
    from estructo_ui.janelas.central_meios import JanelaMeio
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_meios_de_ligacao_bp4 import ELETRODO, PARABOLT, PARAFUSO, RESINA, TODOS
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome, n=60, da_tela=False):
        w.show()
        for _ in range(n):
            app.processEvents()
        (w.screen().grabWindow(w.winId()) if da_tela else w.grab()).save(str(saida / f"bp4a-{nome}.png"))
        print(nome)
    b = bb.Biblioteca()
    for m in TODOS:
        bb.guardar_meio(b, m)
    arquivo = Path(tempfile.mkdtemp()) / bb.NOME_ARQUIVO
    bb.gravar(b, arquivo)
    bb.usar(b)
    central = cp.CentralDePerfis(arquivo)
    central.resize(1200, 720)
    abas = central.materiais
    central.abas.setCurrentWidget(abas)
    for k, (grupo, nome) in enumerate(((cm.PARAFUSOS, PARAFUSO.nome), (cm.ELETRODOS, ELETRODO.nome), (cm.CHUMBADORES, PARABOLT.nome)), 1):
        abas.grupos.setCurrentRow(list(cm.NOTAS).index(grupo))
        abas.recarregar(nome)
        foto(central, f"{k}-central-{('parafusos', 'eletrodos', 'chumbadores')[k - 1]}")
    foto(JanelaMeio(PARAFUSO, "Editar parafuso", lambda m: ""), "4-parafuso")
    foto(JanelaMeio(RESINA, "Editar chumbador", lambda m: "", tipos=tuple(mp.CHUMBADORES)), "5-chumbador-quimico")
    foto(JanelaMeio(PARABOLT, "Editar chumbador", lambda m: ""), "6-parabolt")
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.resize(1600, 950)
    c.show()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
    c.eletrodo.setCurrentIndex(c.eletrodo.findData(ELETRODO.nome))
    c.tipo_chumbador.setCurrentIndex(c.tipo_chumbador.findData(an.PARABOLT))
    c.aco_chumbador.setCurrentIndex(c.aco_chumbador.findText(PARABOLT.nome))
    c.arvore.setCurrentItem(c._itens[CHUMBADORES])                                # noqa: SLF001
    c.atualizar_previa()
    central.hide()
    foto(c, "7-calculadora", da_tela=True)
    sys.stdout.flush()
    os._exit(0)
