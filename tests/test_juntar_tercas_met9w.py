"""MET.9w: juntar duas terças com transpasse (D-4071).

Oráculo: abscissas somadas à mão; e dividir seguido de unir devolve a terça de partida."""
import copy

import pytest

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from tests.test_nos_e_barras_met20g import _b
from tests.test_terca_continua_edificio_met9g import ALTO, UE, _sobre_postes, _verificar


def _aplicar(e, dif):
    cm.aplicar(e, dif)
    return dif


def _tercas(e):
    return [b for b in e.barras_metalicas if b.funcao == "Terça"]


def _unir(e):
    dif = _aplicar(e, ee.unir(e, [b.id for b in _tercas(e)]))
    t, = _tercas(e)
    assert not bm.validar_barra(t, "b")
    return dif, t


@pytest.mark.parametrize("onde", [6.0, 12.0, 9.0, 11.7, 12.3, 5.5])
def test_dividir_e_unir_devolve_a_terca(onde):
    """No apoio, no meio do vão e dentro do transpasse, dos dois lados do apoio."""
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    antes = copy.deepcopy(t)
    _aplicar(e, ee.dividir(e, [t.id], distancia=onde))
    assert len(_tercas(e)) == 2
    dif, t = _unir(e)
    assert t.transpasses == ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6)) and (t.inicio, t.fim, t.nome) == (antes.inicio, antes.fim, antes.nome)
    assert ("com transpasse de 0,60 m" in dif.descricao) == (onde in (6.0, 12.0))
    assert ("perfil corrido" in dif.descricao) == (onde not in (6.0, 12.0))


def test_dividir_em_tres_e_unir():
    """Quatro vãos de 6 m em três partes de 8 m: cada corte cai no meio de um vão."""
    p, e, t = _sobre_postes((6.0, 6.0, 6.0, 6.0))
    _aplicar(e, ee.dividir(e, [t.id], partes=3))
    assert [b.transpasses for b in _tercas(e)] == [((6.0, 0.6, 0.6),), ((4.0, 0.6, 0.6),), ((2.0, 0.6, 0.6),)]
    _dif, t = _unir(e)
    assert t.transpasses == ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6), (18.0, 0.6, 0.6))


def _duas(invertida=False, **da_segunda):
    """Terças de 6 + 5 m e de 7 + 6 m, que se encontram no poste de x = 11 m."""
    p, e, t = _sobre_postes((6.0, 5.0, 7.0, 6.0))
    t.fim, t.transpasses = (11.0, 0.0, ALTO), ((6.0, 0.9, 0.6),)
    a, b = (11.0, 0.0, ALTO), (24.0, 0.0, ALTO)
    campos = {"transpasses": ((6.0, 0.7, 0.8),) if invertida else ((7.0, 0.8, 0.7),), **da_segunda}
    u = _b(e, *((b, a) if invertida else (a, b)), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, **campos)
    u.nome = "T2"
    if invertida:                                  # o mesmo lugar da seção, com o eixo ao contrário
        u.angulo = t.angulo
    return p, e, t, u


@pytest.mark.parametrize("invertida", [False, True])
def test_encontro_no_apoio_ganha_transpasse(invertida):
    """O 3º apoio da segunda fica a 11 + 7 = 18 m do início; no encontro entram as maiores medidas de cada vizinho, 0,90 e 0,80 m."""
    p, e, t, u = _duas(invertida)
    _dif, junta = _unir(e)
    assert junta.id == t.id and junta.transpasses == ((6.0, 0.9, 0.6), (11.0, 0.9, 0.8), (18.0, 0.8, 0.7))
    assert junta.comprimento == pytest.approx(24.0) and junta.articulada_inicio and junta.articulada_fim
    assert _verificar(p, e)["T1"].aproveitamento > 0.0


def test_uma_so_com_transpasse():
    p, e, _t, _u = _duas(transpasses=())
    assert _unir(e)[1].transpasses == ((6.0, 0.9, 0.6), (11.0, 0.9, 0.9))


def test_as_duas_sem_transpasse_seguem_corridas():
    p, e, t, _u = _duas(transpasses=())
    t.transpasses = ()
    dif, junta = _unir(e)
    assert junta.transpasses == () and dif.descricao == "Unir 2 barras em T1, com o perfil corrido no encontro, sem transpasse"


def test_vale_a_chapa_mais_grossa_dos_vaos_extremos():
    p, e, t, _u = _duas(chapa_extremo=3.0)
    assert _unir(e)[1].chapa_extremo == 3.0


def test_transpasse_que_nao_cabe_no_vao_e_recusado():
    """Poste a 1,60 m do encontro: 0,90 + 0,60 m deixam 0,10 m, menos de um décimo do vão."""
    p, e, t, _u = _duas()
    t.transpasses = ((9.4, 0.9, 0.6),)
    with pytest.raises(cm.ComandoRecusado, match="não cabem"):
        ee.unir(e, [b.id for b in _tercas(e)])


def test_corrente_e_viga_paralela_nao_sao_apoio():
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    _b(e, (9.0, 0.0, ALTO), (9.0, 1.5, ALTO), perfil=UE, funcao=bm.CORRENTE)
    _b(e, (8.0, 0.0, ALTO), (10.0, 0.0, ALTO), perfil=UE, funcao="Viga de cobertura")
    _aplicar(e, ee.dividir(e, [t.id], distancia=9.0))
    assert len(_unir(e)[1].transpasses) == 2


def test_corte_junto_do_apoio_metalico_volta_ao_eixo_dele():
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    _aplicar(e, ee.dividir(e, [t.id], distancia=6.015))
    assert _unir(e)[1].transpasses == ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6))


def test_dividida_em_todos_os_apoios_avisa_que_fica_sem_transpasse():
    """A medida do transpasse saiu com ele na divisão: não há de onde tirar outra."""
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    _aplicar(e, ee.dividir(e, [t.id], partes=3))
    dif, t = _unir(e)
    assert t.transpasses == () and dif.descricao.endswith("sem transpasse")


def _na_planta(apoio, encontro, **campos):
    """Três vãos de 6 m na cota da cobertura; em x = 6 m, no lugar do poste, um apoio da planta. As duas terças se encontram em `encontro`."""
    from estructo.modelo.elementos import LancePilar, Pilar, Viga
    from estructo.modelo.nos_metalicos import ARTICULADO, NoMetalico
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    base, pav = (f(e.pavimentos, key=lambda q: q.cota) for f in (min, max))
    z = pav.cota - campos.pop("abaixo", 0.0)
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if b is t or b.inicio[0] != 6.0]
    for b in e.barras_metalicas:
        if b is not t:
            b.fim = (*b.fim[:2], z)
    t.inicio, t.fim = (0.0, 0.0, z), (18.0, 0.0, z)

    def pilar(x, y):
        e.pilares.append(Pilar(nome=f"P{len(e.pilares) + 1}", x=x, y=y, nasce_pavimento_id=base.id, morre_pavimento_id=pav.id,
                               lances=[LancePilar(q.id, **(campos if apoio == "pilar" else {"b": 0.8, "h": 0.8}))
                                       for q in e.pavimentos if q is not base]))
    if apoio == "viga":
        for y in (-2.0, 2.0):
            pilar(6.0, y)
        pav.vigas.append(Viga(nome="V1", pontos=[(6.0, -2.0), (6.0, 2.0)], **{"b": 0.2, "h": 0.4, **campos}))
    elif apoio == "vinculo":
        e.nos_metalicos.append(NoMetalico(ponto=(6.0, 0.0, z), vinculo=ARTICULADO))
    elif apoio == "pilar":
        pilar(6.0, 0.0)
    _aplicar(e, ee.dividir(e, [t.id], distancia=encontro))
    for b in _tercas(e):                                    # como se tivessem sido lançadas assim, sem o transpasse do encontro
        b.transpasses = tuple(q for q in b.transpasses if abs(b.inicio[0] + q[0] - 6.0) > 0.5)
    return p, e


@pytest.mark.parametrize("apoio, encontro, campos, eixo", [
    ("viga", 6.0, {}, 6.0), ("viga", 6.08, {}, 6.0), ("viga", 5.85, {"b": 0.4}, 6.0), ("vinculo", 6.0, {}, 6.0),
    ("viga", 6.3, {"excentricidade": -0.3}, 6.3),                                        # de y = −2 para y = 2, a direita é +x
    ("viga", 5.8, {"b": 0.4, "alinhamento": "Face inferior"}, 5.8),
    ("viga", 6.0, {"dfs": 0.0, "dfs_fim": 1.0, "abaixo": 0.5}, 6.0),                     # no meio do vão o topo está 0,50 m abaixo
    ("pilar", 6.0, {}, 6.0), ("pilar", 6.15, {"b": 0.4, "h": 0.4}, 6.0)])
def test_apoio_da_planta_no_eixo_dele(apoio, encontro, campos, eixo):
    """O transpasse vai para o eixo do apoio, onde o pórtico põe o nó: a verificação da terça contínua o aceita."""
    p, e = _na_planta(apoio, encontro, **campos)
    _dif, t = _unir(e)
    onde = [s for s, _a, _d in t.transpasses]
    assert onde == pytest.approx([eixo, 12.0])
    if apoio != "vinculo":
        q = _verificar(p, e)["T1"]
        assert q.aproveitamento and not q.motivo


@pytest.mark.parametrize("apoio, encontro, campos", [
    ("nada", 6.0, {}), ("viga", 6.0, {"excentricidade": -0.3}), ("viga", 6.0, {"dfs": 0.0, "dfs_fim": 1.0, "h": 0.3})])
def test_fora_do_apoio_da_planta(apoio, encontro, campos):
    p, e = _na_planta(apoio, encontro, **campos)
    dif, t = _unir(e)
    assert [s for s, _a, _d in t.transpasses] == [12.0] and "perfil corrido" in dif.descricao


def test_cortada_ao_lado_do_eixo_da_viga_nao_ganha_outro_transpasse():
    p, e = _na_planta("viga", 9.0)
    t = _unir(e)[1]
    t.transpasses = ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6))
    _aplicar(e, ee.dividir(e, [t.id], distancia=6.08))
    assert _unir(e)[1].transpasses == ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6))
