"""T.12e (27/11/2026): soma das reações por caso do pórtico do TQS (FOR*.Lst) × Estructo.

Oráculos à mão:
- leitura: os números das linhas abaixo; o bloco repetido na troca de página não duplica o caso; CB fica de fora;
- Estructo (caso da fatia de pilares, `test_fatia_pilar`): viga sem peso próprio com 30 kN/m permanentes em 5 m e dois
  pilares 50 × 20 de 3,00 m: ΣFZ(Permanente) = 30·5 = 150 kN; ΣFZ(PP) = 2·25·0,50·0,20·3,00 = 15 kN;
- tolerância (TOLERANCIAS v1, item 4): |E − T| ≤ 0,005·9,80665 + 0,001·|T|.
"""
from __future__ import annotations

import pytest

from estructo.tqs import comparar_cargas as cc
from estructo.tqs.comparar_vigas import FORA, INFO, OK, SEM_PAR

# D-2238: oráculos com a carga da viga inteira no trecho deformável (padrão anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

G = 9.80665

FOR = """\
                                 Modulo Portico Espacial -  Regiao de Interesse:  0
--------------------------REACOES DOS APOIOS (Tf m) NC. 1   Todas permanentes e acidentais dos pavim-----------------
  no        FX        FY        FZ        MX        MY        MZ
   1      0.00     -0.04     36.78     -0.05      0.00      0.00

 SOMA REACOES      FX=        0.04 FY=       -0.03 FZ=      17.30
 SOMA F. EXTERNAS  FX=       -0.04 FY=        0.02 FZ=     -17.30
--------------------------REACOES DOS APOIOS (Tf m) NC. 2   Peso Próprio---------------------------------------------
 SOMA REACOES      FX=        0.01 FY=        0.01 FZ=       1.53
--------------------------REACOES DOS APOIOS (Tf m) NC. 3   Cargas permanentes----------------------------------------
 SOMA REACOES      FX=       -0.02 FY=        0.00 FZ=      15.30
--------------------------REACOES DOS APOIOS (Tf m) NC. 4   Cargas acidentais-----------------------------------------
   1      0.00     -0.04     36.78     -0.05      0.00      0.00
--------------------------REACOES DOS APOIOS (Tf m) NC. 4   Cargas acidentais-----------------------------------------
 SOMA REACOES      FX=       -0.01 FY=        0.00 FZ=       0.47
--------------------------REACOES DOS APOIOS (Tf m) NC. 5   Vento (1) 90°--------------------------------------------
 SOMA REACOES      FX=        0.00 FY=      -12.12 FZ=        0.00
--------------------------REACOES DOS APOIOS (Tf m) CB. 1   ELU1/PERMACID/PP+PERM+ACID ------------------------------
 SOMA REACOES      FX=       -0.02 FY=        0.01 FZ=      553.26
"""


def test_le_somas():
    s = cc.ler_somas(FOR)
    assert [(x.numero, x.titulo, x.fx, x.fy, x.fz) for x in s] == [
        (1, "Todas permanentes e acidentais dos pavim", 0.04, -0.03, 17.30), (2, "Peso Próprio", 0.01, 0.01, 1.53),
        (3, "Cargas permanentes", -0.02, 0.0, 15.30), (4, "Cargas acidentais", -0.01, 0.0, 0.47),
        (5, "Vento (1) 90°", 0.0, -12.12, 0.0)]
    assert [cc.casos_do_estructo(x.titulo) for x in s] == [
        ("PP", "Permanente", "Variável"), ("PP",), ("Permanente",), ("Variável",), None]


def test_comparacao_por_caso():
    est = {"PP": (0.0, 0.0, 15.0), "Permanente": (0.0, 0.0, 150.0), "Variável": (0.0, 0.0, 4.5),
           "Desaprumo X": (1.0, 0.0, 0.0)}
    comps = {c.nome: c for c in cc.comparar(cc.ler_somas(FOR), est)}
    soma = {x.grandeza: x for x in comps["NC 1 · Todas permanentes e acidentais dos pavim"].linhas}["ΣFZ das reações"]
    assert soma.estructo == pytest.approx(169.5) and soma.tqs == pytest.approx(17.30 * G)
    # 17,30 tf = 169,655 kN; limite = 0,049 + 0,170 = 0,219 kN; |169,5 − 169,655| = 0,155 → dentro
    assert soma.situacao == OK
    pp = {x.grandeza: x for x in comps["NC 2 · Peso Próprio"].linhas}["ΣFZ das reações"]
    assert pp.situacao == OK                         # 1,53 tf = 15,004 kN
    perm = {x.grandeza: x for x in comps["NC 3 · Cargas permanentes"].linhas}["ΣFZ das reações"]
    assert perm.situacao == OK                       # 15,30 tf = 150,042 kN; limite 0,049 + 0,150 = 0,199; Δ = 0,042
    fora = cc.comparar(cc.ler_somas(FOR), {**est, "Permanente": (0.0, 0.0, 150.5)})[2]
    assert {x.grandeza: x for x in fora.linhas}["ΣFZ das reações"].situacao == FORA     # Δ = 0,458 > 0,199
    vento = {x.grandeza: x for x in comps["NC 5 · Vento (1) 90°"].linhas}
    assert vento["ΣFY das reações"].situacao == INFO and vento["ΣFY das reações"].estructo is None
    assert comps["Estructo · Desaprumo X"].linhas[0].situacao == SEM_PAR
    sem = cc.comparar(cc.ler_somas(FOR), {"PP": (0, 0, 15.0)})
    assert {x.grandeza: x for x in sem[0].linhas}["ΣFZ das reações"].situacao == SEM_PAR


@pytest.fixture(scope="module")
def fatia():
    from test_fatia_pilar import caso

    from estructo.pilares import processamento as pp
    proj, ed = caso()
    return pp.processar(proj, ed)


def test_somas_do_estructo(fatia):
    s = cc.somas_do_estructo(fatia.portico)
    assert s["Permanente"][2] == pytest.approx(30.0 * 5.0, rel=1e-9)
    assert s["PP"][2] == pytest.approx(2 * 25.0 * 0.50 * 0.20 * 3.00, rel=1e-9)
    assert abs(s["Permanente"][0]) < 1e-9 and abs(s["Permanente"][1]) < 1e-9


def test_ler_pasta(tmp_path):
    (tmp_path / "ESPACIAL").mkdir()
    assert not cc.tem_resultados(tmp_path)
    with pytest.raises(ValueError):
        cc.ler_pasta(tmp_path)
    (tmp_path / "ESPACIAL" / "FOR0001.Lst").write_bytes(FOR.encode("cp1252"))
    assert cc.tem_resultados(tmp_path)
    somas, avisos = cc.ler_pasta(tmp_path)
    assert len(somas) == 5 and avisos == []


def test_janela_equilibrio(qtbot, tmp_path):
    from estructo_ui.janelas.comparar_tqs import JanelaCompararTQS
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "FOR0001.Lst").write_bytes(FOR.encode("cp1252"))
    est = {"PP": (0.0, 0.0, 15.0), "Permanente": (0.0, 0.0, 150.0), "Variável": (0.0, 0.0, 4.5)}
    janela = JanelaCompararTQS(lambda *a: ([], []), [("p1", "Tipo")], str(tmp_path), "p1",
                               comparar_equilibrio=lambda p: (cc.comparar(cc.ler_pasta(p)[0], est), []))
    qtbot.addWidget(janela)
    janela.elemento.setCurrentText("Equilíbrio")
    assert janela.equilibrio and janela.botao.isEnabled()
    assert janela.executar() and janela.lista.count() == 5
    assert "1 dentro · 0 fora" in janela.lista.item(0).text()          # ΣFZ dentro; ΣFX e ΣFY informativos


def test_comando_equilibrio_pede_processamento(qtbot, tmp_path):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[Edificio("x", pavimentos=[
        Pavimento("Tipo", 3.0, 3.0, "Tipo")])]))
    abertas = []
    janela.comandos_modelador.janela_comparar_tqs = lambda *a: abertas.append(a)
    assert janela.comandos_modelador.comparar_tqs()
    with pytest.raises(ValueError, match="pórtico ainda não foi processado"):
        abertas[0][6](str(tmp_path))


def test_acidentais_reduzidas_vao_ao_caso_reduzido():
    # D-2450 (EST-OP-CARGAS-16B, 21/12/2026): o NC 10 do pórtico do TQS com redutor de sobrecarga por piso
    from estructo.tqs.comparar_cargas import casos_do_estructo
    assert casos_do_estructo("Cargas acidentais - Reduzidas") == ("Variável reduzida",)
    assert casos_do_estructo("Cargas acidentais - Reduzidas - VTN") == ("Variável reduzida",)
    assert casos_do_estructo("Cargas acidentais") == ("Variável",)
