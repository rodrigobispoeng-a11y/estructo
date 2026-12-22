"""VI.5 (ADR-0016): o edifício de teste com laje MACIÇA em Modelo VI contra o TQS V26 (caso «Todas … - VTN»).

Edifício: o mesmo da VI.5b (`test_vi5b_mesa_macica._edificio`), 8 × 8 m, pilares de canto 20 × 40, vigas 20 × 50,
V6 no Piso 1 e V5 na Cobertura em y = 4, P5 20 × 20 nascendo na V6 e morrendo na V5, laje maciça de 12 cm, com as
cargas da rodada no TQS: permanente 0,10 tf/m² e acidental 0,20 tf/m² em todas as lajes (ΣFz do TQS 96,10 tf =
PP 60,90 + permanente 11,97 + acidental 23,94).

Referência: rodada EST-VI5-MACICA-V no TQS V26, Modelo VI («vigas, pilares e lajes discretizados»), redutores 0,40
vigas / 0,80 pilares, caso 5 do FOR0001.RSX («Todas permanentes e acidentais dos pavimentos - VTN»), que é o
comparável ao pórtico principal do Estructo (os casos 1–4 multiplicam a viga de transição pelo MULETR = 10, D-1415).
Valores lidos do RSX em tf e tf·m (extração no notebook, 10/12/2026; dados em privado/VI-modelo/VI5-macica/).
Variante EST-VI5-MACICA (P5 nascendo na LAJE do Piso 1, sem a V6, L1 maciça de 8 × 8 m): o TQS só processa com a laje
de apoio marcada como plana (D-1720); o P5 sai TRACIONADO (a V5 da Cobertura pendura a laje do Piso 1 pelo pilar),
ΣFz 95,16 tf.
Tolerâncias: 3 % nos esforços dominantes (normal dos pilares, momentos das vigas), 6 % nos momentos dos pilares e no
deslocamento do P5. As diferenças medidas estão em docs/progresso (VI.5) e na D-1720.
"""
import pytest

from estructo.analitico import cargas, portico, transferencia
from estructo.analitico import combinacoes as cm
from estructo.modelo import elementos as el

from test_vi5b_mesa_macica import _edificio

# D-2330: oráculos com o peso próprio do pórtico pelo volume sem os encontros
pytestmark = pytest.mark.usefixtures("pp_portico_pelo_volume_antes_d2330")

TF = 9.80665   # kN por tf

# TQS, caso 5 (VTN). Pilar: (N base, N topo, |My| base, |My| topo, |Mz| base, |Mz| topo), tf e tf·m.
TQS_PILARES = {
    ("P1", 0.0): (23.914, 23.314, 2.0189, 4.0678, 0.5906, 1.1862),
    ("P1", 3.0): (11.508, 10.908, 7.0396, 8.005, 1.9157, 2.0419),
    ("P5", 3.0): (1.9463, 1.6463, None, None, None, None),
}
# TQS, caso 5: |M| máximo da viga (tf·m) e |M| na ponta (tf·m).
TQS_VIGAS = {
    ("Piso 1", "V6"): (21.839, None),
    ("Piso 1", "V3"): (13.52, 10.60),
    ("Piso 1", "V1"): (7.41, 2.95),
    ("Cobertura", "V5"): (15.271, None),
    ("Cobertura", "V3"): (13.124, 7.538),
    ("Cobertura", "V1"): (8.213, 1.888),
}
TQS_DZ_P5 = -36.915e-3     # m, nó 110 (P5 na V6)
TQS_SOMA_FZ = 96.104       # tf

# Variante com o P5 nascendo na laje (caso 5 do FOR0001.RSX da EST-VI5-MACICA). Normal negativa = tração.
TQS_L_PILARES = {
    ("P1", 0.0): (23.675, 23.075, 0.66919, 1.2744, 0.72183, 1.4344),
    ("P1", 3.0): (13.619, 13.019, 5.9476, 10.083, 2.2635, 2.3134),
    ("P5", 3.0): (-6.4612, -6.7612, None, None, None, None),
}
TQS_L_VIGAS = {
    ("Piso 1", "V3"): (6.8237, 6.8237),
    ("Piso 1", "V1"): (8.7618, 3.4876),
    ("Cobertura", "V5"): (28.199, None),
    ("Cobertura", "V3"): (18.367, 9.4891),
    ("Cobertura", "V1"): (9.0691, 2.1244),
}
TQS_L_DZ_P5 = -57.168e-3   # m, nó 102 (base do P5, na laje)
TQS_L_SOMA_FZ = 95.160     # tf


def _rodar(na_laje: bool):
    proj, ed = _edificio("VI")
    if na_laje:
        piso = ed.pavimentos[1]
        piso.vigas = [v for v in piso.vigas if v.nome != "V6"]
        piso.lajes = [el.Laje("L1", contorno=[(0., 0.), (8., 0.), (8., 8.), (0., 8.)], espessura=0.12)]
        next(p for p in ed.pilares if p.nome == "P5").nasce_em = "Laje"
    for pav in ed.pavimentos:
        for laje in pav.lajes:   # 0,10 e 0,20 tf/m², como na rodada do TQS
            laje.cargas = [el.CargaAplicada("Permanente", 0.10 * TF, "revestimento"),
                           el.CargaAplicada("Variável", 0.20 * TF, "uso")]
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    assert not t.erros
    r = cm.resolver_casos(t)

    def soma(b, i):
        return sum(r[c].esforcos[b][i] for c in r) / TF

    pilares, vigas = {}, {}
    nomes_p = {p.id: p.nome for p in ed.pilares}
    nomes_v = {v.id: (pav.nome, v.nome) for pav in ed.pavimentos for v in pav.vigas}
    for b in t.barras:
        o = b.origem[0] if b.origem else None
        if not o or b.tipo != "portico" or b.id not in r[next(iter(r))].esforcos:
            continue
        if o.elemento_id in nomes_p:
            e = [soma(b.id, i) for i in range(12)]
            pilares[(nomes_p[o.elemento_id], round(t.no(b.no_i).z, 2))] = (b, e)
        elif o.elemento_id in nomes_v:
            vigas.setdefault(nomes_v[o.elemento_id], []).append([soma(b.id, i) for i in range(12)])
    dz = {n: sum(r[c].deslocamentos[n][2] for c in r) for n in r[next(iter(r))].deslocamentos}
    return t, pilares, vigas, dz


@pytest.fixture(scope="module")
def rodada():
    return _rodar(False)


@pytest.fixture(scope="module")
def rodada_laje():
    return _rodar(True)


def _soma(rodada, alvo):
    _, pilares, _, _ = rodada
    soma = sum(e[0] for (nome, z), (_, e) in pilares.items() if z == 0.0)
    assert soma == pytest.approx(alvo, rel=0.01)


def test_soma_das_cargas(rodada, rodada_laje):
    _soma(rodada, TQS_SOMA_FZ)
    _soma(rodada_laje, TQS_L_SOMA_FZ)


def _pilar(rodada, chave, tqs):
    _, pilares, _, _ = rodada
    _, e = pilares[chave]
    n_base, n_topo, my_b, my_t, mz_b, mz_t = tqs[chave]
    assert e[0] == pytest.approx(n_base, rel=0.03)
    assert -e[6] == pytest.approx(n_topo, rel=0.03)
    if my_b is not None:   # momentos no plano das vigas de 8 m e no outro (eixos locais do Estructo: 4 e 5)
        assert abs(e[4]) == pytest.approx(my_b, rel=0.06)
        assert abs(e[10]) == pytest.approx(my_t, rel=0.06)
        assert abs(e[5]) == pytest.approx(mz_b, rel=0.06)
        assert abs(e[11]) == pytest.approx(mz_t, rel=0.06)


@pytest.mark.parametrize("chave", list(TQS_PILARES))
def test_pilares(rodada, chave):
    _pilar(rodada, chave, TQS_PILARES)


@pytest.mark.parametrize("chave", list(TQS_L_PILARES))
def test_pilares_p5_na_laje(rodada_laje, chave):
    _pilar(rodada_laje, chave, TQS_L_PILARES)


def _viga(rodada, chave, tqs):
    _, _, vigas, _ = rodada
    barras = vigas[chave]
    m_max, m_ponta = tqs[chave]
    assert max(max(abs(e[4]), abs(e[10])) for e in barras) == pytest.approx(m_max, rel=0.03)
    if m_ponta is not None:
        assert abs(barras[0][4]) == pytest.approx(m_ponta, rel=0.06)


@pytest.mark.parametrize("chave", list(TQS_VIGAS))
def test_vigas(rodada, chave):
    _viga(rodada, chave, TQS_VIGAS)


@pytest.mark.parametrize("chave", list(TQS_L_VIGAS))
def test_vigas_p5_na_laje(rodada_laje, chave):
    _viga(rodada_laje, chave, TQS_L_VIGAS)


def test_flecha_do_p5(rodada, rodada_laje):
    for (t, pilares, _, dz), alvo in ((rodada, TQS_DZ_P5), (rodada_laje, TQS_L_DZ_P5)):
        b, _ = pilares[("P5", 3.0)]
        assert dz[b.no_i] == pytest.approx(alvo, rel=0.06)
