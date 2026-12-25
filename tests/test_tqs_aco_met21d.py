"""MET.21d (D-3079): o edifício metálico na ida ao TQS, na montagem e na volta.

Oráculos: medidas do catálogo da Gerdau (W 310 × 38,7: 310 × 165 × 5,8 × 9,7 mm; W 200 × 35,9: 201 × 165 × 6,2 × 10,2 mm) passadas a
cm, e fy/fu do ASTM A572 Gr. 50 (345/450 MPa)."""
import json

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.tqs import ida


def edificio(viga="W 310 × 38,7", pilar="W 200 × 35,9", barras=0):
    f, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 4.0, 4.0, "Cobertura")
    e = Edificio("Aço", tipo_estrutura=pm.METALICA, pavimentos=[f, c])
    for k, x in enumerate((0.0, 6.0), 1):
        p = el.Pilar(nome=f"P{k}", x=x, y=0.0, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        p.lances = [el.LancePilar(c.id, perfil=pilar)]
        e.pilares.append(p)
    c.vigas.append(el.Viga(nome="V1", pontos=[(0.0, 0.0), (6.0, 0.0)], perfil=viga))
    for k in range(barras):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(0.0, float(k), 5.0), fim=(6.0, float(k), 5.0),
                                                   perfil="Ue 150 × 60 × 20 × 2,00", funcao="Terça"))
    return e


def pacote(e):
    return json.loads(json.dumps(ida.pacote(e)))


def test_viga_e_pilar_levam_o_perfil_e_o_aco():
    d = pacote(edificio())
    v = next(p for p in d["plantas"] if p["nome"] == "Cobertura")["vigas"][0]["perfil"]
    assert (v["nome"], v["forma"], v["aco"]) == ("W 310 × 38,7", "I", "ASTM A572 Gr. 50")
    assert [v[k] for k in ("h", "b", "tw", "tf", "massa", "fy", "fu")] == pytest.approx([31.0, 16.5, 0.58, 0.97, 38.7, 345, 450])
    for p in d["pilares"]:
        assert [p["lances"][0]["perfil"][k] for k in ("h", "b", "tw", "tf")] == pytest.approx([20.1, 16.5, 0.62, 1.02])
    assert not [a for a in d["avisos"] if "aço" in a or "perfis" in a]


def test_tubo_vai_pela_caixa_com_aviso():
    from estructo.modelo import perfis_metalicos as pf
    tubo = next(p.nome for p in pf.catalogo().values() if p.familia == pf.TUBO_RETANGULAR)
    d = pacote(edificio(pilar=tubo))
    assert "perfil" not in d["pilares"][0]["lances"][0]
    aviso = next(a for a in d["avisos"] if "só recebe perfis I e U" in a)
    assert f"P1 ({tubo}), P2 ({tubo})" in aviso


def test_barras_soltas_ficam_fora_com_aviso():
    avisos = pacote(edificio(barras=14))["avisos"]
    aviso = next(a for a in avisos if "barras de aço fora das plantas" in a)
    assert aviso.startswith("14 ") and "e mais 2" in aviso


def test_edificio_de_concreto_nao_muda():
    d = pacote(_concreto())
    assert "perfil" not in json.dumps(d)


def _concreto():
    e = Edificio("C", pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 4.0, 4.0, "Cobertura")])
    e.pavimentos[1].vigas.append(el.Viga(nome="V1", b=0.2, h=0.5, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    return e
