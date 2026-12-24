"""D-1762 (OBRA-15, 17/12/2026): vigas protendidas igualadas no TQS. O desenho do grupo tem o título
«VPROT304=VPROT305» (a primeira é a detalhada); o Estructo iguala as vigas (`igualado` = id da primeira) e a igualada
sai com o cabo da primeira, avisando quando o perfil difere da RPU dela mais que a tolerância."""
from types import SimpleNamespace as NS

from estructo.modelo.elementos import Viga
from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
from estructo.protensao.vigacalc import protensao_tqs as ptqs
from estructo.tqs import cabos_vigas as cv
from estructo.tqs.armadura_vigas import iguais_do_titulo
from estructo.tqs.dwg_ferros import DesenhoTQS, TextoDWG
from estructo.tqs.edificio_pasta import igualar_protendidas_do_tqs


def test_titulo_do_grupo():
    d = DesenhoTQS(textos=[TextoDWG(0, 0, 10, "Corte A"), TextoDWG(0, 50, 10, "VPROT308=VPROT309=VPROT310")])
    assert iguais_do_titulo(d) == ["VPROT308", "VPROT309", "VPROT310"]
    assert iguais_do_titulo(DesenhoTQS(textos=[TextoDWG(0, 0, 10, "VPROT304")])) == []


def _viga(nome, titulo, y, protendida=True):
    return Viga(nome, titulo_tqs=titulo, b=0.5, h=0.30, pontos=[(0.0, y), (17.34, y)],
                protensao="Viga faixa protendida" if protendida else "Não")


def test_iguala_so_protendidas_pelo_titulo():
    a, b, c = _viga("V908", "VPROT308", 0.0), _viga("V909", "VPROT309", 5.0), _viga("V910", "VPROT310", 10.0)
    comum1, comum2 = _viga("V1", "", 20.0, False), _viga("V2", "", 25.0, False)
    a.armadura_tqs = {"iguais": ["VPROT308", "VPROT309"]}
    comum1.armadura_tqs = {"iguais": ["V1", "V2"]}
    pav = NS(nome="Cobertura", vigas=[a, b, c, comum1, comum2])
    avisos = igualar_protendidas_do_tqs(pav)
    assert (a.igualado, b.igualado, c.igualado) == (a.id, a.id, "")
    assert (comum1.igualado, comum2.igualado) == ("", "")
    assert avisos == ["Cobertura: vigas protendidas igualadas como no TQS: VPROT308=VPROT309"]


def test_igualada_com_o_cabo_da_primeira(tmp_path, monkeypatch):
    # V908 e V909 com RPU iguais (2 cabos, mínimo 6 cm); V910 igualada também, mas a RPU dela tem mínimo 12 cm
    (tmp_path / "PRO0007E.DXF").write_text("")
    perfil = [(0.0, 20.0), (867.0, 6.0), (1734.0, 20.0)]
    cabo = ptqs.CaboTQS("C8", 2, perfil, [(0.0, 20.0)], 30.0, [[(0.0, 0.0), (1734.0, 0.0)]], "P", "A", "LONGITUDINAIS")
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: [cabo])
    a, b, c = _viga("V908", "VPROT308", 0.0), _viga("V909", "VPROT309", 5.0), _viga("V910", "VPROT310", 10.0)
    b.igualado = c.igualado = a.igualado = a.id

    def rpu(y, zmin):
        return RegiaoProtensaoUniforme(nome=f"RPU {int(y)}", pontos=[(0.0, y), (17.34, y)], largura=0.5, numero_cabos=2,
                                       perfil=[(0.0, 20.0, 0.0), (867.0, zmin, 0.0), (1734.0, 20.0, 0.0)])
    pav = NS(id="c", nome="Cobertura", vigas=[a, b, c], rpus=[rpu(0.0, 6.0), rpu(5.0, 6.0), rpu(10.0, 12.0)])
    avisos = cv.importar_cabos_das_vigas(NS(pavimentos=[pav]), {"c": tmp_path})
    assert a.protensao_tqs["cabo"]["nome"] == "C8"
    assert b.protensao_tqs["cabo"]["nome"] == "C8" and c.protensao_tqs["cabo"]["nome"] == "C8"
    assert any("V909: igualada à V908" in x and "difere" not in x for x in avisos)
    assert any("V910: igualada à V908" in x and "difere 6.0 cm" in x for x in avisos)
