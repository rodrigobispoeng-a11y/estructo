"""PRE.6j (25/12/2026, D-2975): nas cargas depois da solidarização, o vão da viga pré-moldada vai até o pilar.

Oráculos à mão, com a geometria da PRE.6b: pilares de 40 × 40 em x = 0 e 8 m, consolos de 40 cm, a peça assenta a 0,4667 m do eixo.
O peso próprio (3 kN/m) entra antes da solidarização: vão de 8 − 2 · 0,4667 = 7,0667 m, e o pilar recebe R · 0,4667. Uma carga
permanente de 10 kN/m entra depois: com a ligação articulada, M = 10 · 8²/8 = 80 kN·m no meio e nenhum momento no pilar.
"""
import copy

import pytest

from estructo.analitico import cargas, combinacoes as can, els_grelha as eg, grelha, portico as pt, transferencia
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo import criterios as cr
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo import pre_moldado as pm
from estructo.vigas import diagramas as dg
from tests.test_apoio_rigido_pre6b import E, W, _barras, _com_laje, _criterio, _lig, _momentos_nos_pilares, _processada, _rigidas, _snaps
from tests.test_apoio_viga_pre5b import com_consolos
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo

CHAVE = "pre_moldados_solidarizada_no_consolo"
Q, L = 10.0, 8.0
VAO = L - 2 * E


def _viga(fator=0.0, no_consolo=False, ligacao=el.SOLIDARIZADA):
    p, e, v = com_consolos()
    v.capa_ligacao = ligacao
    v.cargas.append(el.CargaAplicada("Permanente", Q))
    _criterio(p, e, "pre_moldados_engaste_vigas", fator)
    _criterio(p, e, CHAVE, no_consolo)
    return p, e, v


def _momento(snap, r, barras, s):
    """M (positivo o que traciona embaixo) na abscissa `s` da viga ao longo de x."""
    b = next(x for x in barras if x.origem[0].intervalo[0] - 1e-6 <= s <= x.origem[0].intervalo[1] + 1e-6)
    x0 = snap.no(b.no_i).x + (snap.offset(b.offset_i).vetor[0] if b.offset_i else 0.0)
    return -can.esforcos_na_estacao(snap, r, can.Estacao(b.id, s - x0, "esq"))[4]


def _no_pilar(snap, r, pilar_id):
    """O momento que os lances do pilar equilibram no nó do piso, no plano da viga (pórtico)."""
    m = 0.0
    for b in snap.barras:
        if b.origem and b.origem[0].elemento_id == pilar_id and b.origem[0].motivo == "lance_pilar":
            for k, no in ((3, b.no_i), (9, b.no_j)):
                if abs(snap.no(no).z - 4.0) < 1e-6:
                    m += sum(r.esforcos[b.id][k + n] * r.eixos[b.id][n][1] for n in range(3))
    return m


# --- o critério -----------------------------------------------------------------------------------------------------
def test_desligado_de_fabrica():
    c = cr.POR_CHAVE[CHAVE]
    assert c.padrao is False and c.tipo == "sim/não"


@pytest.mark.parametrize("ligacao, no_consolo, vai", ((el.SOLIDARIZADA, False, True), (el.SOLIDARIZADA, True, False), (el.SOLTA, False, False),
                                                      (el.NA_MONTAGEM, False, True)))
def test_so_a_viga_solidarizada_vai_ate_o_pilar(ligacao, no_consolo, vai):
    p, e, v = _viga(ligacao=ligacao, no_consolo=no_consolo)
    assert [a[lig.ATE_O_PILAR] for a in _lig(p, e, v)] == [vai, vai]


def test_na_aba_e_no_topo_continua_como_estava():
    from tests.test_apoio_viga_pre5c import T_INV, planta
    from tests.test_peca_pre_moldada_pre4 import portico
    p, e, v = planta(**T_INV)
    v.capa_ligacao = el.SOLIDARIZADA
    assert not any(a[lig.ATE_O_PILAR] for a in _lig(p, e, v))
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0), (16.0, 0.0)))
    for q in e.pilares:
        q.desnivel_topo = 0.61
    e.pavimentos[1].vigas[0].capa_ligacao = el.SOLIDARIZADA
    assert not any(a[lig.ATE_O_PILAR] for a in _lig(p, e, e.pavimentos[1].vigas[0]))


@pytest.mark.parametrize("tipo, ligacao", (("pré-moldada", el.SOLTA), ("moldada", el.SOLIDARIZADA)))
def test_nao_solidarizada_e_moldada_no_local_nao_mudam(tipo, ligacao):
    """O modelo analítico é o mesmo, barra por barra e carga por carga, com o critério ligado e desligado."""
    modelos = []
    p, e, _v = _viga(ligacao=ligacao)
    if tipo == "moldada":
        e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    for no_consolo in (False, True):
        _criterio(p, e, CHAVE, no_consolo)
        modelos.append([(s.nos, s.barras, s.cargas, s.cargas_concentradas, s.casos) for s in _snaps(p, e)])
    assert modelos[0] == modelos[1]


# --- vão e excentricidade -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("qual", ("pórtico", "grelha"))
def test_antes_da_solidarizacao_no_consolo_e_depois_ate_o_pilar(qual):
    p, e, v = _viga()
    s, g = _snaps(p, e)
    snap = s if qual == "pórtico" else g
    barras = _barras(snap, v)
    assert barras[0].origem[0].intervalo[0] == 0.0 and barras[-1].origem[0].intervalo[1] == L
    peso, depois = (ss.resolver_snapshot(snap, c) for c in ("PP", "Permanente"))
    assert _momento(snap, peso, barras, 4.0) == pytest.approx(W * VAO ** 2 / 8, rel=2e-3)
    assert _momento(snap, depois, barras, 4.0) == pytest.approx(Q * L ** 2 / 8, rel=2e-3)
    assert abs(_momento(snap, depois, barras, 0.0)) < 1e-3
    assert _momento(snap, depois, barras, E) == pytest.approx(Q * E * (L - E) / 2, rel=2e-3)
    rigidas = _rigidas(snap, v)
    assert len(rigidas) == 2
    for x in rigidas:                       # o consolo leva R · e do peso, e nada do que vem depois
        assert max(abs(peso.esforcos[x.id][k]) for k in (4, 10)) == pytest.approx(W * L / 2 * E, rel=1e-3)
        assert max(map(abs, depois.esforcos[x.id])) < 1e-3
    if qual == "pórtico":
        assert abs(_no_pilar(snap, peso, e.pilares[0].id)) == pytest.approx(W * L / 2 * E, rel=1e-3)
        assert abs(_no_pilar(snap, depois, e.pilares[0].id)) < 1e-3
    assert sum(z[2] for z in depois.reacoes.values()) == pytest.approx(Q * L, rel=1e-6)


@pytest.mark.parametrize("qual", (0, 1))
@pytest.mark.parametrize("fator", (0.0, 0.7))
def test_o_peso_proprio_nao_muda_com_o_criterio(qual, fator):
    pilar, meio = [], []
    for no_consolo in (False, True):
        p, e, v = _viga(fator, no_consolo)
        snap = _snaps(p, e)[qual]
        r = ss.resolver_snapshot(snap, "PP")
        meio.append(_momento(snap, r, _barras(snap, v), 4.0))
        pilar.append(sorted(abs(z[4]) for z in r.reacoes.values()) if qual == 0 else [0.0])
    assert meio[0] == pytest.approx(meio[1], rel=1e-3)
    assert pilar[0] == pytest.approx(pilar[1], rel=1e-3)


@pytest.mark.parametrize("qual", (0, 1))
def test_com_engaste_o_vao_livre_e_o_de_eixo_a_eixo(qual):
    """Equilíbrio do vão: M no meio + média dos negativos nos eixos = q · L²/8, com L = 8 m."""
    p, e, v = _viga(0.7)
    snap = _snaps(p, e)[qual]
    barras, r = _barras(snap, v), ss.resolver_snapshot(snap, "Permanente")
    pontas = [_momento(snap, r, barras, s) for s in (0.0, L)]
    assert max(pontas) < -5.0
    assert _momento(snap, r, barras, 4.0) - sum(pontas) / 2 == pytest.approx(Q * L ** 2 / 8, rel=2e-3)


def test_na_grelha_o_engaste_e_a_fracao_do_elastico():
    """Fator f na grelha: M na ponta = f · M da ligação contínua (AT.2c), agora no eixo do pilar."""
    pontas = []
    for f in (0.7, 1.0):
        p, e, v = _viga(f)
        g = _snaps(p, e)[1]
        pontas.append(_momento(g, ss.resolver_snapshot(g, "Permanente"), _barras(g, v), 0.0))
    assert pontas[0] == pytest.approx(0.7 * pontas[1], rel=1e-3) and pontas[1] < -5.0


@pytest.mark.parametrize("qual", (0, 1))
def test_negativo_no_pilar_do_meio(qual):
    """Dois vãos de 8 m, contínuos no P2 e articulados nas pontas: M = −q · L²/8 = −80 kN·m no eixo do P2, que por simetria não gira."""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)), ligacao=el.SOLIDARIZADA)
    v = e.pavimentos[1].vigas[0]
    v.cargas.append(el.CargaAplicada("Permanente", Q))
    v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 16.0, "lado": "fim", "flexao": 0.0}]
    _criterio(p, e, "pre_moldados_engaste_vigas", 1.0)
    snap = _snaps(p, e)[qual]
    barras = _barras(snap, v)
    depois, peso = (ss.resolver_snapshot(snap, c) for c in ("Permanente", "PP"))
    assert _momento(snap, depois, barras, 8.0) == pytest.approx(-Q * L ** 2 / 8, rel=5e-3)
    assert _momento(snap, peso, barras, 4.0) == pytest.approx(W * VAO ** 2 / 8, rel=5e-3)


def test_solidarizada_na_montagem_vai_ao_pilar_em_todas_as_cargas():
    p, e, v = _viga(ligacao=el.NA_MONTAGEM)
    for snap in _snaps(p, e):
        assert not any(c.articulado for c in snap.casos)
        r = ss.resolver_snapshot(snap, "PP")
        assert _momento(snap, r, _barras(snap, v), 4.0) == pytest.approx(W * L ** 2 / 8, rel=2e-3)


def test_uma_ponta_no_consolo_e_a_outra_no_topo():
    """O P2 termina sob a viga, que assenta no eixo dele: depois da solidarização o vão é o de 8 m; antes, 7,5333 m."""
    p, e, v = _viga()
    e.pavimentos[1].consolos.pop()
    p2 = e.pilares[1]
    p2.morre_pavimento_id, p2.desnivel_topo = e.pavimentos[1].id, 0.61
    el.sincronizar_lances(e, p2)
    from estructo.aplicacoes import consolos_do_modelo as cdm
    c1, = cdm.calcular(p, e, {})            # 1,4 · (3 · (0,4667 + 7,5333/2) + 10 · 8/2) = 73,78
    assert c1.reacao == pytest.approx(73.78, rel=1e-3)
    s, _g = _snaps(p, e)
    barras = _barras(s, v)
    x, vao = 4.0, L - E
    depois, peso = (ss.resolver_snapshot(s, c) for c in ("Permanente", "PP"))
    assert _momento(s, depois, barras, x) == pytest.approx(Q * L ** 2 / 8, rel=5e-3)
    assert _momento(s, peso, barras, x) == pytest.approx(W * (x - E) * (vao - (x - E)) / 2, rel=5e-3)


# --- diagramas, consolo e peça --------------------------------------------------------------------------------------
def test_diagrama_soma_as_duas_etapas():
    """1,4 · (PP no vão de 7,0667 m + permanente no de 8 m). Entre o ponto de apoio e o eixo, o peso guarda a reação da peça (D-2838) e a
    permanente segue até o pilar: em x = 0,3, V = 1,4 · (12 + 10 · 3,7) = 68,6 e M = 1,4 · 10 · 0,3 · 7,7/2 = 16,17."""
    p, e, v = _viga()
    d = dg.montar(_processada(p, e), v.id)
    corte = next(c for c in d.grandezas["V"].curvas if c.tipo == "ELU")
    m = next(c for c in d.grandezas["M"].curvas if c.combinacao == corte.combinacao)
    assert m.valor(4.0) == pytest.approx(1.4 * (W * VAO ** 2 / 8 + Q * L ** 2 / 8), rel=2e-3)
    assert corte.valor(0.001) == pytest.approx(1.4 * (12.0 + 40.0), rel=2e-3) and corte.valor(7.999) == pytest.approx(-72.8, rel=2e-3)
    assert corte.valor(0.3) == pytest.approx(1.4 * (12.0 + 37.0), rel=5e-3)
    assert m.valor(0.3) == pytest.approx(16.17, rel=0.02) and abs(m.valor(0.0)) < 1e-2


@pytest.mark.parametrize("fator", (0.0, 0.7))
def test_o_consolo_leva_a_reacao_inteira(fator):
    """A favor da segurança, o consolo segue com todas as cargas: 1,4 · 13 · 8/2 = 72,8 kN, com o critério ligado ou não."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    for no_consolo in (False, True):
        p, e, _v = _viga(fator, no_consolo)
        assert [x.reacao for x in cdm.calcular(p, e, {})] == [pytest.approx(72.8, rel=2e-3)] * 2


def test_carga_no_centro_do_pilar_nao_vai_ao_consolo():
    from estructo.aplicacoes import consolos_do_modelo as cdm
    reacoes = []
    for fz in (0.0, 500.0):
        p, e, _v = _viga()
        e.pavimentos[1].cargas_pontuais += [el.CargaPontual(pontos=[(x, 0.0)], permanente=[0.0, 0.0, fz, 0.0, 0.0]) for x in (0.0, L)]
        reacoes.append([x.reacao for x in cdm.calcular(p, e, {})])
    assert reacoes[1] == pytest.approx(reacoes[0], rel=1e-6)


def test_a_peca_e_armada_com_o_momento_das_duas_etapas():
    from estructo.aplicacoes import viga_pre_moldada_armadura as va
    p, e, v = _viga()
    proc = _processada(p, e)
    armadas, avisos, _t = va.armar_vigas(p, e, {v.id: (proc, proc.vigas[v.id])})
    assert not [a for a in avisos if "biapoiadas" in a]
    assert armadas[0].armada.msd == pytest.approx(1.4 * (W * VAO ** 2 / 8 + Q * L ** 2 / 8), rel=5e-3)


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_a_ponta_da_peca_leva_a_mesma_reacao_do_consolo(modelo):
    """Com laje: o cortante no eixo do apoio, que arma a ponta, não fica abaixo do que se tem com o critério ligado, nem da reação no consolo
    além da folga da malha."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    cortes = []
    for no_consolo in (True, False):
        p, e, v = _com_laje()
        for x in e.pavimentos[1].vigas:
            x.capa_ligacao = el.SOLIDARIZADA
        _criterio(p, e, CHAVE, no_consolo)
        e.pavimentos[1].lajes[0].cargas.append(el.CargaAplicada("Permanente", 4.0))
        e.modelo_estrutural = modelo
        proc = _processada(p, e)
        curvas = [c for c in dg.montar(proc, v.id).grandezas["V"].curvas if c.tipo == "ELU"]
        cortes.append([max(abs(c.valores[k]) for c in curvas) for k in (0, -1)])
        consolos = [x.reacao for x in cdm.calcular(p, e, {e.pavimentos[1].id: proc})[:2]]
        assert all(c >= 0.98 * r for c, r in zip(cortes[-1], consolos))
    assert all(b >= 0.98 * a for a, b in zip(*cortes))


@pytest.mark.parametrize("fora", (0.05, 0.10))
def test_viga_fora_do_centro_do_pilar_nao_ganha_torcao(fora):
    p, e, v = _viga()
    v.pontos = [(0.0, fora), (L, fora)]
    s, _g = _snaps(p, e)
    barras = _barras(s, v)
    for caso, momento in (("Permanente", Q * L ** 2 / 8), ("PP", W * VAO ** 2 / 8)):
        r = ss.resolver_snapshot(s, caso)
        assert max(abs(r.esforcos[b.id][3]) for b in barras) < 1e-3
        assert _momento(s, r, barras, 4.0) == pytest.approx(momento, rel=2e-3)


def test_flecha_na_grelha_nao_linear_com_o_vao_ate_o_pilar():
    """Numa resolução só, com a ligação articulada no eixo do pilar: a = 5 · p · L⁴/(384 · E · I) com p = 13 kN/m e L = 8 m, sem fissuração."""
    p, e, v = _viga(0.7)
    g = _snaps(p, e)[1]
    comb = can.CombinacaoAnalise("QP", "quase permanente", (("PP", 1.0), ("Permanente", 1.0)))
    s = eg._caso_da_combinacao(g, comb)
    r = ss.resolver_snapshot(s, "QP")
    barras = _barras(s, v)
    b = next(x for x in barras if x.origem[0].intervalo[1] == pytest.approx(4.0, abs=1e-4))
    ei = r.modulos[b.material_id][0] * next(x for x in s.secoes if x.id == b.secao_id).iy
    assert -r.deslocamentos[b.no_j][2] == pytest.approx(5 * 13.0 * L ** 4 / (384 * ei), rel=0.02)


# --- com laje, nos dois modelos do pórtico --------------------------------------------------------------------------
@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_com_laje_nada_se_perde_e_so_o_peso_e_excentrico(modelo):
    """Vigas 48 kN e laje 139,2 kN no peso; 4 kN/m² na laje depois, 4 · 8 · 5,8 a 6 m (até o eixo das vigas) = 185,6 a 192 kN."""
    momentos = []
    for q in (0.0, 4.0):
        p, e, v = _com_laje()
        for x in e.pavimentos[1].vigas:
            x.capa_ligacao = el.SOLIDARIZADA
        e.modelo_estrutural = modelo
        if q:
            e.pavimentos[1].lajes[0].cargas.append(el.CargaAplicada("Permanente", q))
        t = transferencia.transferir_edificio(p, e, cargas.carregar_portico(p, e, pt.gerar(p, e))).portico
        so_viga = cargas.carregar_portico(p, e, pt.gerar(p, e))
        pilares = sum(z[2] for z in ss.resolver_snapshot(so_viga, "PP").reacoes.values()) - 2 * W * L
        total = sum(z[2] for z in ss.resolver_snapshot(t, "PP").reacoes.values())
        assert total - pilares == pytest.approx(48.0 + 139.2, rel=1e-6)
        if q:
            assert 185.0 < sum(z[2] for z in ss.resolver_snapshot(t, "Permanente").reacoes.values()) < 192.5
        momentos.append(_momentos_nos_pilares(p, e, 0.0, ((0, 1), (1, -1), (2, 1), (3, -1))))
    peso = 1.4 * (48.0 + 139.2) / 4 * E
    assert momentos[0] == [pytest.approx(peso, rel=0.08)] * 4
    assert momentos[1] == [pytest.approx(peso, rel=0.12)] * 4            # a carga de depois não faz momento no pilar


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_consolo_com_laje_segue_com_a_carga_toda(modelo):
    from estructo.aplicacoes import consolos_do_modelo as cdm
    reacoes = []
    for no_consolo in (True, False):
        p, e, _v = _com_laje()
        for x in e.pavimentos[1].vigas:
            x.capa_ligacao = el.SOLIDARIZADA
        _criterio(p, e, CHAVE, no_consolo)
        e.pavimentos[1].lajes[0].cargas.append(el.CargaAplicada("Permanente", 4.0))
        e.modelo_estrutural = modelo
        r = [x.reacao for x in cdm.calcular(p, e, {})]
        assert sum(r) >= 1.4 * (48.0 + 139.2 + 4 * 8 * 5.8) * 0.995
        reacoes.append(r)
    assert all(b >= 0.98 * a for a, b in zip(*reacoes))


def test_pilar_parede_em_faixas():
    """O P1 de 1,70 × 0,25 em duas faixas (D-2930): a viga e a barra do consolo saem do nó do pilar para as faixas, e a viga segue de eixo a
    eixo nas cargas de depois. No peso, de 0,85 + 0,2667 = 1,1167 m a 7,5333 m."""
    p, e, v = _viga()
    e.modelo_estrutural = "VI"
    e.pilares[0].pilar_parede = "Inércia à torção aproximada"
    for lance in e.pilares[0].lances:
        lance.b, lance.h = 1.70, 0.25
    _criterio(p, e, "portico_vi_pilar_em_faixas", 1.0)
    t = transferencia.transferir_edificio(p, e, cargas.carregar_portico(p, e, pt.gerar(p, e))).portico
    faixas = {n for b in t.barras if any(o.motivo.startswith("lamina:") for o in b.origem) for n in (b.no_i, b.no_j)}
    do_consolo = next(b for b in _rigidas(t, v) if b.origem[0].sentido > 0)
    barras = _barras(t, v)
    assert do_consolo.no_i in faixas and barras[0].no_i in faixas and do_consolo.offset_i and barras[0].offset_i
    depois, peso = (ss.resolver_snapshot(t, c) for c in ("Permanente", "PP"))
    assert sum(z[2] for z in depois.reacoes.values()) == pytest.approx(Q * L, rel=1e-6)
    assert _momento(t, depois, barras, 4.0) == pytest.approx(Q * L ** 2 / 8, rel=5e-3)
    a, vao = 0.85 + E - 0.20, 8.0 - E - (0.85 + E - 0.20)
    assert _momento(t, peso, barras, 4.0) == pytest.approx(W * (4.0 - a) * (vao - (4.0 - a)) / 2, rel=5e-3)


def test_os_campos_novos_ficam_fora_do_texto_quando_vazios():
    p, e, v = _viga(no_consolo=True)
    for snap in _snaps(p, e):
        assert "liberacoes_caso" not in ct.texto_canonico(snap)
    p, e, v = _viga()
    for snap in _snaps(p, e):
        assert "liberacoes_caso" in ct.texto_canonico(snap)
        assert ct.texto_canonico(copy.deepcopy(snap)) == ct.texto_canonico(snap)
