"""A carga concentrada do steel deck com as etapas de montagem, o guarda-corpo e as peças do mesmo nó (junção da pilha do steel deck com a da calha). Contas à mão."""
import numpy as np
import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import cargas as cg
from estructo.analitico import combinacoes as cm
from estructo.analitico import portico as po
from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import etapas_montagem as em
from tests.test_macros_metalicas_met20d import H, _por
from tests.test_viga_mista_as9g import _piso

P = 12.0
COM = " com carga concentrada"


def _na_etapa(fracao):
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=P)
    ultimo = em.pisos(e)[-1].numero
    return e, ec.projeto_da_etapa(p, e, em.EtapaMontagem("Etapa 1", "e1", montada={"": ultimo}, solidarizada={"": ultimo}, variavel=fracao))


@pytest.mark.parametrize("fracao", [1.0, 0.5])
def test_a_forca_entra_na_fracao_da_variavel(fracao):
    """Cada posição leva ao pórtico da etapa a força do modelo vezes a fração das cargas variáveis."""
    e, x = _na_etapa(fracao)
    no_modelo, na_etapa = ({o.forca for o in ccp.posicoes(q)} for q in (e, x.edificio))
    assert no_modelo and sorted(na_etapa) == pytest.approx(sorted(f * fracao for f in no_modelo))
    assert all(c.parametros.get("carga_concentrada", P) == P for c in e.conjuntos_metalicos)          # o modelo não muda


def test_sem_variavel_na_etapa_nao_ha_forca():
    _e, x = _na_etapa(0.0)
    assert not ccp.posicoes(x.edificio)


def test_o_nome_sem_a_posicao_guarda_a_etapa():
    posicao = " com carga concentrada em V6 a 2,50 m"
    assert ccp.sem_a_posicao(f"ELU1/PP{posicao}") == "ELU1/PP"
    assert ccp.sem_a_posicao(f"ELU1/PP{posicao} (posição 2) (Etapa 1)") == "ELU1/PP (Etapa 1)"
    assert ccp.sem_a_posicao(f"ELU1/PP (Etapa 1){posicao}") == "ELU1/PP (Etapa 1)"


@pytest.fixture(scope="module")
def verificador():
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=P)
    s = cg.carregar_portico(p, e, po.gerar(p, e))
    return ve.Verificador(p, e, (s, cm.resolver_casos(s)))


def test_pecas_do_no_nas_mesmas_combinacoes(verificador):
    """As posições que pedem de cada peça são outras; no nó, todas levam as de todas, na mesma ordem. A linha da posição que a peça não tinha é a da combinação
    mais 1,5 vez a força sozinha."""
    v = verificador
    ks = list(range(len(v.pecas)))
    assert len({tuple(v._nomes_da(k)) for k in ks}) > 1  # noqa: SLF001
    juntas = v.alinhados(ks)
    assert len({tuple(nomes) for nomes, _esf in juntas}) == 1 and all(len(nomes) == len(esf) for nomes, esf in juntas)
    das_duas = 0
    for k, (nomes, esf) in zip(ks, juntas):
        antes, dela = dict(zip(nomes, esf)), dict(zip(v._nomes_da(k), v._esforcos(k)))  # noqa: SLF001
        assert all(np.allclose(antes[n], q) for n, q in dela.items())
        novas = [n for n in nomes if n not in dela]
        das_duas += len(novas)
        for n in novas[:5]:
            caso = next(c for c, texto in v._nomes_moveis.items() if n.endswith(" com " + texto))  # noqa: SLF001
            assert np.allclose(antes[n] - antes[ccp.sem_a_posicao(n)], 1.5 * v._so_da_forca(k, [caso])[0], atol=1e-6)  # noqa: SLF001
    assert das_duas


def test_torcao_na_ordem_das_combinacoes_da_peca(verificador):
    """O T que vai à conta da torção é o de `_esforcos`, combinação a combinação."""
    v = verificador
    for k in range(len(v.pecas)):
        assert np.allclose(v._t_do_portico(k)[v.linhas_da(k)], v._esforcos(k)[..., 3], atol=1e-9)  # noqa: SLF001


def test_a_forca_junto_do_vao_com_requadro():
    """Vão de 1,4 × 1,5 m com requadro. A laje acaba nele: a travessa da borda não tem balanço e recebe a força inteira, e não P·(1 + c/L) com o `c` até o outro
    lado do piso. O barrote, ao longo das nervuras, também a recebe, no meio e nas pontas."""
    _p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=P)
    antes = {(o.peca, round(o.x, 2)): o.forca for o in ccp.posicoes(e)}
    _por(e, cj.VAZAR, [(3.8, 1.5, H), (5.2, 1.5, H), (5.2, 3.0, H), (3.8, 3.0, H)], normal=(0.0, 0.0, 1.0))
    por: dict = {}
    for o in ccp.posicoes(e):
        por.setdefault(o.peca, {})[round(o.x, 2)] = o.forca
    for nome in ("AP1-T1", "AP1-T2", "AP1-B1", "AP1-B2"):
        assert list(por[nome].values()) == pytest.approx([P] * len(por[nome]))
    compridos = {b.nome: b.comprimento for b in e.barras_metalicas}
    assert {0.05, round(compridos["AP1-B1"] / 2, 2), round(compridos["AP1-B1"] - 0.05, 2)} <= set(por["AP1-B1"])
    assert max(por["V5"].values()) == pytest.approx(max(f for (n, _x), f in antes.items() if n == "V5"))


def test_o_reforco_do_vao_avisa_que_a_carga_concentrada_nao_entra():
    from estructo.aco import armadura_laje_mista as al
    for carga in (0.0, P):
        _p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=carga)
        _por(e, cj.VAZAR, [(4.0, 1.5, H), (5.0, 1.5, H), (5.0, 2.1, H), (4.0, 2.1, H)], normal=(0.0, 0.0, 1.0))
        (x,) = al.do_edificio(e)
        assert x.reforcos and any("AP1: a carga concentrada não entra" in a for a in x.avisos) == bool(carga)
