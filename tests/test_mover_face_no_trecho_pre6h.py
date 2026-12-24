"""PRE.6h (D-2927): «Mover face» e «Ajustar face» clicados num trecho de viga com largura ou excentricidade própria.

Oráculo à mão, pelas faces em y. V1 em +x com vértices em x = 0, 3, 6 e 9; 20 cm e excentricidade 0,05: faces em −0,05 e 0,15.
Trecho 1 com 30 cm e excentricidade 0,10: faces em −0,05 e 0,25.
"""
import pytest

from estructo.geometria.solidos import solidos_da_viga
from estructo.modelo import Edificio, Pavimento, comandos
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo.elementos import Viga

GERAL, PROPRIA = (-0.05, 0.15), (-0.05, 0.25)


def _obra(proprios=(1,), lado="Eixo", **extra):
    """`lado` muda só a referência: as faces são as mesmas."""
    ref = {"Eixo": lambda d, e: (d + e) / 2, "Face superior": lambda d, e: e, "Face inferior": lambda d, e: d}[lado]
    v = Viga("V1", b=0.20, h=0.50, alinhamento=lado, excentricidade=ref(*GERAL), pontos=[(0.0, 0.0), (3.0, 0.0), (6.0, 0.0), (9.0, 0.0)],
             secoes_trecho=[{"trecho": i, "b": 0.30, "h": 0.50, "exc": ref(*PROPRIA)} | extra for i in proprios])
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo", vigas=[v])])
    return ed, v


def _faces(ed, v):
    return [(round(min(y for _x, y in s.contorno), 6), round(max(y for _x, y in s.contorno), 6)) for s in solidos_da_viga(ed, v, ed.pavimentos[0].id)]


def _mover(ed, v, x, de, para):
    comandos.aplicar(ed, cmd.mover_face(ed, v.id, (x, de), (x, para)))
    return ed.pavimentos[0].vigas[0]


@pytest.mark.parametrize("lado", ["Eixo", "Face superior", "Face inferior"])
def test_face_do_trecho_proprio_muda_so_ele(lado):
    ed, v = _obra(lado=lado)
    assert _faces(ed, v) == [GERAL, PROPRIA, GERAL]
    v = _mover(ed, v, 4.5, 0.24, 0.40)
    assert _faces(ed, v) == [GERAL, (-0.05, 0.40), GERAL]


@pytest.mark.parametrize("lado", ["Eixo", "Face superior", "Face inferior"])
def test_face_da_viga_deixa_o_trecho_proprio_no_lugar(lado):
    ed, v = _obra(lado=lado)
    v = _mover(ed, v, 1.0, -0.04, -0.15)
    assert _faces(ed, v) == [(-0.15, 0.15), PROPRIA, (-0.15, 0.15)]


def test_trecho_so_com_a_largura_propria_tambem_fica_no_lugar():
    """30 cm sem excentricidade própria: segue a da viga, 0,05, com faces em −0,10 e 0,20."""
    ed, v = _obra()
    del v.secoes_trecho[0]["exc"]
    v = _mover(ed, v, 1.0, 0.14, 0.35)
    assert _faces(ed, v) == [(-0.05, 0.35), (-0.10, 0.20), (-0.05, 0.35)]


def test_vizinhos_de_faces_iguais_andam_juntos():
    ed, v = _obra(proprios=(1, 2))
    v = _mover(ed, v, 4.5, 0.24, 0.40)
    assert _faces(ed, v) == [GERAL, (-0.05, 0.40), (-0.05, 0.40)]


def test_trecho_so_com_altura_propria_acompanha_a_viga():
    ed, v = _obra()
    v.secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.70}]
    v = _mover(ed, v, 1.0, 0.14, 0.35)
    assert _faces(ed, v) == [(-0.05, 0.35)] * 3 and v.secoes_trecho == [{"trecho": 1, "b": pytest.approx(0.40), "h": 0.70}]


def test_inercia_propria_do_trecho_fica():
    ed, v = _obra(inercia={"divisor_torcao": 10.0})
    v = _mover(ed, v, 4.5, 0.24, 0.40)
    assert v.secoes_trecho[0]["inercia"] == {"divisor_torcao": 10.0}


def test_recusa_a_face_no_mesmo_lugar_e_a_que_passa_da_outra():
    ed, v = _obra()
    for para in (0.25, -0.10):
        with pytest.raises(comandos.ComandoRecusado):
            cmd.mover_face(ed, v.id, (4.5, 0.24), (4.5, para))


def test_ajustar_face_usa_a_face_do_trecho_clicado():
    """A face de cima do trecho 1 (0,25) vai a y = 1,00: a viga inteira sobe 0,75."""
    ed, v = _obra()
    comandos.aplicar(ed, comandos.ajustar_face(ed, v.id, (4.5, 0.24), ((0.0, 1.0), (9.0, 1.0))))
    v = ed.pavimentos[0].vigas[0]
    assert _faces(ed, v) == [(0.70, 0.90), (0.70, 1.00), (0.70, 0.90)]
