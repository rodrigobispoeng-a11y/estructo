"""D-2623 (VI.11d2s8): o FAVt de cada pórtico (principal, transição enrijecida e VTN) no 0,95·γz do vento, como o TQS.

Oráculo à mão no pilar em balanço de `test_estabilidade_favt` (Timoshenko e Gere, Mechanics of Materials: força na ponta
u = F·L³/(3EI), momento na ponta u = M·L²/(2EI)). O pórtico auxiliar só muda os casos verticais; aqui, com a inércia × k
neles, o deslocamento do caso Permanente vira u_M/k e o do vento continua u_F:
    M1 = ψ·F·L;  M2 = P·(ψ·u_F + 0,75·u_M/k);  FAVt = máx(γz do caso; 1/(1 − (1,4/1,1)·M2/M1)).
Com P = 200, M = 5, F = 10: u_F = 0,0095267 m, u_M = 0,0023817 m; ψ = 0,6:
    principal: M2 = 200·(0,0057160 + 0,0017863) = 1,50046; M1 = 18 → 1/(1 − 0,106093) = 1,11868 → 0,95·FAVt = 1,06275
    k = 4:     M2 = 200·(0,0057160 + 0,0004466) = 1,23252 → 1/(1 − 0,087148) = 1,09547 → até 1,1 não majora (15.5.3)
Leituras do TQS (PORALF da EST-OP-TRANS-16, vento a 270°): MultH 1,110/1,109 nas combinações dos casos principais (transição
× MULETR) e 1,124/1,117 nas do VTN: o fator é de cada pórtico.
"""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import estabilidade as es
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import segunda_ordem as so
from test_estabilidade_favt import COMB, EI, G, L, _modelo

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")

P, M, F = 200.0, 5.0, 10.0
U_F, U_M = F * L ** 3 / (3 * EI), M * L ** 2 / (2 * EI)


def _favt(k: float, p: float = P) -> float:
    gz_caso = 1 / (1 - G * p * U_F / (F * L))
    return max(gz_caso, 1 / (1 - G * p * (0.6 * U_F + 0.75 * U_M / k) / (0.6 * F * L)))


def _auxiliar(s, r, k: float):
    """(snapshot, resultados) com o caso vertical resolvido com a inércia × k (o M dele ÷ k dá o mesmo u_M/k) e o do vento
    igual, como `pilares_nascendo.resolver_enrijecido`."""
    s2 = ct.com_hash(replace(s, cargas_nodais=tuple(replace(c, momento=tuple(m / k for m in c.momento))
                                                    if c.caso == "Permanente" else c for c in s.cargas_nodais)))
    r2 = cm.resolver_casos(s2)
    return s2, {"Permanente": r2["Permanente"], "Vento 0°": replace(r["Vento 0°"], hash_snapshot=s2.hash)}


def _portico(k_enrijecido=None, k_vtn=None, p=P):
    s, r = _modelo(P=p, M=M, F=F)
    port = pm.PorticoResolvido((s, r, [COMB], []))
    if k_enrijecido:
        port.enrijecido = _auxiliar(s, r, k_enrijecido)
    if k_vtn:
        port.vtn = _auxiliar(s, r, k_vtn)
    return port


@pytest.fixture
def obra(monkeypatch):
    """Projeto só com o que a 2ª ordem lê: γq = 1,4 e os critérios no padrão."""
    monkeypatch.setattr(cm, "coeficientes_do_projeto", lambda _p, _e: (SimpleNamespace(gama_q=1.4), None))
    return SimpleNamespace(criterios=[]), SimpleNamespace(id="ed", norma="NBR 6118:2023", pilares=[])


def test_contas_a_mao_do_cabecalho():
    assert _favt(1) == pytest.approx(1.11868, abs=1e-4)
    assert _favt(4) == pytest.approx(1.09547, abs=1e-4)


@pytest.mark.norma("NBR 6118", "15.7.2")
def test_favt_de_cada_portico(obra):
    proj, ed = obra
    port = _portico(k_enrijecido=4, k_vtn=0.5)
    s, r, *_ = port
    principal = es.favt_do_projeto(proj, ed, s, r, cache=es.cache_do_portico(port))
    assert principal(COMB)[0] == pytest.approx(_favt(1), rel=1e-9)
    assert es.favt_do_auxiliar(proj, ed, port, "enrijecido")(COMB)[0] == pytest.approx(_favt(4), rel=1e-9)
    assert es.favt_do_auxiliar(proj, ed, port, "vtn")(COMB)[0] == pytest.approx(_favt(0.5), rel=1e-9)
    # o γz do caso simples (só vento) é um só: o dos auxiliares é o do principal
    cache = getattr(port, es.CACHE_FAVT)
    assert cache["vtn"]["Vento 0°"] is cache[""]["Vento 0°"] is cache["enrijecido"]["Vento 0°"]
    assert es.favt_do_auxiliar(proj, ed, _portico(), "vtn") is None              # sem o pórtico


@pytest.mark.norma("NBR 6118", "15.7.2")
def test_vigas_com_o_fator_de_cada_portico(obra):
    proj, ed = obra
    port = _portico(k_enrijecido=4, k_vtn=0.5)
    assert so.do_projeto(proj, ed, port)["ELU1"].fator == pytest.approx(0.95 * _favt(1), rel=1e-9)
    aux = so.dos_auxiliares(proj, ed, port)
    assert aux["enrijecido"]["ELU1"].fator == 1.0                                 # 1,0955 ≤ 1,1: nós fixos
    assert aux["vtn"]["ELU1"].fator == pytest.approx(0.95 * _favt(0.5), rel=1e-9)
    assert so.dos_auxiliares(proj, ed, port) is aux                               # uma conta por pórtico


@pytest.mark.norma("NBR 6118", "15.7.2")
def test_pilares_e_fundacoes_com_o_fator_de_cada_portico(obra):
    proj, ed = obra
    port = _portico(k_enrijecido=4, k_vtn=0.5)
    s, r, combs, _ = port
    mapa, _res, _av = pm.segunda_ordem_do_projeto(proj, ed, s, r, combs, portico=port)

    def fator(par):
        return dict(par[0].parcelas)["Vento 0°"] / 0.84
    avisos = []
    for qual, esperado in (("enrijecido", 1.0), ("vtn", 0.95 * _favt(0.5))):
        m = pm.mapa_do_auxiliar(proj, ed, port, qual, combs, mapa, avisos)
        assert fator(m["ELU1"]) == pytest.approx(esperado, rel=1e-9)
        assert dict(m["ELU1"][0].parcelas)["Permanente"] == 1.4
    assert fator(mapa["ELU1"]) == pytest.approx(0.95 * _favt(1), rel=1e-9) and avisos == []
    # fundação: momento na base = 1,4·M' + 0,84·fator·F·L, com o fator do pórtico de cada linha
    _todas, acoes = pm.acoes_das_fundacoes(proj, ed, port, s, r, combs, mapa, avisos)
    for nome, k, f in ((f"ELU1{pm.SUFIXO_ENRIJECIDO}", 4, 1.0), ("ELU1 (VTN)", 0.5, 0.95 * _favt(0.5))):
        (e,) = acoes[nome].values()
        assert max(abs(e.Mx), abs(e.My)) == pytest.approx(1.4 * M / k + 0.84 * f * F * L, rel=1e-6)


def test_criterio_desligado_volta_ao_fator_do_principal(obra):
    from estructo.modelo import Criterio
    proj, ed = obra
    proj.criterios.append(Criterio("favt_por_portico", 0.0, "edifício", ed.id))
    port = _portico(k_enrijecido=4)
    s, r, combs, _ = port
    assert so.dos_auxiliares(proj, ed, port) == {}
    mapa, _res, _av = pm.segunda_ordem_do_projeto(proj, ed, s, r, combs, portico=port)
    assert pm.mapa_do_auxiliar(proj, ed, port, "enrijecido", combs, mapa, []) is mapa


def test_p_delta_e_favt_acima_do_limite(obra):
    """A combinação do P-Δ (casos só do principal) fica como está. O FAVt do pórtico acima de 1,3 com o do principal até 1,3
    majora mesmo assim, com aviso: recusar tiraria a combinação da envoltória."""
    proj, ed = obra
    port = _portico(k_vtn=0.1)
    s, r, combs, _ = port
    pdelta = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("ELU1|Vento 0° P-Δ", 0.84)))
    mapa = {"ELU1": (pdelta, 1.2)}
    assert pm.mapa_do_auxiliar(proj, ed, port, "vtn", combs, mapa, [])["ELU1"] == (pdelta, 1.2)
    mapa, _res, _av = pm.segunda_ordem_do_projeto(proj, ed, s, r, combs, portico=port)
    assert _favt(0.1) > 1.3 > _favt(1)
    avisos = []
    c, valor = pm.mapa_do_auxiliar(proj, ed, port, "vtn", combs, mapa, avisos)["ELU1"]
    assert valor == pytest.approx(_favt(0.1), rel=1e-9)
    assert dict(c.parcelas)["Vento 0°"] == pytest.approx(0.84 * 0.95 * _favt(0.1), rel=1e-9)
    assert any("D-2623" in a and "VTN" in a for a in avisos)


@pytest.mark.norma("NBR 6118", "15.5.3")
def test_favt_por_partes_igual_a_conta_inteira():
    """O M2 por superposição (vento × ψ + verticais projetadas na direção) contra `desaprumo.gama_z` direto, em oito
    direções de vento no pilar 20 × 60 com momento nas duas direções; as verticais só se calculam em duas."""
    import math
    s, _ = _modelo(P=P, M=M, F=F)
    topo = max(s.nos, key=lambda n: n.z).id
    angulos = (90, 270, 0, 180, 30, 45, 210, 300)
    casos = (s.casos[0],) + tuple(ct.CasoAnalise(f"Vento {a}°", "ELU_horizontal", "teste", tipo=cb.VENTO) for a in angulos)
    nodais = (ct.CargaNodal("P", "Permanente", topo, (0.0, 0.0, -P), (-3.0, M, 0.0), ()),) + tuple(
        ct.CargaNodal(f"F{a}", f"Vento {a}°", topo, (F * math.cos(math.radians(a)), F * math.sin(math.radians(a)), 0.0),
                      (0.0, 0.0, 0.0), ()) for a in angulos)
    s = ct.com_hash(replace(s, casos=casos, cargas_nodais=nodais))
    r = cm.resolver_casos(s)
    cache = {}
    for a in angulos:
        for f in (0.84, 1.4):
            c = cm.CombinacaoAnalise("ELU", cb.ELU, (("Permanente", 1.4), (f"Vento {a}°", f)))
            gk = es.favt_da_combinacao(s, r, c, 1.4, None, cache)[5]
            car = cm.CombinacaoAnalise("K", cb.ELU, (("Permanente", 1.0), (f"Vento {a}°", f / 1.4)))
            g = dp.gama_z(s, r, car, deslocamentos=replace(car, parcelas=(("Permanente", 0.75), (f"Vento {a}°", f / 1.4))))
            assert gk.m1 == pytest.approx(g.m1, rel=1e-12)
            assert gk.delta_m == pytest.approx(g.delta_m, rel=1e-9)
            assert gk.valor == pytest.approx(g.valor, rel=1e-9)
    [verticais] = [v for k, v in cache.items() if isinstance(k, tuple) and k[0] == "verticais"]
    assert len(verticais) == 2


def test_pickle_do_portico_sem_as_contas_parciais(obra):
    import pickle
    proj, ed = obra
    port = _portico(k_vtn=0.5)
    antes = pickle.dumps(port, protocol=5)
    es.favt_do_projeto(proj, ed, port[0], port[1], cache=es.cache_do_portico(port))(COMB)
    volta = pickle.loads(pickle.dumps(port, protocol=5))
    assert getattr(port, es.CACHE_FAVT)[""] and not hasattr(volta, es.CACHE_FAVT)
    assert volta.vtn[0] == port.vtn[0] and tuple(volta)[2] == port[2]
    assert not hasattr(pickle.loads(antes), es.CACHE_FAVT)


def test_favt_nao_aplicavel_fica_com_o_fator_do_principal(obra):
    """k = 0,02: M2/M1 passa de 1,1/1,4 e o FAVt do VTN não se aplica. O vento não pode ficar menor que o do principal, nas vigas
    e nos pilares, e os dois avisam."""
    proj, ed = obra
    assert G * P * (0.6 * U_F + 0.75 * U_M / 0.02) / (0.6 * F * L) > 1.0
    port = _portico(k_vtn=0.02)
    s, r, combs, _ = port
    esperado = 0.95 * _favt(1)
    aux = so.dos_auxiliares(proj, ed, port)
    assert aux["vtn"]["ELU1"].fator == pytest.approx(esperado, rel=1e-9)
    [aviso] = so.avisos_dos_auxiliares(aux)
    assert aviso.startswith("VTN: ") and "D-2623" in aviso
    mapa, _res, _av = pm.segunda_ordem_do_projeto(proj, ed, s, r, combs, portico=port)
    avisos = []
    c, _v = pm.mapa_do_auxiliar(proj, ed, port, "vtn", combs, mapa, avisos)["ELU1"]
    assert dict(c.parcelas)["Vento 0°"] == pytest.approx(0.84 * esperado, rel=1e-9) and len(avisos) == 1


def test_viga_avisa_o_favt_do_portico_acima_do_limite(obra):
    proj, ed = obra
    assert _favt(0.1) > 1.3
    [aviso] = so.avisos_dos_auxiliares(so.dos_auxiliares(proj, ed, _portico(k_enrijecido=4, k_vtn=0.1)))
    assert aviso.startswith("VTN: ") and "ELU1" in aviso
    assert so.avisos_dos_auxiliares(so.dos_auxiliares(proj, ed, _portico(k_enrijecido=4, k_vtn=0.5))) == ()


def test_fatores_das_vigas_com_os_indices_de_um_portico_por_vez(obra, monkeypatch):
    """PG.68 (OBRA-7: ~1 GB de índices por pórtico): os fatores de cada pórtico são os das contas à mão, e os índices de um
    pórtico grande saem antes de o seguinte ser lido."""
    from estructo.aplicacoes import portico_em_etapas as pe
    proj, ed = obra
    port = _portico(k_enrijecido=4, k_vtn=0.5)
    monkeypatch.setattr(pe, "grande", lambda _s: True)

    def com_indices(snap):
        return any(k not in snap.__dataclass_fields__ for k in snap.__dict__)
    assert so.do_projeto(proj, ed, port)[COMB.nome].valor == pytest.approx(_favt(1), rel=1e-9)
    assert com_indices(port[0])
    vistos, original = [], es.favt_do_auxiliar

    def favt_do_auxiliar(projeto, edificio, p, qual):
        vistos.append((qual, com_indices(p[0]), com_indices(p.enrijecido[0])))
        return original(projeto, edificio, p, qual)
    monkeypatch.setattr(es, "favt_do_auxiliar", favt_do_auxiliar)
    saida = so.dos_auxiliares(proj, ed, port)
    assert vistos == [("enrijecido", False, True), ("vtn", False, False)] and not com_indices(port.vtn[0])
    assert saida["enrijecido"][COMB.nome].valor == pytest.approx(_favt(4), rel=1e-9)
    assert saida["vtn"][COMB.nome].valor == pytest.approx(_favt(0.5), rel=1e-9)
