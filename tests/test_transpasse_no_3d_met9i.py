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
    girada = bm.transpasses_na_nova_posicao(t, (0.0, 0.0, 4.0), (0.0, 13.0, 4.0))        # outra direção: conta do início, que ficou
    assert girada == ((6.0, 0.9, 0.5),) and math.isclose(t.comprimento, 12.0)


def test_cortada_no_apoio_continua_verificada():
    """De três vãos para dois: a linha que sobra tem um transpasse e é verificada como as outras."""
    p, e, t = _sobre_postes((6.0, 6.0, 6.0), permanente=0.3)
    cm.aplicar(e, cm.alterar(e, t.id, fim=(12.0, 0.0, 4.0)))
    q = _verificar(p, e)["T1"]
    assert not q.motivo and q.comprimento == pytest.approx(12.0) and any("6,00 + 6,00 m" in a for a in q.avisos)


def test_ifc_leva_um_perfil_por_vao(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    caminho = tmp_path / "terca.ifc"
    exportar_edificio(e, caminho, p)
    f = ifcopenshell.open(str(caminho))
    membros = [m for m in f.by_type("IfcMember") if m.Name.startswith(t.nome)]
    assert len(membros) == 3 and len({m.GlobalId for m in membros}) == 3
