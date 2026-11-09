"""J.1: o que a planta de lançamento desenha (sem Qt), no edifício de exemplo (`tools/exemplo_3d.py`).

Oráculos manuais, contados no código do exemplo:
- Fundação: os 12 pilares nascem nela. Térreo: os 12 passam; 7 vigas (3 em x, 4 em y), 6 lajes e a abertura A1.
- Tipo com o vizinho de baixo (Térreo): 7 vigas + 6 lajes + 1 abertura esmaecidas = 14 figuras na camada "abaixo".
- Cobertura: os 8 pilares de fora do núcleo têm o último lance no Tipo, então morrem nela (tracejados); os 4 do núcleo
  passam, com a seção reduzida 25×50 do lance da cobertura. Reservatório: os 4 do núcleo morrem (lance 25×50).
- P6 (4,5; 5,0), núcleo 30×60, centro: cantos (4,35; 4,70), (4,65; 4,70), (4,65; 5,30), (4,35; 5,30).
- P2 (4,5; 0,0), fachada 20×50 girada 90°: o b (20) fica em y e o h (50) em x → x de 4,25 a 4,75, y de −0,10 a 0,10.
- Caixa do Tipo: P1 de canto 20×40 sem giro em (0; 0) → x desde −0,10 e y desde −0,20; P4 em x = 14 → até 14,10.
- V1 do Tipo (y = 0, b = 15, eixo): faixa de y = −0,075 a +0,075, x de 0 a 14.
- Passo da grade com 24 px no mínimo: 100 px/m → 0,24 m → 0,5 m; 1000 px/m → 0,024 → 0,05; 2 px/m → 12 → 20.
"""
import pytest

from estructo import planta as pl
from estructo.geometria import snaps
from tools.exemplo_3d import edificio_exemplo


@pytest.fixture(scope="module")
def ed():
    return edificio_exemplo()


def _pav(ed, nome):
    return next(p for p in ed.pavimentos if p.nome == nome)


def _caixa(contorno):
    xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
    return min(xs), min(ys), max(xs), max(ys)


def _por_tipo(figs, tipo, camada="ativo"):
    return [f for f in figs if f.tipo == tipo and f.camada == camada]


def test_pilares_nascem_passam_e_morrem(ed):
    fund = pl.figuras_da_planta(ed, _pav(ed, "Fundação").id)
    assert len(_por_tipo(fund, "Pilar")) == 12 and {f.situacao for f in fund if f.tipo == "Pilar"} == {"nasce"}
    terreo = pl.figuras_da_planta(ed, _pav(ed, "Térreo").id)
    assert {f.situacao for f in _por_tipo(terreo, "Pilar")} == {"passa"}
    cob = _por_tipo(pl.figuras_da_planta(ed, _pav(ed, "Cobertura").id), "Pilar")
    morrem = [f for f in cob if f.situacao == "morre"]
    passam = [f for f in cob if f.situacao == "passa"]
    assert len(morrem) == 8 and len(passam) == 4 and all(f.tracejado for f in morrem)
    assert {f.rotulo.split()[1] for f in passam} == {"25x50"}
    res = _por_tipo(pl.figuras_da_planta(ed, _pav(ed, "Reservatório").id), "Pilar")
    assert len(res) == 4 and {f.situacao for f in res} == {"morre"} and {f.rotulo.split()[1] for f in res} == {"25x50"}
    assert all(f.diagonais for f in _por_tipo(fund, "Pilar"))


def test_secao_do_pilar_em_planta(ed):
    tipo = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    p6 = next(f for f in tipo if f.nome == "P6")
    esperado = sorted([(4.35, 4.7), (4.65, 4.7), (4.65, 5.3), (4.35, 5.3)])
    assert [c for p in sorted(p6.contornos[0]) for c in p] == pytest.approx([c for p in esperado for c in p])
    assert p6.rotulo == "P6 30x60" and p6.eixo == ((4.5, 5.0),)
    p2 = next(f for f in tipo if f.nome == "P2")
    assert _caixa(p2.contornos[0]) == pytest.approx((4.25, -0.10, 4.75, 0.10))


def test_vigas_lajes_e_aberturas(ed):
    terreo = pl.figuras_da_planta(ed, _pav(ed, "Térreo").id)
    assert len(_por_tipo(terreo, "Viga")) == 7 and len(_por_tipo(terreo, "Laje")) == 6
    assert [f.nome for f in _por_tipo(terreo, "Abertura")] == ["A1"] and _por_tipo(terreo, "Abertura")[0].diagonais
    tipo = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    v1 = next(f for f in _por_tipo(tipo, "Viga") if f.nome == "V1")
    assert _caixa(v1.contornos[0]) == pytest.approx((0.0, -0.075, 14.0, 0.075))
    assert v1.rotulo == "V1 15x50" and v1.eixo == ((0.0, 0.0), (14.0, 0.0))
    em_l = next(f for f in _por_tipo(tipo, "Viga") if len(f.eixo) == 4)
    assert len(em_l.contornos) == 3                       # um retângulo por trecho
    com_furo = next(f for f in _por_tipo(tipo, "Laje") if f.furos)
    assert _caixa(com_furo.furos[0]) == pytest.approx((6.5, 2.0, 7.5, 3.2))
    sacada = next(f for f in _por_tipo(tipo, "Laje") if "reb." in f.rotulo)
    assert sacada.rotulo.endswith("h=10 reb. 5")
    cob = pl.figuras_da_planta(ed, _pav(ed, "Cobertura").id)
    assert next(f for f in cob if f.nome == "V20").rotulo == "V20 15x60 dfs -50"


def test_vizinhos_esmaecidos(ed):
    tipo = _pav(ed, "Tipo").id
    abaixo = [f for f in pl.figuras_da_planta(ed, tipo) if f.camada == "abaixo"]
    assert len(abaixo) == 14 and not any(f.tipo == "Pilar" for f in abaixo)
    assert not [f for f in pl.figuras_da_planta(ed, tipo, "Nenhum") if f.camada != "ativo"]
    acima = [f for f in pl.figuras_da_planta(ed, tipo, "Acima") if f.camada != "ativo"]
    assert {f.camada for f in acima} == {"acima"} and len(acima) == 7 + 1 + 6     # cobertura: V1–V7, V20 e 6 lajes
    assert len([f for f in pl.figuras_da_planta(ed, tipo, "Abaixo e acima") if f.camada != "ativo"]) == 28
    assert not [f for f in pl.figuras_da_planta(ed, _pav(ed, "Fundação").id) if f.camada != "ativo"]
    with pytest.raises(ValueError):
        pl.figuras_da_planta(ed, tipo, "Todos")
    assert pl.figuras_da_planta(ed, "inexistente") == []


def test_referencias_de_snap_so_do_ativo(ed):
    figs = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    refs = pl.referencias_de_snap(figs)
    assert (4.5, 0.0) in refs.pontos                      # ponto de inserção do P2 e cruzamento de eixos
    assert ((0.0, 0.0), (14.0, 0.0)) in refs.segmentos     # eixo da V1
    assert len(refs.pontos) == len(set(refs.pontos))
    s = snaps.resolver((4.52, 0.03), refs, 0.05)
    assert s.tipo == "Ponto" and s.ponto == pytest.approx((4.5, 0.0))
    so_vizinhos = [f for f in figs if f.camada != "ativo"]
    assert pl.referencias_de_snap(so_vizinhos).pontos == ()


def test_caixa_e_passo_da_grade(ed):
    figs = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    xmin, ymin, xmax, ymax = pl.caixa(figs)
    assert xmin == pytest.approx(-0.10) and xmax == pytest.approx(14.10) and ymin == pytest.approx(-0.20)
    assert ymax == pytest.approx(12.075)                # trecho de cima da viga em L (y = 12, b = 15)
    assert pl.caixa([]) is None
    assert pl.passo_grade(0.01) == pytest.approx(0.5)
    assert pl.passo_grade(0.001) == pytest.approx(0.05)
    assert pl.passo_grade(0.5) == pytest.approx(20.0)
    assert pl.passo_grade(0.01, 50) == pytest.approx(0.5)
    assert pl.passo_grade(0.01, 51) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        pl.passo_grade(0.0)
