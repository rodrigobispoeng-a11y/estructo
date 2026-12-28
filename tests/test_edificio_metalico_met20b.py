"""MET.20b: viga e pilar em perfil de aço do catálogo no modelo, na planta, no 3D e no IFC.

Oráculos à mão, com as medidas do catálogo do fabricante (mm): W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7, 49,7 cm²),
HP 250 × 62,0 (d 246, bf 256, tw 10,5, tf 10,7), W 250 × 22,3 (d 254, bf 102, tw 5,8, tf 6,9).
"""
import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria import solidos_pecas as sp
from estructo.geometria.solidos import solidos_do_pilar
from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm


def _obra(giro=0.0):
    """Um vão de 6 m entre P1 e P2, a mesa dos pilares em y; V2 sai do meio da V1 e chega na V3, 5 m ao lado."""
    a, b = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", 4.0, 4.0, "Cobertura")
    e = Edificio(nome="E", uso="Residencial", tipo_estrutura=pm.METALICA, pavimentos=[a, b])
    p = Projeto(obra=Obra("O", autores=["A"]))
    adicionar_edificio(p, e)
    for n, (x, y) in enumerate(((0, 0), (6, 0), (0, 5), (6, 5)), 1):
        e.pilares.append(el.Pilar(nome=f"P{n}", x=x, y=y, angulo=giro, nasce_pavimento_id=a.id, morre_pavimento_id=b.id,
                                  lances=[el.LancePilar(b.id, perfil="HP 250 × 62,0")]))
    ids = [q.id for q in e.pilares]
    b.vigas += [el.Viga(nome="V1", pontos=[(0, 0), (6, 0)], perfil="W 310 × 38,7", apoios=ids[:2]),
                el.Viga(nome="V3", pontos=[(0, 5), (6, 5)], perfil="W 310 × 38,7", apoios=ids[2:])]
    b.vigas.append(el.Viga(nome="V2", pontos=[(3, 0), (3, 5)], perfil="W 250 × 22,3", apoios=[v.id for v in b.vigas]))
    return p, e


def _barras(e, nome):
    v = next(v for v in e.pavimentos[1].vigas if v.nome == nome)
    return sp.das_vigas(e)[v.id]


def test_a_secao_vem_do_catalogo():
    v = el.Viga(perfil="W 310 × 38,7")
    assert (v.b, v.h) == (0.165, 0.310)
    p, e = _obra()
    assert [m for m in validar(p) if m.severidade == ERRO] == []
    v = e.pavimentos[1].vigas[0]
    with pytest.raises(cm.ComandoRecusado):
        cm.alterar(e, v.id, h=0.5)
    cm.aplicar(e, cm.alterar(e, v.id, perfil="W 250 × 22,3"))
    assert (e.pavimentos[1].vigas[0].b, e.pavimentos[1].vigas[0].h) == (0.102, 0.254)
    e.pavimentos[1].vigas[0].perfil = "W 999"
    assert any(m.severidade == ERRO and "W 999" in m.mensagem for m in validar(p))


@pytest.mark.parametrize("giro, face", [(0.0, 0.0105 / 2), (math.pi / 2, 0.246 / 2)])
def test_a_viga_para_na_alma_ou_na_mesa_do_pilar(giro, face):
    """Pilar sem giro: a viga em x chega na alma (tw/2 do eixo). Girado de 90°: chega na mesa (d/2)."""
    _p, e = _obra(giro)
    (barra,) = _barras(e, "V1")
    x0, y0, z0, x1, y1, z1 = barra.caixa
    assert (x0, x1) == pytest.approx((face, 6 - face), abs=1e-6)
    assert (y0, y1, z0, z1) == pytest.approx((-0.0825, 0.0825, 3.69, 4.0), abs=1e-6)
    assert barra.volume == pytest.approx(49.7e-4 * (6 - 2 * face), rel=0.002)          # a área publicada, com os raios


def test_a_viga_apoiada_em_viga_para_na_alma_com_a_mesa_recortada():
    _p, e = _obra()
    (barra,) = _barras(e, "V2")
    _x0, y0, z0, _x1, y1, z1 = barra.caixa
    assert (y0, y1) == pytest.approx((0.0029, 5 - 0.0029), abs=1e-6)       # tw/2 da W 310 × 38,7
    assert (z0, z1) == pytest.approx((4 - 0.254, 4.0), abs=1e-6)
    na_ponta = [z for _x, y, z in barra.vertices if y < 0.0825 - 1e-6]      # sob a mesa da V1
    raio = math.sqrt((49.7e-4 - 2 * 0.165 * 0.0097 - (0.310 - 2 * 0.0097) * 0.0058) / (4 - math.pi))     # o que falta na área publicada da V1
    assert raio == pytest.approx(0.010, abs=2e-4)
    assert max(na_ponta) == pytest.approx(4 - 0.0097 - raio, abs=1e-6)     # livra a mesa da V1 e o raio dela
    # o recorte tira a mesa de cima inteira (6,9 mm), os dois raios dela e o resto na alma, nos 79,6 mm de cada ponta
    da_v2 = 28.9e-4 - 2 * 0.102 * 0.0069 - (0.254 - 2 * 0.0069) * 0.0058
    recorte = (0.102 * 0.0069 + da_v2 / 2 + (0.0097 + raio - 0.0069) * 0.0058) * (0.0825 - 0.0029) * 2
    assert barra.volume == pytest.approx(28.9e-4 * (5 - 0.0058) - recorte, rel=0.002)


def test_pilar_na_planta_e_no_3d():
    from estructo.planta import _dimensao_pilar
    _p, e = _obra()
    (lance,) = solidos_do_pilar(e, e.pilares[0])
    assert pg.area(lance.contorno) == pytest.approx(79.6e-4, rel=0.002)     # a área publicada, com os raios
    assert lance.volume == pytest.approx(79.6e-4 * 4.0, rel=0.002)
    assert _dimensao_pilar(e.pilares[0], e.pilares[0].lances[0]) == "HP 250 × 62,0"


def test_tubo_sai_vazado():
    _p, e = _obra()
    nome = next(n for n in ba.da_familia(ba.pf.TUBO_CIRCULAR))
    tubo = ba.pf.perfil(nome)
    el.alterar_secao(e.pilares[0], e.pavimentos[1].id, perfil=nome)
    (lance,) = solidos_do_pilar(e, e.pilares[0])
    d, t = tubo.h / 1000, tubo.tw / 1000
    assert lance.volume == pytest.approx(math.pi * (d - t) * t * 4.0, rel=0.005)            # polígono de 48 lados
    e.pavimentos[1].vigas[0].perfil = nome
    el.sincronizar_perfil(e.pavimentos[1].vigas[0])
    barra = _barras(e, "V1")[0]
    vao = barra.caixa[3] - barra.caixa[0]
    assert barra.volume == pytest.approx(math.pi * (d - t) * t * vao, rel=0.005)


def test_mexer_no_pilar_refaz_a_ponta_da_viga():
    from estructo.cena3d import Cena3D
    _p, e = _obra()
    cena = Cena3D()
    cena.carregar(e)
    dif = cm.alterar(e, e.pilares[0].id, angulo=math.pi / 2)
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    nova = Cena3D()
    nova.carregar(e)
    assert {k: v.caixa for k, v in cena.exibidos.items()} == {k: v.caixa for k, v in nova.exibidos.items()}
    v1 = e.pavimentos[1].vigas[0].id
    assert next(p for p in cena.exibidos.values() if p.elemento_id == v1).caixa[0] == pytest.approx(0.123, abs=1e-6)


def test_ifc_leva_o_perfil_e_o_aco(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from ifcopenshell.util.element import get_material

    from estructo.bim.exportar_ifc import exportar_edificio
    p, e = _obra()
    exportar_edificio(e, tmp_path / "e.ifc", p)
    f = ifcopenshell.open(str(tmp_path / "e.ifc"))
    assert len(f.by_type("IfcBeam")) == 3 and len(f.by_type("IfcColumn")) == 4
    v1 = next(b for b in f.by_type("IfcBeam") if b.Name == "V1")
    assert v1.ObjectType == "W 310 × 38,7"
    secao = get_material(v1).MaterialProfiles[0].Profile
    assert secao.is_a("IfcIShapeProfileDef")
    assert (secao.OverallDepth, secao.OverallWidth, secao.WebThickness, secao.FlangeThickness) == pytest.approx(
        (0.310, 0.165, 0.0058, 0.0097))
    assert {m.Name for m in f.by_type("IfcMaterial")} == {"Aço estrutural"}


def test_aco_nao_conta_como_concreto():
    from estructo.desenho.quantitativos_planta import _solidos
    p, e = _obra()
    assert _solidos(e) == []
    assert not ba.avisos_da_central(p, e)
    e.pavimentos[1].vigas.append(el.Viga(nome="V9", pontos=[(0, 1), (6, 1)]))
    assert "V9" in next(a.mensagem for a in ba.avisos_da_central(p, e) if a.codigo == "ACO-03")


def test_sem_perfil_a_assinatura_e_a_de_antes():
    from dataclasses import asdict

    from estructo.processamento import sem_desenho
    lance = el.LancePilar("p")
    dados = sem_desenho({**asdict(el.Viga()), "lances": [asdict(lance)]})
    assert "perfil" not in dados and "perfil" not in dados["lances"][0]
    assert sem_desenho(asdict(el.Viga(perfil="W 310 × 38,7")))["perfil"] == "W 310 × 38,7"


def test_ida_e_volta_no_arquivo():
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    p, e = _obra()
    f = de_dicionario(para_dicionario(p)).edificios[0]
    assert [v.perfil for v in f.pavimentos[1].vigas] == [v.perfil for v in e.pavimentos[1].vigas]
    assert f.pilares[0].lances[0].perfil == "HP 250 × 62,0"


def test_perfil_parecido_ao_trocar_de_serie():
    novo = ba.pf.perfil(ba.parecido("W 310 × 38,7", ba.pf.U_LAMINADO))
    assert novo.familia == ba.pf.U_LAMINADO and novo.h == 305 and novo.massa == 37.0
    assert ba.parecido("W 310 × 38,7", ba.CONCRETO) == ""


def test_barra_de_lancamento_e_propriedades(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import elementos as jel
    p, e = _obra()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    combo = j.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(e.pavimentos[1].id))
    j.registro.executar("modelagem.viga")
    campos = j.barra_opcoes.campos
    assert "perfil" in campos and not {"secao", "b", "h"} & set(campos)
    familia = campos["familia"]
    familia.definir_valor(ba.pf.U_LAMINADO)
    familia.escolhaAlterada.emit(ba.pf.U_LAMINADO)
    nome = campos["perfil"].valor()
    assert ba.familia_de(nome) == ba.pf.U_LAMINADO
    j._lancar("Viga", [(0.0, 2.0), (6.0, 2.0)])
    nova = e.pavimentos[1].vigas[-1]
    assert nova.perfil == nome and nova.h == ba.pf.perfil(nome).h / 1000
    j.barra_opcoes.cancelar()
    j.registro.executar("modelagem.viga")                   # lembra o último
    assert j.barra_opcoes.valores()["perfil"] == nome
    j.barra_opcoes.cancelar()

    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    objetos = [jel.AtributosViga(v1, e.pavimentos[1])]
    j.inspector.mostrar(jel.descricao_viga(e, objetos), objetos, "V1")
    j._aplicar_propriedades({"perfil_familia": ba.pf.U_LAMINADO})
    assert ba.familia_de(v1.perfil) == ba.pf.U_LAMINADO and v1.h == 0.305
    j.pilha_desfazer.undo()
    assert (v1.perfil, v1.b, v1.h) == ("W 310 × 38,7", 0.165, 0.310)
    objetos = [jel.AtributosPilar(e, p1, e.pavimentos[1].id)]
    chaves = {x.chave for x in jel.descricao_pilar(e, objetos).propriedades}
    assert {"perfil", "perfil_familia"} <= chaves
    objetos[0]["perfil_familia"] = ba.CONCRETO
    assert p1.lances[0].perfil == "" and (p1.lances[0].b, p1.lances[0].h) == (0.256, 0.246)


def test_edificio_de_concreto_nao_mostra_perfil():
    from estructo_ui.janelas import elementos as jel
    e = Edificio(nome="E", uso="Residencial", pavimentos=[Pavimento("T", 0.0, 3.0, "Tipo")])
    v = el.Viga()
    assert jel.descricao_viga(e, [jel.AtributosViga(v)]) is jel.DESCRICAO_VIGA
    assert "perfil" not in {x.chave for x in jel.descricao_pilar(e, []).propriedades}
