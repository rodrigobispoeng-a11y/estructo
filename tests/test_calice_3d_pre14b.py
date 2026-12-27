"""PRE.14b (D-3620): o cálice no 3D, no IFC, nos quantitativos, no corte e na planta de fundações.

Contas à mão do exemplo `galpao`: pilar 40 × 40, embutimento 0,80 e folga de 5 cm em volta e embaixo: furo 50 × 50 × 85. Parede automática de um
terço do furo, 16,7 → 20 cm: colarinho 90 × 90 × 45. Fundação 2,00 × 2,00 × 0,70, com o topo 45 cm abaixo da planta."""
import math

import pytest

from estructo.cena3d import Cena3D
from estructo.desenho import cortes_edificio
from estructo.desenho import quantitativos_planta as qp
from estructo.geometria import solidos_pecas
from estructo.geometria.encontros import recortar_encontros
from estructo.geometria.solidos import Prisma, solidos_do_edificio
from estructo.geometria.solidos_calice import ENCHIMENTO, FundacaoComCalice, em_faixas
from estructo.modelo import CortePlanta, Criterio, calices
from estructo.modelo.pre_moldado import MOLDADA_NO_LOCAL
from estructo.planta import figuras_da_planta
from tests.test_calice_modelo_pre14 import galpao

FURO = 0.50 * 0.50 * 0.85
CONCRETO = 2.0 * 2.0 * 0.70 + 0.90 * 0.90 * 0.45 - FURO              # 2,952 m³
FOLGA = FURO - 0.40 * 0.40 * 0.80                                    # 0,0845 m³
FORMA = 4 * 0.90 * 0.45 + 4 * 0.50 * 0.85                            # 3,32 m²


def _de(edificio, nome):
    fund = edificio.pavimentos[0]
    [f] = [x for x in (*fund.sapatas, *fund.blocos) if x.nome == nome]
    return f, solidos_do_edificio(edificio)[f.id]


@pytest.mark.parametrize("nome", ["S1", "B1"])
def test_volumes_e_cotas_a_mao(nome):
    _p, e = galpao()
    _f, lista = _de(e, nome)
    [fundacao] = [x for x in lista if isinstance(x, FundacaoComCalice)]
    [folga] = [x for x in lista if x.tipo == ENCHIMENTO]
    assert fundacao.volume == pytest.approx(CONCRETO) and folga.volume == pytest.approx(FOLGA)
    assert (fundacao.z0, fundacao.topo, fundacao.z1) == pytest.approx((-1.15, -0.45, 0.0))
    assert (folga.z0, folga.z1) == pytest.approx((-0.85, 0.0))
    assert fundacao.forma == pytest.approx(FORMA) and not fundacao.chanfrada
    assert sum(x.volume for x in fundacao.faixas) == pytest.approx(CONCRETO)
    assert sum(x.volume for x in folga.faixas) == pytest.approx(FOLGA)
    assert all(x.z1 == pytest.approx(-1.15) for x in lista if x.tipo == "Estaca")           # não aparecem no furo


def test_o_pilar_ocupa_o_que_falta_no_furo():
    """Fundação, enchimento e pilar não se cruzam e fecham o furo: depois do recorte dos encontros nada muda de volume."""
    _p, e = galpao()
    todos = [x for lista in solidos_do_edificio(e).values() for x in lista]
    depois = [x for lista in recortar_encontros(todos).values() for x in lista]
    for tipo in ("Sapata", "Bloco", ENCHIMENTO, "Pilar"):
        assert sum(x.volume for x in depois if x.tipo == tipo) == pytest.approx(sum(x.volume for x in todos if x.tipo == tipo)), tipo


def test_sapata_chanfrada_com_a_rampa_ate_o_colarinho():
    """Tronco: 0,30 reto e 0,40 inclinado, da base 2,00 × 2,00 ao colarinho 0,90 × 0,90, pela fórmula do prismatoide."""
    _p, e = galpao()
    e.pavimentos[0].sapatas[1].altura_borda = 0.30
    s, lista = _de(e, "S3")
    [fundacao] = [x for x in lista if isinstance(x, FundacaoComCalice)]
    tronco = 0.40 / 6 * (4.0 + 4 * 1.45 ** 2 + 0.81)
    assert fundacao.volume == pytest.approx(4.0 * 0.30 + tronco + 0.81 * 0.45 - FURO) and fundacao.chanfrada
    u0, u1, v0, v1 = calices.plataforma(e, e.pavimentos[0].id, s, calices.da_fundacao(e, e.pavimentos[0].id, s))
    assert (u0, u1, v0, v1) == pytest.approx((-0.45, 0.45, -0.45, 0.45))


def test_sem_colarinho_so_o_furo():
    _p, e = galpao(desnivel=0.0, altura=1.20)
    f, lista = _de(e, "B1")
    [fundacao] = [x for x in lista if isinstance(x, FundacaoComCalice)]
    assert fundacao.volume == pytest.approx(4.0 * 1.20 - FURO) and fundacao.forma == pytest.approx(4 * 0.50 * 0.85)
    [figura] = [x for x in figuras_da_planta(e, e.pavimentos[0].id) if x.elemento_id == f.id]
    assert len(figura.linhas_calice) == 4                             # só o furo


def test_folga_do_criterio_e_pilar_girado():
    """A folga do critério muda o furo; o pilar girado leva o cálice com ele, sem mudar o volume."""
    _p, e = galpao()
    e.pilares[1].angulo = math.radians(30.0)
    solidos_pecas.criterios_do_projeto = (Criterio("pre_moldados_calice_folga", 0.08, "edifício", e.id),)
    try:
        _f, lista = _de(e, "B1")
        [c] = calices.da_fundacao(e, e.pavimentos[0].id, _f, solidos_pecas.criterios_do_projeto)
    finally:
        solidos_pecas.criterios_do_projeto = ()
    furo = 0.56 * 0.56 * 0.88
    lado = c.dados.ext_x
    [fundacao] = [x for x in lista if isinstance(x, FundacaoComCalice)]
    assert c.dados.furo_x == pytest.approx(0.56) and fundacao.volume == pytest.approx(4.0 * 0.70 + lado ** 2 * 0.45 - furo)
    x, y = c.colarinho[1][0] - c.colarinho[0][0], c.colarinho[1][1] - c.colarinho[0][1]
    assert math.degrees(math.atan2(y, x)) == pytest.approx(30.0)


def _sem_calice(e):
    return all(type(x) is not FundacaoComCalice and x.tipo != ENCHIMENTO for lista in solidos_do_edificio(e).values() for x in lista)


def test_fica_macica_quando_nao_ha_calice():
    _p, e = galpao(embutido=0.0)
    assert _sem_calice(e)
    _p, e = galpao(embutido=1.15)                                     # não sobra concreto embaixo do furo
    assert _sem_calice(e)
    _p, e = galpao()
    e.tipo_estrutura = MOLDADA_NO_LOCAL
    antes = [(type(x), x.volume) for lista in solidos_do_edificio(e).values() for x in lista if x.tipo in ("Sapata", "Bloco")]
    assert _sem_calice(e) and {round(v, 6) for _t, v in antes} == {2.8}
    assert not any(f.linhas_calice for f in figuras_da_planta(e, e.pavimentos[0].id))


def test_quantitativos_sem_o_enchimento():
    _p, e = galpao()
    por = {q.tipo: q for q in qp.quantitativos_por_elemento(e) if q.tipo in ("Bloco", "Sapata")}
    assert set(por) == {"Bloco", "Sapata"}
    for q in por.values():
        assert q.concreto == pytest.approx(CONCRETO) and q.forma == pytest.approx(4 * 2.0 * 0.70 + FORMA)


def test_mudar_o_pilar_refaz_a_fundacao_no_3d():
    from estructo.modelo import comandos as cm
    _p, e = galpao()
    cena = Cena3D()
    cena.carregar(e)
    f = e.pavimentos[0].blocos[0]

    def volume():
        return sum(x.volume for x in cena.por_elemento[f.id] if x.tipo == "Bloco")
    assert volume() == pytest.approx(CONCRETO)
    pilar = e.pilares[1]
    dif = cm.alterar(e, pilar.id, altura_fundacao=0.70)
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert volume() == pytest.approx(CONCRETO + 0.50 * 0.50 * 0.10)


def test_ifc_com_a_fundacao_furada_e_o_enchimento_a_parte(tmp_path):
    import ifcopenshell
    from estructo.bim.exportar_ifc import exportar_edificio
    p, e = galpao()
    exportar_edificio(e, tmp_path / "g.ifc", p)
    m = ifcopenshell.open(str(tmp_path / "g.ifc"))
    nomes = {x.Name for x in m.by_type("IfcElement")}
    assert {"B1", "S1", "S3"} <= {x.Name for x in m.by_type("IfcFooting")}
    assert {n for n in nomes if "enchimento do cálice" in n} == {f"{k} enchimento do cálice" for k in ("B1", "S1", "S3")}


def test_corte_mostra_o_colarinho_e_a_parede():
    _p, e = galpao()
    g = cortes_edificio.geometria(e, CortePlanta("A", (6.0, 0.0), (10.0, 0.0), "edificio"))
    f = e.pavimentos[0].blocos[0]
    caixas = {tuple(round(v, 3) for v in (r.u0, r.u1, r.z0, r.z1)) for r in g.cortados if r.elemento_id == f.id and r.tipo == "Bloco"}
    # eixo do pilar em u = 2,00: paredes de 1,55 a 1,75 e de 2,25 a 2,45 acima do bloco, e o fundo inteiro abaixo do furo
    assert {(1.55, 1.75, -0.45, 0.0), (2.25, 2.45, -0.45, 0.0), (1.0, 3.0, -1.15, -0.85)} <= caixas


def test_tekla_recebe_as_faixas():
    from estructo.tekla.enviar import edificio_para_tekla
    _p, e = galpao()
    e.pavimentos[0].sapatas[1].altura_borda = 0.30
    d = edificio_para_tekla(e)
    assert sum(x["tipo"] == ENCHIMENTO for x in d["pecas"]) == 6
    assert [a for a in d["avisos"] if "chanfrada" in a] == ["S3: sapata chanfrada com cálice, enviada como sapata reta."]


def test_em_faixas_nao_mexe_no_resto():
    p = Prisma("a", "a", "Viga", "p", 0, ((0, 0), (1, 0), (1, 1)), (), 0.0, 1.0)
    assert em_faixas([p]) == [p]


@pytest.mark.parametrize("borda", [0.70, 0.30])
def test_viga_alavanca_recortada_no_macico_e_no_colarinho(borda):
    """Viga 25 × 60 a 45 cm da planta, de 16 m entre os eixos dos pilares: saem dela a metade de cada sapata (1,00 m) e o bloco do meio (2,00 m)."""
    from estructo.modelo import elementos as el
    _p, e = galpao()
    fund = e.pavimentos[0]
    for s in fund.sapatas:
        s.altura_borda = borda
    va = el.VigaAlavanca("VA1", sapata_divisa=fund.sapatas[0].id, equilibrio=fund.sapatas[1].id, desnivel_topo=0.45)
    fund.vigas_alavanca.append(va)

    def depois():
        return sum(x.volume for x in recortar_encontros([x for lista in solidos_do_edificio(e).values() for x in lista])[va.id])
    if borda == 0.70:
        assert depois() == pytest.approx(0.25 * 0.60 * 12.0, rel=1e-4)
    else:                                                             # a rampa: 0,40 de altura e 0,55 de avanço, em cada sapata
        assert depois() == pytest.approx(0.25 * (0.60 * 12.0 + 2 * 0.40 * 0.55 / 2), rel=1e-3)
    va.desnivel_topo = 0.0                                            # a viga cruza também o colarinho, de 45 cm acima da sapata
    fund.sapatas[0].altura_borda = fund.sapatas[1].altura_borda = 0.70
    assert depois() == pytest.approx(0.25 * (0.45 * (16.0 - 2 * 0.45 - 0.90) + 0.15 * 12.0), rel=1e-3)


def _lido(e):
    from estructo.tekla.enviar import edificio_para_tekla
    from tests.tekla_de_mentira import leitura
    return leitura(edificio_para_tekla(e))


def test_volta_do_tekla_monta_a_fundacao_inteira():
    from estructo.tekla.receber import tekla_para_edificio
    _p, e = galpao()
    novo, _avisos = tekla_para_edificio(_lido(e))
    assert [p.nome for p in novo.pavimentos][0] == "Fundação" and not any(p.lajes for p in novo.pavimentos)
    fund = novo.pavimentos[0]
    assert sorted(f.nome for f in (*fund.sapatas, *fund.blocos)) == ["B1", "S1", "S3"]
    for f in (*fund.sapatas, *fund.blocos):
        assert (f.altura, f.desnivel_topo, len(f.pilares)) == pytest.approx((0.70, 0.45, 1))
        assert max(x for x, _ in f.contorno) - min(x for x, _ in f.contorno) == pytest.approx(2.0)


def test_sapata_movida_no_tekla_so_muda_de_lugar():
    from estructo.modelo import comandos as cm
    from estructo.tekla.atualizar import planejar
    _p, e = galpao()
    lido, s = _lido(e), e.pavimentos[0].sapatas[0]
    for q in lido["pecas"]:
        if s.id in str(q.get("id")):
            for c in q["contorno"]:
                c["p"][0] += 200.0
            q["minimo"][0] += 200.0
            q["maximo"][0] += 200.0
    plano = planejar(e, lido)
    cm.aplicar(e, plano.diferenca)
    s = e.pavimentos[0].sapatas[0]
    assert s.origem == pytest.approx((0.20, 0.0)) and s.contorno == [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    assert (s.altura, s.desnivel_topo, len(s.pilares)) == pytest.approx((0.70, 0.45, 1))
