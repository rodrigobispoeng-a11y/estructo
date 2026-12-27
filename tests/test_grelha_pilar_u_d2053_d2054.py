"""VI.10f (OBRA-7, P12 × P13): D-2053 viga que fecha um pilar em U apoia nas duas abas; D-2054 G11 da laje
nervurada na faixa maciça junto do pilar-parede usa a largura do intereixo."""
import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from test_grelha_pavimento import _gerar, _pilar

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo")   # D-2414: oráculos sem as células sem fôrma

TOL = 1e-9


def _edificio(nome):
    ed = Edificio(nome, "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                   Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    return Projeto(edificios=[ed]), ed, *ed.pavimentos


def _vinculos(s, pilar, motivo):
    return [v for v in s.vinculos if v.origem[0].elemento_id == pilar.id and v.origem[0].motivo == motivo]


def test_viga_que_fecha_o_u_apoia_nas_duas_abas():
    """Pilar em U (alma em x 1,95–2,20, abas em y 0–0,25 e 4,11–4,36, aberto em x = 0) e a V1 (b = 0,15) fechando o U
    em x = 0,075, de y = 0,125 a 4,235. O eixo da V1 entra no pilar duas vezes (nas abas) e passa fora dele no vão
    (o vão interno do U). Como o TQS (nós 5686/5459 da V620 na grelha da obra), cada trecho dentro do pilar é um apoio
    G7: à mão, no meio da corda de cada aba, y = 0,25/2 = 0,125 e y = 4,11 + 0,25/2 = 4,235. Antes saía um só G7 no
    meio do intervalo todo, y = (0 + 4,36)/2 = 2,18, no vão livre."""
    proj, ed, fund, cob = _edificio("U")
    p = _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    p.forma = "Poligonal"
    for lc in p.lances:
        lc.poligono = [(0, 4.36), (0, 4.11), (1.95, 4.11), (1.95, 0.25), (0, 0.25), (0, 0), (2.2, 0), (2.2, 4.36)]
    cob.vigas.append(el.Viga("V1", b=0.15, h=0.60, pontos=[(0.075, 0.125), (0.075, 4.235)]))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.15, 0.25), (1.95, 0.25), (1.95, 4.11), (0.15, 4.11)],
                             espessura=0.12))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    g7 = sorted((round(s.no(v.no).x, 6), round(s.no(v.no).y, 6)) for v in _vinculos(s, p, "apoio_viga_grelha"))
    assert g7 == [(0.075, 0.125), (0.075, 4.235)]


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
def test_g11_da_nervurada_na_faixa_macica_usa_o_intereixo():
    """Nervurada C65 (intereixo e = 0,65, h = 0,25) de 3,9 × 1,95 com vazios em x = 0,975…2,925 (base 0,56, até
    x = 3,205), pilar-parede P3 0,25 × 2,15 centrado em (3,9; 0,975) sem viga nessa face. Entre o último vazio e o
    pilar a laje é maciça; a linha da malha que chega à face leva, como no TQS (molas 10140 × 31790 tf/m na alma do
    P13 da obra), a faixa de um intereixo: as duas meias-faixas (±e/2) entram no mesmo pilar e não caem em vazio.
    G11 (D-186): coeficiente de Z = b·d/L/4 com b = e = 0,65, d = min(corda 0,25; 1,5·h = 0,375) = 0,25, L = 3,0:
    0,65·0,25/3/4 = 0,0135417 (antes 0,35·0,25/12, a largura da faixa da malha)."""
    proj, ed, fund, cob = _edificio("N")
    for i, (x, y) in enumerate(((0.0, 0.0), (0.0, 1.95)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    p3 = _pilar(ed, "P3", 3.9, 0.975, fund, fund, b=0.25, h=2.15)
    for nome, pts in (("V1", [(0.0, 0.0), (3.9, 0.0)]), ("V2", [(0.0, 1.95), (3.9, 1.95)]),
                      ("V3", [(0.0, 0.0), (0.0, 1.95)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    cob.lajes.append(el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (3.9, 0.0), (3.9, 1.95), (0.0, 1.95)],
                             espessura=0.25, nervura=el.NervuraLaje(
                                 forma, 0.04, 0.0, 0.0,
                                 [el.VazioLaje((x, 0.975)) for x in (0.975, 1.625, 2.275, 2.925)])))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    g11 = _vinculos(s, p3, "apoio_laje_grelha")
    assert len(g11) == 2
    for v in g11:
        kz = dict(((a, b), c) for a, b, c in v.mola_regra.coeficientes)[("UZ", "UZ")]
        assert abs(kz - 0.65 * 0.25 / 3.0 / 4.0) < TOL
