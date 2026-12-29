"""AS.9i2: a carga concentrada do steel deck nas vigas de apoio, no pórtico e no balanço da laje (D-4123). Oráculos à mão."""
import math

import numpy as np
import pytest

from estructo.aco import balanco_deck as bd
from estructo.aco import carga_concentrada_deck as cc
from estructo.aco import laje_mista as lm
from estructo.aco import verificacao_edificio as ve
from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import portico as po
from estructo.analitico import cargas as cg
from estructo.analitico import combinacoes as cm
from estructo.modelo import produtos_fechamento as pr
from estructo.processamento import assinatura_edificio, assinaturas
from tests.test_viga_mista_as9g import _piso

P = 12.0


def test_fatores_com_a_laje_em_balanco():
    """1,2 m de balanço, vão de 3 m, contato de 10 cm: a carga a 1,15 m do eixo dá 1 + 1,15/3 na primeira viga; a outra ponta não tem balanço."""
    assert ccp.fatores([1.2, 4.2, 7.2], 7.2, 0.05) == pytest.approx([1 + 1.15 / 3, 1.0, 1.0])
    assert ccp.fatores([0.0, 3.0], 3.02, 0.05) == [1.0, 1.0]


def test_posicoes_ao_longo_da_viga():
    xs = ccp._ao_longo(0.0, 6.0)
    assert xs[0] == 0.05 and xs[-1] == 5.95 and max(np.diff(xs)) <= 1.0 and 3.0 in xs and 2.5 in ccp._ao_longo(0.0, 5.0)
    assert len(ccp._ao_longo(0.0, 0.1)) == 1


# --- no pórtico -----------------------------------------------------------------------------------------------------
def _verificador(**v):
    p, e, area = _piso("W 310 × 28,3", viga_mista=False, **v)
    s = cg.carregar_portico(p, e, po.gerar(p, e))
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    return v, {q.rotulo: k for k, q in enumerate(v.pecas)}


@pytest.fixture(scope="module")
def com_e_sem():
    return _verificador(carga_concentrada=P), _verificador()


def _maior(v, k, coluna):
    return np.abs(v._esforcos(k)[..., coluna]).max()  # noqa: SLF001


def test_viga_biapoiada_a_mao(com_e_sem):
    """V6, 5 m biapoiada: a força no meio soma γ·P·L/4 ao momento do meio, e a 5 cm do apoio, γ·P·(1 − 0,05/5) à cortante."""
    (com, onde), (sem, _o) = com_e_sem
    k = onde["V6"]
    x = com._estacoes[k][1]  # noqa: SLF001
    meio = int(np.abs(x - 2.5).argmin())
    antes, depois = (np.abs(v._esforcos(k)[:, meio, 4]).max() for v in (sem, com))  # noqa: SLF001
    assert abs(x[meio] - 2.5) < 1e-6 and depois - antes == pytest.approx(1.5 * P * 5 / 4, rel=5e-3)
    assert _maior(com, k, 2) - _maior(sem, k, 2) == pytest.approx(1.5 * P * (1 - 0.05 / 5), rel=5e-3)


def test_combinacoes_sem_a_carga_ficam_iguais(com_e_sem):
    (com, onde), (sem, _o) = com_e_sem
    for k in onde.values():
        a, b = com._esforcos(k), sem._esforcos(k)  # noqa: SLF001
        assert len(com._nomes_da(k)) == len(a) >= len(b) and np.allclose(a[:len(b)], b)  # noqa: SLF001


def test_viga_principal_e_pilares_recebem_a_carga(com_e_sem):
    """A principal em y = 0 leva a força da secundária do meio; e o pilar, a força quase inteira posta perto dele."""
    (com, onde), (sem, _o) = com_e_sem
    principal = next(k for n, k in onde.items() if n.startswith("V3"))
    assert _maior(com, principal, 4) > _maior(sem, principal, 4) + 1.5 * P * 12 / 8                                 # nem engastada fica abaixo de P·L/8
    n = [_maior(v, onde["P1"], 0) for v in (com, sem)]
    assert 0.9 * 1.5 * P < n[0] - n[1] < 1.1 * 1.5 * P


def test_equilibrio_de_cada_posicao(com_e_sem):
    """A soma das reações verticais de cada caso é a força."""
    (com, onde), _sem = com_e_sem
    local = com._movel  # noqa: SLF001
    pes = [k for n, k in onde.items() if n.startswith("P")]
    casos = [c.id for c in local.casos]
    assert len(casos) == len(com._nomes_moveis) and len(casos) > 20  # noqa: SLF001
    for c in casos[::7]:
        soma = sum(cm.esforcos_em_bloco(local, com._resolver_movel(local, c), [(com.pecas[k].barras[0].id, cm.estacoes(local, com.pecas[k].barras[0].id, 2))])[0][0] for k in pes)
        assert abs(soma) == pytest.approx(P, rel=1e-3)


def test_flecha_a_mao(com_e_sem):
    """P·L³/(48·EI) na combinação rara, somada à flecha da V6."""
    from estructo.aco.secoes import secao
    (com, onde), (sem, _o) = com_e_sem
    a, b = (next(q for q in v.peca(onde["V6"]).verificacoes if q.nome == "Flecha").solicitante for v in (com, sem))
    assert a - b == pytest.approx(1000 * P * 125 / (48 * 200e6 * secao("W 310 × 28,3").ix), rel=0.03)       # com a deformação por cortante do pórtico


def _verificados(p, e):
    s = cg.carregar_portico(p, e, po.gerar(p, e))
    return {q.nome: q for q in ve.verificar(p, e, (s, cm.resolver_casos(s))).perfis}


@pytest.mark.parametrize("perfil, mista, carga", (("W 310 × 28,3", False, 50.0), ("W 310 × 28,3", True, 50.0), ("W 310 × 28,3", True, 12.0),
                                                  ("W 310 × 38,7", False, 10.0), ("W 250 × 17,9", False, 8.0)))
def test_as_posicoes_escolhidas_governam_como_todas(monkeypatch, perfil, mista, carga):
    """Verificação por verificação. O Cb e, na viga mista, os pinos mudam a resistência com a posição da carga."""
    p, e, _a = _piso(perfil, viga_mista=mista, carga_concentrada=carga)
    e.vento.v0 = 45.0
    escolhidas = _verificados(p, e)
    monkeypatch.setattr(ve.Verificador, "_posicoes_que_pedem", lambda self, k, meu, na_peca: set(range(len(meu))))
    for nome, q in _verificados(p, e).items():
        de = {v.nome: v.aproveitamento for v in escolhidas[nome].verificacoes}
        for v in q.verificacoes:
            assert de[v.nome] >= v.aproveitamento * 0.998 - 1e-3, (nome, v.nome)


def test_pilar_trelicado_com_a_carga():
    """O pilar inteiro também a recebe: sob a viga principal, mais P·γ de compressão, no máximo."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import H, _por

    def pilar(carga):
        p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=carga)
        _por(e, cj.PILAR, [(6.0, 0.0, 0.0), (6.0, 0.0, H)])
        q = next(q for q in _verificados(p, e).values() if q.tipo == ve.PILAR_TRELICADO)
        return next(v for v in q.verificacoes if v.nome == "Compressão do conjunto")
    com, sem = pilar(40.0), pilar(0.0)
    assert "carga concentrada em" in com.combinacao and 0.5 * 1.5 * 40 < com.solicitante - sem.solicitante < 1.05 * 1.5 * 40


def test_diagonal_so_a_tracao_nao_trabalha_a_compressao():
    from estructo.modelo import barras_metalicas as bm
    from tests.test_macros_metalicas_met20d import H
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=40.0)
    for a, b in (((0.0, 0.0, 0.0), (12.0, 0.0, H)), ((12.0, 0.0, 0.0), (0.0, 0.0, H))):
        e.barras_metalicas.append(bm.BarraMetalica(nome=f"B{len(e.barras_metalicas) + 1}", inicio=a, fim=b, perfil="TC 88,90 × 3,00", funcao="Contraventamento",
                                                   articulada_inicio=True, articulada_fim=True, so_tracao=True))
    s = cg.carregar_portico(p, e, po.gerar(p, e))
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    assert len(v._x) == 2  # noqa: SLF001
    k = min(v._x)  # noqa: SLF001
    assert k in v._moveis and v._lineares(k)[..., 0].min() < -0.5 and v._esforcos(k)[..., 0].min() >= -1e-6  # noqa: SLF001


def test_a_viga_mista_tambem():
    from estructo.aco import viga_mista as vm
    from tests.test_viga_mista_as9g import _de, _perfis
    com, sem = (_perfis(*_piso(carga_concentrada=c)[:2])["V6"] for c in (P, 0.0))
    m, n = _de(com, vm.MOMENTO), _de(sem, vm.MOMENTO)
    assert "carga concentrada em V" in m.combinacao and m.aproveitamento > n.aproveitamento
    assert _de(com, vm.FLECHA).solicitante > _de(sem, vm.FLECHA).solicitante


def test_assinatura_so_muda_com_a_carga():
    p, e, area = _piso()
    antes = assinaturas(e, p.criterios), assinatura_edificio(e, p.criterios)
    area.parametros["contato_vao"] = 0.2
    assert (assinaturas(e, p.criterios), assinatura_edificio(e, p.criterios)) == antes
    area.parametros["carga_concentrada"] = P
    assert assinaturas(e, p.criterios) != antes[0]


# --- o balanço da laje ----------------------------------------------------------------------------------------------
Q = dict(produto=pr.PRODUTOS["MF-75"], ht=0.15, fck=25, cobrimento=0.025, wk=0.3, tela="Q75", balanco=0.6, vao=3.0)


def _q():
    from estructo.modelo import cargas_steel_deck as csd
    return csd.PorArea(2.8125, 0.109, 1.0, 2.5)


def test_balanco_com_a_carga_na_ponta_a_mao():
    """γn = 1,95 − 0,05·15 = 1,2. A força, a 5 cm da borda, espalha em 10 + 2·7,5 = 25 cm: 1,2·1,5·2/0,25·0,55 = 7,92 kN·m/m a mais que a carga por área."""
    com, sem = bd.dimensionar(q=_q(), carga=cc.Carga(2.0, 0.10, 0.10), **Q), bd.dimensionar(q=_q(), **Q)
    assert com.md - sem.md == pytest.approx(7.92, rel=1e-6) and com.vd - sem.vd == pytest.approx(1.2 * 1.5 * 2 / 0.25, rel=1e-6)
    assert bd.aco(com.phi, com.passo) > bd.aco(sem.phi, sem.passo) and com.dentro > sem.dentro and com.ok


def test_contato_maior_que_o_balanco_a_mao():
    """Contato de 1,2 m no balanço de 0,6: metade da força, com braço de 0,3 m. 1,2·1,5·(4/2)/0,25·0,3 = 4,32 kN·m/m."""
    com, sem = bd.dimensionar(q=_q(), carga=cc.Carga(4.0, 1.20, 0.10), **Q), bd.dimensionar(q=_q(), **Q)
    assert com.md - sem.md == pytest.approx(4.32, rel=1e-6)


def test_flecha_da_ponta_a_mao():
    a, b = (bd._flecha(2.5, 0.6, 3.0, 5.0, 0.11, 0.6, 25, f) for f in (0.0, 8.0))  # noqa: SLF001
    n = 2 * 210_000 / ((0.8 + 0.2 * 25 / 80) * 5600 * 5)
    w, s = 0.6 / n, 5e-4
    x = (math.sqrt(s * s + 2 * w * s * 0.11) - s) / w
    ei = 210e6 * (w * x ** 3 / 3 + s * (0.11 - x) ** 2)
    assert b - a == pytest.approx(8 * 0.6 ** 3 / (3 * ei) + 8 * 0.6 * 3 / (3 * ei) * 0.6, rel=1e-9)


def test_carga_sozinha_no_balanco_nunca_pede_menos_que_a_sobrecarga():
    pouca = bd.dimensionar(q=_q(), carga=cc.Carga(0.01, 0.10, 0.10, 0.0, False), **Q)
    assert pouca.md == pytest.approx(bd.dimensionar(q=_q(), **Q).md)


def test_ponta_curta_desce_direto_ou_fica_sem_verificar():
    from estructo.modelo import catalogo_steel_deck as ct
    d = ct.DE_FABRICA["MF-75", "1,25 mm"]

    def laje(ponta, mesa=0.05):
        return lm.verificar(pr.PRODUTOS["MF-75"], d, ponta + 3.0, [ponta, ponta + 3.0], 0.15, 25.0, 0.1435, 2.8125, 1.0, 2.5, carga=cc.Carga(2.0, 0.10, 0.10),
                            meias_mesas=(mesa, mesa))
    assert not any("na ponta" in t for t in laje(0.20).sem_verificar)           # 20 − 5 − 5 = 10 cm < 11,2 cm
    assert any("ponta de 28 cm" in t for t in laje(0.28).sem_verificar)


def test_o_processamento_avisa_quem_nao_recebe():
    """Viga de concreto pela grelha: o aviso traz os nomes e o valor e vai à Central. Pelo pórtico e com tubulão, todos recebem (AS.9i5, AS.9i7)."""
    from estructo.analitico import central
    from estructo.modelo import Criterio
    from estructo.modelo import elementos as el
    from estructo.vigas.processamento import ESFORCOS_GRELHA

    def avisos(carga, preparar=lambda e: None, criterios=()):
        p, e, a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=carga)
        preparar(e)
        p.criterios = [*criterios] or p.criterios
        s = cg.carregar_portico(p, e, po.gerar(p, e))
        return e, a, [d for d in s.diagnosticos if d.codigo == "K4-CARGA-CONCENTRADA-FORA"]

    def de_concreto(e):
        e.pavimentos[-1].vigas[2].perfil = ""

    def com_tubulao(e):
        e.pavimentos[0].tubuloes.append(el.Tubulao("TB1", pilares=[e.pilares[0].id]))
    assert avisos(0.0)[2] == []
    assert avisos(40.0)[2] == avisos(40.0, de_concreto)[2] == avisos(40.0, com_tubulao)[2] == []
    e, a, (d,) = avisos(40.0, de_concreto, [Criterio("vigas_esforcos", ESFORCOS_GRELHA)])
    assert d.elemento_id == a.id and d.codigo in central.DO_GLOBAL
    assert f"40,0 kN não entra nas vigas de concreto ({e.pavimentos[-1].vigas[2].nome})" in d.mensagem
