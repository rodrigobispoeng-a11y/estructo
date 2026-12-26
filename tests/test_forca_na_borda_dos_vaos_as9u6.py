"""AS.9u6: a força horizontal no guarda-corpo e o vento na parede da borda dos vãos (D-4044).

Oráculos à mão. Piso: vão de 2 × 2 m, requadro W 410 × 38,8 (h = 39,9 cm) com B1 e B2 de 6 m e T1 e T2 de 2 m, laje de 15 cm, corrimão a 1,10 m, 1 kN/m e γ = 1,5. O braço
até o eixo da peça é 1,10 + 0,15 + 0,399/2 = 1,4495 m. Cobertura: a de `test_aberturas_cobertura_as9d`, com terças de 20 cm e o vão de 2 × 2 m entre elas."""
import copy
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import forca_na_borda as fb
from estructo.aco import torcao_barras as tb
from estructo.aco.secoes import secao
from estructo.aplicacoes import ligacoes_do_portico as lgp
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_aberturas_cobertura_as9d import VAO, _com_vao
from tests.test_aberturas_piso_as9s import GRANDE, _cantos, _com_vigas_de_borda
from tests.test_ligacao_requadro_as9u import _verificador
from tests.test_macros_metalicas_met20d import _das, _por
from tests.test_macros_metalicas_met20e import _de_aco_cheio

GUARDA = dict.fromkeys(cj.BORDAS, cj.GUARDA_CORPO_NA_BORDA)
W, UE = "W 410 × 38,8", "Ue 200 × 75 × 25 × 2,65"
BRACO = 1.10 + 0.15 + 0.399 / 2


def _piso(pontos=GRANDE, **valores):
    p, e, (a,) = _com_vigas_de_borda(pontos, meio=W)
    a = copy.deepcopy(a)
    a.parametros.update(perfil=W, **valores)
    cm.aplicar(e, cj.lancar(e, a))
    return p, e, next(c for c in e.conjuntos_metalicos if c.id == a.id)


def _k(v, ident: str) -> int:
    return next(k for k, p in enumerate(v.pecas) if p.elemento.id == ident)


def _maior(v, ident: str) -> np.ndarray:
    k = _k(v, ident)
    return np.max([v.na_borda.na_estacao(k, i) for i in range(len(v._estacoes[k][1]))], axis=0)


def _razao(x, nome: str) -> float:
    return next(q.aproveitamento for q in x.verificacoes if q.nome == nome)


# --- onde a força age -------------------------------------------------------------------------------------------------
def test_no_piso_a_forca_age_na_altura_do_corrimao():
    _p, e, a = _piso(**GUARDA)
    b = _das(e, a)
    por = {f.apoio.id: f for f in bv.de_lado(e)}
    assert set(por) == {x.id for x in b.values()}
    f = por[b["B1"].id]
    assert (f.de, f.ate) == (pytest.approx((2.0, 1.5, 6.0 + 0.15 + 1.10)), pytest.approx((4.0, 1.5, 7.25)))
    assert f.fora == pytest.approx((0, 1, 0)) and por[b["T1"].id].fora == pytest.approx((1, 0, 0)) and f.face == pytest.approx(6.0)


def test_a_parede_no_piso_e_a_forca_zerada_nao_empurram():
    for valores in (dict.fromkeys(cj.BORDAS, cj.PAREDE) | {"parede_altura": 1.0}, {**GUARDA, "guarda_horizontal": 0.0}, {**GUARDA, "piso_segura": True}):
        p, e, _a = _piso(**valores)
        assert bv.de_lado(e) == [] and not _verificador(p, e).na_borda


def test_na_cobertura_conta_da_mesa_de_cima_da_terca():
    """A terça de x = 2 m tem o eixo em 6,20 m: 6,20 + 0,10 + 1,10 no corrimão; a parede de 0,80 m recebe o vento no meio, 6,20 + 0,10 + 0,40."""
    for valores, z, topo in ((GUARDA, 7.40, 7.40), (dict.fromkeys(cj.BORDAS, cj.PAREDE) | {"parede_altura": 0.8}, 6.70, 7.10)):
        _p, e, _t, c = _com_vao(VAO, **valores)
        f = next(f for f in bv.de_lado(e) if f.apoio.id == _das(e, c)["T1"].id)
        assert (f.de[2], f.ate[2], f.topo, f.lado) == pytest.approx((z, z, topo, 2.0)) and math.isnan(f.face)


# --- esforços ---------------------------------------------------------------------------------------------------------
def test_flexao_de_lado_e_torcao_no_requadro_a_mao():
    """T1: 1,5 kN/m em 2 m, My = 1,5 × 2²/8 = 0,75. B1: 3 kN no meio de 6 m, dos 2 aos 4, My = 1,5 × 3 − 1,5 × 0,5 = 3,75. Cada ponta segura metade de 3 × 1,4495."""
    p, e, a = _piso(**GUARDA)
    v, b = _verificador(p, e), _das(e, a)
    for nome, my in (("T1", 0.75), ("B1", 3.75)):
        maior = _maior(v, b[nome].id)
        assert maior[[1, 3, 5]] == pytest.approx([1.5, 1.5 * BRACO, my], rel=0.02)
        assert v.na_borda.nas_pontas(b[nome].id, W) == pytest.approx((1.5 * BRACO, 1.5 * BRACO), rel=1e-6)


def test_o_giro_das_travessas_chega_como_momento_nas_barras():
    """T1 entrega 2,174 kN·m a B1 a 2 m da ponta, e T2 a 4 m: em B1, Mx vai no máximo a 2,174 com os dois a favor (|1/3| + |2/3|)."""
    p, e, a = _piso(**GUARDA)
    v, b = _verificador(p, e), _das(e, a)
    assert _maior(v, b["B1"].id)[4] == pytest.approx(1.5 * BRACO, rel=0.02)


def test_bimomento_da_forca_uniforme_pela_formula():
    """Garfo nas duas pontas e torque uniforme t: B no meio = t/λ² · (1 − 1/cosh(λL/2)), com λ² = GJ/ECw. Na ponta, o maior é o de uma só presa
    ao empenamento, pela analogia com a viga tracionada: o giro da carga, t/(λ³E Cw) · (u − tanh u), u = λL/2, igual ao do momento, B/(λE Cw) · (coth 2u − 1/2u)."""
    p, e, a = _piso(**GUARDA)
    v, b = _verificador(p, e), _das(e, a)
    k, s, t, comprimento = _k(v, b["T1"].id), secao(W), 1.5 * BRACO, 2.0
    x = np.array([0.0, comprimento / 2])
    bim, _livre, _empenada = v.na_borda.direta(k, v.pecas[k], x)
    lam = math.sqrt(tb.G * s.j / (tb.E * s.cw))
    u = lam * comprimento / 2
    assert bim[1] == pytest.approx(t / lam ** 2 * (1 - 1 / math.cosh(u)), rel=0.005)
    assert bim[0] == pytest.approx(t / lam ** 2 * (u - math.tanh(u)) / (1 / math.tanh(2 * u) - 1 / (2 * u)), rel=0.005)


def test_na_cobertura_o_vento_da_parede_a_mao():
    """V0 = 40, categoria IV, classe A (b = 0,86, p = 0,12), topo a 6,20 + 0,10 + 0,80 = 7,10 m do chão. Cf 1,5 e γ = 1,4. ℓ/h = 2/0,8 = 2,5: resultante a 0,3833ℓ da borda,
    metades com 1 ± 0,4667."""
    p, e, _t, c = _com_vao(VAO, borda_esquerda=cj.PAREDE, parede_altura=0.8, parede="Drywall")
    e.vento.v0 = 40.0
    v, t1 = _verificador(p, e), _das(e, c)["T1"]
    q = 0.613 * (40 * 0.86 * (7.10 / 10) ** 0.12) ** 2 / 1000
    forca = 1.4 * 1.5 * q * 0.8 * 2.0
    parte, = v.na_borda._partes
    assert parte.f.apoio.id == t1.id and parte.forcas.sum(axis=1) == pytest.approx([forca, forca], rel=1e-6)
    assert parte.forcas[0][0] / parte.forcas[1][0] == pytest.approx((1 + 0.4 / 0.6 * 0.7) / (1 - 0.4 / 0.6 * 0.7), rel=1e-3)
    # do meio da parede ao eixo da terça, 0,10 + 0,40, e o centro de torção, a 7,08 cm do eixo na largura que sobe 10 %; a ponta mais perto da resultante leva 1 − 0,3833
    assert v.na_borda.nas_pontas(t1.id, UE) == pytest.approx((forca * (0.5 + 0.0708 * 0.0995) * (1 - 0.38333),) * 2, rel=0.002)
    assert _maior(v, t1.id)[1] == pytest.approx(forca * (1 - 0.38333), rel=0.02)
    assert not any("vento na parede" in a for a in v.avisos)


@pytest.mark.parametrize("comprimento, altura, e", [(1.0, 1.0, 0.4), (0.5, 1.0, 0.4), (5.5, 1.0, 0.35), (10.0, 1.0, 0.3), (30.0, 1.0, 0.3)])
def test_excentricidade_do_vento(comprimento, altura, e):
    assert fb.excentricidade(comprimento, altura) == pytest.approx(e)


def test_sem_vento_a_parede_da_cobertura_avisa():
    p, e, _t, _c = _com_vao(VAO, borda_esquerda=cj.PAREDE, parede_altura=0.8)
    e.vento.v0 = 0.0
    v = _verificador(p, e)
    assert not v.na_borda and any("o vento na parede da borda não foi contado" in a for a in v.avisos)


def test_soma_no_sinal_de_cada_esforco_e_comprime_quando_pode():
    nb = object.__new__(fb.NaBorda)
    nb._partes, nb._por_peca, nb._v = [], {0: np.array([[5.0, 1.0, 1.0, 1.0, 1.0, 1.0]])}, SimpleNamespace(_x={})
    esf = np.array([[[3.0, 2.0, -2.0, 0.0, -4.0, 4.0]], [[10.0, 0, 0, 0, 0, 0]], [[-1.0, 0, 0, 0, 0, 0]]])
    saida = nb.somar(0, esf)
    assert saida[0, 0].tolist() == [-8.0, 3.0, -3.0, 1.0, -5.0, 5.0] and saida[1:, 0, 0].tolist() == [15.0, -6.0]
    assert nb.somar(1, esf) is esf
    # na ligação, os dois sentidos da normal, em que a tração de 3 vai a 8 e a −2, e os dois da torção
    nos_dois, nomes = nb.nas_ligacoes(0, esf[:1], ["ELU1"])
    assert nos_dois[:, 0].tolist() == [[n, 3.0, -3.0, t, -5.0, 5.0] for n in (8.0, -2.0) for t in (1.0, -1.0)]
    assert nomes == [f"ELU1, borda do vão {como}, torção {para}" for como in ("tracionando", "comprimindo") for para in ("positiva", "negativa")] and nb.nas_ligacoes(1, esf, ["A"]) == (esf, ["A"])
    # a diagonal só à tração não comprime
    nb._v = SimpleNamespace(_x={0: 1})
    assert nb.somar(0, esf)[:, 0, 0].tolist() == [8.0, 15.0, 4.0]


def test_a_compressao_da_diagonal_frouxa_passa_a_outra_e_a_borda():
    """X com 6 e 4 kN nas diagonais: cada uma pode levar a dela e a que a outra larga, 10; a travessa, com 0,8 da diagonal, ganha 0,8 × 6 = 4,8 só no painel."""
    nb = object.__new__(fb.NaBorda)
    nb._v = SimpleNamespace(_x={0: 1, 1: 0}, _borda={2: [(np.array([True, False]), 0, 0.8)]})
    total = np.zeros((6, 6))
    total[:, 0] = [6, 6, 4, 4, 1, 1]
    nb._diagonais_frouxas(total, [slice(0, 2), slice(2, 4), slice(4, 6)])
    assert total[:, 0].tolist() == pytest.approx([10, 10, 10, 10, 5.8, 1])


# --- na verificação ---------------------------------------------------------------------------------------------------
def test_a_viga_de_apoio_e_o_requadro_dizem_o_que_fazer():
    p, e, a = _piso(_cantos(0.0, 2.0, 1.5, 3.5), **GUARDA)
    v = _verificador(p, e)
    por, b = {x.elemento_id: x for x in v.resultado().perfis}, _das(e, a)
    viga = next(x for x in por.values() if x.nome == "V1")
    assert _razao(viga, "Torção com flexão") > 1 and fb.NO_PISO in viga.avisos
    # 3 × 1,4495 × 5/6 = 3,62 kN·m pela estática e, com o empenamento preso só nesta ponta, B0/L a mais: 4,06 kN·m (D-4047)
    k = _k(v, b["B1"].id)
    da_ponta = 3 * BRACO * 5 / 6 + v.na_borda.direta(k, v.pecas[k], v._estacoes[k][1])[0][0] / 6.0
    assert v.na_borda._na_ligacao(k)[0][0] == pytest.approx(da_ponta, rel=2e-3) and da_ponta > 3.7
    assert any(f"torção de até {da_ponta / 9.80665:.2f} tf·m".replace(".", ",") in n for n in por[b["B1"].id].avisos)


def test_o_piso_que_segura_tira_a_torcao():
    livre, preso = (next(x for x in _verificador(p, e).resultado().perfis if x.elemento_id == _das(e, a)["B1"].id)
                    for p, e, a in (_piso(**GUARDA), _piso(**GUARDA, piso_segura=True)))
    assert _razao(livre, "Torção com flexão") > 1
    assert "Torção com flexão" not in {q.nome for q in preso.verificacoes}


def test_o_tubo_aguenta_o_que_o_perfil_aberto_nao():
    """No tubo de 20 cm a torção vai inteira por Saint-Venant, 1,5 × (1,25 + 0,10) = 2,025 kN·m na ponta, abaixo de 20 % da resistência: a norma a dispensa na soma."""
    p, e, a = _piso(**GUARDA)
    v = _verificador(p, e)
    k = _k(v, _das(e, a)["B1"].id)
    aberto, tubo = ({q.nome: q.aproveitamento for q in v.peca(k, perfil).verificacoes} for perfil in (W, "TQ 200 × 6,30"))
    assert aberto["Torção com flexão"] > 1 > max(tubo.values()) and "Torção com flexão" not in tubo
    bim, livre, _empenada = v.na_borda.direta(k, v._com(k, "TQ 200 × 6,30")[0], np.array([0.0]))
    assert (bim[0], livre[0]) == pytest.approx((0.0, 2.025), rel=1e-6)


def test_a_torcao_entra_na_cantoneira_das_pontas_uma_vez():
    """T1 leva 3 kN a 6,20 + 0,10 + 1,10 − 6,20 = 1,20 m do eixo: 1,8 kN·m em cada ponta, e o centro de torção da terça inclinada soma até 0,07 × 0,1."""
    p, e, _t, c = _com_vao(VAO, borda_esquerda=cj.GUARDA_CORPO_NA_BORDA)
    v, t1 = _verificador(p, e), _das(e, c)["T1"]
    dos_vaos = v.torcao_dos_vaos
    encontros = [q for _p, _a, q in dos_vaos.encontros if not isinstance(q, str) and q.peca.id == t1.id]
    assert len(encontros) == 2
    for q in encontros:
        mais = dos_vaos.na_ligacao(q) - dos_vaos.na_ponta(q)
        assert mais == pytest.approx(np.full(len(mais), 1.5 * 1.2), rel=0.01)
        sem = v._lineares(_k(v, t1.id))
        assert np.abs(q.forcas[:, 1]).max() == pytest.approx(np.abs(sem[:, 0, 1]).max() + 1.5, rel=0.02)
    assert max(q.aproveitamento for l in v.resultado().ligacoes for q in l.verificacoes) > 1


def test_so_as_pecas_que_recebem_mudam():
    """Com a força zerada, a verificação é a de antes; com ela, o que não recebe nada continua igual."""
    def casos(**v):
        p, e, _a = _piso(**GUARDA, **v)
        v = _verificador(p, e)
        return v, {x.nome: [(q.nome, q.aproveitamento) for q in x.verificacoes] for x in v.resultado().perfis}
    com, cheio = casos()
    _sem, zero = casos(guarda_horizontal=0.0)
    recebem = {com.pecas[k].rotulo for k in com.na_borda._por_peca}
    assert recebem and {n for n in cheio if cheio[n] != zero[n]} <= recebem


def test_o_contraventamento_continua_so_a_tracao():
    p, e, base, _t = _de_aco_cheio()
    _por(e, cj.COBERTURA, base=base)
    _por(e, cj.ABRIR, _cantos(2.0, 4.0, 1.5, 3.5), normal=(0.0, 0.0, 1.0), **GUARDA)
    v = _verificador(p, e)
    recebem = [k for k in v._x if k in v.na_borda._por_peca]
    assert recebem and all(v._esforcos(k)[..., 0].min() >= 0.0 for k in recebem)
    por = {x.elemento_id: x for x in v.resultado().perfis}
    # a esbeltez é a da tração, 300, e não a da compressão, 200
    dela = [q for k in recebem for q in por[v.pecas[k].elemento.id].verificacoes]
    assert not any(q.nome == "Compressão" for q in dela) and {q.resistente for q in dela if q.nome == "Esbeltez"} == {300.0}


def test_a_ligacao_metalica_le_a_normal_nos_dois_sentidos():
    """Na ponta de T1, cada combinação aparece com a normal e a torção da borda a mais e a menos."""
    p, e, a = _piso(**GUARDA)
    v, t1 = _verificador(p, e), _das(e, a)["T1"]
    lidos = object.__new__(lgp.Esforcos)
    lidos.v, lidos.xyz = v, {n.id: np.array((n.x, n.y, n.z)) for n in v.snap.nos}
    lidos.eixos, lidos._prontos = v._juncoes.eixos, {}
    k = _k(v, t1.id)
    lidos.da_peca = {t1.id: [k]}
    nomes, valores, _rotulada = lidos._na_ponta(lgp.Ponta(t1.id, t1.inicio, (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)))
    meio, mais = len(nomes) // 2, v.na_borda.na_estacao(k, 0)[0]
    assert len(set(nomes)) == len(nomes) == 4 * len(v._nomes_da(k)) and mais > 1.0
    assert valores[:meio, 0] - valores[meio:, 0] == pytest.approx(np.full(meio, 2 * mais))
