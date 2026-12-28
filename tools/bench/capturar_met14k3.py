"""MET.14k3: as macros da viga em assento e da viga sobre o apoio, na vista de trabalho em 3D, e o vídeo de como se criam.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met14k3.py <pasta de saída> [fotos | video]
O vídeo sai em quadros numerados, que o ffmpeg junta (a linha dele aparece no fim)."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
W, H, T = "W 310 × 38,7", "W 200 × 46,1 (H)", 0.12


def modelo():
    """Cada encontro numa linha própria, a 5 m da outra."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import perfis_metalicos as pf
    pilar = H if H in pf.catalogo() else next(n for n in pf.catalogo() if n.startswith("W 200 × 46,1"))
    p, e = _galpao()
    e.pilares.clear()
    for pav in e.pavimentos:
        pav.vigas.clear()
        pav.lajes.clear()
    b = {}
    for nome, i, f, perfil, funcao in (
            ("C1", (0, 0, 0), (0, 0, 5), pilar, "Pilar"), ("V1", (0, 0, 4), (6, 0, 4), W, "Viga"),
            ("C2", (0, 5, 0), (0, 5, 5), pilar, "Pilar"), ("V2", (0, 5, 4), (6, 5, 4), W, "Viga"),
            ("C3", (0, 10, 0), (0, 10, 5), pilar, "Pilar"), ("V3", (0, 10, 4), (6, 10, 4 + 6 * T), W, "Viga"),
            ("C4", (0, 15, 0), (0, 15, 4), pilar, "Pilar"), ("V4", (0, 15, 4), (5, 15, 4), W, "Viga"), ("V5", (0, 15, 4), (-5, 15, 4), W, "Viga"),
            ("C5", (0, 20, 0), (0, 20, 4), pilar, "Pilar"), ("V6", (-5, 20, 4 - 5 * T), (5, 20, 4 + 5 * T), W, "Viga"),
            ("V7", (0, 23, 3.68), (0, 27, 3.68), W, "Viga"), ("V8", (-5, 25, 4), (5, 25, 4), W, "Viga")):
        x = b[nome] = bm.BarraMetalica(nome, inicio=tuple(map(float, i)), fim=tuple(map(float, f)), perfil=perfil, funcao=funcao)
        if funcao == "Pilar":
            x.angulo = bm.giro_para(x.inicio, x.fim, (1.0, 0.0, 0.0))
    e.barras_metalicas[:] = b.values()
    return p, b


def main(pasta: Path, qual: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    p, b = modelo()
    j = JanelaPrincipal()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    b = {x.nome: x for x in e.barras_metalicas}
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q, quadros = vista.quadro_3d, []

    def olhar(ponto, escala, giro=215.0, altura=14.0) -> None:
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = tuple(map(float, ponto)), escala

    def foto(nome: str, espera: int = 700) -> None:
        QTest.qWait(espera)
        app.primaryScreen().grabWindow(vista.winId()).save(str(pasta / f"{nome}.png"))

    def quadro(vezes: int = 1) -> None:
        foto(f"quadro-{len(quadros):03d}", 250)
        quadros.append(vezes)

    def valores(**v) -> None:
        painel = vista.painel_ligacao
        painel._escrever({**painel.valores(), **v})  # noqa: SLF001
        vista._atualizar_ligacao()  # noqa: SLF001

    def criar(tipo, nomes, **v):
        vista.usar(tipo)
        valores(**v)
        vista._pecas_da_ligacao({b[n].id for n in nomes}, True)  # noqa: SLF001
        assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
        return e.ligacoes_metalicas[-1]

    if qual == "video":
        olhar((0.15, 0.0, 3.95), 620.0)
        vista.usar(qd.SELECIONAR)
        quadro(3)
        vista.usar(lgm.ASSENTO)
        quadro(3)
        for n in ("V1", "C1"):
            vista._peca_clicada_3d(b[n].id, True)  # noqa: SLF001
            quadro(3)
        for v in ({"como": lgm.NO_CONSOLE}, {"projecao": 180.0, "altura": 260.0}, {"nervuras": "2"}, {"mesa_baixo": True}):
            valores(**v)
            quadro(4)
        assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
        vista.usar(qd.SELECIONAR)
        quadro(5)
        lista = pasta / "quadros.txt"
        lista.write_text("".join(f"file 'quadro-{k:03d}.png'\nduration {0.4 * n}\n" for k, n in enumerate(quadros)) + f"file 'quadro-{len(quadros) - 1:03d}.png'\n", encoding="utf-8")
        print(f'ffmpeg -y -f concat -safe 0 -i {lista} -vf "fps=2.5,scale=1400:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=none" {pasta / "met14k3.gif"}')
        return
    for nome, tipo, pecas, ponto, escala, giro, v in (
            ("1-cantoneira", lgm.ASSENTO, ("V1", "C1"), (0.15, 0, 3.98), 900.0, 215.0, {}),
            ("2-console", lgm.ASSENTO, ("V2", "C2"), (0.15, 5, 3.9), 760.0, 215.0, {"como": lgm.NO_CONSOLE, "enrijecer": True, "enrijecer_viga": True}),
            ("3-console-inclinado", lgm.ASSENTO, ("V3", "C3"), (0.15, 10, 3.9), 760.0, 262.0, {"como": lgm.NO_CONSOLE, "enrijecer": False, "enrijecer_viga": False}),
            ("4-duas-vigas-na-tampa", lgm.SOBRE, ("V4", "C4", "V5"), (0, 15, 3.92), 800.0, 215.0, {"enrijecer_viga": True}),
            ("5-tampa-inclinada", lgm.SOBRE, ("V6", "C5"), (0, 20, 3.92), 800.0, 262.0, {"enrijecer_viga": False}),
            ("6-viga-sobre-viga", lgm.SOBRE, ("V8", "V7"), (0, 25, 3.85), 700.0, 215.0, {})):
        x = criar(tipo, pecas, **v)
        olhar(ponto, escala, giro)
        vista.usar(qd.SELECIONAR)
        chave = next((k for k in ("CL", "CH", "EV1") if k in x.criadas), next(iter(x.criadas)))
        vista._peca_clicada_3d(x.criadas[chave], False)  # noqa: SLF001
        foto(f"met14k3-{nome}")


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    main(saida, (sys.argv[2:] or ["fotos"])[0])
    sys.stdout.flush()
    import os
    os._exit(0)
