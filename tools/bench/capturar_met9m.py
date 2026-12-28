"""MET.9m e MET.9n: capturas do suporte da terça como peça do modelo: 3D de perto, painel da macro e pranchas de fabricação. Com `nervura` no fim, as terças
levam mais carga e os suportes ganham a nervura do cálculo; com `chanfro`, ela ainda leva os chanfros da MET.9p; com `central`, a nervura do meio em todos os suportes (MET.9v); com `tubo`,
as terças são de tubo, entre duas chapas (MET.9x); com `perfil_i`, são W 150 × 13,0 apoiadas pela mesa de baixo (MET.9y).

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=1.5 xvfb-run -a -s "-screen 0 2700x1700x24" python tools/bench/capturar_met9m.py <pasta de saída> 3d|painel|pronta|folhas [nervura|chanfro|central|tubo|perfil_i]"""
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CHANFRO = {"chanfro_x": 30.0, "chanfro_y": 60.0, "canto": 15.0} if sys.argv[-1] == "chanfro" else {}
CENTRAL, TUBO, EM_I = (sys.argv[-1] == q for q in ("central", "tubo", "perfil_i"))
NERVURA = sys.argv[-1] == "nervura" or bool(CHANFRO)
NOME = "met-9y" if EM_I else "met-9x" if TUBO else "met-9v" if CENTRAL else "met-9p" if CHANFRO else "met-9n" if NERVURA else "met-9m"


def montar(continua: bool, importar: bool = True):
    """As vigas inclinadas com uma linha de terças dos testes, com os suportes calculados já importados."""
    from estructo.aplicacoes import importar_suportes as sp
    from estructo.modelo import comandos as cm
    from tests.test_suporte_da_terca_met9m import _nas_vigas, _resultado
    if EM_I:                                                    # com carga menor no primeiro, para sair um apoio sem enrijecedor e outro com
        from tests.test_terca_em_perfil_i_met9y import W31, _modelo
        p, e = _modelo(viga=W31, carga=2.5 if continua else 1.0)
    else:
        p, e = _nas_vigas(continua=continua)
    for b in e.barras_metalicas:
        if TUBO and b.funcao == "Terça":
            b.perfil = "TQ 100 × 3,00"
        if NERVURA and b.funcao == "Terça":
            b.carga_variavel *= 2.0 if continua else 4.0
    if CENTRAL:
        from estructo.criterios.catalogo.metalicas import NERVURA_CENTRAL_SEMPRE
        from tests.test_terca_continua_edificio_met9g import _criterio
        _criterio(p, "metalicas_suporte_nervura", NERVURA_CENTRAL_SEMPRE)
    if importar:
        r = sp.importar(e, _resultado(p, e))
        print(r.lugares, r.fora)
        cm.Historico(p).executar(r.diferenca)
        if CHANFRO:
            from dataclasses import replace

            from estructo.modelo import ligacoes_modelo as lgm
            cm.Historico(p).executar(lgm.lancar(e, [replace(x, parametros={**x.parametros, **CHANFRO}) for x in e.ligacoes_metalicas]))
    return p, e


def folhas(saida: Path) -> None:
    import tempfile

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from tools.bench.capturar_pre11d import png
    p, e = montar(not TUBO or EM_I)
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        print(k, f.titulo, f.formato)
        png(tmp, saida / f"{NOME}-folha-{k:02d}.png", 110)


def main(saida: Path, qual: str) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    if qual == "folhas":
        folhas(saida)
        return
    from PySide6.QtWidgets import QApplication

    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication([])
    aplicar_tema(app)
    if qual in ("painel", "pronta"):
        from estructo.modelo import ligacoes_modelo as lgm
        from estructo_ui.janela_principal import JanelaPrincipal
        j = JanelaPrincipal()
        j.definir_projeto(montar(CENTRAL, importar=False)[0])
        v = j.abrir_vista_de_trabalho()
        v.resize(1700, 1000)
        v.acao_rotulos.setChecked(False)
        v.abrir_3d()
        tipo = lgm.SOBRE if EM_I else lgm.SUPORTE
        if CENTRAL:
            v.painel_ligacao.guardados[lgm.SUPORTE] = {**lgm.padroes(lgm.SUPORTE), "nervura": lgm.NERVURA_CENTRAL}
        if NERVURA:
            v.painel_ligacao.guardados[lgm.SUPORTE] = {**lgm.padroes(lgm.SUPORTE), "nervura": lgm.COM_NERVURA, **CHANFRO}
        v.usar(tipo)
        v._pecas_da_ligacao({b.id for b in j.projeto.edificios[0].barras_metalicas if b.funcao == "Terça"}, True)
        if qual == "pronta":
            v.aplicar_ligacao()
            e = j.projeto.edificios[0]
            v._peca_clicada_3d((e.chapas_metalicas[1:] or e.parafusos_metalicos)[0].id, False)
        q = v.quadro_3d
        q.olhar(235.0, 18.0)
        q.grab()
        q._ajustar = False
        q.camera.alvo, q.camera.escala = (3.0, 6.0, 4.75), 900.0
        for _ in range(60):
            app.processEvents()
            time.sleep(0.02)
        v.grab().save(str(saida / f"{NOME}-{qual}.png"))
        return
    from estructo_ui.vista3d.widget import Vista3D
    for nome, continua in ((("sem-enrijecedor", False), ("com-enrijecedor", True)) if EM_I else (("biapoiadas", False), ("transpasse", True)))[:1 if TUBO else 2]:
        _p, e = montar(continua)
        vista = Vista3D(fundo_escuro=False)
        vista.resize(1700, 1050)
        vista.show()
        vista.renderer.malhas_em_segundo_plano = False
        vista.carregar(e)
        for _ in range(40):                                  # o enquadramento da abertura vem antes da câmera daqui
            app.processEvents()
            time.sleep(0.02)
        for lado, direcao, longe in (("costas", (0.75, 0.55, -0.30), 1.5), ("frente", (-0.75, 0.5, -0.25), 1.5), ("geral", (0.6, 0.7, -0.35), 16.0)):
            if lado == "geral" and not continua:
                continue
            alvo = (3.0, 6.0, 4.75)
            cam = vista.renderer.ren.GetActiveCamera()
            cam.SetFocalPoint(*alvo)
            cam.SetPosition(*(a - d * longe for a, d in zip(alvo, direcao)))
            cam.SetViewUp(0, 0, 1)
            vista.renderer.ren.ResetCameraClippingRange()
            fim = time.perf_counter() + 1.5
            while time.perf_counter() < fim:
                vista.renderer.ren.GetRenderWindow().Render()
                app.processEvents()
                time.sleep(0.05)
            app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"{NOME}-{nome}-{lado}.png"))
        vista.hide()


if __name__ == "__main__":
    sys.path.insert(0, str(RAIZ))
    main(Path(sys.argv[1]), sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
