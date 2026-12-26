"""AS.2k (D-4165): pilar de aço que nasce preso no lado de uma viga de aço, com o eixo a 20,5 cm do eixo dela.

Oráculo de estática à mão, que não depende da rigidez: o pilar sobe do mezanino com o topo solto, e o peso dele G desce pelo pé. No nó da viga o cortante
salta G, e o momento torçor salta G · e, com e = 0,205 m (Beer e Johnston, *Estática*, 9.ª ed., 3.16: a força levada a um ponto paralelo pede o binário).
As faces se encostam: 0,165 / 2 da mesa da viga + 0,246 / 2 do pilar = 0,2055 m."""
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
