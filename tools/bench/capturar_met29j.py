"""Capturas da MET.29j (perfis duplos no nó de treliça): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29j.py <pasta> [2u, tc, cumeeira, cumeeira_tc, apoio ou apoio_tc].

Com «2u», a tesoura é de dois U laminados pelas costas (MET.29k); com «tc», o banzo segue de duas cantoneiras e as diagonais e montantes são tubos (MET.29t);
com «cumeeira» e «cumeeira_tc», o nó calculado é o da cumeeira, onde o banzo acaba (MET.29w), também com a alma em tubos;
com «apoio» e «apoio_tc», o do apoio, onde o montante em perfil I sobe até cobrir a chapa (MET.29x).

A tesoura dos testes, sem dados de obra, engastada nas pontas e com 6 kN em cada nó de cima (4,5 no «apoio»). Calcula o nó do meio do banzo inferior; os outros entram no 3D com o
detalhe sugerido.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


DOIS_U = {"banzo_superior": '2U 6" × 12,20 (8 mm)', "banzo_inferior": '2U 6" × 12,20 (8 mm)', "montante": '2U 3" × 6,10 (8 mm)', "diagonal": '2U 3" × 6,10 (8 mm)'}


TUBOS = {"montante": "TC 48,30 × 3,00", "diagonal": "TC 48,30 × 3,00"}
ITEM = {"": ("met29j", {}), "2u": ("met29k", DOIS_U), "tc": ("met29t", TUBOS), "cumeeira": ("met29w", {}), "cumeeira_tc": ("met29w-tc", TUBOS),
        "apoio": ("met29x", {}), "apoio_tc": ("met29x-tc", TUBOS)}


def main(pasta: str, qual: str = "") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_no_de_trelica_duas_pecas_met29j import em_banzo, tesoura
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo.modelo import nos_metalicos as nm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"{ITEM[qual][0]}-{nome}.png"))

    j, g = JanelaPrincipal(), tesoura(**ITEM[qual][1])
    e = g.e
    de_cima = {tuple(round(c, 3) for c in x.ponto) for x in em_banzo(g) if x.ponto[2] > 6.01}
    e.nos_metalicos += [nm.NoMetalico(ponto=p, cargas=[nm.CargaNoNo(fz=4.5 if qual == "apoio" else 6.0)]) for p in de_cima]
    e.nos_metalicos += [nm.NoMetalico(ponto=(x, 0.0, z), vinculo=nm.ENGASTADO) for x in (20.0, 32.0) for z in ((6.0,) if qual.startswith("apoio") else (6.0, 6.5))]
    j.definir_projeto(g.projeto)
    na_cumeeira = qual.startswith("cumeeira")
    meio = next(x for x in em_banzo(g) if x.banzo_acaba) if na_cumeeira else max(em_banzo(g), key=lambda x: len(x.barras))
    onde = (26.0, 0.0, 7.0 if na_cumeeira else 6.12)
    if qual.startswith("apoio"):
        meio, onde = next(x for x in lp.lugares(e) if x.fim_do_pilar and x.ponto[0] < 21.0), (20.15, 0.0, 6.45)
    aberta = j.ligacoes.criar([meio])
    calc = aberta.calc
    calc.resize(1700, 960)
    calc.elemento.setValue(30.0)
    calc.modos.setCurrentIndex(0)
    calc.escolher_item("barras")
    foto(calc, "1-calculadora")
    calc.calcular()
    foto(calc, "2-tensoes")
    aberta.importar()
    foto(calc, "3-no-3d")
    print(*[(x.nome, len(x.lugares), x.resultado) for x in e.ligacoes_projeto], j.statusBar().currentMessage(), sep="\n")
    for x in em_banzo(g):
        if x.pecas != meio.pecas:
            y = copy.deepcopy(j.ligacoes.criar([x]).x)
            y.resultado = {"ok": True, "aproveitamento": 0.8, "governa": "Chapa", "assinatura": lgp.assinatura(y.entrada)}
            j.ligacoes.guardar(y)
    j.ligacoes.importar()
    vista = j.abrir_nos_e_barras()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    q = vista.quadro_3d
    for nome, onde, giro, escala in (("4-3d-no", onde, 235.0, 1300.0), ("5-3d-tesoura", (26.0, 0.0, 6.5), 250.0, 125.0)):
        q.olhar(giro, 18.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = onde, escala
        foto(vista, nome)
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(*sys.argv[1:3])
