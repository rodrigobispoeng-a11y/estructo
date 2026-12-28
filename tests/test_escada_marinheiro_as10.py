"""AS.10: a escada marinheiro com gaiola. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import marinheiro as am
from estructo.aco import no_de_tubos as nt
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.cargas import guarda_corpos as gcs
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_marinheiro as mm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import validar
from tests.test_barras_no_portico_met20c2 import _snap
from tests.test_macros_metalicas_met20d import _das, _galpao, _por

LADO = {"u": (0.0, 1.0, 0.0), "normal": (1.0, 0.0, 0.0)}             # a vista de lado do galpão
GAMAS = {"gama_peso_proprio": 1.25, "gama_variavel": 1.50}
P5000 = lambda _nome: aco("ASTM A500 Gr. B")  # noqa: E731


def _escada(e, H=6.0, **v):
    """Na planta: a face da parede em y = 0, com quem sobe para +y."""
    return _por(e, cj.MARINHEIRO, [(6.0, 0.0, 0.0), (6.0, 1.0, 0.0)], altura=H, **v)


def _s(e, c):
    return mm.resolver(c, cj.conferir(c.tipo, c.parametros), e)


# --- geometria ------------------------------------------------------------------------------------------------------
def test_degraus_montantes_e_medidas_da_nr12():
    _p, e = _galpao(2)
    c = _escada(e)
    b, s = _das(e, c), _s(e, c)
    # 6,00 / 0,30 = 20 degraus, o último no nível do piso de cima; montantes até 6,00 + 1,10
    assert s.degraus == 20 and s.e == pytest.approx(0.30)
    assert b["DG20"].inicio[2] == pytest.approx(6.0) and b["DG1"].inicio[2] == pytest.approx(0.30)
    assert b["ME"].fim[2] == pytest.approx(7.10)
    # 20 cm livres da parede às costas do tubo de 33,7; 45 cm livres entre os montantes de 60 mm
    assert b["DG1"].inicio[1] == pytest.approx(0.20 + 0.0337 / 2)
    assert abs(b["ME"].inicio[0] - b["MD"].inicio[0]) == pytest.approx(0.45 + 0.06)
    assert b["DG1"].comprimento == pytest.approx(0.45)
    # quem sobe olha para −y: a esquerda dele é +x
    assert b["ME"].inicio[0] > b["MD"].inicio[0]


def test_gaiola_na_medida():
    _p, e = _galpao(2)
    c = _escada(e)
    s = _s(e, c)
    arcos = [x for x in e.chapas_metalicas if x.nome.partition(".")[2].startswith("AR")]
    # de 2,00 a 7,10: entre os meios dos arcos de 50 mm, 5,05 m → 5 vãos de 1,01 com o limite de 1,20
    assert len(arcos) == 6 and s.arcos[1] - s.arcos[0] == pytest.approx(5.05 / 5)
    assert min(x.origem[2] for x in arcos) - 0.025 == pytest.approx(2.00)
    # livre por dentro das verticais: 0,70 de lado a lado e do degrau ao fundo
    verticais = [pa.da_chapa(x).caixa for x in e.chapas_metalicas if x.nome.partition(".")[2].startswith("GV")]
    frente_do_degrau = 0.20 + 0.0337
    assert max(q[0][1] for q in verticais) == pytest.approx(frente_do_degrau + 0.70, abs=0.001)
    # nos lados, a face de fora do arco fica a 0,35 + a barra vertical + a espessura do próprio arco
    assert max(pa.da_chapa(x).caixa[1][0] for x in arcos) - 6.0 == pytest.approx(0.35 + 2 * 0.00635, abs=0.001)
    # as barras repartem o desenvolvimento em partes de até 30 cm: dois lados e meia volta
    raio, frente = 0.35 + 0.00635 * 1.5, s.x + 0.030
    lado = math.hypot(frente_do_degrau + 0.35 - frente, raio - (0.255 + 0.030 + 0.003175))
    n = math.ceil((2 * lado + math.pi * raio) / 0.30)
    assert len(verticais) == n + n % 2 - 1


@pytest.mark.parametrize("H, tem", [(3.5, False), (3.6, True)])
def test_gaiola_automatica_acima_de_tres_metros_e_meio(H, tem):
    _p, e = _galpao(2)
    c = _escada(e, H)
    assert any(k.startswith("AR") for k in c.criadas) is tem


def test_recusas():
    _p, e = _galpao(2)
    with pytest.raises(cm.ComandoRecusado, match="mesma prumada"):
        _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (1.0, 0.0, 6.0)])
    with pytest.raises(cm.ComandoRecusado, match="até 10 m"):
        _por(e, cj.MARINHEIRO, [(3.0, 0.0, 0.0), (3.0, 0.0, 10.5)])
    with pytest.raises(cm.ComandoRecusado, match="nenhum perfil"):
        _escada(e, fixacao=cj.NO_PERFIL)
    assert not e.barras_metalicas


# --- fixação --------------------------------------------------------------------------------------------------------
def _encosta_e_aperta(p, e):
    assert not [x for x in validar(p) if x.severidade == "erro"]
    assert sem_contato(e) == []
    with pa.lendo(e):
        for g in e.parafusos_metalicos:
            for q in pa.pegas(e, g):
                assert len(q.ids) >= (1 if g.chumbador else 2), g.nome
        assert [x.nome for x in e.chapas_metalicas if pa.furos_na_borda(e, x)] == []


@pytest.mark.parametrize("v", [{}, {"largura": 0.60, "diametro_gaiola": 0.80, "diametro": '5/8"'}, {"montante": "TR 80 × 40 × 3,00", "gaiola": cj.SEM_GAIOLA},
                               {"pe": cj.SEM_CHAPA, "degrau": "TC 33,70 × 2,00", "afastamento": 0.15}])
def test_na_parede_tudo_encosta(v):
    p, e = _galpao(2)
    c = _escada(e, **v)
    _encosta_e_aperta(p, e)
    # as placas ficam na face da parede e os chumbadores entram nela
    placas = [pa.da_chapa(x).caixa for x in e.chapas_metalicas if x.nome.partition(".")[2].startswith("PL")]
    assert min(q[0][1] for q in placas) == pytest.approx(0.0, abs=1e-6)
    assert {g.direcao for g in e.parafusos_metalicos if "PF" in g.nome} == {(0.0, -1.0, 0.0)}
    s = _s(e, c)
    zs = [f.z for f in s.fixacoes]
    assert zs[0] == 0.50 and zs[-1] == pytest.approx(5.75) and max(np.diff(zs)) <= 2.0
    assert c.base == []


@pytest.mark.parametrize("lado, parafusada", [(cj.ATRAS, True), (cj.NA_FRENTE, True), (cj.A_DIREITA, False), (cj.A_ESQUERDA, False)])
def test_no_pilar_com_travessa(lado, parafusada):
    p, e = _galpao(2)                                        # HP 250 × 62,0: 246 de altura em y e 256 de aba em x
    c = _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=lado, fixacao=cj.NO_PERFIL)
    _encosta_e_aperta(p, e)
    s = _s(e, c)
    assert all(f.travessa and bool(f.parafusos) is parafusada for f in s.fixacoes)
    assert s.fixacoes[0].face == pytest.approx(0.123 if parafusada else 0.128, abs=1e-4)
    assert set(c.base) == {e.pilares[0].id} and len(c.base) == len(s.fixacoes)


@pytest.mark.parametrize("encosto, face", [(cj.NO_EIXO, 0.100), (cj.POR_FORA_DO_PILAR, 0.328)])      # AS.9e: metade da aba do pilar, 128, e os 200 mm
def test_nas_longarinas_e_na_viga(encosto, face):
    p, e = _galpao(2)
    _por(e, cj.FECHAMENTO, [(0.0, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 5.0, 6.0), (0.0, 0.0, 6.0)], encosto=encosto, **LADO)
    c = _por(e, cj.MARINHEIRO, [(0.0, 2.0, 0.0), (0.0, 2.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL, **LADO)
    _encosta_e_aperta(p, e)
    s = _s(e, c)
    # longarinas de 200 mm deitadas em 1,20, 2,80 e 4,40 e a W 200 com o topo na cota 6: 6 − 0,10
    assert [f.z for f in s.fixacoes] == pytest.approx([1.2, 2.8, 4.4, 5.9]) and [f.face for f in s.fixacoes[:3]] == pytest.approx([face] * 3)
    assert all(f.parafusos and not f.travessa for f in s.fixacoes)
    # mudar as longarinas de altura leva as fixações com elas
    f = copy.deepcopy(next(x for x in e.conjuntos_metalicos if x.tipo == cj.FECHAMENTO))
    f.parametros["primeira"] = 1.40
    cm.aplicar(e, cj.lancar(e, f))
    depois = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert _das(e, depois)["BE1"].inicio[2] == pytest.approx(1.40)


def test_vai_e_volta_do_arquivo(tmp_path):
    p, e = _galpao(2)
    _escada(e)
    arq.salvar(p, tmp_path / "x.json")
    q = arq.abrir(tmp_path / "x.json").edificios[0]
    assert q.conjuntos_metalicos == e.conjuntos_metalicos and q.chapas_metalicas == e.chapas_metalicas


# --- listas ---------------------------------------------------------------------------------------------------------
def test_barra_chata_nas_listas_e_fora_do_corte():
    from estructo.aplicacoes import exportar_cnc as cnc
    _p, e = _galpao(2)
    c = _escada(e)
    f = fb.fabricacao(e)
    assert any(q.marca.startswith("EM") for q in f.marcas) and any(m.startswith("BC") for m in f.chapas.values())
    chapas = [x for q in f.marcas if hasattr(q.peca, "geometria") for _parte, x in q.peca.geometria.chapas]
    textos = {x.texto() for x in chapas if x.barra}
    s = _s(e, c)
    L = sum(math.dist(a, b) for a, b in zip(s.linha, s.linha[1:]))
    assert any(t.startswith("Barra chata 50 × 6,35, curvada, L = ") for t in textos) and any(t.startswith("Barra chata 38 × 6,35, L = ") for t in textos)
    arco = next(x for x in chapas if x.barra.startswith("50"))
    assert arco.peso == pytest.approx(7850 * L * 0.050 * 0.00635, rel=5e-3)            # o contorno das listas é de 0,1 em 0,1 mm, em 6,35 de espessura
    assert not any("curvada" in x.descricao or " × 50" in x.descricao for x in cnc.linhas(e, f=f))


# --- cargas ---------------------------------------------------------------------------------------------------------
def test_o_peso_vai_ao_pilar_e_a_escada_fica_fora_do_portico():
    from estructo.analitico.solver.snapshot import resolver_snapshot

    def reacao(p, e):
        return sum(x[2] for x in resolver_snapshot(_snap(p, e), "Permanente").reacoes.values())
    p, e = _galpao(2)
    antes = reacao(p, e)
    c = _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL)
    barras = _das(e, c)
    chapas = [x for x in e.chapas_metalicas if x.id in c.criadas.values()]
    # o vácuo da conta: área × comprimento de cada tubo, contorno × espessura de cada chapa, 77 kN/m³
    total = 77.0 * (sum(secao(b.perfil).area * b.comprimento for b in barras.values()) + sum(x.area * x.espessura / 1000 for x in chapas))
    assert gcs.pesos(e) == {e.pilares[0].id: pytest.approx(total)}
    snap = _snap(p, e)
    assert reacao(p, e) - antes == pytest.approx(total, rel=1e-3)
    assert not [x for x in snap.barras if x.origem and x.origem[0].elemento_id in c.barras.values()]
    assert gcs.em_parede(e) == [] and gcs.soltos(e) == []


# --- verificação ----------------------------------------------------------------------------------------------------
def _modelo(e, c):
    v = cj.conferir(c.tipo, c.parametros)
    s = mm.resolver(c, v, e)
    return s, v, am.montar(s, v)[0]


def test_equilibrio_do_modelo_da_escada():
    _p, e = _galpao(2)
    s, v, m = _modelo(e, _escada(e))
    nome, _g, cargas = next(x for x in am.casos(s, v, m) if x[0] == "Pessoa no degrau 5")
    (_f, r) = am.resolver(m, [cargas])
    soma = sum(x[0] for x in r.values())
    # 2,5 kN para baixo; mãos e pés: 2,5 · 0,30/1,20 = 0,625 kN para fora e para dentro, soma nula
    assert soma[2] == pytest.approx(2.5, rel=1e-6) and abs(soma[0]) < 1e-6 and abs(soma[1]) < 1e-6
    # tombamento em torno da parede: 2,5 · x do degrau − 0,625 · 1,20 de braço = 2,5 · (x + 0,30), o peso no centro do corpo
    My = sum(x[0][4] + m.nos[n][2] * x[0][0] - m.nos[n][0] * x[0][2] for n, x in r.items())
    assert abs(My) == pytest.approx(2.5 * (s.x + 0.30), rel=1e-6)


def test_degrau_pela_estatica():
    """Degrau com a pessoa no meio: os momentos na ponta e no meio somam P·L/4, com L de eixo a eixo dos montantes."""
    _p, e = _galpao(2)
    s, v, m = _modelo(e, _escada(e))
    cargas = {m.no(s.x, 0.0, 5 * s.e): (0.0, 0.0, -2.5, 0.0, 0.0, 0.0)}
    f, _r = am.resolver(m, [cargas])
    do_degrau = [k for k, (t, x) in enumerate(zip(m.tipos, m.elementos)) if t == am.DEGRAU and abs(m.nos[x.i][2] - 5 * s.e) < 1e-6]
    ponta = abs(f[0, do_degrau[0], 4])
    outra = abs(f[0, do_degrau[-1], 10])
    meio = abs(f[0, do_degrau[-1], 4])
    assert meio + (ponta + outra) / 2 == pytest.approx(2.5 * 0.51 / 4, rel=1e-6)


def test_barra_chata_plastica_a_mao():
    # 50 × 6,35 em A36: Mpl = 6,35 · 50²/4 · 250/1,1 = 0,902 kN·m em pé e 50 · 6,35²/4 = 0,1145 deitada
    # T = 0,6 · 250/1,1 · 6,35² · (50 − 6,35/3)/2 = 0,1316 kN·m
    n, mx, my, t, vr = am._Chata(0.050, 0.00635).resiste(250.0)
    assert (n, vr) == (pytest.approx(50 * 6.35 * 250 / 1.1 / 1e3), pytest.approx(0.6 * 50 * 6.35 * 250 / 1.1 / 1e3))
    assert (mx, my, t) == (pytest.approx(0.902, abs=1e-3), pytest.approx(0.1146, abs=1e-4), pytest.approx(0.1316, abs=2e-4))


def test_vertical_da_gaiola_a_mao():
    """0,5 kN no meio de uma barra vertical entre dois arcos: os momentos somam P·L/4 e a barra, 38 × 6,35 em A36, resiste a 0,0871 kN·m."""
    _p, e = _galpao(2)
    c = _escada(e)
    s, v, m = _modelo(e, c)
    fundo = max(s.barras, key=lambda b: b[0])
    z0, z1 = s.arcos[2], s.arcos[3]
    f, _r = am.resolver(m, [{m.no(fundo[0], fundo[1], (z0 + z1) / 2): (0.5, 0.0, 0.0, 0.0, 0.0, 0.0)}])
    ks = [k for k, (t, x) in enumerate(zip(m.tipos, m.elementos)) if t == am.VERTICAL and m.nos[x.i][:2] == (round(fundo[0], 5), round(fundo[1], 5))
          and z0 - 1e-6 < m.nos[x.i][2] < z1 - 1e-6]
    a, b = ks
    assert abs(f[0, b, 5] - (f[0, a, 5] - f[0, b, 11]) / 2) == pytest.approx(0.5 * (z1 - z0) / 4, rel=1e-3)
    assert am._Chata(0.038, 0.00635).resiste(250.0)[2] == pytest.approx(0.25 * 38 * 6.35 ** 2 * 250 / 1.1 / 1e6)


def test_tudo_verificado_e_o_pior_caso_no_resultado():
    _p, e = _galpao(2)
    c = _escada(e)
    faltas: dict = {}
    r = {x.nome: x for x in am.verificar(e, c, P5000, GAMAS, faltas)}
    assert set(r) == {"EM1-montante", "EM1-degrau", "EM1-fixação", "EM1-gaiola"}
    assert all(q.aproveitamento <= 1.0 for x in r.values() for q in x.verificacoes)
    nomes = {q.nome for q in r["EM1-fixação"].verificacoes}
    assert {"Solda do braço", "Flexão da placa da fixação", "Chumbadores da fixação: arrancamento"} <= nomes
    # a pessoa junto do montante num degrau entre fixações não passa do que o tubo de 33,7 × 3 aguenta em P·L/4
    q = next(x for x in r["EM1-degrau"].verificacoes if x.nome == "Flexão com força axial do degrau")
    tubo = (33.7 ** 3 - 27.7 ** 3) / 6 * 290 / 1.10 / 1e6                         # Z · fy/γa1, kN·m
    assert 0.3 < q.aproveitamento < 1.5 * 2.5 * 0.51 / 4 / tubo * 1.05
    assert [k for k in faltas if "parede em que ela se prende" in k[1]]
    # a parede do montante está nos limites da NBR 16239 e diz que atende
    assert {"Parede do montante no degrau", "Parede do montante no braço"} <= {q.nome for x in r.values() for q in x.verificacoes}
    assert not [k for k in faltas if k[1].startswith("parede do montante nas soldas")]


def test_chumbadores_a_mao():
    # um momento de 0,30 kN·m do peso com o braço de 50 mm e os chumbadores a ±50: 300/(50 + 25) = 4,0 kN num só; 1 kN puxando: + 0,5
    v = cj.conferir(cj.MARINHEIRO, {})
    x = am.na_parede((1.0, 0.0, -2.0, 0.0, 0.30, 0.0), v, secao("TQ 50 × 3,00"), 50.0, 100.0, 150.0, (2000.0, 2000.0, 200.0), aco("ASTM A36"))
    por = {q.titulo: q for q in x}
    assert por["Flexão da placa da fixação"].sd == pytest.approx(4.5)
    # b = 50 − 25 = 25; p = 87,5; t²·p·fu/(4·(b − 6)·γa1) = 9,5² · 87,5 · 400/(4 · 19 · 1,1) = 37,8 kN
    assert por["Flexão da placa da fixação"].rd == pytest.approx(9.5 ** 2 * 87.5 * 400 / (4 * (25 - 6) * 1.1) / 1e3)
    assert max(q.sd for q in x if "arrancamento" in q.titulo) == pytest.approx(4.5)


def test_peca_mudada_a_mao_nao_se_verifica():
    _p, e = _galpao(2)
    c = _escada(e)
    next(b for b in e.barras_metalicas if b.id == c.barras["DG3"]).perfil = "TC 42,20 × 3,00"
    faltas: dict = {}
    assert am.verificar(e, c, P5000, GAMAS, faltas) == []
    assert "como a macro as faz" in next(iter(faltas))[1]


def test_no_processamento_e_na_assinatura():
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _galpao(2)
    c = _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    minhas = [x for x in r.perfis if x.tipo == am.TIPO]
    assert len(minhas) == 5 and all(x.verificado for x in minhas)
    assert any("Escada marinheiro (EM1)" in a for a in r.avisos)
    antes = copy.deepcopy(gcs.lidas_pelo_calculo(e))
    c.parametros["pessoa"] = 3.0
    assert gcs.lidas_pelo_calculo(e) != antes


def test_solda_do_braco_no_montante_a_mao():
    """TQ 50 na face de 60 com parede de 3,75: a parte plana tem 60 − 4 · 3,75 = 45 mm e só há filete em cima e embaixo, a 50 mm um do outro."""
    q = np.array([1.0, 0.0, 2.0, 0.0, 0.40, 0.0])
    c = am.solda_no_montante("", q, secao("TQ 50 × 3,00"), am._plana(0.060, 0.00375), 3.0, 485.0)
    assert c.sd == pytest.approx(math.hypot(1000 / 90 + 0.40e6 / (50 * 45), 2000 / 90))
    # numa face larga o contorno todo conta, 200 mm
    c = am.solda_no_montante("", q, secao("TQ 50 × 3,00"), am._plana(0.100, 0.003), 3.0, 485.0)
    assert dict((p.simbolo, p.valor) for p in c.passos)["comprimento"] == pytest.approx(200.0)


def test_parede_do_montante_a_mao():
    """Tubo de 33,7 na face de 60 com 3 mm: β = η = 0,5617; 1/(2η) + 2/√(1 − β) + η/(1 − β) = 0,890 + 3,021 + 1,281 = 5,192; o 1,1 da NBR 16239 cancela o γa1:
    M = π/4 · 290 · 9 · 33,7 · 5,192 = 0,3587 kN·m; N = π/4 · 290 · 9 · (2η + 4·√(1 − β))/(1 − β) = 17,64 kN."""
    f = np.array([[0.0, 0.0, 0.0, 0.0, 0.3587, 0.0], [17.64, 0.0, 0.0, 0.0, 0.0, 0.0]])
    a500, tubo, poste = aco("ASTM A500 Gr. B"), secao("TC 33,70 × 3,00"), secao("TQ 60 × 3,00")
    um, dois = (am.parede_do_montante("", x[None], am.no_no_montante(tubo, a500, poste, a500, False)).sd for x in f)
    assert (um, dois) == (pytest.approx(1.0, rel=2e-3), pytest.approx(1.0, rel=2e-3))
    # com 60 % da tensão no montante, kn = 1,3 − 0,4 · 0,6/0,5617 = 0,873
    c = am.parede_do_montante("", f[:1], am.no_no_montante(tubo, a500, poste, a500, False, 0.6))
    assert c.sd == pytest.approx(1 / 0.8727, rel=3e-3)
    # montante fino reprova
    _p, e = _galpao(2)
    faltas: dict = {}
    r = {x.nome: x for x in am.verificar(e, _escada(e, montante="TR 60 × 40 × 2,00"), P5000, GAMAS, faltas)}
    assert next(q for q in r["EM1-degrau"].verificacoes if q.nome == "Parede do montante no degrau").aproveitamento > 1.0
    # a do braço passa, mas a norma pede parede de 2,5 mm: sai do resultado, e o aviso diz que não é ela que reprova
    assert not any(q.nome == "Parede do montante no braço" for q in r["EM1-fixação"].verificacoes)
    assert any("fora a conta que já reprova" in k[1] and "parede do montante no braço" in k[1] and "2,5 mm" in k[1] for k in faltas)


def test_parede_do_montante_com_exemplo_publicado():
    """Só a força axial: D. J. R. Pereira, dissertação, UFOP, 2018, Tabelas 4.2 e 6.2. Tubo redondo de 38 mm na face de 120 × 3,0 mm, fy 363 MPa: 14,79 kN pela NBR 16239,
    sem o γn = 1,1 que ela manda dividir acima de 350 MPa (6.1.2 g) e que aqui entra."""
    no = nt.NoT(120.0, 120.0, 3.0, 363.0, 38.0, 38.0, 3.0, 363.0, True)
    assert nt.resistencias(no)[0] == pytest.approx(14.79 / 1.10, rel=1e-3)


def test_parafusos_da_travessa_pela_estatica():
    """Num pilar, os dois parafusos seguram a travessa como um binário vertical: nenhum recebe giro no plano da face."""
    _p, e = _galpao(2)
    s, v, m = _modelo(e, _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL))
    y = s.y
    _f, r = am.resolver(m, [{m.no(s.x, y, s.fixacoes[1].z): (0.0, 0.0, -2.0, 0.0, 0.0, 0.0)}])
    assert max(abs(x[0][3]) for x in r.values()) < 1e-9
    # em volta do eixo x da escada: Σ Fz · y dos parafusos equilibra 2,0 · y, com as forças de lado vezes as alturas
    giro = sum(x[0][2] * m.nos[n][1] - x[0][1] * m.nos[n][2] for n, x in r.items())
    assert giro == pytest.approx(2.0 * y, rel=1e-6)


@pytest.mark.parametrize("passa", [1.10, 0.0])
def test_o_peso_fora_do_eixo_entra_em_todo_degrau(passa):
    """Em qualquer degrau, mãos, pés e momento somam P · 0,30 = 0,75 kN·m em volta do pé, e nenhuma força horizontal sobra."""
    _p, e = _galpao(2)
    s, v, m = _modelo(e, _escada(e, passa=passa))
    for nome, _g, cargas in am.casos(s, v, m):
        if nome.startswith("Pessoa no degrau") and "montante" not in nome:
            z = int(nome.split()[-1]) * s.e
            assert sum(q[4] + q[0] * (m.nos[n][2] - z) for n, q in cargas.items()) == pytest.approx(2.5 * 0.30, abs=2e-5)
            assert sum(q[0] for q in cargas.values()) == pytest.approx(0.0, abs=1e-9)
    assert any("1,10" in a for a in s.avisos) is (passa < 1.0)


def test_a_copia_e_a_movida_pesam_onde_estao():
    _p, e = _galpao(2)                                       # P1 em (0, 0) e P2 em (12, 0) ou adiante, no mesmo alinhamento
    c = _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL)
    antes = gcs.pesos(e)
    (origem, total), = antes.items()
    outro = next(q for q in e.pilares if q.id != origem and q.y == 0.0)
    ids = [*c.barras.values()]
    cm.aplicar(e, cm.copiar(e, ids, outro.x, 0.0))
    assert gcs.pesos(e) == {origem: pytest.approx(total), outro.id: pytest.approx(total)}
    cm.aplicar(e, cm.mover(e, ids, 3.0, 0.0))                # longe de qualquer perfil
    assert gcs.pesos(e) == {outro.id: pytest.approx(total)}
    assert {b.id for b in gcs.soltos(e)} == set(ids)


def test_degrau_quadrado_mais_largo_que_a_face_perde_solda():
    """TQ 80 num montante de 60 × 4,75: sobram 60 − 19 = 41 mm planos, com filete em cima e embaixo. Com 5,5 kN num degrau, a perna mínima, de
    3 mm (457,3 N/mm), não passaria; a de 6 mm, que conta inteira (MET.29r), resiste a 914,5."""
    _p, e = _galpao(2)
    c = _escada(e, degrau="TQ 80 × 3,00", montante="TQ 60 × 4,75", pessoa=5.5)
    q = next(q for x in am.verificar(e, c, P5000, GAMAS, {}) if x.nome == "EM1-degrau" for q in x.verificacoes if q.nome == "Solda do degrau")
    assert q.solicitante > 457.3 and q.resistente == pytest.approx(914.5, abs=0.1)
    assert next(p.valor for p in q.passos if p.simbolo == "comprimento") == pytest.approx(82.0)


@pytest.mark.parametrize("degrau, montante, cabe", [("TC 33,70 × 3,00", "TQ 60 × 3,75", True),      # 33,7 + 2 · 3 = 39,7 em 60 − 15 = 45
                                                    ("TC 42,20 × 3,00", "TQ 50 × 4,75", False)])    # 48,2 em 50 − 19 = 31
def test_degrau_redondo_tem_de_caber_na_face_plana(degrau, montante, cabe):
    _p, e = _galpao(2)
    if cabe:
        _escada(e, degrau=degrau, montante=montante)
        return
    with pytest.raises(cm.ComandoRecusado, match="não cabe na parte plana"):
        _escada(e, degrau=degrau, montante=montante)
