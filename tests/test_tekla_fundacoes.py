"""Ponte com o Tekla (TK.3b): sapatas, blocos e estacas na volta. Oráculo: as fundações do próprio edifício-exemplo, enviadas e lidas."""
import copy
from pathlib import Path

import pytest

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio, arquivo, validar
from estructo.modelo import elementos as el
from estructo.modelo.blocos import contorno_na_planta, estacas_na_planta
from estructo.modelo.sapatas import sapata_corrida
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import ler_modelo
from tekla_de_mentira import leitura

EXEMPLO = Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(scope="module")
def exemplo():
    return arquivo.abrir(EXEMPLO).edificios[0]


@pytest.fixture(scope="module", params=(True, False), ids=("do Estructo", "feito no Tekla"))
def lido(request, exemplo):
    return leitura(edificio_para_tekla(exemplo), request.param)


def _planta(f):
    return {(round(x, 3), round(y, 3)) for x, y in contorno_na_planta(f)}


def _nomes(e, f):
    n = {p.id: p.nome for p in e.pilares}
    return sorted(n[i] for i in f.pilares)


def _par(lista, outra):
    por_planta = {frozenset(_planta(f)): f for f in outra}
    assert len(lista) == len(outra) == len(por_planta)
    return [(f, por_planta[frozenset(_planta(f))]) for f in lista]


def test_sapatas_voltam_iguais(exemplo, lido):
    e = ler_modelo(copy.deepcopy(lido)).e
    for a, b in _par(exemplo.pavimentos[0].sapatas, e.pavimentos[0].sapatas):
        assert (a.nome, _nomes(exemplo, a)) == (b.nome, _nomes(e, b))
        assert (b.altura, b.altura_borda, b.desnivel_topo) == pytest.approx((a.altura, a.altura_borda, a.desnivel_topo), abs=1e-3)
        com_alavanca = any(v.sapata_divisa == b.id for v in e.pavimentos[0].vigas_alavanca)
        assert b.tipo == ("Associada" if len(a.pilares) > 1 else "Divisa" if com_alavanca else "Isolada")


def test_viga_alavanca_volta_entre_as_sapatas(exemplo):
    e = ler_modelo(leitura(edificio_para_tekla(exemplo))).e
    (a,), (b,) = exemplo.pavimentos[0].vigas_alavanca, e.pavimentos[0].vigas_alavanca
    nomes = {x.id: x.nome for q in (exemplo, e) for x in (*q.pavimentos[0].sapatas, *q.pilares)}
    assert (a.nome, a.b, a.h, a.desnivel_topo, nomes[a.sapata_divisa]) == (b.nome, b.b, b.h, b.desnivel_topo, nomes[b.sapata_divisa])
    equilibrio = next(s for s in e.pavimentos[0].sapatas if s.id == b.equilibrio)
    assert nomes[a.equilibrio] in (equilibrio.nome, *(nomes[i] for i in equilibrio.pilares))


@pytest.mark.parametrize("identificada", (True, False))
def test_tubulao_e_corrida_voltam(identificada):
    base, topo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Térreo")
    e = Edificio("OBRA-1", pavimentos=[base, topo])
    e.pilares = [el.Pilar("P1", x=2.0, y=3.0, nasce_pavimento_id=base.id, morre_pavimento_id=topo.id, lances=[el.LancePilar(topo.id, 0.3, 0.3)])]
    base.tubuloes = [el.Tubulao("TUBULAO 1", origem=(2.0, 3.0), fuste=0.8, base=1.7, comprimento=7.0, altura_base=0.95, rodape=0.2, pilares=[e.pilares[0].id])]
    base.sapatas = [sapata_corrida((6.0, 0.0), (11.0, 0.0), 0.2, 50.0, altura=0.4, largura=0.8, nome="SC1")]
    lido = leitura(edificio_para_tekla(e), identificada)
    for p in lido["pecas"]:
        p["nome"] = p["nome"].replace("SC1", "SAPATA CORRIDA")
    r = ler_modelo(lido)
    (t,), (s,) = r.e.pavimentos[0].tubuloes, r.e.pavimentos[0].sapatas
    assert (t.fuste, t.base, t.comprimento, t.altura_base, t.rodape, len(t.pilares)) == pytest.approx((0.8, 1.7, 7.0, 0.95, 0.2, 1), abs=2e-3)
    assert t.origem == pytest.approx((2.0, 3.0), abs=1e-3)
    assert s.tipo == "Corrida" and not s.pilares and _planta(s) == _planta(base.sapatas[0]) == {(6.0, -0.4), (11.0, -0.4), (11.0, 0.4), (6.0, 0.4)}
    us, vs = zip(*s.contorno)
    assert (max(us) - min(us), max(vs) - min(vs)) == pytest.approx((0.8, 5.0))        # a parede corre no y local


def test_blocos_voltam_com_as_estacas(exemplo, lido):
    r = ler_modelo(copy.deepcopy(lido))
    for a, b in _par(exemplo.pavimentos[0].blocos, r.e.pavimentos[0].blocos):
        assert (a.nome, _nomes(exemplo, a), round(a.altura, 3)) == (b.nome, _nomes(r.e, b), b.altura)
        assert b.embutimento == 0.05
        x, y = ({(round(q[0], 3), round(q[1], 3), s.diametro) for s, q in estacas_na_planta(f)} for f in (a, b))
        assert x == y
    assert any("embutidas" in a for a in r.avisos)


def test_o_edificio_que_volta_e_valido(lido):
    e = ler_modelo(copy.deepcopy(lido), "OBRA-1").e
    projeto = Projeto(obra=Obra(nome="OBRA-1"))
    adicionar_edificio(projeto, e)
    assert not [p for p in validar(projeto) if p.severidade == "erro" and ("sapatas" in p.caminho or "blocos" in p.caminho)]


def test_chanfro_que_nao_e_o_do_estructo_entra_reto(exemplo):
    dados = leitura(edificio_para_tekla(exemplo))
    s = next(p for p in dados["pecas"] if p["nome"] == "S2")
    s["volume"] *= 0.3                                                    # nem com a borda zerada
    r = ler_modelo(dados)
    s2 = next(q for q in r.e.pavimentos[0].sapatas if q.nome == "S2")
    assert s2.altura_borda == s2.altura == 0.7 and any("S2" in a and "reta" in a for a in r.avisos)


def test_sapata_em_peca_de_prumo_do_tekla():
    """O «pad footing» do Tekla: barra de prumo com a base como seção, embaixo de um pilar."""
    def prumo(nome, x, y, z0, z1, b, h, **mais):
        return {"guid": nome, "classe": "Beam", "nome": nome, "perfil": f"{h}*{b}", "material": "C30", "tipo_perfil": "B", "tipo_material": "CONCRETE",
                "height": h, "width": b, "linha": [[x, y, z0], [x, y, z1]], "eixo_x": [0, 0, 1], "eixo_y": [0, 1, 0], "minimo": [x, y, z0],
                "maximo": [x, y, z1], "cortes": [], **mais}
    pecas = [prumo("P1", 0, 0, 0, 3000, 200, 400), prumo("FOOTING", 0, 0, -500, 0, 1500, 1800, tipo_viga="PAD_FOOTING"),
             prumo("P2", 5000, 0, 0, 3000, 300, 300), prumo("PILE CAP", 5000, 0, -600, 0, 700, 1600), prumo("PILE", 5000, -500, -8600, -500, 400, 400, tipo_perfil="RU"),
             prumo("PILE", 5000, 500, -8600, -500, 400, 400, tipo_perfil="RU")]
    e = ler_modelo({"formato": "estructo-tekla", "versao": 1, "tekla": {}, "pecas": pecas, "malhas": []}).e
    f = e.pavimentos[0]
    (s,), (b,) = f.sapatas, f.blocos
    assert (s.nome, s.altura, s.altura_borda, len(s.pilares)) == ("S1", 0.5, 0.5, 1)
    assert _planta(s) == {(-0.75, -0.9), (0.75, -0.9), (0.75, 0.9), (-0.75, 0.9)}
    assert (b.nome, b.altura, b.embutimento, [q.comprimento for q in b.estacas]) == ("B1", 0.6, 0.1, [8.1, 8.1])
