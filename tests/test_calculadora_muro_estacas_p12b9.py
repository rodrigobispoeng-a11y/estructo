"""P.12b9: muro sobre estacas na calculadora de muro (Ferramentas › Calculadora › Muro de arrimo).

O muro sobre estacas da calculadora vai ao mesmo cálculo do muro lançado com estacas (P.6c10, binário e bloco do
MuroCalc); a capacidade à compressão é informada ou sai da sondagem pelo FundaCalc (o motor da calculadora de estaca).

Oráculos [C] à mão.

1. Muro M-A: H = 3,0; t = 0,20; h = 0,40; B = 2,0; a = 0,30; γc = 25; aterro γ = 18, φ' = 30° (Ka = 1/3), q = 10 kPa,
   Rankine, sem água. Momentos em relação à aresta da ponta:
   - fuste 25·0,20·2,60 = 13,0 kN/m (x = 0,40) → 5,2; base 25·2,0·0,40 = 20,0 (x = 1,00) → 20,0;
     solo sobre o talão (1,50 × 2,60) 18·1,5·2,6 = 70,2 (x = 1,25) → 87,75; q sobre o talão 10·1,5 = 15 (x = 1,25) →
     18,75. ΣV = 118,2 kN/m; M_estab = 131,7.
   - empuxo no plano vertical do talão (3,0 m): solo ½·⅓·18·3² = 27 (a 1,0 m) → 27; q ⅓·10·3 = 10 (a 1,5 m) → 15.
     ΣH = 37 kN/m; M_tomb = 42.
   Estacas hélice Ø0,40 a cada 1,50 m: linhas a 0,10 + Ø/2 das bordas, x_f = 0,30, x_t = 1,70, e = 1,40 m.
   Binário (estacas.reacoes_binario do app), combinação característica:
   - frente, com tudo: R_f = (ΣV·x_t − (M_estab − M_tomb))/e = (118,2·1,70 − 89,7)/1,40 = 111,24/1,40 = 79,457143 kN/m
     → ·1,5 = 119,1857 kN por estaca;
   - tardoz, q no talão sem o empuxo de q: R_t = ((131,7 − 27) − 118,2·0,30)/1,40 = 69,24/1,40 = 49,457143 → 74,1857 kN;
   - horizontal: 37·1,5/2 estacas = 27,75 kN por estaca.
   Capacidade pela sondagem padrão (a do exemplo do FundaCalc: argila arenosa até 3 m, areia argilosa abaixo, SPT 4, 6,
   8, 12, 15, 20, 25, 30), topo no fundo da base, L = 5 m: é o exemplo conferido à mão da calculadora de estaca,
   Padm = 188,50 kN (Décourt-Quaresma, Rl = 30·π·0,4·5 = 188,50 kN e Rp limitada a Rl, NBR 6122:2022, 8.2.1.2).
   Tração (FundaCalc): fator 0,7 do atrito lateral e FS 2: 0,7·188,50/2 = 65,97 kN (a menor dos métodos: Aoki
   0,7·200,18/2 = 70,06).

2. Muro M-B, estacas Ø0,30 a cada 2,0 m: H = 5,0; t = 0,25; h = 0,50; B = 1,60; a = 0,30; mesmo aterro.
   - fuste 25·0,25·4,5 = 28,125 (x = 0,425) → 11,953125; base 25·1,6·0,5 = 20 (x = 0,8) → 16; talão 1,05 m:
     18·1,05·4,5 = 85,05 (x = 1,075) → 91,42875; q 10,5 (x = 1,075) → 11,2875. ΣV = 143,675; M_estab = 130,669375.
   - empuxo: solo ½·⅓·18·25 = 75 (a 5/3) → 125; q ⅓·10·5 = 16,6667 (a 2,5) → 41,6667. M_tomb = 166,6667.
   - x_f = 0,25; x_t = 1,35; e = 1,10. Frente com tudo: R_f = (143,675·1,35 − (130,669375 − 166,6667))/1,10 =
     (193,96125 + 35,99729)/1,10 = 209,05322 → ·2 = 418,106 kN por estaca.
   Pela sondagem, Ø0,30 e L = 5 m (Décourt-Quaresma): Rl = 30·π·0,3·5 = 141,372 kN; Rp = 236,25·(0,3/0,4)² =
   132,891 kN (< Rl, sem limitação); Padm = mín((Rp + Rl)/2; Rp/4 + Rl/1,3) = mín(137,131; 141,971) = 137,131 kN. A
   tração do FundaCalc 0,7·141,372/2 = 49,480 kN fica abaixo dos 70 % da compressão (0,7·137,131 = 95,99 kN) do motor
   do muro: governa a do FundaCalc (D-894).
"""
import math

import pytest

from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.muros import calculadora as cm
from estructo.fundacoes.muros import estabilidade as es


def _checks(r, etapa=0):
    return {c["verificacao"]: c for c in r.estabilidade.etapas[etapa].checks}


def _ma(**k):
    return cm.DadosMuroIsolado(altura_base=0.40, estacas=cm.EstacasIsoladas(**(dict(diametro=0.40, espacamento=1.5) | k)))


def _mb(**k):
    return cm.DadosMuroIsolado(altura=5.0, espessura_topo=0.25, espessura_base=0.25, altura_base=0.5,
                               largura_base=1.6, estacas=cm.EstacasIsoladas(**k))


def test_oraculos_a_mao():
    assert (118.2 * 1.70 - (131.7 - 42.0)) / 1.40 * 1.5 == pytest.approx(119.1857, abs=1e-4)
    assert ((131.7 - 27.0) - 118.2 * 0.30) / 1.40 * 1.5 == pytest.approx(74.1857, abs=1e-4)
    assert 30 * math.pi * 0.4 * 5 == pytest.approx(188.50, abs=0.01)
    assert 0.7 * 30 * math.pi * 0.4 * 5 / 2 == pytest.approx(65.97, abs=0.01)
    rl, rp = 30 * math.pi * 0.3 * 5, 236.25 * (0.3 / 0.4) ** 2
    assert min((rp + rl) / 2, rp / 4 + rl / 1.3) == pytest.approx(137.131, abs=1e-3)
    m_tomb = 125.0 + 50.0 / 3 * 2.5
    assert (143.675 * 1.35 - (130.669375 - m_tomb)) / 1.10 * 2 == pytest.approx(418.106, abs=1e-3)


@pytest.mark.norma("NBR 6122", "8.2.1.2")
def test_binario_com_capacidade_informada():
    *_x, r = cm.calcular(_ma(compressao=150.0, horizontal=30.0))
    assert r.erro is None
    c = _checks(r)
    assert c["FS tombamento"]["estado"] == "Não aplicável"          # base em estacas: o binário equilibra
    assert c["Estacas — compressão (linha da frente)"]["valor"] == pytest.approx(119.1857, rel=1e-5)
    assert c["Estacas — compressão (linha do tardoz)"]["valor"] == pytest.approx(74.1857, rel=1e-5)
    assert c["Estacas — esforço horizontal"]["valor"] == pytest.approx(27.75, rel=1e-6)
    assert c["Estacas — compressão (linha da frente)"]["limite"] == 150.0
    assert cm.TRACAO_SONDAGEM not in c                              # informada: só o motor do muro (D-219)


@pytest.mark.norma("NBR 6122", "8.2.1.2")
def test_capacidade_pela_sondagem_do_fundacalc():
    d = _ma(capacidade=cm.CAPACIDADE_SONDAGEM, horizontal=30.0)
    fc = cm.capacidade(d)
    assert fc.padm_final == pytest.approx(188.50, abs=0.01) and fc.estaca.ponta == pytest.approx(5.0)
    _ed, _p, m, r = cm.calcular(d)
    assert m.estacas.compressao == pytest.approx(188.50, abs=0.01) and m.estacas.tipo == "Hélice contínua"
    c = _checks(r)
    assert c["Estacas — compressão (linha da frente)"]["valor"] == pytest.approx(119.1857, rel=1e-5)
    assert c["Estacas — compressão (linha da frente)"]["estado"] == es.ATENDE
    t = c[cm.TRACAO_SONDAGEM]
    assert t["limite"] == pytest.approx(65.97, abs=0.01) and t["estado"] == es.ATENDE
    assert any("FundaCalc" in h and "188,50" in h for h in r.estabilidade.hipoteses)


def test_arrasamento_desce_a_ponta_na_sondagem():
    fc = cm.capacidade(_ma(capacidade=cm.CAPACIDADE_SONDAGEM, arrasamento=1.0, comprimento=4.0))
    assert (fc.estaca.topo, fc.estaca.ponta) == (pytest.approx(1.0), pytest.approx(5.0))


def test_tracao_do_fundacalc_governa_quando_menor_que_70_por_cento():
    """M-B: compressão da frente 418,11 kN contra 137,13 kN da sondagem; a tração do tardoz passa dos 49,48 kN do
    FundaCalc, abaixo dos 95,99 kN (70 %) do motor do muro: a verificação D-894 também reprova e entra no MUR-11."""
    d = _mb(capacidade=cm.CAPACIDADE_SONDAGEM, horizontal=100.0)
    *_x, r = cm.calcular(d)
    c = _checks(r)
    frente = c["Estacas — compressão (linha da frente)"]
    assert frente["valor"] == pytest.approx(418.106, rel=1e-5) and frente["limite"] == pytest.approx(137.131, abs=1e-3)
    assert c["Estacas — tração (linha do tardoz)"]["limite"] == pytest.approx(0.7 * 137.131, abs=1e-3)
    t = c[cm.TRACAO_SONDAGEM]
    assert t["limite"] == pytest.approx(49.480, abs=1e-3)
    assert t["valor"] == pytest.approx(c["Estacas — tração (linha do tardoz)"]["valor"]) and t["estado"] == es.NAO_ATENDE
    assert r.estabilidade.etapas[0].estado == es.NAO_ATENDE


def test_tracao_entre_os_dois_limites_reprova_so_pela_sondagem():
    """O check D-894 isolado: T entre a tração do FundaCalc e os 70 % reprova só por ele."""
    class _Tr:
        padm, criterio = 50.0, "Décourt-Quaresma"

    class _Fc:
        tracao = _Tr()

    et = es.EtapaVerificada("Única", ({"verificacao": "Estacas — tração (linha do tardoz)", "valor": 60.0,
                                       "estado": es.ATENDE},), es.ATENDE)
    c = cm._check_tracao(et, _Fc())
    assert (c["valor"], c["limite"], c["estado"]) == (60.0, 50.0, es.NAO_ATENDE)
    et = es.EtapaVerificada("Única", ({"verificacao": "Estacas — tração (linha do tardoz)", "valor": 0.0,
                                       "estado": es.ATENDE},), es.ATENDE)
    assert cm._check_tracao(et, _Fc())["estado"] == es.ATENDE


def test_tipos_do_fundacalc_viram_o_tipo_do_muro():
    for chave, tipo in ((pm.ESC_FLUIDO, "Escavada"), (pm.RAIZ, "Raiz"), (pm.PM_CIRCULAR, "Pré-moldada")):
        _ed, _p, m = cm.modelo(_ma(tipo=chave, compressao=150.0))
        assert m.estacas.tipo == tipo
    assert pm.STRAUSS not in cm.TIPOS_ESTACA


@pytest.mark.parametrize("kw, msg", [
    (dict(tipo=pm.STRAUSS), "fora dos tipos"), (dict(diametro=0.0), "positivo"),
    (dict(arrasamento=-1.0), "arrasamento"), (dict(capacidade=cm.CAPACIDADE_SONDAGEM, comprimento=12.0), "sondagem"),
    (dict(diametro=0.70), "estreita")])
def test_estacas_invalidas(kw, msg):
    with pytest.raises(ValueError, match=msg):
        cm.modelo(_ma(**kw))


def test_sem_sigma_na_base_com_estacas():
    """Com estacas a base é bloco sobre o binário: σadm não entra nem é exigida."""
    _ed, _p, m, r = cm.calcular(cm.DadosMuroIsolado(tensao_admissivel=None, altura_base=0.4,
                                                     estacas=cm.EstacasIsoladas(compressao=300.0)))
    assert m.tensao_admissivel is None and r.erro is None
    assert r.dimensionamento.arranjo.feixe_estaca >= 1 and r.dimensionamento.arranjo.estribo_bloco is not None


# ------------------------------------------------------------------------------------------------- tela


def test_tela_muro_sobre_estacas(qtbot):
    from estructo_ui.ferramenta_isolada import ATUALIZADO
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    c = CalculadoraMuro()
    qtbot.addWidget(c)
    assert c.dados().estacas is None and not c.estacas_painel.isEnabled()
    c.fundacao.setCurrentIndex(1)
    assert c.estacas_painel.isEnabled() and not c.sigma.isEnabled()
    c.h.setValue(0.40)
    c.diametro_estaca.setValue(0.40)
    c.s_estaca.setValue(1.5)
    c.capacidade_estaca.setCurrentText(cm.CAPACIDADE_SONDAGEM)
    assert c.calcular() and c.estado.estado == ATUALIZADO
    d = c.dados()
    assert d.estacas.pela_sondagem and d.estacas.tipo == pm.HELICE
    linhas = {c.calculo.tabela.item(i, 2).text(): i for i in range(c.calculo.tabela.rowCount())}
    i = linhas["Estacas — compressão (linha da frente)"]
    assert c.calculo.tabela.item(i, 3).text() != "—"                  # força nas unidades da tela
    assert cm.TRACAO_SONDAGEM in linhas
    assert "feixe" in c.calculo.arranjo.text() and "estribo do bloco" in c.calculo.arranjo.text()
    assert "19,22 tf" in c.capacidade_txt.text()                        # 188,50 kN
    j = c.abrir_editor()
    assert j is not None and j.dados_atuais.arranjo.feixe_estaca == c.resultado.dimensionamento.arranjo.feixe_estaca
    j.close()


def test_tela_sondagem_curta_recusa(qtbot):
    from estructo_ui.ferramenta_isolada import FALHA
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    c = CalculadoraMuro()
    qtbot.addWidget(c)
    c.fundacao.setCurrentIndex(1)
    c.capacidade_estaca.setCurrentText(cm.CAPACIDADE_SONDAGEM)
    c.L_estaca.setValue(12.0)
    assert not c.calcular() and c.estado.estado == FALHA and "sondagem" in c.erro.text()


# ------------------------------------------------- P.12b9a: seção esquemática (pedido do Eng. Rodrigo, RV-845)


def test_esquema_da_secao_t1():
    """Contorno na convenção do motor: face livre em x = a; face do aterro de (a + t_base, h) a (a + t_topo, H)."""
    from estructo.fundacoes.muros.esquema import esquema
    e = esquema(cm.DadosMuroIsolado(espessura_topo=0.15, espessura_base=0.25))
    assert e.concreto == [pytest.approx(p) for p in ((0.0, 0.0), (2.0, 0.0), (2.0, 0.3), (0.55, 0.3), (0.45, 3.0),
                                                     (0.3, 3.0), (0.3, 0.3), (0.0, 0.3))]
    cotas = {c.chave: c for c in e.cotas}
    assert cotas["altura"].texto == "H = 3,00" and cotas["ponta"].texto == "0,30"
    assert cotas["talao"].texto == "1,45" and cotas["largura_base"].afastamento > cotas["talao"].afastamento
    assert e.estacas == [] and e.na is None and len(e.sobrecarga) == 5


def test_esquema_com_estacas_na_e_solo_a_frente():
    from estructo.fundacoes.muros.esquema import esquema
    d = _ma(comprimento=12.0)
    d.na_acima_do_fundo, d.solo_frente = 1.0, 0.8
    e = esquema(d)
    (x0, y0, x1, _), (x2, _, x3, _) = e.estacas
    assert (x0 + x1) / 2 == pytest.approx(0.30) and (x2 + x3) / 2 == pytest.approx(1.70)   # 0,10 + Ø/2
    assert -y0 < 12.0 and "L = 12,00 m" in e.texto_estacas                  # cortada, o comprimento real no texto
    cotas = {c.chave: c for c in e.cotas}
    assert cotas["estacas_eixos"].texto == "e = 1,40"
    assert e.na[0][1] == pytest.approx(1.0) and e.frente is not None


def test_tela_redesenha_e_destaca_o_campo(qtbot):
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    c = CalculadoraMuro()
    qtbot.addWidget(c)
    c.show()
    assert c.esquema.esquema is not None
    c.H.setValue(4.0)
    assert {x.chave: x for x in c.esquema.esquema.cotas}["altura"].texto == "H = 4,00"
    c.B.setFocus()
    qtbot.waitUntil(lambda: c.esquema.destaque == "largura_base", timeout=2000)
    c.fundacao.setCurrentIndex(1)
    assert len(c.esquema.esquema.estacas) == 2
    c.esquema.grab()                                                     # pinta sem erro
