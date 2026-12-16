"""GR.3: cargas de trecho e concentradas no desenho da grelha, como no GRE0003.DWG do TQS (D-2341).

Oráculo: o GRE0003.DWG e o FOR0003M.GRE do modelo-padrão (Tipo, TQS V26, 30/11/2026), lidos no notebook só para
leitura (os arquivos do TQS não entram no repositório; os valores medidos estão escritos aqui):
- barra 3, viga horizontal y = 5,375 (nó −7,395), «FUZLL −.850 −.850 .150 .000» (carga de .15 do início até o fim, que
  segue até −6,175): «.85» (h .05) em (−6,785; 5,3875), «.17» em (−6,86; 5,45), «.17(2)» em (−6,935; 5,5125),
  «.85(3)» em (−6,86; 5,575); linhas de chamada no nível 12: (−6,785; 5,4125)→(−7,245; 5,4125) com a seta para
  (−7,2283; 5,4042) e (−7,2283; 5,4208), (−6,635; 5,4125)→(−6,175; 5,4125); no «.85(3)», (−6,86; 5,6)→(−7,245; 5,6)
  e (−6,56; 5,6)→(−6,175; 5,6). A carga da barra inteira («.17», «.17(2)») não tem linha.
- barra 16, vertical x = −6,175, trecho de .075 a .145 (mais curto que o texto): «.17» a 90° em (−6,25; .035), linhas
  (−6,275; .035)→(−6,275; .075) com a seta para (−6,2667/−6,2833; .0583) e (−6,275; .185)→(−6,275; .145).
- barra 641 (−2,1; 4,55)→(−1,75; 4,55), «FCZLL −.284 .000 .075» nos casos 1 e 3: dois $CE no nível 234 com escala
  (.05; .10) em (−2,025; 4,498) e os textos «CE.284» e «a3CE.284» a 90°, h .025, em (−2,025; 4,5105).
"""
import math
from types import SimpleNamespace

from estructo.analitico import contrato as ct
from estructo.analitico import desenho_grelha as dg


def _barra(i, a, b):
    return ct.BarraAnalitica(i, "grelha_viga", a, b, (0, 0, 1), "V", "C30", "eb", (False,) * 6, (False,) * 6, None,
                             None, None, None, (("grelha", (1.0, 1.0, 1.0, 1.0)),), "", ())


VIGA = ct.SecaoAnalitica("V", "Retangular", 0.075, 1e-3, 1e-4, 0, 0, 1e-4, False, (("b", 0.14), ("h", 0.35)))
CASOS = [SimpleNamespace(id="PP"), SimpleNamespace(id="PERM")]      # casos 2 e 3 do .GRE (o 1 é a soma)


def _origem(fonte):
    return (ct.OrigemAnalitica(fonte, 0, "carga", None, 1, 1, "cargas_lancadas"),)


def _r(p):
    return tuple(round(v, 4) for v in p)


def test_carga_de_trecho_e_da_barra_inteira_como_a_barra_3():
    nos = [SimpleNamespace(id="A", x=-7.395, y=5.375), SimpleNamespace(id="B", x=-6.175, y=5.375)]
    q17, q85 = (0, 0, -0.175 * dg.TF), (0, 0, -0.85 * dg.TF)
    cargas = [SimpleNamespace(caso="PP", barra_id="b3", q=q17, trecho=None, origem=_origem("pp")),
              SimpleNamespace(caso="PERM", barra_id="b3", q=q85, trecho=(0.15, 1.22), origem=_origem("parede"))]
    snap = SimpleNamespace(nos=nos, secoes=[VIGA], barras=[_barra("b3", "A", "B")], casos=CASOS, cargas=cargas,
                           vinculos=[])
    d = dg.montar(snap)
    textos = sorted((t.texto, _r(t.p), round(math.degrees(t.angulo))) for t in d.textos if t.nivel == dg.N_CARGA_VIGA)
    assert textos == sorted([(".85", (-6.785, 5.3875), 0), (".17", (-6.86, 5.45), 0), (".17(2)", (-6.935, 5.5125), 0),
                             (".85(3)", (-6.86, 5.575), 0)])
    linhas = {(_r(ln.a), _r(ln.b)) for ln in d.linhas if ln.nivel == dg.N_CHAMADA}
    assert linhas == {((-6.785, 5.4125), (-7.245, 5.4125)), ((-7.245, 5.4125), (-7.2283, 5.4042)),
                      ((-7.245, 5.4125), (-7.2283, 5.4208)), ((-6.635, 5.4125), (-6.175, 5.4125)),
                      ((-6.175, 5.4125), (-6.1917, 5.4042)), ((-6.175, 5.4125), (-6.1917, 5.4208)),
                      ((-6.86, 5.6), (-7.245, 5.6)), ((-7.245, 5.6), (-7.2283, 5.5917)),
                      ((-7.245, 5.6), (-7.2283, 5.6083)), ((-6.56, 5.6), (-6.175, 5.6)),
                      ((-6.175, 5.6), (-6.1917, 5.5917)), ((-6.175, 5.6), (-6.1917, 5.6083))}
    assert dg.cor_do_nivel(dg.N_CHAMADA) == 12


def test_trecho_mais_curto_que_o_texto_como_a_barra_16():
    d = dg.DesenhoGrelha()
    dg._rotulo_de_carga(d, (-6.175, 0.075), (-6.175, 0.145), ".17", 1, chamada=True)
    (t,) = d.textos
    assert (t.texto, _r(t.p), round(math.degrees(t.angulo))) == (".17", (-6.25, 0.035), 90)
    assert {(_r(ln.a), _r(ln.b)) for ln in d.linhas} == {
        ((-6.275, 0.035), (-6.275, 0.075)), ((-6.275, 0.075), (-6.2667, 0.0583)), ((-6.275, 0.075), (-6.2833, 0.0583)),
        ((-6.275, 0.185), (-6.275, 0.145)), ((-6.275, 0.145), (-6.2667, 0.1617)), ((-6.275, 0.145), (-6.2833, 0.1617))}


def test_trechos_da_mesma_parede_juntam_e_de_paredes_diferentes_nao():
    """Três barras seguidas com a mesma parede viram um rótulo só; duas paredes seguidas com o mesmo valor ficam
    separadas, como as duas FUZLL da barra 7 do GRE0003 (setas em −3,105 e −3,025)."""
    nos = [SimpleNamespace(id=k, x=x, y=0.0) for k, x in {"A": 0.0, "B": 1.0, "C": 2.0, "D": 3.0}.items()]
    q = (0, 0, -0.85 * dg.TF)
    barras = [_barra("b1", "A", "B"), _barra("b2", "B", "C"), _barra("b3", "C", "D")]
    snap = SimpleNamespace(nos=nos, secoes=[VIGA], barras=barras, casos=CASOS[:1], vinculos=[], cargas=[
        SimpleNamespace(caso="PP", barra_id="b1", q=q, trecho=(0.5, 1.0), origem=_origem("p1")),
        SimpleNamespace(caso="PP", barra_id="b2", q=q, trecho=(0.0, 1.0), origem=_origem("p1")),
        SimpleNamespace(caso="PP", barra_id="b3", q=q, trecho=(0.0, 0.5), origem=_origem("p2"))])
    d = dg.montar(snap)
    meios = sorted(round(t.p[0] + len(t.texto) * dg.H_CARGA_VIGA / 2, 4) for t in d.textos if t.texto == ".85")
    assert meios == [1.25, 2.25]                        # (.5 a 2) e (2 a 2,5)


def test_carga_concentrada_como_a_barra_641():
    nos = [SimpleNamespace(id="A", x=-2.1, y=4.55), SimpleNamespace(id="B", x=-1.75, y=4.55)]
    fz = -0.284 * dg.TF
    # o gerador põe a carga em .075 da barra com o momento do transporte do ponto lançado (r = (0; −.052)): M = r × F
    m = (-0.052 * fz, 0.0, 0.0)
    conc = [ct.CargaConcentrada("c1", "PERM", "b641", 0.075, (0.0, 0.0, fz), m, ())]
    snap = SimpleNamespace(nos=nos, secoes=[VIGA], barras=[_barra("b641", "A", "B")], casos=CASOS, cargas=[],
                           vinculos=[], cargas_concentradas=conc)
    d = dg.montar(snap)
    textos = sorted((t.texto, _r(t.p), t.altura, round(math.degrees(t.angulo))) for t in d.textos
                    if t.nivel == dg.N_CONCENTRADA)
    assert textos == [("CE.284", (-2.025, 4.5105), 0.025, 90), ("a3CE.284", (-2.025, 4.5105), 0.025, 90)]
    elipses = sorted((_r(e.centro), round(e.rx, 4), round(e.ry, 4)) for e in d.elipses if e.nivel == dg.N_CONCENTRADA)
    unico = [((-2.025, 4.498), 0.005, 0.01), ((-2.025, 4.498), 0.0125, 0.025), ((-2.025, 4.498), 0.025, 0.05)]
    assert elipses == sorted(unico * 2)                 # um $CE por caso, no mesmo ponto
    assert dg.cor_do_nivel(dg.N_CONCENTRADA) == 2


def test_dxf_com_as_elipses_do_ce(tmp_path):
    import ezdxf
    d = dg.DesenhoGrelha()
    d.inserir("$CE", (1.0, 2.0))
    dg.gravar_dxf(d, tmp_path / "g.dxf")
    el = [e for e in ezdxf.readfile(tmp_path / "g.dxf").modelspace() if e.dxftype() == "ELLIPSE"]
    assert sorted(round(e.dxf.major_axis.magnitude, 4) for e in el) == [0.01, 0.025, 0.05]
    assert all(e.dxf.layer == "234" and abs(e.dxf.ratio - 0.5) < 1e-9 for e in el)


def test_cores_na_tela_das_cargas_como_no_editor_do_tqs():
    """GR.5 (D-2341): oráculo = pixels da tela do editor gráfico de grelhas do TQS V26 com o GRE0003.DWG do modelo-padrão
    (notebook, 15/12/2026; nível conferido na janela de propriedades da entidade clicada): as linhas de chamada do
    nível 12 («Flechas de carga parcial») saem RGB (50, 50, 255), o mesmo azul das vigas do nível 4 (ACI 5); o $CE e o
    texto «CE…» do nível 234 saem RGB (255, 255, 0), ACI 2. O DXF continua com a cor do nível (12 e 2)."""
    assert dg.rgb_na_tela(dg.N_CHAMADA) == (50, 50, 255)      # GR.6: o RGB medido, na paleta do TQS
    assert dg.rgb_na_tela(dg.N_CONCENTRADA) == (255, 255, 0)
    assert dg.cor_do_nivel(dg.N_CHAMADA) == 12
