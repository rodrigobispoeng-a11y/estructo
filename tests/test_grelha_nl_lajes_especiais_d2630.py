"""VI.11e4 (D-2630, 23/12/2026): a grelha não linear do TQS nas lajes nervuradas, treliçadas e com capitel. Lido no FOR<n>N.R02 do
modelo-padrão de lajes especiais (TQS V26): a rigidez de cada barra é a da seção cheia com o aço homogeneizado, sem as
reduções da grelha elástica. Os oráculos são contas à mão da seção (Gere & Goodno, *Mechanics of Materials*, cap. 6: teorema
dos eixos paralelos e seção transformada), sem usar as funções do programa."""
import pytest

from estructo.analitico import els_grelha as eg
from estructo.lajes import hiperestatico as hp
from estructo.vigas import processamento as pr
from tools.obra_padrao_lajes_tqs import projeto_lajes

AE = 210000.0 / 26838.0            # Es/Ecs do C30 (8.2.8, αE = 1,0)
FCT = 2.896                        # MPa


def _inercia_t(bw, h, bf, hf):
    """Alma bw × h mais as abas (bf − bw) × hf em cima (cm⁴)."""
    a1, a2 = bw * h, (bf - bw) * hf
    y = (a1 * h / 2 + a2 * hf / 2) / (a1 + a2)
    return bw * h ** 3 / 12 + a1 * (h / 2 - y) ** 2 + (bf - bw) * hf ** 3 / 12 + a2 * (y - hf / 2) ** 2


@pytest.fixture(scope="module")
def modelo():
    proj = projeto_lajes()
    ed = proj.edificios[0]
    cache = {}

    def pavimento(nome):
        if nome not in cache:
            pav = next(p for p in ed.pavimentos if p.nome == nome)
            proc = pr.resolver_grelha(proj, ed, pav.id)
            cache[nome] = (proc.snapshot, hp.qp_de_flecha(proc.combinacoes))
        return cache[nome]
    return proj, ed, pavimento


def _inercias(modelo, nome, fracao, armaduras=None, incrementos=(1, 0, 0)):
    """{barra: (barra, seção, inércia da barra no último incremento em cm⁴)}."""
    proj, ed, pavimento = modelo
    snap, qp = pavimento(nome)
    c = type(qp)(qp.nome, qp.finalidade, tuple((k, fracao * f) for k, f in qp.parcelas), qp.regra)
    final = eg.resolver_incrementos_tqs(snap, c, proj, ed, armaduras or {}, eg.IncrementosTQS(*incrementos))[-1]
    conj, sec = final.snapshot.casos[0].conjunto_id, {s.id: s for s in final.snapshot.secoes}
    return {b.id: (b, sec[b.secao_id], dict(b.modificadores)[conj][1] * sec[b.secao_id].iy * 1e8)
            for b in final.snapshot.barras if b.tipo in eg.TIPOS}, final


def test_nervura_integra_com_a_t_da_alma_media(modelo):
    """Fôrma Atex 610 N125: alma média 16,05 cm, h 30, mesa 61 × 5 (a seção 6 do .GRE). A grelha elástica usa a inércia do trapézio,
    9 % menor (55 560 contra 50 970 cm⁴); a não linear, a da T de alma média."""
    barras, _ = _inercias(modelo, "Piso 1", 0.05)
    esperado = _inercia_t(16.05, 30.0, 61.0, 5.0)
    nervuras = [(s, i) for _b, s, i in barras.values() if s.forma == "T_nervura"]
    assert len(nervuras) > 500
    for s, i in nervuras:
        assert i == pytest.approx(esperado * dict(s.dimensoes)["largura"] / 0.61, rel=2e-3)


def test_trelicada_sem_as_reducoes_e_viga_so_com_a_alma(modelo):
    """Treliçada TR12: transversais e pontas com I ÷ 200 na elástica voltam à seção cheia; a viga ao lado dela, 15 × 50 sem mesa."""
    barras, final = _inercias(modelo, "Piso 2", 0.02)
    assert not [b for b, f in final.fatores.items() if f < 0.9]
    snap = modelo[2]("Piso 2")[0]
    conj = snap.casos[0].conjunto_id
    reduzidas = [b.id for b in snap.barras if b.tipo == "grelha_laje" and dict(b.modificadores)[conj][1] < 0.01]
    assert len(reduzidas) > 100
    for bid in reduzidas:
        _b, s, i = barras[bid]
        d = dict(s.dimensoes)
        esperado = _inercia_t(9.0, 16.0, 42.0, 4.0) * d["largura"] / 0.42 if s.forma == "T_nervura" else \
            100 * d["b"] * (100 * d["h"]) ** 3 / 12
        assert i == pytest.approx(esperado, rel=2e-3)
    vigas = [i for b, _s, i in barras.values() if b.tipo == "grelha_viga"]
    assert vigas and all(i == pytest.approx(15.0 * 50.0 ** 3 / 12.0, rel=1e-6) for i in vigas)


def test_viga_sem_mesa_fissura_como_retangular(modelo):
    """A viga de 15 × 50 ao lado da treliçada também tem Mr e III só da alma: Mr = 1,5·fct·b·h²/6 e III com 0,15 % de aço a 4 cm."""
    # 1 incremento só para medir o momento, outro para a rigidez que ele deixa
    barras, final = _inercias(modelo, "Piso 2", 3.0, incrementos=(2, 1, 0))
    proj, ed, pavimento = modelo
    snap, qp = pavimento("Piso 2")
    c = type(qp)(qp.nome, qp.finalidade, tuple((k, 1.5 * f) for k, f in qp.parcelas), qp.regra)
    meio = eg.resolver_incrementos_tqs(snap, c, proj, ed, {}, eg.IncrementosTQS(1, 0, 0))[-1].resultado
    mr = 1.5 * FCT / 10.0 * 15.0 * 50.0 ** 2 / 6.0                     # kN·cm
    taxa = 0.0015
    vistas = 0
    for bid, (b, _s, i) in barras.items():
        if b.tipo != "grelha_viga":
            continue
        f = meio.esforcos[bid]
        ma = max(abs(f[4]), abs(f[10])) * 100.0
        ic = 15.0 * 50.0 ** 3 / 12.0
        if ma <= mr:
            assert i == pytest.approx(ic, rel=1e-6)
            continue
        vistas += 1
        n, ast, d = AE, taxa * 15.0 * 50.0, 46.0
        x = (-n * ast + ((n * ast) ** 2 + 2.0 * 15.0 * n * ast * d) ** 0.5) / 15.0
        i2 = 15.0 * x ** 3 / 3.0 + n * ast * (d - x) ** 2
        r4 = (mr / ma) ** 4
        assert i == pytest.approx(r4 * ic + (1.0 - r4) * i2, rel=0.02)
    assert vistas > 5


def test_capitel_e_borda_da_laje_lisa_com_a_secao_cheia(modelo):
    """Tipo: capitel de 26 cm (I ÷ 2 na elástica) e borda (I ÷ 40) com b·h³/12."""
    barras, _ = _inercias(modelo, "Tipo", 0.05)
    snap = modelo[2]("Tipo")[0]
    conj = snap.casos[0].conjunto_id
    fatores = {b.id: dict(b.modificadores)[conj][1] for b in snap.barras if b.tipo == "grelha_laje"}
    assert {round(f, 4) for f in fatores.values()} == {1.0, 0.5, 0.025, 0.0125}
    for bid in fatores:
        d = dict(barras[bid][1].dimensoes)
        assert barras[bid][2] == pytest.approx(100 * d["b"] * (100 * d["h"]) ** 3 / 12, rel=1e-6)


def test_nervura_com_aco_homogeneizada(modelo):
    """Com 0,852 cm² embaixo e nada em cima, a 2,5 cm da face: I1 da T mais (αe − 1)·As no baricentro transformado (1,026 × a da
    T, o que o TQS tem nas barras do Piso 1)."""
    snap = modelo[2]("Piso 1")[0]
    sec = {s.id: s for s in snap.secoes}
    aco = {b.id: eg.ArmaduraBarra(0.852e-4 * dict(sec[b.secao_id].dimensoes)["largura"] / 0.61, 0.0, 0.025, 0.025)
           for b in snap.barras if b.tipo == "grelha_laje" and sec[b.secao_id].forma == "T_nervura"}
    barras, _ = _inercias(modelo, "Piso 1", 0.05, aco)
    a = 16.05 * 30.0 + (61.0 - 16.05) * 5.0
    y = (16.05 * 30.0 * 15.0 + 44.95 * 5.0 * 2.5) / a
    ic, at = _inercia_t(16.05, 30.0, 61.0, 5.0), (AE - 1.0) * 0.852
    yh = (a * y + at * 27.5) / (a + at)
    i1 = ic + a * (y - yh) ** 2 + at * (27.5 - yh) ** 2
    for bid in aco:
        _b, s, i = barras[bid]
        assert i == pytest.approx(i1 * dict(s.dimensoes)["largura"] / 0.61, rel=2e-3)


def test_laje_com_rpu_nao_fissura(modelo):
    """Laje atravessada por uma RPU: o TQS não leva o aço dela à grelha não linear (as 6 516 barras saem sem As no FOR0003N.GRE do
    modelo-padrão de protendidas) e a inércia fica a da seção de concreto em todos os incrementos, com Ma até 9 × Mr. A laje
    vizinha, sem RPU, fissura; com o critério em «Fissurar com a armadura passiva», as duas fissuram."""
    from estructo.modelo import Criterio
    from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
    proj, ed, pavimento = modelo
    pavimento("Piso 1")               # a grelha sem a RPU: só a fissuração muda aqui, não as cargas de alívio
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    com, sem = pav.lajes[:2]
    xs, ys = [p[0] for p in com.contorno], [p[1] for p in com.contorno]
    y = min(ys) + 0.4 * (max(ys) - min(ys))
    criterios = list(proj.criterios)
    pav.rpus.append(RegiaoProtensaoUniforme(pontos=[(min(xs), y), (max(xs), y)]))
    try:
        integra, final = _inercias(modelo, "Piso 1", 4.0, incrementos=(4, 1, 1))
        proj.criterios.append(Criterio("grelha_nl_laje_protendida", "Fissurar com a armadura passiva", "edifício", ed.id))
        fissurada, _ = _inercias(modelo, "Piso 1", 4.0, incrementos=(4, 1, 1))
    finally:
        pav.rpus.clear()
        proj.criterios[:] = criterios
    esperado = _inercia_t(16.05, 30.0, 61.0, 5.0)

    def menor(barras, laje):
        return min(i / (esperado * dict(s.dimensoes)["largura"] / 0.61) for b, s, i in barras.values()
                   if s.forma == "T_nervura" and b.origem[0].elemento_id == laje.id)
    assert menor(integra, com) == pytest.approx(1.0, rel=2e-3)
    assert menor(integra, sem) < 0.6 and menor(fissurada, com) < 0.6
    assert any(a.startswith("S4C-PROTENDIDA-INTEGRA") for a in final.avisos)
