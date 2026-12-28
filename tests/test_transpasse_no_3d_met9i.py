"""MET.9i: a terça com transpasse no 3D, com um perfil por vão, e nas edições que mudam as pontas dela.

Oráculo: comprimentos e abscissas somados à mão."""
import math

import pytest

from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo.perfis_metalicos import perfil
from tests.test_terca_continua_edificio_met9g import UE, _sobre_postes, _verificar


def test_um_perfil_por_vao_no_comprimento_de_fabricacao():
    """Três vãos de 6 m com 0,60 m para cada lado: 6,60 + 7,20 + 6,60 m, sobrepostos 1,20 m em cada apoio."""
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    s = solidos_do_elemento(e, t.id)
    assert [(round(q.caixa[0], 3), round(q.caixa[3], 3)) for q in s] == [(0.0, 6.6), (5.4, 12.6), (11.4, 18.0)]
    assert len({q.id for q in s}) == 3 and {q.elemento_id for q in s} == {t.id}
    area = s[0].volume_exato / 6.6
    assert sum(q.volume_exato for q in s) == pytest.approx(20.4 * area)
    # o do meio fica ao lado, à espessura da alma
    assert s[1].caixa[1] - s[0].caixa[1] == pytest.approx(perfil(UE).tw / 1000, abs=1e-6) and s[2].caixa[1] == pytest.approx(s[0].caixa[1])
    t.transpasses = ()
    inteira, = solidos_do_elemento(e, t.id)
    assert inteira.volume_exato == pytest.approx(18.0 * area) and inteira.id == s[0].id


@pytest.mark.parametrize("inicio, fim, esperado", [
    ((0.0, 0.0), (12.0, 0.0), ((6.0, 0.6, 0.6),)),                                   # cortada no 3º apoio: ele passa a ser ponta
    ((6.0, 0.0), (18.0, 0.0), ((6.0, 0.6, 0.6),)),                                   # cortada no 2º: o 3º fica a 6 m do novo início
    ((0.0, 0.0), (12.3, 0.0), ((6.0, 0.6, 0.6), (12.0, 0.6, 0.3))),                  # sobra só 0,30 m depois do apoio
    ((-1.0, 0.0), (18.0, 0.0), ((7.0, 0.6, 0.6), (13.0, 0.6, 0.6))),                 # esticada para trás
    ((18.0, 0.0), (0.0, 0.0), ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6))),                  # invertida
    ((0.0, 2.0), (18.0, 2.0), ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6))),                  # só mudou de lugar
    ((3.0, 0.0), (21.0, 0.0), ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6)))])                 # andou na própria reta
def test_mudar_as_pontas_leva_os_transpasses(inicio, fim, esperado):
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    dif = cm.alterar(e, t.id, inicio=(*inicio, 4.0), fim=(*fim, 4.0))
    depois = dif.alterados[0].depois
    assert [tuple(map(pytest.approx, x)) for x in esperado] == list(depois.transpasses)
    assert t.transpasses == ((6.0, 0.6, 0.6), (12.0, 0.6, 0.6)) and not bm.validar_barra(depois, "b")


def test_lados_diferentes_trocam_na_barra_invertida():
    p, e, t = _sobre_postes((6.0, 6.0))
    t.transpasses = ((6.0, 0.9, 0.5),)
    assert bm.transpasses_na_nova_posicao(t, t.fim, t.inicio) == ((6.0, 0.5, 0.9),)
    # vãos de 5 e 7 m, invertida e 2 m para o lado: o apoio passa a 7 m do novo início
    t.transpasses = ((5.0, 0.9, 0.5),)
    assert bm.transpasses_na_nova_posicao(t, (12.0, 2.0, 4.0), (0.0, 2.0, 4.0)) == ((7.0, 0.5, 0.9),)
    # 2 m mais curta no início e 2 m para o lado: 5 − 2 = 3 m
    assert bm.transpasses_na_nova_posicao(t, (2.0, 2.0, 4.0), (12.0, 2.0, 4.0)) == ((3.0, 0.9, 0.5),)


def test_levar_a_terca_de_lado_uma_ponta_por_vez():
    """Tesouras em planos paralelos a cada 6 m: com uma ponta 3 m para o lado, a linha mede √(18² + 3²) = 18,248 m e o 1º apoio fica a um terço
    dela, 6,083 m; com as duas, volta a 6 m."""
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    terco = math.hypot(18.0, 3.0) / 3
    for ponta, y, esperado in (("inicio", 3.0, terco), ("fim", 3.0, 6.0), ("fim", 0.0, terco), ("inicio", 0.0, 6.0)):
        x, _y, z = getattr(t, ponta)
        cm.aplicar(e, cm.alterar(e, t.id, **{ponta: (x, y, z)}))
        t = next(b for b in e.barras_metalicas if b.id == t.id)
        assert [s for s, _a, _d in t.transpasses] == pytest.approx([esperado, 2 * esperado], abs=1e-5)


def test_ponta_arrastada_no_tekla():
    from estructo.tekla import atualizar as at
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    at._Plano._por(None, t, "pontas", ((6.0, 0.0, 4.0), (18.0, 0.0, 4.0)), "")
    assert t.transpasses == ((6.0, 0.6, 0.6),)


def test_pincel_nao_leva_o_transpasse():
    """O apoio é do lugar da barra: o pincel não o leva para outra terça."""
    assert "transpasses" in cm.FORA_DA_COPIA["BarraMetalica"]


@pytest.mark.parametrize("ponta", ["x", (1.0, 2.0), (None, 0.0, 0.0), (math.inf, 0.0, 0.0)])
def test_ponta_mal_escrita_e_recusada(ponta):
    p, e, t = _sobre_postes((6.0, 6.0))
    for transpasses in (t.transpasses, ()):
        t.transpasses = transpasses
        with pytest.raises(cm.ComandoRecusado, match="três números"):
            cm.alterar(e, t.id, inicio=ponta)


def test_ifc_leva_um_perfil_por_vao(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    caminho = tmp_path / "terca.ifc"
    exportar_edificio(e, caminho, p)
    f = ifcopenshell.open(str(caminho))
    membros = [m for m in f.by_type("IfcMember") if m.Name.startswith(t.nome)]
    assert len(membros) == 3 and len({m.GlobalId for m in membros}) == 3


def test_fabricacao_lista_um_perfil_por_vao():
    """Três vãos de 6 m com 0,60 m para cada lado: 6,60 + 7,20 + 6,60 m na lista de peças, e não uma barra de 18 m."""
    from estructo.aco import fabricacao as fb
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    f = fb.fabricacao(e)
    pecas = [x for m in f.barras for x in m.pecas if x.elemento_id == t.id]
    assert sorted(round((x.s1 - x.s0) / 1000, 2) for x in pecas) == [6.6, 6.6, 7.2]
