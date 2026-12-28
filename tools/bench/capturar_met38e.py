"""MET.38e: as chapas novas calculadas na calculadora «Ligação metálica» (análises de verdade) e a mesma ligação no 3D, sem o aviso.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met38e.py <pasta de saída> [cena ...]"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

OLHAR = {"3": (1.0, -1.4, -0.7), "5": (-1.2, -1.0, 0.6), "6": (1.2, -1.0, 0.7)}                     # a cruz por baixo; o enrijecedor por trás


def cenas() -> dict:
    """nome → (parâmetros, item da árvore aberto)."""
    from estructo.aco import base_pilar as bp
    from estructo.aco import ligacao_mef as lm
    from estructo.aco import ligacao_reforcos as rf
    from estructo.aco import ligacao_tipos as lt
    from estructo.aco import secoes as se
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    from estructo_ui.janelas import calculadora_ligacao_reforcos as cr
    aco = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)

    def base(nervuras, casos, **campos):
        pilar = lt.Barra("Pilar", se.secao("W 310 × 97,0"), aco)
        p = lt.sugerir(lt.BASE, pilar, pilar, reforcos=rf.Reforcos(nervuras) if nervuras else None)
        p.casos = {"ELU 1": casos}
        for k, v in campos.items():
            setattr(p, k, v)
        return p

    def simples(apoio, **escolhas):
        viga, pilar = lt.Barra("Viga", se.secao("W 310 × 38,7"), aco), lt.Barra("Pilar", se.secao("W 410 × 60,0" if apoio == lt.VIGA else "HP 250 × 62,0"), aco)
        p = lt.sugerir(lt.CHAPA_SIMPLES, viga, pilar, apoio=apoio, desnivel=0.0, dentro=False, reforcos=rf.Reforcos(**escolhas))
        p.casos = {"ELU 1": (0.0, 0.0, -80.0 if apoio == lt.VIGA else -60.0, 0.0, 0.0, 0.0)}
        return p
    flexao = (-300.0, 0.0, -30.0, 0.0, 110.0, 0.0)
    return {"1-base-nervuras": (base(rf.NAS_DUAS, flexao), cr.NERVURAS), "2-base-travessas": (base(rf.TRAVESSAS, flexao), cr.NERVURAS),
            "3-base-cruz": (base("", (-300.0, 30.0, -40.0, 0.0, 0.0, 0.0), cortante=bp.CHAVE, chave_cruz=True), cj.CORTANTE),
            "4-viga-mesa-a-mesa": (simples(lt.VIGA, mesa_a_mesa=True), cr.NO_APOIO), "5-viga-atras": (simples(lt.VIGA, atras=9.5), cr.NO_APOIO),
            "6-pilar-travas": (simples(lt.ALMA, travas=9.5), cr.NO_APOIO)}


def main(saida: Path, quais) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    for nome, (p, item) in cenas().items():
        if quais and nome[0] not in quais:
            continue
        c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
        c.resize(1700, 960)
        c.show()
        c.abrir_dados(p, 5.0, 5.0)
        if nome[0] in "134":                                  # os campos, antes da análise
            c.atualizar_previa()
            c.escolher_item(item)
            QTest.qWait(700)
            app.primaryScreen().grabWindow(c.winId()).save(str(saida / f"met38e-{nome}-campos.png"))
        ok = c.calcular()
        c.ver(cj.VON_MISES)
        c.ver_cargas.setChecked(False)
        c.vista.enquadrar()
        if d := OLHAR.get(nome[0]):
            c.vista.olhar_de(d)
        QTest.qWait(700)
        app.primaryScreen().grabWindow(c.winId()).save(str(saida / f"met38e-{nome}.png"))
        r = c.resultado
        pior = sorted(r.verificacoes, key=lambda v: -v.conferencia.aproveitamento)[:3] if ok else []
        print(nome, ok, c.erro.text(), [f"{v.elemento}, {v.conferencia.titulo}: {v.conferencia.aproveitamento:.2f}" for v in pior], flush=True)
        c.close()


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta, sys.argv[2:])
