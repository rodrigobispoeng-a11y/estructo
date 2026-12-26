"""BP.2f e BP.2g: o I de mesas diferentes no joelho e com vigas nas duas mesas do pilar: calculadora, lista, 3D, detalhe e um GIF do uso.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_bp2f_bp2g.py <pasta de saída> [joelho|mesas|3d]

Sem a parte, faz as três; separadas, podem rodar ao mesmo tempo.
As análises por elementos finitos são de verdade, com malha de 60 mm para a captura não demorar."""
import copy
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
MALHA = 60.0


def main(saida: Path, partes=("joelho", "mesas", "3d")) -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_pre11d import png                         # depois do app: ele escolhe a plataforma sem tela
    from test_i_mono_e_t_bp2c import DEFINICOES, MONO
    from test_joelho_dois_lados_3d_as4k import S, V, dois_vaos
    from test_joelho_e_cumeeira_as4h import VIGA, Y
    from test_ligacoes_do_projeto_met29d import com_opostas

    from estructo.aco import biblioteca as bb
    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.desenho import saida_folha
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    b = bb.Biblioteca()
    for d in DEFINICOES.values():
        bb.guardar_perfil(b, d)
    bb.usar(b)
    quadros: list = []

    def foto(janela, nome: str = "", gif: int = 0) -> None:
        """`gif`: ms na animação."""
        janela.raise_()
        QTest.qWait(1800 if gif else 700)                      # a prévia espera 0,3 s e refaz a malha
        if hasattr(janela, "vista") and hasattr(janela.vista, "girar"):          # sem gerenciador de janelas, a tela guarda o quadro anterior
            janela.vista.girar(0)
            QTest.qWait(400)
        arquivo = saida / f"{nome or 'quadro-' + partes[0]}.png"
        app.primaryScreen().grabWindow(janela.winId()).save(str(arquivo))
        if gif:
            with Image.open(arquivo) as im:
                quadros.append((im.convert("RGB").resize((1280, 1280 * im.height // im.width)), gif))
        if not nome:
            arquivo.unlink()

    def guardar_gif(nome: str) -> None:
        maior = max(q.height for q, _t in quadros)
        telas = []
        for q, _t in quadros:
            fundo = Image.new("RGB", (1280, maior), "white")
            fundo.paste(q, (0, 0))
            telas.append(fundo.quantize(256, Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE))
        telas[0].save(saida / f"{nome}.gif", save_all=True, append_images=telas[1:], duration=[t for _q, t in quadros], loop=0)
        quadros.clear()

    # --- a calculadora solta: o joelho, do pilar de mesas iguais ao de mesas diferentes nos dois lados
    if "joelho" in partes:
        c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
        c.resize(1700, 960)
        c.show()
        c.tipo.setCurrentIndex(c.tipo.findData(lt.JOELHO))
        c.escolher_item("pilar")
        foto(c, gif=1200)
        c.pilar.setCurrentText(MONO)
        foto(c, gif=1600)
        c.mesa_de_baixo.setChecked(True)
        foto(c, gif=1600)
        c.mesa_de_baixo.setChecked(False)
        c.dois_lados.setChecked(True)
        foto(c, "bp2f-1-joelho", gif=1600)
        c.elemento.setValue(MALHA)
        c.calcular()
        foto(c, "bp2f-2-joelho-calculado", gif=2500)
        guardar_gif("bp2f-uso")
        c.close()

    # --- o projeto: as vigas nas duas mesas
    if "mesas" in partes:
        g = com_opostas(True, "W 250 × 17,9")
        for p in g.e.pilares:
            for lance in p.lances:
                lance.perfil = MONO
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        bb.usar(b)                                          # abrir o projeto traz a biblioteca do escritório
        lista = j.ligacoes.abrir_lista()
        lista.resize(1500, 760)
        lista.sugerir_bt.click()
        QTest.qWait(300)
        print([(x.nome, x.no, len(x.lugares), x.origem, x.dois_detalhes, "outra" in x.entrada) for x in g.e.ligacoes_projeto])
        foto(lista, "bp2g-1-lista", gif=1800)
        x = next(x for x in g.e.ligacoes_projeto if x.dois_detalhes)
        y = copy.deepcopy(x)
        enxugar(y.entrada)
        y, a = lj.ajustar(y)
        print(y.nome, a.ok, a.motivo, y.resultado)
        j.ligacoes.guardar(y)
        j.ligacoes.abrir(x.id)
        calc = j.ligacoes.calculadoras[x.id].calc
        calc.resize(1700, 960)
        calc.escolher_item("pilar")
        foto(calc, "bp2g-2-mesa-de-cima", gif=1800)
        calc.trocar_lado(True)
        calc.escolher_item("pilar")
        foto(calc, "bp2g-3-mesa-de-baixo", gif=1800)
        calc.trocar_lado(False)
        calc.calcular()
        foto(calc, "bp2g-4-verificacao", gif=2200)
        pdf = Path(tempfile.mkdtemp()) / "a.pdf"
        saida_folha.exportar_pdf_documento(de.documento(calc.resultado, x.nome, de.perfis_dos(calc.dados())), pdf)
        png(pdf, saida / "bp2g-5-detalhe.png", 130)
        j.ligacoes.importar([x.id])
        calc.close()
        lista.close()
        no_3d(j, app, g, next(m for m in g.e.ligacoes_metalicas if m.criadas), foto, "bp2g-6-no-3d", qd, None)
        guardar_gif("bp2g-uso")

    # --- o joelho no 3D
    if "3d" in partes:
        k = dois_vaos(MONO, VIGA)
        w = JanelaPrincipal()
        w.definir_projeto(k.projeto)
        bb.usar(b)                                          # abrir o projeto traz a biblioteca do escritório
        lista = w.ligacoes.abrir_lista()
        lista.sugerir_bt.click()
        QTest.qWait(300)
        print([(x.nome, x.no, len(x.lugares), x.dois_detalhes, x.entrada.get("mesa_de_baixo")) for x in k.e.ligacoes_projeto])
        x = next(x for x in k.e.ligacoes_projeto if x.no == lgp.JOELHO and any(q.pecas[1] == k.C2.id for q in x.lugares))
        y = copy.deepcopy(x)
        enxugar(y.entrada)
        y, a = lj.ajustar(y)
        print(y.nome, a.ok, a.motivo)
        w.ligacoes.guardar(y)
        w.ligacoes.importar([x.id])
        lista.close()
        macro = next((m for m in k.e.ligacoes_metalicas if m.criadas), None)
        no_3d(w, app, k, macro, foto, "bp2f-3-no-3d", qd, (2 * V, Y, 6.0 - S / 4))


def enxugar(entrada: dict) -> None:
    """Malha grossa e só os dois primeiros casos, nos dois lados."""
    casos = list(entrada["casos"])[:2]
    for e in (entrada, entrada.get("outra")):
        if e:
            e["elemento"], e["casos"] = MALHA, {k: e["casos"][k] for k in casos}


def no_3d(j, app, g, macro, foto, nome, qd, alvo) -> None:
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    vista.usar(qd.SELECIONAR)
    if macro is not None:
        vista._peca_clicada_3d(next(iter(macro.criadas.values())), False)  # noqa: SLF001
    if alvo is None:
        chapa = next(c for c in g.e.chapas_metalicas if c.id in macro.criadas.values())
        alvo = tuple(chapa.origem) if hasattr(chapa, "origem") else tuple(chapa.ponto)
    q.olhar(250.0, 14.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = alvo, 480.0
    foto(vista, nome, gif=2500)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta, sys.argv[2:] or ("joelho", "mesas", "3d"))
