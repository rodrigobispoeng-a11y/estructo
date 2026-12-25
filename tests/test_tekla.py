"""Ponte com o Tekla Structures (TK.1): ida e volta do edifício sem o Tekla. Oráculo: a geometria do próprio edifício lançado."""
import math
from pathlib import Path

import pytest

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio, arquivo, validar
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pm
from estructo.modelo.elementos import LancePilar, Pilar, Viga
from estructo.tekla import perfis as tp
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import _coordenadas, tekla_para_edificio
from tekla_de_mentira import leitura

EXEMPLO = Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(scope="module")
def exemplo():
    return arquivo.abrir(EXEMPLO).edificios[0]


@pytest.fixture(scope="module")
def envio(exemplo):
    return edificio_para_tekla(exemplo)


def _plantas(e):
    """(cota, pavimento) por ocorrência: o Tekla não tem pavimento repetido."""
    por_id = {p.id: p for p in e.pavimentos}
    return [(round(i.cota, 3), por_id[i.pavimento_id]) for i in e.instancias()]


def _pontos(q):
    return {(round(x, 3), round(y, 3)) for x, y in q}


# --- perfis e materiais ---------------------------------------------------------------------------------------------
def test_todo_perfil_do_catalogo_volta_do_nome_parametrico():
    for p in pm.catalogo().values():
        if p.familia in pm.FAMILIAS_DE_ACO:
            assert tp.perfil_do_estructo({"perfil": tp.parametrico(p)}) == (p.nome, True), p.nome


def test_perfil_pelo_catalogo_do_tekla():
    # medidas lidas do catálogo do ambiente Brasil do Tekla 2025
    item = {"nome": "W310X38.7", "tipo": "PROFILE_I", "medidas": {"HEIGHT": 310, "WIDTH": 165, "WEB_THICKNESS": 5.8, "FLANGE_THICKNESS": 9.7}}
    ue = {"nome": "C250X85X25X2.65", "tipo": "PROFILE_CC", "medidas": {"HEIGHT": 250, "WIDTH": 85, "PLATE_THICKNESS": 2.65, "EDGE_FOLD": 25}}
    cat = {"perfis": [ue, item]}
    assert tp.nome_no_tekla("W 310 × 38,7", cat) == "W310X38.7"
    assert tp.nome_no_tekla("Ue 250 × 85 × 25 × 2,65", cat) == "C250X85X25X2.65"
    assert tp.nome_no_tekla("W 310 × 38,7", None) == "HI310-5.8-9.7*165"
    # outro nome, mesmas medidas: reconhecido pelo catálogo que a leitura traz
    outro = {**item, "nome": "XX_38"}
    assert tp.perfil_do_estructo({"perfil": "XX_38", "tipo_perfil": "I"}, outro) == ("W 310 × 38,7", True)
    nome, igual = tp.perfil_do_estructo({"perfil": "HI305-6-10*165", "tipo_perfil": "I"})
    assert not igual and pm.perfil(nome).forma == "I"


def test_materiais():
    cat = {"materiais": [{"nome": n} for n in ("FCK 30", "C30/37", "A572-GR.50", "A500-GR.B", "NBR 6649", "A36")]}
    assert tp.concreto_no_tekla(30.0, cat) == "FCK 30" and tp.concreto_no_tekla(30.0, None) == "C30"
    assert tp.concreto_no_tekla(30.0, {"materiais": [{"nome": "C30/37"}]}) == "C30/37"
    assert [tp.aco_no_tekla(a, cat) for a in ("ASTM A572 Gr. 50", "ASTM A500 Gr. B", "NBR 6649/6650 CF-26", "ASTM A36")] == [
        "A572-GR.50", "A500-GR.B", "NBR 6649", "A36"]
    assert [tp.fck_do_material(m) for m in ("FCK 30", "C30/37", "B35", "A36", "CONCRETO")] == [30.0, 30.0, 35.0, None, None]


def test_coordenadas_da_malha():
    assert _coordenadas("0.0 2*5000.0 4500", relativas=True) == [0.0, 5000.0, 10000.0, 14500.0]
    assert _coordenadas("0 3000 5880", relativas=False) == [0.0, 3000.0, 5880.0]


# --- ida ------------------------------------------------------------------------------------------------------------
def test_ida_nao_conta_concreto_duas_vezes(exemplo, envio):
    """O volume das peças é o da união dos sólidos, não a soma dos que se atravessam: pilar + viga até a face + laje entre vigas."""
    assert len({p["id"] for p in envio["pecas"]}) == len(envio["pecas"])
    pilares = [p for p in envio["pecas"] if p["tipo"] == "Pilar"]
    assert len(pilares) == sum(len(exemplo.instancias()) - 1 if p.morre_pavimento_id == exemplo.pavimentos[-1].id else
                               len(exemplo.instancias()) - 2 for p in exemplo.pilares)
    # V2 do Térreo (20 × 60, pilares P5 a P8 com 20, 30, 30 e 20 cm no eixo): três trechos, de face a face
    v2 = sorted((p for p in envio["pecas"] if p["nome"] == "V2" and p["pavimento"] == "Térreo|0"), key=lambda p: p["inicio"][0])
    assert [(p["inicio"][0], p["fim"][0]) for p in v2] == [(100.0, 4350.0), (4650.0, 9350.0), (9650.0, 13900.0)]
    assert {p["perfil"] for p in v2} == {"600*200"} and {p["inicio"][2] for p in v2} == {-300.0}


# --- volta de um modelo que saiu do Estructo --------------------------------------------------------------------------
def test_ida_e_volta_do_exemplo(exemplo, envio):
    novo, avisos = tekla_para_edificio(leitura(envio))
    assert [p.cota for p in novo.pavimentos] == [c for c, _p in _plantas(exemplo)]
    assert [p.nome for p in novo.pavimentos][:3] == ["Fundação", "Térreo", "Tipo 1"]
    for (cota, antes), depois in zip(_plantas(exemplo), novo.pavimentos):
        vigas = {v.nome: v for v in depois.vigas}
        assert set(vigas) == {v.nome for v in antes.vigas}
        for v in antes.vigas:
            w = vigas[v.nome]
            assert [pytest.approx(q, abs=1e-6) for q in v.pontos] == w.pontos, (cota, v.nome)
            assert (w.b, w.h, w.dfs) == pytest.approx((v.b, v.h, v.dfs))
        lajes = {lj.nome: lj for lj in depois.lajes}
        assert set(lajes) == {lj.nome for lj in antes.lajes}
        for lj in antes.lajes:
            m = lajes[lj.nome]
            vazios = [*lj.furos, *(a.contorno for a in antes.aberturas if a.laje_id == lj.id)]      # as aberturas voltam como furo
            assert _pontos(m.contorno) == _pontos(lj.contorno) and [_pontos(f) for f in m.furos] == [_pontos(f) for f in vazios]
            assert m.rebaixo == pytest.approx(lj.rebaixo)
            if lj.tipo == "Maciça":
                assert m.espessura == pytest.approx(lj.espessura)
    pilares = {p.nome: p for p in novo.pilares}
    for p in exemplo.pilares:
        q = pilares[p.nome]
        assert (q.x, q.y, q.angulo) == pytest.approx((p.x, p.y, p.angulo), abs=1e-6)
        assert {(lc.b, lc.h) for lc in q.lances} == {(lc.b, lc.h) for lc in p.lances}
        assert next(x.cota for x in novo.pavimentos if x.id == q.nasce_pavimento_id) == next(
            x.cota for x in exemplo.pavimentos if x.id == p.nasce_pavimento_id)
    assert [x.nome for x in novo.eixos] == [x.nome for x in exemplo.eixos]
    assert any("fundações" in a for a in avisos) and any("cargas" in a for a in avisos)


def test_ponta_recortada_nao_muda_o_nivel_da_viga(envio):
    """Achado da rodada no Tekla (25/12/2026): as peças vêm noutra ordem, e o pedaço de 30 cm da V4 da Cobertura (15 × 40) debaixo da
    V20 invertida não diz o nível dela."""
    dados = leitura(envio)
    dados["pecas"].sort(key=lambda p: p["height"])
    novo, _avisos = tekla_para_edificio(dados)
    cobertura = next(p for p in novo.pavimentos if p.nome == "Cobertura")
    assert {v.nome: (v.h, v.dfs) for v in cobertura.vigas} == {**{f"V{k}": (0.4, 0.0) for k in range(1, 8)}, "V20": (0.6, -0.5)}


def test_obra_importada_abre_sem_erro(envio):
    novo, _avisos = tekla_para_edificio(leitura(envio))
    projeto = Projeto(obra=Obra(nome="Tekla"))
    adicionar_edificio(projeto, novo, "25/12/2026")
    assert [p.mensagem for p in validar(projeto) if p.severidade == "erro"] == []


# --- volta de um modelo nascido no Tekla (sem identificação) ------------------------------------------------------------
def test_modelo_nascido_no_tekla(exemplo, envio):
    novo, _avisos = tekla_para_edificio(leitura(envio, identificada=False))
    assert [p.cota for p in novo.pavimentos] == pytest.approx([c for c, _p in _plantas(exemplo)])
    terreo = novo.pavimentos[1]
    assert {v.nome: v.pontos for v in terreo.vigas} == {v.nome: v.pontos for v in exemplo.pavimentos[1].vigas}
    assert len(terreo.lajes) == len(exemplo.pavimentos[1].lajes)
    assert len(novo.pilares) == len(exemplo.pilares)
    for p in novo.pilares:                                   # retângulo reto: b em X, h em Y
        assert p.angulo == 0.0


def test_placa_unica_vira_uma_laje_por_painel(envio):
    """No Tekla é comum modelar a laje do pavimento inteira numa placa só, passando por cima das vigas."""
    dados = leitura(envio, identificada=False)
    placa = next(p for p in dados["pecas"] if p["classe"] == "ContourPlate" and p["minimo"][2] == -100.0 and p["maximo"][2] == 0.0)
    dados["pecas"] = [p for p in dados["pecas"] if p["classe"] != "ContourPlate" or p["maximo"][2] != 0.0]
    contorno = [[0.0, 0.0, -50.0], [14000.0, 0.0, -50.0], [14000.0, 10500.0, -50.0], [0.0, 10500.0, -50.0]]
    dados["pecas"].append({**placa, "nome": "LAJE", "cortes": [], "contorno": [{"p": q, "chanfro": "CHAMFER_NONE"} for q in contorno]})
    novo, _avisos = tekla_para_edificio(dados)
    lajes = novo.pavimentos[1].lajes
    assert sorted(lj.nome for lj in lajes) == ["L1", "L2", "L3", "L4", "L5", "L6"]
    assert sum(_area(lj.contorno) for lj in lajes) == pytest.approx(14.0 * 10.5)


def _area(q):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, (*q[1:], q[0])))) / 2


# --- aço ------------------------------------------------------------------------------------------------------------
def _metalico():
    base, topo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Mezanino", 4.0, 4.0, "Mezanino")
    e = Edificio("OBRA-1", pavimentos=[base, topo])
    for k, (x, y, a) in enumerate(((0, 0, 0.0), (6, 0, 0.0), (6, 5, math.pi / 2), (0, 5, math.pi / 2)), start=1):
        e.pilares.append(Pilar(f"P{k}", x=float(x), y=float(y), angulo=a, nasce_pavimento_id=base.id, morre_pavimento_id=topo.id,
                               lances=[LancePilar(topo.id, perfil="W 200 × 35,9")]))
    topo.vigas = [Viga("V1", perfil="W 310 × 38,7", pontos=[(0.0, 0.0), (6.0, 0.0)]),
                  Viga("V2", perfil="U 200 × 50 × 3,00", pontos=[(6.0, 5.0), (0.0, 5.0)], dfs=0.05),
                  Viga("V3", perfil="U 200 × 50 × 3,00", pontos=[(0.0, 0.0), (0.0, 5.0)])]
    e.barras_metalicas = [bm.BarraMetalica(f"B{k}", inicio=a, fim=b, perfil=p, angulo=g, funcao=f) for k, (a, b, p, g, f) in enumerate((
        ((0.0, 0.0, 4.0), (3.0, 0.0, 5.0), "Ue 200 × 75 × 25 × 3,00", 0.0, "Banzo"),
        ((6.0, 0.0, 4.0), (3.0, 0.0, 5.0), 'L 2" × 1/4"', 0.3, "Diagonal"),
        ((3.0, 0.0, 5.0), (3.0, 5.0, 5.0), "U 200 × 50 × 3,00", 1.2, "Terça"),
        ((0.0, 0.0, 0.0), (0.0, 5.0, 4.0), "TC 60,30 × 2,00", 0.0, "Contraventamento"),
        ((6.0, 5.0, 4.0), (6.0, 0.0, 0.0), "TR 100 × 50 × 3,00", -0.5, "Contraventamento")), start=1)]
    return e


def _secao_no_espaco(b):
    """Os vértices do perfil na ponta do começo: o que a pessoa vê, sem depender do sentido nem do ângulo guardado."""
    _x, largura, altura = bm.eixos_locais(b.inicio, b.fim, b.angulo)
    return {tuple(round(o + u * p + v * q, 3) + 0.0 for o, p, q in zip(b.inicio, largura, altura)) for u, v in pm.contorno(pm.perfil(b.perfil))}


@pytest.mark.parametrize("identificada", (True, False))
def test_ida_e_volta_do_aco(identificada):
    e = _metalico()
    novo, avisos = tekla_para_edificio(leitura(edificio_para_tekla(e), identificada))
    assert novo.tipo_estrutura == "Metálica" and [p.cota for p in novo.pavimentos] == [0.0, 4.0]
    for p, q in zip(e.pilares, sorted(novo.pilares, key=lambda q: q.nome)):
        assert (q.nome, q.x, q.y) == (p.nome, p.x, p.y) and q.lances[0].perfil == p.lances[0].perfil
        assert abs(math.sin(q.angulo - p.angulo)) < 1e-6
    vigas = {v.nome: v for v in novo.pavimentos[1].vigas}
    for v in e.pavimentos[1].vigas:
        w = vigas[v.nome]
        assert w.perfil == v.perfil and w.dfs == pytest.approx(v.dfs)
        # a abertura do U fica à esquerda do lançamento: o sentido tem que voltar o mesmo
        assert w.pontos == [pytest.approx(q, abs=1e-6) for q in v.pontos], v.nome
    barras = {b.nome: b for b in novo.barras_metalicas}
    for b in e.barras_metalicas:
        c = barras[b.nome]
        assert (c.perfil, c.inicio, c.fim) == (b.perfil, b.inicio, b.fim)
        assert _secao_no_espaco(c) == _secao_no_espaco(b), b.nome
    assert not any("trocados" in a for a in avisos)


def test_o_que_nao_tem_correspondente_e_dito():
    dados = leitura(edificio_para_tekla(_metalico()), identificada=False)
    dados["outros"] = {"Reinforcement": 0, "BoltGroup": 12, "BaseWeld": 7}
    dados["pecas"].append({**dados["pecas"][0], "perfil": "PL10*200", "tipo_perfil": "B", "nome": "CHAPA"})
    _novo, avisos = tekla_para_edificio(dados)
    assert any("12 grupos de parafusos" in a and "7 soldas" in a and "1 chapas de aço" in a for a in avisos)


def test_modelo_vazio_e_recusado():
    with pytest.raises(ValueError, match="não tem pilares"):
        tekla_para_edificio({"formato": "estructo-tekla", "pecas": [], "tekla": {"modelo": "X.db1"}})
    with pytest.raises(ValueError, match="não é uma leitura"):
        tekla_para_edificio({})
