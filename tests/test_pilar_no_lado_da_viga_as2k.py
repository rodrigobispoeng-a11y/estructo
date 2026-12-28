"""AS.2k (D-4165): pilar de aço que nasce preso no lado de uma viga de aço, com o eixo a 20,5 cm do eixo dela.

Oráculo de estática à mão, que não depende da rigidez: o pilar sobe do mezanino com o topo solto, e o peso dele G desce pelo pé. No nó da viga o cortante
salta G, e o momento torçor salta G · e, com e = 0,205 m (Beer e Johnston, *Estática*, 9.ª ed., 3.16: a força levada a um ponto paralelo pede o binário).
As faces se encostam: 0,165 / 2 da mesa da viga + 0,246 / 2 do pilar = 0,2055 m."""
import math

import pytest

from estructo.analitico import cargas, pilares_nascendo as pn, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv
from tests.test_vistas_de_trabalho_met20c import HP, _galpao

E = 0.205


def _caso(y=E, com_pilar=True):
    p, e = _galpao()
    _f, m, c = e.pavimentos
    c.vigas.pop(0)                                                       # a viga da cobertura na mesma linha seguraria o topo
    q = el.Pilar(nome="P7", x=3.0, y=y, nasce_pavimento_id=m.id, morre_pavimento_id=c.id, nasce_em="Viga")
    q.lances = [el.LancePilar(c.id, perfil=HP)]
    if com_pilar:
        e.pilares.append(q)
    return p, e, q, m.vigas[0]


def _confere(p, e, q, v, braco):
    """A consistência, a transição, o pórtico e a grelha dizem o mesmo; `braco`: do eixo da viga ao centro do pilar."""
    assert cp.apoio_do_pilar(e, q) and any(i == v.id for i, _k in pn.vigas_de_transicao(e))
    s, r, erros = _portico(p, e)
    assert erros == []
    pe, = [b for b in s.barras if b.origem[0].elemento_id == q.id]
    G = 62.0 * 9.81 / 1000.0 * 3.0
    assert r.esforcos[pe.id][0] == pytest.approx(G, rel=0.02)
    c, = [c for c in pv.resolver_grelha(p, e, e.pavimentos[1].id, 1).snapshot.cargas_concentradas if c.origem[0].elemento_id == q.id and c.caso == "PP"]
    assert -c.forca[2] == pytest.approx(G, rel=0.02)
    assert math.hypot(*c.momento) == pytest.approx(-c.forca[2] * braco, rel=1e-6)


@pytest.mark.parametrize("campos, y", [({"excentricidade": 0.05}, 0.05 + E), ({"alinhamento": "Face superior"}, -0.0825 - E),
                                       ({"alinhamento": "Face inferior"}, 0.0825 + E), ({"excentricidade": -0.05}, -0.05 + E)])
def test_mede_do_eixo_da_secao_da_viga(campos, y):
    """A viga de 0,165 m lançada pela face tem o eixo da seção a 0,0825 m da linha desenhada."""
    p, e, q, v = _caso(y)
    for k, x in campos.items():
        setattr(v, k, x)
    _confere(p, e, q, v, E)


def test_a_linha_desenhada_perto_nao_basta():
    """Lançada pela face superior, a viga fica toda para baixo da linha: sobram 8 cm entre as faces."""
    p, e, q, v = _caso(E)
    v.alinhamento = "Face superior"
    assert not cp.apoio_do_pilar(e, q) and pn.vigas_de_transicao(e) == set() and "K2-NASCE-VIGA" in _portico(p, e)[2]


@pytest.mark.parametrize("x", [13.1, 13.3, 13.7, 14.3, 15.1])
def test_na_ponta_do_balanco(x):
    p, e, q, v = _caso()
    v.pontos, q.x = [(0.0, 0.0), (6.0, 0.0), (12.0, 0.0), (x, 0.0)], x
    _confere(p, e, q, v, E)


def test_do_lado_de_fora_do_vertice_da_viga_poligonal():
    """O centro não se projeta em nenhum dos dois trechos: o ponto da viga mais perto dele é o vértice, a 0,205 m."""
    p, e, q, v = _caso(-0.5 - E)
    v.pontos = [(0.0, 0.0), (3.0, -0.5), (6.0, 0.0), (12.0, 0.0)]
    _confere(p, e, q, v, E)


def _portico(p, e):
    s = portico.gerar(p, e)
    erros = [d.codigo for d in s.diagnosticos if d.gravidade == "erro"]
    return (None, None, erros) if erros else ((s := cargas.carregar_portico(p, e, s)), ss.resolver_snapshot(s, "PP"), erros)


def _peso(r):
    return sum(x[2] for x in r.reacoes.values())


@pytest.mark.parametrize("lado", [1.0, -1.0])
def test_o_peso_vai_a_viga_com_a_excentricidade(lado):
    p, e, q, v = _caso(lado * E)
    s, r, _ = _portico(p, e)
    p0, e0, *_ = _caso(com_pilar=False)
    G = _peso(r) - _peso(_portico(p0, e0)[1])
    assert G == pytest.approx(62.0 * 9.81 / 1000.0 * 3.0, rel=0.02)                          # HP 250 × 62,0: 62 kg/m, 3 m
    pe, = [b for b in s.barras if b.origem[0].elemento_id == q.id]
    f = r.esforcos[pe.id]
    assert f[0] == pytest.approx(G) and max(abs(x) for x in f[1:6]) < 1e-6                   # só a normal chega ao pé
    antes, depois = sorted((b for b in s.barras if b.origem[0].elemento_id == v.id), key=lambda b: b.origem[0].intervalo)[:2]
    a, d = r.esforcos[antes.id], r.esforcos[depois.id]
    assert (antes.origem[0].intervalo[1], depois.origem[0].intervalo[0]) == (3.0, 3.0)
    assert -(a[8] + d[2]) == pytest.approx(G, rel=1e-6)
    assert abs(a[9] + d[3]) == pytest.approx(G * E, rel=1e-6)
    assert any(x.codigo == "K2-PILAR-NA-LARGURA" and x.mensagem.startswith("P7: nasce preso no lado da V1") for x in s.diagnosticos)


def test_a_grelha_recebe_a_carga_com_o_momento():
    p, e, q, _v = _caso()
    proc = pv.resolver_grelha(p, e, e.pavimentos[1].id, 1)
    c, = [c for c in proc.snapshot.cargas_concentradas if c.origem[0].elemento_id == q.id and c.caso == "PP"]
    assert c.forca[2] == pytest.approx(-62.0 * 9.81 / 1000.0 * 3.0, rel=0.02)
    assert c.momento == pytest.approx((E * c.forca[2], 0.0, 0.0), abs=1e-9)                   # r × F, com r = (0; 0,205; 0)


def test_consistencia_e_transicao():
    _p, e, q, v = _caso()
    assert cp.apoio_do_pilar(e, q) and cp.base_do_pilar(e, q, e.pavimentos[1]) == [v]
    assert pn.vigas_de_transicao(e) == {(v.id, 1)}


@pytest.mark.parametrize("muda", ["longe", "viga de concreto", "pilar de concreto", "fora da ponta"])
def test_o_que_nao_segura_no_lado(muda):
    p, e, q, v = _caso(E + 0.01 if muda == "longe" else E)
    if muda == "viga de concreto":
        v.perfil = ""
    elif muda == "pilar de concreto":
        q.lances[0].perfil = ""
        q.lances[0].b = q.lances[0].h = 0.25
    elif muda == "fora da ponta":
        q.x = -0.01
    assert not cp.apoio_do_pilar(e, q)
    if muda == "longe":
        assert "K2-NASCE-VIGA" in _portico(p, e)[2]
