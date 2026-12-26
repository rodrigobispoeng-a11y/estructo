"""PRE.23m (26/12/2026, D-4107): o desaprumo somado ao vento no diafragma da laje de painéis. Oráculo: peso à mão × θ1."""
import math
from types import SimpleNamespace

import pytest
from test_diafragma_pre23i import galpao
from test_laje_pi_edificio_pre23 import secao

from estructo import execucao_global as eg
from estructo import relatorio_pecas as rp
from estructo.lajes import diafragma_pre as dg
from estructo.modelo import Criterio

VIGAS = (2 * 30.0 + 4 * 8.0) * 0.40 * 0.90 * 25.0            # 828 kN
PILARES = 8 * 0.40 * 0.40 * 4.0 * 25.0                       # 128 kN
LAJES = 3 * 9.60 * 7.60 * (secao().area / 2.50 + 0.05) * 25.0     # entre as faces das vigas: painéis de 2,50 m e capa de 5 cm


def com_desaprumo(projeto, e):
    projeto.criterios = [c for c in projeto.criterios if c.chave != "desaprumo_no_portico"]
    projeto.criterios.append(Criterio("desaprumo_no_portico", 1.0, "edifício", e.id))


def _das(projeto, e, graus):
    return [d for d in dg.verificar(projeto, e) if d.graus == graus]


def test_sem_o_criterio_nada_muda():
    """O padrão, como o pórtico: o desaprumo fica de fora, e o relatório não fala dele."""
    projeto, e, _pav = galpao()
    lista = dg.verificar(projeto, e)
    assert not any(d.com_desaprumo for d in lista)
    pagina = rp.pagina(SimpleNamespace(edificio=e, projeto=projeto, resultado=SimpleNamespace(lajes={}, diafragmas=lista)))
    assert "desaprumo está somado" not in pagina


def test_desaprumo_somado_ao_vento():
    """Pé-direito de 4 m: θ1 = 1/(100·√4) = 1/200. O vento a 0° pega a fachada de 8 m e fica no caso «combinados» da regra de 30 %: a força do piso
    cresce 1/200 do peso das vigas, das lajes e dos pilares, e os esforços da laje, simétrica, na mesma proporção."""
    projeto, e, _pav = galpao()
    antes = _das(projeto, e, 0)[0]
    com_desaprumo(projeto, e)
    d = _das(projeto, e, 0)[0]
    assert d.com_desaprumo and not d.motivo
    assert d.forca - antes.forca == pytest.approx((VIGAS + PILARES + LAJES) / 200.0, rel=0.02)
    assert d.vd / antes.vd == pytest.approx(d.forca / antes.forca, rel=0.02)
    assert d.junta / antes.junta == pytest.approx(d.forca / antes.forca, rel=0.02)
    pagina = rp.pagina(SimpleNamespace(edificio=e, projeto=projeto, resultado=SimpleNamespace(lajes={}, diafragmas=[d])))
    assert "O desaprumo está somado ao vento" in pagina


def test_vento_que_manda_dispensa_o_desaprumo():
    """A 90° a fachada de 30 m dá um vento de que o desaprumo não chega a 30 %: fica só o vento (NBR 6118:2023, 11.3.3.4.1)."""
    projeto, e, _pav = galpao()
    antes = _das(projeto, e, 90)[0]
    com_desaprumo(projeto, e)
    assert _das(projeto, e, 90)[0].forca == pytest.approx(antes.forca, rel=1e-9)


def test_pares_que_se_somam():
    casos = [SimpleNamespace(angulo=0.0, nome="Vento 0°"), SimpleNamespace(angulo=math.radians(45.0), nome="Vento 45°")]
    resultados = dict.fromkeys(("Vento 0°", "Vento 45°", "Desaprumo 0°", "Desaprumo 90°", "Desaprumo 180°"))
    pares = [x for _a, x in dg._grupos(casos, resultados) if len(x) > 1]
    assert pares == [("Vento 0°", "Desaprumo 0°"), ("Vento 45°", "Desaprumo 0°"), ("Vento 45°", "Desaprumo 90°")]
    todos = [x for _a, x in dg._grupos(casos, resultados, False) if len(x) > 1]
    assert len(todos) == 2 * 3 and ("Vento 0°", "Desaprumo 90°") in todos


def test_o_global_que_detalha_nao_remonta_o_portico(monkeypatch):
    from estructo.aplicacoes import pilares_do_modelo as pmo
    projeto, e, _pav = galpao()
    com_desaprumo(projeto, e)
    vezes, original = [], pmo.montar_volta
    monkeypatch.setattr(pmo, "montar_volta", lambda *a, **k: vezes.append(a[2]) or original(*a, **k))
    r = eg.executar(projeto, e, ("grelhas", "portico"), detalhar=True)
    assert r.diafragmas and all(d.com_desaprumo for d in r.diafragmas) and "o diafragma" not in vezes


def test_em_pedacos_e_no_segundo_piso():
    """O equilíbrio de cada pedaço fecha com as cargas horizontais nas barras, e os dois pedaços iguais recebem o mesmo."""
    projeto, e, pav = galpao()
    com_desaprumo(projeto, e)
    e.vento.v0 = 20.0
    del pav.lajes[1]
    a, b = _das(projeto, e, 90)
    assert not a.motivo and not b.motivo and a.com_desaprumo
    assert a.forca == pytest.approx(b.forca, rel=1e-3) and a.vd == pytest.approx(b.vd, rel=1e-3)


@pytest.mark.parametrize("com", [False, True])
def test_no_global(com):
    """O global passa o pórtico dele, já com as cargas, e dá o mesmo que a conta avulsa."""
    projeto, e, _pav = galpao()
    if com:
        com_desaprumo(projeto, e)
    r = eg.executar(projeto, e, ("grelhas", "portico"))
    avulso = dg.verificar(projeto, e)
    assert [d.com_desaprumo for d in r.diafragmas] == [com, com]
    for x, y in zip(r.diafragmas, avulso, strict=True):
        assert x.forca == pytest.approx(y.forca, rel=1e-6) and x.junta == pytest.approx(y.junta, rel=1e-6)
