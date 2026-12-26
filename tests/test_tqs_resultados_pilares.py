"""T.12c (27/11/2026): leitores de SELEC.LST, LISPIL.LST e CARPIL.LST do TQS e comparação por lance com o Estructo.

Listagens sintéticas no formato das do TQS V22.13.2 (Mod-Padrão), sem o cabeçalho do licenciado.

Oráculos à mão:
- leitura: os números das linhas abaixo, copiados à mão;
- CARPIL: o topo é o início da barra (N menor) e o pé o fim (N maior, com o peso próprio): 2,48 → 3,23 tf no lance de
  20 × 50 com 3,00 m = 0,20·0,50·3,00·2,5 = 0,75 tf; no piso com duas barras com peso o topo é o menor início e o pé o
  maior fim; a barra sem peso (N igual nas pontas) fica de fora do lance e vira o «N no apoio»;
- pórtico do Estructo, só verticais (caso da fatia de pilares, `test_fatia_pilar`): viga de 5 m com 30 kN/m apoiada
  em dois pilares iguais, 50 × 20, 3,00 m: N topo = qL/2 = 75 kN; N pé = 75 + 25·0,50·0,20·3,00 = 82,5 kN;
- tolerância (TOLERANCIAS v1, item 8): |E − T| ≤ 0,005·9,80665 + 0,01·max_grupo + 0,02·|T|.
"""
from __future__ import annotations

import pytest

from estructo.tqs import comparar_pilares as cp
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import FORA, INFO, OK

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

G = 9.80665

SELEC = """\
PILAR:P1                                                                                                  num:  1 Lances:  1 à   2
-----------------------------------------------------------------------------------------------------------------------------------
Lance  Título         Seção         Área   NFer  Bitola PDD      As   Taxa  Estr   C/  PP  fck   Cobr    T  Lbd    Ni  2OrdM
                       [cm]         [cm2]         [mm]  x y    [cm2]   [%]  [mm]  [cm]    (MPa)  (cm)
   2  Primeiro        20.x  50.    1000.0    6    10.0  N N      4.7  0.47   5.0  12.0 N  25.0    2.5   4.5  56. 0.0251 ELOL KAPA
   1  Térreo          20.x  50.    1000.0    6    12.5  N N      7.4  0.74   6.3  14.0 N  25.0    2.5  51.5  54. 0.2881 ELOL KAPA
-----------------------------------------------------------------------------------------------------------------------------------
PILAR:P2                                                                                                  num:  2 Lances:  1 à   1
-----------------------------------------------------------------------------------------------------------------------------------
   1  Térreo          14.x  35.     490.0   --     --   N N*** AVISO *** LANCE SEM DIM N  25.0    2.5 138.0  79. 0.772 ELOL KAPA
"""

LISPIL = """\
 PILAR:P1
 num.  1                                                                             Esforço de Cálculo do Dimensionamento
LANCE B(cm) H(cm) ROS SEL BITL BITE  Nb NbH NbB AS(cm)  RO ASnec | LBDALM   LAMBDA | FNd (tf)     Mxd (tf,cm)      Myd (tf,cm) |
| Primeiro  .....|...|...|....|....|...|...|...|......|...|......|........|........|............|..............|...............|
|L.  2  20.0  50.0 0.5   6 10.0  5.0   6   3   0   4.71 0.5   4.00|   77.2    55.9  |     4.8          17.6            0.0     |
|                          12.5  6.3   6   3   0   7.36 0.7   4.00|                 |   CASO PÓRTICO =   9 (COMBINAÇÃO=   1)   |
| VALORES CÁLCULOS DEFINIDOS ARQUIVO CRITÉRIOS  -  24/11/26 - 22:30:29   Sub-projeto: 0001.SUB                                 |
|  Cobrimento[cm]   fck[MPa] GamaAço  GamaConcreto   AsMax[%]  AsMin[%]  GmapN  GmapM  GmavN Gmavm                             |
|     2.5             25.0     1.15       1.40        8.00     0.40       1.40   1.40   1.40  1.40                             |
| Térreo    .....|...|...|....|....|...|...|...|......|...|......|........|........|............|..............|...............|
|L.  1  20.0  50.0 0.7   6 12.5  6.3   6   3   0   7.36 0.7   5.10|   35.0    53.7  |    58.4         204.5            0.0     |
|                          16.0  6.3   6   3   0  12.06 1.2   5.20|                 |   CASO PÓRTICO =  10 (COMBINAÇÃO=   2)   |
| Fundacao                                                                                                                     |
 PILAR:P2
|L.  1  **AVISO*..LANCE NAO DIMENSIONADO..*                                                                                    |
"""

CARPIL = """\
Esforços em pilares - sistema LOCAL
===================================

Pil  Ps Barr Cas  Mom Y   Mom Z  Normal      DeslXY   Mom Y   Mom Z  Normal      DeslXY
                    Ini     Ini     Ini         Ini     Fim     Fim     Fim         Fim
                    tfm     tfm     tf          cm      tfm     tfm     tf          cm
P1
180ø  2  362  1   -0.29    0.16    2.48        0.38    0.31   -0.22    3.23        0.30
      1   58  1   -0.06   -0.01   10.44        0.02    0.01   -0.48   10.63        0.00
      1   57  1   -0.01    0.58    9.19        0.04    0.04    0.07    9.36        0.02
      1   56  1   -0.07    0.63   14.03        0.00    0.03    0.39   14.03        0.00
P2
180ø  1  363  1   -0.28    0.03    7.65        0.35    0.25   -0.04    8.41        0.28


Somatória de forças normais nas bases dos pilares
"""


def test_le_selec():
    s = rp.ler_selec(SELEC)
    p1 = s["P1"]
    assert [la.numero for la in p1] == [1, 2]                     # de baixo para cima
    l1 = p1[0]
    assert (l1.titulo, l1.b_cm, l1.h_cm, l1.secao) == ("Térreo", 20.0, 50.0, "20 × 50")
    assert (l1.n_ferros, l1.bitola_mm, l1.as_cm2, l1.taxa_pct) == (6, 12.5, 7.4, 0.74)
    assert (l1.estribo_mm, l1.s_cm, l1.pilar_parede, l1.fck_mpa, l1.cobrimento_cm) == (6.3, 14.0, "N", 25.0, 2.5)
    assert (l1.lambda_max, l1.ni, l1.metodo, l1.dimensionado) == (54.0, 0.2881, "ELOL KAPA", True)
    p2 = s["P2"][0]
    assert not p2.dimensionado and p2.n_ferros is None
    assert (p2.fck_mpa, p2.cobrimento_cm, p2.lambda_max, p2.metodo) == (25.0, 2.5, 79.0, "ELOL KAPA")


def test_le_lispil():
    li = rp.ler_lispil(LISPIL)
    l1, l2 = li["P1"]
    assert (l1.numero, l1.b_cm, l1.h_cm) == (1, 20.0, 50.0)
    assert l1.bitolas == [(12.5, 7.36, 5.10), (16.0, 12.06, 5.20)]  # a primeira é a escolhida
    assert l1.as_nec_cm2 == 5.10
    assert (l1.lambda_lim, l1.lambda_, l1.nd_tf, l1.mxd_tfcm, l1.myd_tfcm) == (35.0, 53.7, 58.4, 204.5, 0.0)
    assert (l1.caso, l1.combinacao) == (10, 2)
    assert (l2.caso, l2.combinacao) == (9, 1)
    c = l2.criterios
    assert (c.cobrimento_cm, c.fck_mpa, c.gama_s, c.gama_c, c.as_max_pct, c.as_min_pct) == (2.5, 25.0, 1.15, 1.4, 8.0, 0.4)
    assert c.gama_n == (1.4, 1.4, 1.4, 1.4)
    p2 = li["P2"][0]
    assert not p2.dimensionado and p2.observacao == "lance não dimensionado"


def test_le_carpil_topo_pe_e_apoio():
    c = rp.ler_carpil(CARPIL)
    l1, l2 = c["P1"]
    assert (l2.piso, l2.n_topo, l2.n_base) == (2, 2.48, 3.23)
    assert l2.n_base - l2.n_topo == pytest.approx(0.20 * 0.50 * 3.00 * 2.5)   # peso próprio do lance, tf
    # piso 1: duas barras com peso (57 em cima, 58 embaixo) e a barra sem peso 56 no apoio
    assert (l1.n_topo, l1.n_base, l1.n_apoio) == (9.19, 10.63, 14.03)
    assert l1.my_max == 0.07 and l1.mz_max == 0.63
    assert c["P2"][0].n_apoio is None


def _est(n_topo, n_base, armadura="6 ø12,5", n=6, phi=12.5, estribo="ø6,3 c/14", b=50.0, h=20.0):
    return cp.LanceEstructo(1, "Térreo", b, h, n_topo, n_base, armadura, n, phi, 7.36, estribo, 800.0, True, "atende")


def test_comparacao_por_lance_e_tolerancia():
    s, li, c = rp.ler_selec(SELEC), rp.ler_lispil(LISPIL), rp.ler_carpil(CARPIL)
    # P1 lance 1: TQS N topo 9,19 tf = 90,123 kN; pé 10,63 tf = 104,245 kN; max_grupo = 10,63 tf (o maior pé)
    t_topo, t_pe = 9.19 * G, 10.63 * G
    mg = 10.63 * G
    lim_topo = 0.005 * G + 0.01 * mg + 0.02 * t_topo           # 0,0490 + 1,0425 + 1,8025 = 2,894 kN
    est = {"P1": [_est(t_topo + 0.95 * lim_topo, t_pe + 1.2 * (0.005 * G + 0.01 * mg + 0.02 * t_pe)),
                  _est(2.48 * G, 3.23 * G, "6 ø10", 6, 10.0, "ø5 c/12")]}
    comps, avisos = cp.comparar_edificio(s, li, c, est)
    p1 = next(x for x in comps if x.nome == "P1")
    lin = {(x.vao, x.grandeza): x for x in p1.linhas}
    assert lin[(1, "N topo (G + Q)")].situacao == OK
    assert lin[(1, "N pé (G + Q)")].situacao == FORA
    assert lin[(1, "N topo (G + Q)")].tqs == pytest.approx(t_topo)
    assert lin[(1, "N no apoio, com o baldrame (TQS)")].tqs == pytest.approx(14.03 * G)
    # seção: o TQS dá 20 × 50 (B × H), o Estructo 50 × 20 (b × h): compara menor com menor
    assert lin[(1, "Seção: menor dimensão")].situacao == OK and lin[(1, "Seção: maior dimensão")].situacao == OK
    assert lin[(1, "Armadura longitudinal")].situacao == OK
    assert lin[(1, "Armadura longitudinal")].texto_tqs == "6 ø12,5"
    assert lin[(1, "Estribo")].situacao == OK
    assert lin[(2, "Armadura longitudinal")].situacao == OK and lin[(2, "Estribo")].situacao == OK
    assert lin[(1, "Nd que selecionou a armadura (TQS) × Nd máx (Estructo)")].situacao == INFO
    assert lin[(1, "ASnec (TQS, bitola escolhida)")].tqs == 5.10
    # P2: só no TQS (sem par), não dimensionado no TQS
    p2 = next(x for x in comps if x.nome == "P2")
    assert any("sem par" in a for a in p2.avisos) and any("SEM DIM" in a for a in p2.avisos)
    assert not avisos


def test_lance_esbelto_sem_as_necessario_compara_na_bitola_do_tqs():
    """D-3510: P1 lance 1 (TQS 6 ø 12,5 = 7,36 cm²), sem ASnec e com λ = 96: o Estructo adotou 4 ø 20 (12,57), e com ø 12,5 daria 7,36."""
    from dataclasses import replace
    s, li, c = rp.ler_selec(SELEC), rp.ler_lispil(LISPIL), rp.ler_carpil(CARPIL)
    li["P1"] = [replace(x, bitolas=[(b[0], b[1], None) for b in x.bitolas], as_nec_asfocs={}) for x in li["P1"]]
    pedidas = []

    def linhas(lam):
        e = replace(_est(9.19 * G, 10.63 * G, "4 ø20", 4, 20.0), as_cm2=12.57, lam=(lam, 30.0),
                    na_bitola=lambda phi: pedidas.append(phi) or 7.36)
        comps, _ = cp.comparar_edificio(s, li, c, {"P1": [e]})
        return [x for x in next(x for x in comps if x.nome == "P1").linhas if x.grupo == "Aço necessário" and x.vao == 1]
    informativa, vale = linhas(96.0)
    assert pedidas == [12.5]
    assert (informativa.situacao, informativa.estructo) == (INFO, 12.57)
    assert (vale.situacao, vale.estructo) == (OK, 7.36) and vale.grandeza.endswith("na bitola do TQS")
    (so,) = linhas(80.0)                       # λ ≤ 90: como antes
    assert (so.situacao, so.estructo, pedidas) == (FORA, 12.57, [12.5])


def test_momentos_do_caso_1_cobrados_pelo_valor():
    """D-655 item 3, decidido pelo Eng. Rodrigo em 27/11/2026 (momentos cobrados). P1 lance 1 no CARPIL (barras 58, 57
    e 56 do piso 1): |My| das pontas 0,06 0,01 0,01 0,04 0,07 0,03 → 0,07 tf·m; |Mz| 0,01 0,48 0,58 0,07 0,63 0,39 →
    0,63 tf·m. Pareados pelo valor: maior 0,63 e menor 0,07. Piso físico = 1 % do maior |M| do edifício no TQS
    (0,63 tf·m, P1 piso 1; P1 piso 2 tem 0,31 e P2 0,28). Arredondamento da listagem 0,005 tf·m.
    Limites: maior 0,005 + 0,0063 + 0,02·0,63 = 0,0239 tf·m; menor 0,005 + 0,0063 + 0,02·0,07 = 0,0127 tf·m."""
    import dataclasses
    s, li, c = rp.ler_selec(SELEC), rp.ler_lispil(LISPIL), rp.ler_carpil(CARPIL)
    lim_maior, lim_menor = 0.0239 * G, 0.0127 * G
    base = _est(None, None)
    est = {"P1": [dataclasses.replace(base, m_maior=0.63 * G + 0.9 * lim_maior, m_menor=0.07 * G + 1.2 * lim_menor)]}
    comps, _ = cp.comparar_edificio(s, li, c, est)
    lin = {(x.vao, x.grandeza): x for x in comps[0].linhas}
    maior = lin[(1, "|M| máx, eixo de maior momento (G + Q)")]
    menor = lin[(1, "|M| máx, eixo de menor momento (G + Q)")]
    assert maior.tqs == pytest.approx(0.63 * G) and maior.situacao == OK
    assert menor.tqs == pytest.approx(0.07 * G) and menor.situacao == FORA
    assert "item 8" in maior.criterio and "pareado pelo valor" in maior.criterio
    # sem o pórtico guardado no Estructo: informativo, não reprova
    comps, _ = cp.comparar_edificio(s, li, c, {"P1": [base]})
    lin = {(x.vao, x.grandeza): x for x in comps[0].linhas}
    assert lin[(1, "|M| máx, eixo de maior momento (G + Q)")].situacao == INFO


def test_armadura_diferente_fica_fora_e_lances_a_mais_avisam():
    s, li, c = rp.ler_selec(SELEC), rp.ler_lispil(LISPIL), rp.ler_carpil(CARPIL)
    est = {"p 1": [_est(None, None, "8 ø10", 8, 10.0), _est(None, None), _est(None, None)]}
    comps, _ = cp.comparar_edificio(s, li, c, est)
    p1 = comps[0]
    lin = {(x.vao, x.grandeza): x for x in p1.linhas}
    assert lin[(1, "Armadura longitudinal")].situacao == FORA
    assert any("2 lance(s) no TQS e 3 no Estructo" in a for a in p1.avisos)
    assert lin[(3, "Lance")].criterio == "só no Estructo"


@pytest.fixture(scope="module")
def fatia():
    from test_fatia_pilar import caso

    from estructo.pilares import processamento as pp
    proj, ed = caso()
    return pp.processar(proj, ed)


def test_normais_verticais_do_estructo(fatia):
    """Oráculo: N topo = qL/2 = 75 kN; N pé = 75 + 25·0,50·0,20·3,00 = 82,5 kN (G + Q, característico)."""
    assert fatia.portico is not None
    ns = cp.normais_verticais(fatia.portico)
    for p in fatia.ordenados():
        (n,) = ns[p.pilar_id]
        assert n.n_topo == pytest.approx(30.0 * 5.0 / 2, rel=1e-9)
        assert n.n_base == pytest.approx(30.0 * 5.0 / 2 + 25.0 * 0.50 * 0.20 * 3.00, rel=1e-9)
    # momentos (D-655 item 3): viga numa direção só e pórtico simétrico → os dois pilares com o mesmo |M| no eixo da
    # viga e nada no outro (verificação por simetria, sem valor de oráculo)
    ms = [ns[p.pilar_id][0] for p in fatia.ordenados()]
    assert ms[0].m_maior == pytest.approx(ms[1].m_maior, rel=1e-6) and ms[0].m_maior > 0
    assert all(m.m_menor == pytest.approx(0.0, abs=1e-6 * ms[0].m_maior) for m in ms)
    lances = cp.lances_do_estructo(fatia)
    (l1,) = lances["P1"]
    assert (l1.numero, l1.nivel) == (1, "Térreo")
    assert sorted((l1.b_cm, l1.h_cm)) == pytest.approx([20.0, 50.0])
    assert l1.n_base == pytest.approx(82.5)
    assert l1.armadura.startswith(f"{l1.n_barras} ø")


def test_ler_pilares_da_pasta(tmp_path):
    (tmp_path / "PILAR").mkdir()
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "PILAR" / "SELEC.LST").write_bytes(SELEC.encode("cp1252"))
    (tmp_path / "PILAR" / "LISPIL.LST").write_bytes(LISPIL.encode("cp1252"))
    assert rp.tem_resultados_de_pilares(tmp_path)
    s, li, c, avisos = cp.ler_pilares(tmp_path)
    assert set(s) == {"P1", "P2"} and set(li) == {"P1", "P2"} and c == {}
    assert avisos == ["ESPACIAL\\CARPIL.LST não encontrado na pasta do TQS"]
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    with pytest.raises(ValueError):
        cp.ler_pilares(vazio)


def test_janela_pilares(qtbot, tmp_path):
    from estructo_ui.janelas.comparar_tqs import JanelaCompararTQS
    (tmp_path / "PILAR").mkdir()
    (tmp_path / "PILAR" / "SELEC.LST").write_bytes(SELEC.encode("cp1252"))
    pedidos = []

    def comparar_pilares(pasta):
        pedidos.append(pasta)
        est = {"P1": [_est(9.19 * G, 10.63 * G), _est(2.48 * G, 3.23 * G, "6 ø10", 6, 10.0, "ø5 c/12")]}
        return cp.comparar_edificio(rp.ler_selec(SELEC), rp.ler_lispil(LISPIL), rp.ler_carpil(CARPIL), est)

    janela = JanelaCompararTQS(lambda *a: ([], []), [("p1", "Tipo")], str(tmp_path), "p1",
                               comparar_pilares=comparar_pilares)
    qtbot.addWidget(janela)
    assert [janela.elemento.itemText(i) for i in range(janela.elemento.count())] == ["Vigas", "Pilares"]
    janela.elemento.setCurrentText("Pilares")
    assert janela.pilares and janela.botao.isEnabled() and not janela.planta.isVisibleTo(janela)
    assert janela.tabela.horizontalHeaderItem(0).text() == "Lance"
    assert janela.executar() and pedidos == [str(tmp_path)]
    assert janela.lista.count() == 2 and janela.lista.item(0).text().startswith("P1")
    assert janela.tabela.rowCount() == len(janela.comparacoes[0].linhas)
    saida = tmp_path / "p.csv"
    janela.gravar_csv(str(saida))
    assert saida.read_text(encoding="utf-8-sig").splitlines()[1].startswith("Pilares;P1;1;")


def test_comando_compara_pilares_pede_processamento(qtbot, tmp_path):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    e = Edificio("x", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[e]))
    abertas = []
    janela.comandos_modelador.janela_comparar_tqs = lambda *a: abertas.append(a)
    assert janela.comandos_modelador.comparar_tqs()
    comparar_pilares = abertas[0][4]
    with pytest.raises(ValueError, match="não foram processados"):
        comparar_pilares(str(tmp_path))
