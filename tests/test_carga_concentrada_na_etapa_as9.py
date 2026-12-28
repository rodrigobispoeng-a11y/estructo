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


# --- as peças do mesmo nó nas ligações, nas soldas e no pilar treliçado ----------------------------------------------------
@pytest.fixture(scope="module")
def com_pilar_no_meio():
    """O piso com mais dois pilares em x = 6 m: V3 e V4 ficam com dois vãos, um de cada lado deles. 40 kN."""
    import copy

    from estructo.aplicacoes import ligacoes_do_portico as lp
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=40.0)
    for y in (0.0, 5.0):
        q = copy.deepcopy(e.pilares[0])
        q.id, q.nome, q.x, q.y = f"{q.id}-{y}", f"PM{y:.0f}", 6.0, y
        e.pilares.append(q)
    s = cg.carregar_portico(p, e, po.gerar(p, e))
    return p, e, lp.Esforcos(p, e, (s, cm.resolver_casos(s)))


def test_o_no_se_equilibra_com_a_forca_na_mesma_posicao(com_pilar_no_meio):
    """No topo do pilar do meio só chegam barras, sem carga no próprio nó: as forças delas, e os momentos, somam zero em cada combinação. Com as posições que
    cada peça escolheu para si, a que não a escolheu entraria sem a força, e a soma não fecharia."""
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.aplicacoes import soldas_do_modelo as sm
    _p, e, x = com_pilar_no_meio
    q = next(q for q in e.pilares if q.nome == "PM0")
    no = next(n for n, c in x.xyz.items() if np.allclose(c, (q.x, q.y, H)))
    o, barras = x.xyz[no], x._saem[no]  # noqa: SLF001
    assert len(barras) == 4                                           # V3 dos dois lados, V6 e o pilar

    def sobra(casos):
        lidas = []
        for i, outro, _fora in barras:
            d = (x.xyz[outro] - o) / np.linalg.norm(x.xyz[outro] - o)
            Y = np.array([1.0, 0.0, 0.0]) if abs(d[1]) > 0.9 else np.array([0.0, 1.0, 0.0])
            eixos = np.array([d, Y, np.cross(d, Y)])
            nomes, v, _r = x._na_ponta(lp.Ponta(i, tuple(o), *map(tuple, eixos)), i, d, casos)  # noqa: SLF001
            lidas.append((nomes, v[:, :3] @ eixos, v[:, 3:] @ eixos, o))
        nomes, valores = sm.Verificador.alinhar(lidas)
        assert any(COM in n for n in nomes)
        return np.abs(sum(F for F, _M, _o in valores)).max(), np.abs(sum(M for _F, M, _o in valores)).max()
    assert sobra(x.posicoes([(i, o) for i, _c, _f in barras])) == pytest.approx((0.0, 0.0), abs=1e-3)
    assert max(sobra(())) > 20.0


def test_vigas_opostas_nas_mesmas_combinacoes(com_pilar_no_meio):
    """Cada ponta de V3 e a oposta dela vêm com a força nas mesmas posições. No pilar do meio, a diferença entre os momentos dos dois lados é a que o pilar toma, pequena."""
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    p, e, x = com_pilar_no_meio
    leitura = lj.Leitura(p, e, lp.lugares(e), x)
    pares = lp.opostas(leitura.lugares, lp.MESMO_PAINEL)
    assert len(pares) == 2
    for (a, i), (b, j) in pares:
        da, db = leitura.demanda(a), leitura.demanda(b)
        um, outro = ([n for n, k in zip(d.nomes, d.ponta) if k == q] for d, q in ((da, i), (db, j)))
        assert um == outro and any(COM in n for n in um)
        va, vb = da.valores[da.ponta == i], db.valores[db.ponta == j]
        assert np.abs(va[:, 4] - vb[:, 4]).max() < 10.0 < np.abs(va[:, 4]).max()


def test_no_pilar_trelicado_a_posicao_de_fora_leva_a_forca():
    """A posição que não pede do pilar treliçado soma 1,5 vez a força do pórtico à combinação sem ela, nos dois sentidos da curvatura."""
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=40.0)
    _por(e, cj.PILAR, [(6.0, 0.0, 0.0), (6.0, 0.0, H)])
    s = cg.carregar_portico(p, e, po.gerar(p, e))
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    k = next(k for k in v._do_conjunto if v.pecas[k].elemento.nome == "PT1-BZ2")  # noqa: SLF001
    c = next(c for c in v._nomes_moveis if c not in v._moveis[k][0] and "V7 a 2,50 m" in v._nomes_moveis[c])  # noqa: SLF001
    nomes, esf = v.alinhados([k], [c])[0]
    forca = v._so_da_forca(k, [c])[0]  # noqa: SLF001
    assert np.abs(forca[:, 0]).max() > 10.0                           # kN, de 40: longe de desprezível
    com = [i for i, n in enumerate(nomes) if COM in n]
    assert com and len(com) % 2 == 0
    for q in {nomes[i] for i in com}:
        aqui, sem = ([i for i, n in enumerate(nomes) if n == y] for y in (q, ccp.sem_a_posicao(q)))
        assert len(aqui) == len(sem) == 2
        for i, j in zip(aqui, sem):
            assert esf[i] - esf[j] == pytest.approx(1.5 * forca)


def test_solda_com_a_escada_numa_das_barras_so():
    """A combinação com quem sobe na escada só existe na barra que a segura; as outras entram com a mesma combinação sem ela."""
    from estructo.aco.apoio_marinheiro import SOMA
    from estructo.aplicacoes import soldas_do_modelo as sm
    um, o = np.ones((1, 3)), np.zeros(3)
    nomes, ((F, _M, _o), (G, _N, _q)) = sm.Verificador.alinhar([(["ELU1", "ELU1" + SOMA], np.vstack([um, 5 * um]), np.zeros((2, 3)), o), (["ELU1"], 2 * um, 0 * um, o)])
    assert nomes == ["ELU1", "ELU1" + SOMA] and F[:, 0].tolist() == [1.0, 5.0] and G[:, 0].tolist() == [2.0, 2.0]


def test_solda_com_a_forca_na_borda_do_vao_numa_das_barras_so():
    """A barra que recebe a força na borda separa os dois sentidos dela; a outra entra em cada um com a combinação que tem, com a carga concentrada ou sem ela."""
    from estructo.aplicacoes import soldas_do_modelo as sm
    um, o = np.ones((1, 3)), np.zeros(3)
    posicao = " com carga concentrada em V6 a 2,50 m"
    com_borda = [f"ELU1{x}, borda do vão {y}" for y in ("tracionando", "comprimindo") for x in ("", posicao)]
    nomes, ((F, _M, _o), (G, _N, _q)) = sm.Verificador.alinhar([(com_borda, np.arange(4.0)[:, None] * um, np.zeros((4, 3)), o), (["ELU1", "ELU1" + posicao], np.vstack([7 * um, 9 * um]), np.zeros((2, 3)), o)])
    pares = dict(zip(nomes, zip(F[:, 0], G[:, 0])))
    assert pares == {com_borda[0]: (0.0, 7.0), com_borda[1]: (1.0, 9.0), com_borda[2]: (2.0, 7.0), com_borda[3]: (3.0, 9.0)}


def test_ligacoes_com_a_quebra_e_a_carga_nas_posicoes_do_no(com_pilar_no_meio):
    """Nas posições das outras peças do nó, os esforços para as ligações, com a torção da conta da peça, são os mesmos que ela dá nas dela, e as contas guardadas não mudam."""
    _p, _e, x = com_pilar_no_meio
    v = x.v
    todos = tuple(dict.fromkeys(c for k in range(len(v.pecas)) for c in v._moveis.get(k, ((),))[0]))  # noqa: SLF001
    for k in range(len(v.pecas)):
        antes, nomes = v.esforcos_nas_ligacoes(k)
        esf, inteiros = v.nas_ligacoes_em(k, todos)
        assert len(esf) == len(inteiros) == len(set(inteiros)) and set(nomes) <= set(inteiros)
        assert esf[[inteiros.index(n) for n in nomes]] == pytest.approx(antes, abs=1e-6)
        assert v.esforcos_nas_ligacoes(k)[0] == pytest.approx(antes, abs=1e-9)


def test_a_parede_do_pilar_de_tubo_com_a_forca_na_posicao_da_viga():
    """A força em cima da viga ainda comprime o pilar, embora a posição dela não esteja entre as que pedem dele: 900 kN sem a força, 1000 com ela."""
    from estructo.aplicacoes import soldas_do_modelo as sm
    from tests.test_parede_do_tubo_met25r import FLEXAO, TUBO, Y, _conta, _momento, _no, _solda, lgm
    g, p, _b = _no(Y, pilar=TUBO, misula=lgm.SEM_MISULA)
    caso, base, com = "CC1", "ELU 1", "ELU 1 com carga concentrada em V1 a 2,50 m"

    class Falsos:
        @staticmethod
        def posicoes(lidas):
            return (caso,) if any(i != p.id for i, _o in lidas) else ()

        @staticmethod
        def _na_ponta(q, casos=()):
            eixos = np.array([q.X, q.Y, q.Z])
            do_pilar = q.peca == p.id
            nomes = [base, com] if casos or not do_pilar else [base]
            linhas = []
            for n in nomes:
                if do_pilar:
                    F, m = np.array([0.0, 0.0, -(1000.0 if n == com else 900.0) * (1 if q.X[2] > 0 else -1)]), np.zeros(3)
                else:
                    F, m = map(np.array, _momento(40.0 if n == com else 20.0))
                linhas.append(np.concatenate([eixos @ F, eixos @ m]))
            return nomes, np.array(linhas), False
    v = sm.Verificador(g.projeto, g.e, Falsos())
    x = _solda(v, g, "P", "V0")
    q = v.prismas[p.id][0]
    n = 1000 / v.secao(q, 3.5).area / v.aco(q).fy / 1000
    assert next(c.valor for c in _conta(x, FLEXAO).passos if c.simbolo.startswith("Compressão")) == pytest.approx(n, rel=1e-3)
    assert not v._casos and not v._lidas  # noqa: SLF001
