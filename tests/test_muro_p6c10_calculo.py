"""P.6c10 (17/11/2026, pedido do Eng. Rodrigo: «pode trazer o cálculo e integrar ao Estructo»): o muro sobre estacas
calculado pelo motor do MuroCalc (`motor.estacas`, binário das estacas, e `motor.bloco_estacas`, o bloco), e o
arranjo do bloco no formato do escritório (U só sobre as estacas, estribo entre elas).

Oráculos [C] à mão, sobre o T1 do `test_muro_p6c8a` (H = 3; B = 2; a = 0,3; t = 0,2; h = 0,3; γ = 18; φ' = 30°;
q = 10 kPa), com as estacas Ø0,30 a cada 2,0 m. As linhas ficam a 0,10 + Ø/2 das bordas (D-148 do app):
x_f = 0,25 e x_t = 1,75, com e = 1,50 m.
Ações do T1 (as do `test_muro_p6c8a`, momentos em relação à aresta da ponta):
- ΣV = 116,4 kN/m com a sobrecarga sobre o talão;
- M estabilizante = 111,525 + 18,75 (q sobre o talão: 10·1,5·1,25);
- M de tombamento = 42 = 27 (solo) + 15 (q: 10·3/3 = 10 kN/m a 1,5 m);
- ΣH = 37 kN/m.
Binário, combinação característica (estacas.reacoes_binario do app): x_R = ΣM/ΣV,
R_f = ΣV·(x_t − x_R)/e e R_t = ΣV − R_f; por estaca, ·s.
- Compressão da frente, com tudo: x_R = (130,275 − 42)/116,4 = 0,758376 m;
  R_f = 116,4·(1,75 − 0,758376)/1,5 = 76,950 → 153,90 kN por estaca.
- Compressão do tardoz, q no talão sem o empuxo de q (q favorável à estabilidade, desfavorável à linha do tardoz):
  x_R = (130,275 − 27)/116,4 = 0,887242 m; R_t = 116,4·(0,887242 − 0,25)/1,5 = 49,450 → 98,90 kN por estaca.
- Horizontal: 37·2,0/2 estacas = 37,0 kN por estaca.
"""
import pytest

from estructo.fundacoes.muros import central as mc
from estructo.fundacoes.muros import dimensionamento as dm
from estructo.modelo import muros as mu
from tests.test_muro_p6c8a import _caso


def _checks(r):
    (et,) = r.estabilidade.etapas
    return {c["verificacao"]: c for c in et.checks}


def test_binario_das_estacas_do_t1():
    ed, m = _caso(estacas=mu.EstacasMuro(compressao=300.0, horizontal=60.0))
    r = mc.calcular_muro(None, ed, m)
    assert r.erro is None
    c = _checks(r)
    assert c["Estacas — compressão (linha da frente)"]["valor"] == pytest.approx(153.90, rel=1e-4)
    assert c["Estacas — compressão (linha do tardoz)"]["valor"] == pytest.approx(98.90, rel=1e-4)
    assert c["Estacas — esforço horizontal"]["valor"] == pytest.approx(37.0, rel=1e-6)
    # as quatro da base direta não se aplicam; capacidade 300 kN: atende
    assert c["FS tombamento"]["estado"] == "Não aplicável"
    assert c["Estacas — compressão (linha da frente)"]["estado"] == mc.es.ATENDE
    # tração admissível = 70 % da compressão (D-219 do app)
    assert c["Estacas — tração (linha do tardoz)"]["limite"] == pytest.approx(210.0)


def test_capacidade_nao_informada_e_estaca_que_nao_atende():
    ed, m = _caso(estacas=mu.EstacasMuro())
    lista = mc.avisos_de_muros(None, ed, {m.id: mc.calcular_muro(None, ed, m)})
    assert any(a.codigo == "MUR-05" and "Estacas" in a.mensagem for a in lista)
    ed, m = _caso(estacas=mu.EstacasMuro(compressao=150.0, horizontal=60.0))
    lista = mc.avisos_de_muros(None, ed, {m.id: mc.calcular_muro(None, ed, m)})
    (a,) = [x for x in lista if x.codigo == "MUR-11"]
    assert a.gravidade == mc.av.ERRO and "compressão (linha da frente)" in a.mensagem


def test_arranjo_do_bloco_a_mao():
    """[C] Faces: inferior As,calc = 1,2 cm²/m, superior 4,0 cm²/m; As,mín 4,5 cm²/m; bloco flexível; s = 2,0 m;
    U de Ø10 (As1 = 0,785398 cm²). n_inf = ⌈1,2·2/0,785398⌉ = ⌈3,056⌉ = 4; n_sup = ⌈4,0·2/0,785398⌉ = ⌈10,186⌉ = 11;
    n = 11. Entre as faixas (flexível): As,mín = 4,5 cm²/m pelos ramos do estribo. Ø6,3 c/20 dá
    0,311725/0,20 = 1,56 cm²/m < 4,5; o Ø6,3 precisaria de s ≤ 0,311725/4,5 = 0,0693 m < 10 cm, não serve; Ø8:
    s ≤ 0,502655/4,5 = 0,1117 → 0,10 (múltiplo de 2,5 cm): Ø8 c/10. Bloco rígido com o mesmo tirante: malha = 4,0/5 =
    0,8 cm²/m e o Ø6,3 c/20 (1,56) já atende."""
    faces = {"inferior": dict(As_calc=1.2e-4, As_min=4.5e-4), "superior": dict(As_calc=4.0e-4, As_min=4.5e-4)}
    dim = dict(elementos=dict(ponta=dict(faces=faces), bloco=dict(classificacao=dict(rigido=False))))
    b = dm.arranjo_do_bloco([dim], 2.0, 10.0, 10.0, (6.3, 0.20))
    assert (b["n_inf"], b["n_sup"], b["n"]) == (4, 11, 11)
    assert b["estribo"] == (8.0, pytest.approx(0.10))
    dim["elementos"]["bloco"]["classificacao"]["rigido"] = True
    b = dm.arranjo_do_bloco([dim], 2.0, 10.0, 10.0, (6.3, 0.20))
    assert b["as_malha"] == pytest.approx(0.8e-4) and b["estribo"] == (6.3, 0.20)


def test_arranjo_do_calculo_vai_ao_detalhe():
    ed, m = _caso(estacas=mu.EstacasMuro(compressao=300.0, horizontal=60.0))
    r = mc.calcular_muro(None, ed, m)
    arr = r.dimensionamento.arranjo
    assert arr.feixe_estaca >= 1 and arr.estribo_bloco is not None
    assert dm.HIPOTESE_BLOCO in r.dimensionamento.hipoteses


def test_painel_do_muro_liga_e_desliga_as_estacas():
    """O painel (adaptador, sem Qt) põe e tira as estacas pelo comando `alterar`, com desfazer (PLANEJAMENTO 10.1)."""
    from estructo.modelo import comandos as cmd
    from estructo_ui.janelas import elementos as el
    from test_muro_p6c1 import _com_muro
    proj, ed, tipo, m = _com_muro()
    a = el.AtributosMuro(m, tipo, ed)
    assert a.get("fundacao") == el.FUNDACAO_DIRETA and a.get("estaca_diametro") == pytest.approx(0.30)
    h = cmd.Historico(proj)
    campos = a.campos_do_dominio({"fundacao": el.FUNDACAO_ESTACAS, "estaca_compressao": 400.0})
    h.executar(cmd.alterar(ed, m.id, **campos))
    e = tipo.muros[0].estacas
    assert (e.tipo, e.diametro, e.compressao, e.horizontal) == ("Hélice contínua", 0.30, 400.0, None)
    a = el.AtributosMuro(tipo.muros[0], tipo, ed)
    h.executar(cmd.alterar(ed, m.id, **a.campos_do_dominio({"estaca_espacamento": 2.5})))
    assert tipo.muros[0].estacas.espacamento == pytest.approx(2.5) and tipo.muros[0].estacas.compressao == 400.0
    h.executar(cmd.alterar(ed, m.id, **a.campos_do_dominio({"fundacao": el.FUNDACAO_DIRETA})))
    assert tipo.muros[0].estacas is None
    h.desfazer()
    assert tipo.muros[0].estacas.espacamento == pytest.approx(2.5)


def test_integrado_com_estacas_recusado_com_mensagem():
    ed, m = _caso(estacas=mu.EstacasMuro(compressao=300.0), integrado=True)
    r = mc.calcular_muro(None, ed, m)
    assert r.erro is not None and "Integrado ao pórtico" in r.erro
