"""MET.22d: a estrutura metálica do IFC de fabricação no modelo, com as peças exatas. O arquivo é sintético (`ifc_metalico_sintetico`) e os
oráculos são contas de mão com as medidas dele."""
from __future__ import annotations

import copy
import math

import ifc_metalico_sintetico as si
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.bim import leitura_aco_ifc as la
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import gerar_folhas as gf
from estructo.modelo import Obra, Projeto, arquivo
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf


@pytest.fixture(scope="module")
def caminho(tmp_path_factory):
    c = tmp_path_factory.mktemp("ifc") / "portico.ifc"
    si.gravar(c)
    return c


@pytest.fixture(scope="module")
def lido(caminho):
    return la.edificio(str(caminho), "Pórtico", nivel=100.0)


@pytest.fixture(scope="module")
def desenhado(lido):
    e, _ = lido
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    r = etapas.estrutura_metalica(p, e)
    cm.aplicar(e, r.diferenca)
    return p, e, r


def test_o_modelo_sai_do_ifc(lido):
    e, avisos = lido
    assert not avisos and [p.cota for p in e.pavimentos] == [pytest.approx(100.0), pytest.approx(102.9)]
    assert sorted((p.x, p.y) for p in e.pilares) == [(0.0, 0.0), (6.0, 0.0)]
    assert {x.perfil for p in e.pilares for x in p.lances} == {"W 310 × 38,7"}
    (v,) = e.pavimentos[1].vigas
    assert v.perfil == "W 310 × 38,7" and sorted(v.pontos) == [(0.0, 0.0), (6.0, 0.0)]      # de eixo a eixo dos pilares
    d = e.detalhamentos_metalicos[0]
    assert d.prefixo == "OB-" and {(p.marca, p.elemento, len(p.lugares)) for p in d.pecas if p.elemento != pd.AVULSA} == {("PL1", pd.PILAR, 2), ("VG1", pd.VIGA, 1)}
    assert [(b.diametro, b.comprimento, len(b.lugares)) for b in d.parafusos] == [('3/4"', '2"', 8)]


def test_as_pecas_exatas_conferem_com_a_conta(lido):
    e, _ = lido
    f = fb.fabricacao(e)
    pilar, viga = f.pilares[0], f.vigas[0]
    assert (pilar.marca, pilar.quantidade, viga.marca, viga.quantidade) == ("PL1", 2, "VG1", 1)
    massa = pf.perfil("W 310 × 38,7").massa

    def placa(a, b, t, d):
        return (a * b - 4 * math.pi * d * d / 4) * t * 7850e-9
    base, topo = placa(*si.PLACA, si.FURO_DA_BASE), placa(*si.TOPO, si.FURO_DE_TOPO)
    assert pilar.peca.peso == pytest.approx(massa * 3.0 + base, rel=2e-3)
    assert viga.peca.peso == pytest.approx(massa * (6.0 - 0.31 - 0.032) + 2 * topo, rel=2e-3)
    a, b = viga.peca.acabado
    assert b - a == pytest.approx(5690.0, abs=0.1) and pilar.peca.acabado[1] - pilar.peca.acabado[0] == pytest.approx(3025.0, abs=0.1)
    chapas = {m: (c.largura, c.altura, c.t, f.quantas[c], c.furos) for c, m in f.chapas.items()}
    assert set(chapas) == {"10", "20"}
    assert chapas["10"][:4] == (400.0, 300.0, 25.0, 2) and chapas["20"][:4] == (350.0, 165.0, 16.0, 2)
    assert sorted((x, y) for x, y, _d in chapas["10"][4]) == [(50.0, 50.0), (50.0, 250.0), (350.0, 50.0), (350.0, 250.0)]
    assert all(d == pytest.approx(si.FURO_DA_BASE, abs=0.3) for *_xy, d in chapas["10"][4])
    assert f.parafusos == {('3/4"', '2"', "ASTM A325"): 8}
    # a peça coberta pelo detalhe não ganha ligação nem base pelos critérios
    assert not f.ligacoes and not f.bases and f.peso == pytest.approx(2 * pilar.peca.peso + viga.peca.peso, abs=1e-6)


def test_a_mesma_marca_com_decimos_de_diferenca_e_uma_peca_so(lido):
    e = copy.deepcopy(lido[0])
    d = e.detalhamentos_metalicos[0]
    pilar = next(p for p in d.pecas if p.elemento == pd.PILAR)
    outro = copy.deepcopy(pilar)
    pilar.lugares, outro.lugares = pilar.lugares[:1], outro.lugares[1:]
    outro.partes[0].faces = [[(s * (1 + 0.2 / 3000), u, v) for s, u, v in f] for f in outro.partes[0].faces]
    d.pecas.append(outro)
    assert [(m.marca, m.quantidade) for m in fb.fabricacao(e).pilares] == [("PL1", 2)]
    outro.partes[0].faces = [[(s * (1 + 30 / 3000), u, v) for s, u, v in f] for f in outro.partes[0].faces]
    assert [m.quantidade for m in fb.fabricacao(e).pilares] == [1, 1]           # 30 mm já é outra peça


def test_elemento_mudado_volta_aos_criterios(lido):
    e = copy.deepcopy(lido[0])
    e.pavimentos[1].vigas[0].perfil = "W 360 × 44,6"
    cobertos, *_ = px.exatas(e)
    assert cobertos == {p.id for p in e.pilares}
    assert [m.peca.perfil for m in fb.fabricacao(e).vigas] == ["W 360 × 44,6"]


def test_grava_e_le_o_mesmo_detalhamento(lido, tmp_path):
    p = Projeto(obra=Obra("Teste"), edificios=[lido[0]])
    arquivo.salvar(p, tmp_path / "p.estructo")
    volta = arquivo.abrir(tmp_path / "p.estructo").edificios[0]
    antes, depois = fb.fabricacao(lido[0]), fb.fabricacao(volta)
    assert antes.peso == pytest.approx(depois.peso) and list(antes.chapas.values()) == list(depois.chapas.values())


def test_desenhos_e_elementos_de_cada_conjunto(desenhado):
    p, e, _r = desenhado
    nomes = {d.nome: d for d in e.documentos}
    assert {"Perspectiva da estrutura metálica", "Locação dos pilares", "PL1", "VG1", "Chapa 10", "Chapa 20", "Lista de material", "Simbologia dos furos"} <= set(nomes)
    assert set(nomes["PL1"].aplicacao["elementos"]) == {x.id for x in e.pilares}
    assert nomes["VG1"].aplicacao["elementos"] == [e.pavimentos[1].vigas[0].id]
    textos = [str(o.anotacao.texto) for o in nomes["VG1"].objetos if o.anotacao is not None and o.anotacao.texto]
    assert "5690" in textos and "COMPRIMENTO ACABADO DA PEÇA" in textos and any(t.startswith("CORTE") for t in textos)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    assert not g.nao_couberam


def test_trechos_interrompidos_guardam_o_que_se_detalha(lido):
    """A viga de 5.690 mm em 1:5 não cabe inteira: ficam as pontas, e o papel é a soma dos trechos com os vãos."""
    e, _ = lido
    f = fb.fabricacao(e)
    o = type("Obra", (), {"f": f, "edificio": e, "criterios": (), "r": fb.regras(e)})()
    d = mj.da_peca(o, f.vigas[0].peca)
    tr = mj.trechos(d, 5)
    assert len(tr.fica) == 2 and tr.comprimento < 1000
    assert tr.fica[0][0] == pytest.approx(d.acabado[0]) and tr.fica[-1][1] == pytest.approx(d.acabado[1])
    assert tr.comprimento == pytest.approx(sum(b - a for a, b in tr.fica) + mj.VAO_MM * 5 * (len(tr.fica) - 1), abs=1.0)


def test_pilar_sem_bloco_no_arquivo_ganha_um_nominal(desenhado):
    """O IFC só com o aço: a locação sai com um bloco nominal que passa da placa, com o topo na face de baixo dela."""
    from estructo.aplicacoes import metalica_cena as mc
    _p, e, _r = desenhado
    r = fb.regras(e)
    cena = mc.montar(e, fb.fabricacao(e), r)
    assert [b.dados for b in cena.blocos] == ["nominal"] * 2
    lo, hi = cena.blocos[0].caixa
    assert hi[2] == pytest.approx(100000.0 - si.PLACA[2])
    assert sorted((hi - lo)[:2].round(0)) == [si.PLACA[1] + 2 * mc.FORA_DA_BASE, si.PLACA[0] + 2 * mc.FORA_DA_BASE]


def test_comando_cria_o_edificio_no_projeto(caminho, qtbot, monkeypatch):
    pytest.importorskip("PySide6")
    from estructo_ui.principal import edificio_do_ifc
    from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
    from tools.bench.capturar_met21b import galpao
    p, _e = galpao()
    j = _janela_com(qtbot, p)
    n = len(j.projeto.edificios)
    monkeypatch.setattr(edificio_do_ifc, "escolher_arquivo", lambda _j: str(caminho))
    monkeypatch.setattr(edificio_do_ifc, "conferir", lambda _j, _a, resultado, _u: resultado.edificio.nome)       # IFC.1: a prévia, aceita
    assert j.registro.implementado("bim.edificio_do_ifc")
    assert edificio_do_ifc.importar(j)
    monkeypatch.setattr(edificio_do_ifc, "perguntar", lambda *_: "")             # AS.2d: o mesmo arquivo de novo pergunta; cancelar não muda nada
    assert not edificio_do_ifc.importar(j) and len(j.projeto.edificios) == n + 1
    monkeypatch.setattr(edificio_do_ifc, "perguntar", lambda *_: "criar")
    assert edificio_do_ifc.importar(j)
    novos = j.projeto.edificios[n:]
    assert [e.nome for e in novos] == ["portico", "portico 2"]
    assert len(novos[0].pilares) == 2 and novos[0].detalhamentos_metalicos
    ruim = caminho.with_name("vazio.ifc")
    ruim.write_text("nada", encoding="utf-8")
    monkeypatch.setattr(edificio_do_ifc, "escolher_arquivo", lambda _j: str(ruim))
    assert not edificio_do_ifc.importar(j) and len(j.projeto.edificios) == n + 2


# --- os casos da revisão independente --------------------------------------------------------------------------------
def _lido_de(tmp_path, monta):
    a = si._Arquivo()
    monta(a)
    a.f.write(str(tmp_path / "x.ifc"))
    return la.edificio(str(tmp_path / "x.ifc"), "X")


Z, X, Y = (0, 0, 1), (1, 0, 0), (0, 1, 0)
W = "W310X38.70"


def _pilar(a, x, marca="OB-PL1", perfil=W, props=None, secao=None):
    a.corpo("IfcColumn", perfil, secao or si._i(), si.ALTURA, (x, 0, 0), Z, (0, -1, 0), si._marcas(marca, "OB-1", perfil, "A572-GR50") if props is None else props)


def _viga(a, y=0.0, marca="OB-VG1", perfil=W, props=None, secao=None):
    a.corpo("IfcBeam", perfil, secao or si._i(), 5690.0, (155, y, 2745), X, Y, si._marcas(marca, "OB-2", perfil, "A572-GR50") if props is None else props)


def _portico(a, **k):
    _pilar(a, 0, **k)
    _pilar(a, si.VAO, **k)


def test_o_detalhamento_anda_e_gira_com_o_edificio(lido):
    """Giro de 90° em volta da origem e translação (1; 2): (x; y) vai a (1 − y; 2 + x)."""
    e = copy.deepcopy(lido[0])
    antes, f = repr(e), fb.fabricacao(e)
    d = cm.transformar_edificio(e, 1.0, 2.0, math.pi / 2)
    cm.aplicar(e, d)
    det = e.detalhamentos_metalicos[0]
    assert not pd.vencidos(e, det)
    pilar = next(p for p in det.pecas if p.elemento == pd.PILAR)
    velho = next(p for p in lido[0].detalhamentos_metalicos[0].pecas if p.elemento == pd.PILAR)
    for novo, era in zip(pilar.lugares, velho.lugares):
        # o giro é em volta do centro que o comando usa: compara-se com o pilar do modelo, que é a mesma reta
        p = next(q for q in e.pilares if q.id == novo.elemento_id)
        q0 = next(q for q in lido[0].pilares if q.id == novo.elemento_id)
        assert (novo.origem[0] - 1000 * p.x, novo.origem[1] - 1000 * p.y) == pytest.approx(
            (-(era.origem[1] - 1000 * q0.y), era.origem[0] - 1000 * q0.x), abs=0.01)
        assert novo.eu == pytest.approx((-era.eu[1], era.eu[0], era.eu[2]), abs=1e-6)
    viga = next(p for p in det.pecas if p.elemento == pd.VIGA).lugares[0]
    # os parafusos continuam a 0 mm do eixo da viga, agora em y, e apontam ao longo dela
    x0 = viga.origem[0]
    assert sorted({round(x[0] - x0) for b in det.parafusos for x in b.lugares}) == [-50, 50]
    assert all(abs(abs(x[4]) - 1.0) < 1e-6 for b in det.parafusos for x in b.lugares)
    g = fb.fabricacao(e)
    assert g.peso == pytest.approx(f.peso) and g.parafusos == f.parafusos and not g.bases
    cm.reverter(e, d)
    assert repr(e) == antes


def test_o_que_estava_vencido_continua_vencido_depois_do_giro(lido):
    e = copy.deepcopy(lido[0])
    e.pavimentos[1].vigas[0].perfil = "W 360 × 44,6"
    cm.aplicar(e, cm.transformar_edificio(e, 5.0, 0.0, 0.0))
    assert pd.vencidos(e, e.detalhamentos_metalicos[0]) == {e.pavimentos[1].vigas[0].id}


def test_parafusos_saem_com_a_viga_apagada(lido):

    from estructo.aplicacoes import metalica_cena as mc
    e = copy.deepcopy(lido[0])
    e.pavimentos[1].vigas = []
    f = fb.fabricacao(e)
    assert not f.parafusos and not f.vigas and [m.quantidade for m in f.pilares] == [2]
    inteira = mc.montar(lido[0], fb.fabricacao(lido[0]), fb.regras(lido[0]))
    assert len(mc.montar(e, f, fb.regras(e)).pecas) < len(inteira.pecas)


def test_viga_mudada_avisa_do_pilar_que_fica_com_o_detalhe_do_arquivo(lido):
    e = copy.deepcopy(lido[0])
    e.pavimentos[1].vigas[0].perfil = "W 360 × 44,6"
    avisos = fb.fabricacao(e).avisos
    assert any("agora seguem os critérios: V1." in a for a in avisos) and any("confira a ligação: P1, P2." in a for a in avisos)


@pytest.mark.parametrize("s, marcas", [(4190.0, {"VG1": 2}), (2700.0, {"VG1": 1, "VG1-A": 1})])
def test_chapa_em_outro_lugar_e_outra_peca(tmp_path, s, marcas):
    """Duas vigas de 5.690 mm com a mesma marca e uma chapa de 10 mm em 1.500 (centro em 1.505). Virada de ponta a ponta e de lado, a segunda
    com a chapa em 4.190 − 10 = 4.180 (centro 4.185 = 5.690 − 1.505) é a mesma peça; em 2.700 é outra."""
    def monta(a):
        _portico(a)
        for y, x, lado in ((0.0, 1500.0, 1), (2000.0, s - (10.0 if s > 4000 else 0.0), -1)):
            _viga(a, y)
            a.corpo("IfcPlate", "PLATE 290x79x10", si._ret(290, 79), 10, (155 + x, y + 43 * lado, 2745), X, Z, si._marcas("OB-VG1", "OB-30", "PLATE 290x79x10", "A36"))
    e, avisos = _lido_de(tmp_path, monta)
    assert {m.marca: m.quantidade for m in fb.fabricacao(e).vigas} == marcas
    assert any("VG1" in a for a in avisos) == (len(marcas) > 1)


def test_chapa_com_o_furo_em_outro_lugar_e_outra_chapa(tmp_path):
    def monta(a):
        _portico(a)
        for k, furos in enumerate(([(-100, 0), (100, 0)], [(-100, 0), (20, 0)], [(100, 0), (-20, 0)])):      # a 3.ª é a 2.ª virada
            a.corpo("IfcPlate", "PLATE 300x200x12", si._ret(300, 200), 12, (1000 + 1000 * k, 900, 1000), Z, X, {}, furos, 21.0)
    f = fb.fabricacao(_lido_de(tmp_path, monta)[0])
    assert sorted(f.quantas[c] for c in f.chapas) == [1, 2] and len(set(f.chapas.values())) == 2


@pytest.mark.parametrize("props", [{}, si._marcas("", "", W, "A572-GR50")])
def test_arquivo_sem_marca_ganha_uma(tmp_path, props):
    def monta(a):
        _portico(a, props=props)
        _viga(a, props=props)
    e, avisos = _lido_de(tmp_path, monta)
    f = fb.fabricacao(e)
    assert [(m.marca, m.quantidade) for m in (*f.pilares, *f.vigas)] == [("PL1", 2), ("VG1", 1)]
    assert any(a.startswith("3 peça(s) sem marca") for a in avisos)
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    assert {"PL1", "VG1"} <= {d.nome for d in e.documentos}


def test_so_pilares_e_perfil_fora_do_catalogo(tmp_path):
    e, avisos = _lido_de(tmp_path, _portico)
    assert [(p.x, p.lances[0].perfil) for p in e.pilares] == [(0.0, "W 310 × 38,7"), (6.0, "W 310 × 38,7")] and not avisos
    assert [p.cota for p in e.pavimentos] == [pytest.approx(0.0), pytest.approx(3.0)]

    def com_soldada(a):
        _portico(a)
        _viga(a, perfil="VS333X50", secao=si._i(333, 177, 7, 12))
    e, avisos = _lido_de(tmp_path, com_soldada)
    assert not e.pavimentos[1].vigas and any("VS333X50 (1)" in a for a in avisos)
    assert "Avulsa" in {p.elemento for p in e.detalhamentos_metalicos[0].pecas}


def test_fixador_desconhecido_e_corpo_sem_forma_dao_aviso(tmp_path):
    def monta(a):
        _portico(a)
        for y in (-50, 50):
            a.corpo("IfcMechanicalFastener", "M20x60 8.8", si._ret(30, 30), 60, (155, y, 2745), X, Y, {})
        e = a.corpo("IfcPlate", "Chapa vazia", si._ret(30, 30), 5, (0, 0, 0), Z, X, {})
        e.Representation = a.f.createIfcProductDefinitionShape(None, None, [a.f.createIfcShapeRepresentation(a.contexto, "Body", "Brep", [
            a.f.createIfcFacetedBrep(a.f.createIfcClosedShell([]))])])
    e, avisos = _lido_de(tmp_path, monta)
    assert not fb.fabricacao(e).chapas
    assert any("2 fixador(es)" in a and "M20x60 8.8" in a for a in avisos) and any("1 corpo(s) sem geometria" in a for a in avisos)


def test_marca_dos_criterios_nao_repete_a_do_arquivo(tmp_path):
    from estructo.modelo.barras_metalicas import BarraMetalica

    def monta(a):
        _portico(a)
        a.corpo("IfcMember", "L76X76X6.3", si._ret(76, 76), 3000, (1000, 0, 500), (0.6, 0, 0.8), Y, si._marcas("OB-CV1", "OB-7", "L76X76X6.3", "A36"))
    e, _ = _lido_de(tmp_path, monta)
    e.barras_metalicas.append(BarraMetalica(nome="B1", perfil=next(n for n in pf.catalogo() if pf.perfil(n).forma == "L"), funcao="Contraventamento",
                                            inicio=(0, 0, 0), fim=(6, 0, 2.9)))
    marcas = [m.marca for m in fb.fabricacao(e).barras]
    assert "CV1" in marcas and len(marcas) == len(set(marcas)) == 2


@pytest.mark.parametrize("h, b, tw, tf, nome", [(201, 165, 6.2, 10.2, "W200X35.90"), (162, 154, 8.1, 11.6, "W150X37.10")])
@pytest.mark.parametrize("dentro", [False, True])
def test_viga_apagada_deixa_os_parafusos_da_vizinha(tmp_path, h, b, tw, tf, nome, dentro):
    """Três pilares estreitos em linha e duas vigas com 4 parafusos de 2" por ponta: sem a segunda viga ficam os 8 da primeira. Os furos das
    duas estão na mesma reta, um de cada lado do pilar do meio."""
    def monta(a):
        for x in (0, 6000, 12000):
            a.corpo("IfcColumn", nome, si._i(h, b, tw, tf), si.ALTURA, (x, 0, 0), Z, (0, -1, 0), si._marcas("OB-PL1", "OB-1", nome, "A572"))
        for i in (0, 1):
            x0, vao = 6000 * i + h / 2 + 16, 6000 - h - 32
            m = f"OB-VG{i + 1}"
            a.corpo("IfcBeam", W, si._i(), vao, (x0, 0, 2745), X, Y, si._marcas(m, f"OB-{i + 2}", W, "A572"))
            for px_, face, dx in ((x0 - 16, x0, -1), (x0 + vao, x0 + vao, 1)):
                a.corpo("IfcPlate", "PLATE 350x165x16", si._ret(350, 165), 16, (px_, 0, 2745), X, Z, si._marcas(m, "OB-20", "PLATE 350x165x16", "A36"),
                        si.FUROS_DE_TOPO, 21.0)
                cabeca, v = (face + dx * (16 + tf), -dx) if dentro else (face, dx)
                for fz, fy in si.FUROS_DE_TOPO:
                    a.corpo("IfcBuildingElementProxy", "BOLT (A) 19.05 X 50.8", si._ret(30, 30), 12, (cabeca, fy, 2745 + fz), (v, 0, 0), Y, {})
    e, _ = _lido_de(tmp_path, monta)
    assert sum(fb.fabricacao(e).parafusos.values()) == 16
    e.pavimentos[1].vigas = [v for v in e.pavimentos[1].vigas if min(p[0] for p in v.pontos) < 3.0]
    assert sum(fb.fabricacao(e).parafusos.values()) == 8


@pytest.mark.parametrize("marcada", [True, False])
@pytest.mark.parametrize("o_que", ["furo", "aço"])
def test_furo_ou_aco_diferente_e_outra_peca(tmp_path, marcada, o_que):
    """Vigas iguais, com a chapa no mesmo lugar: uma de furo ø21 e A572, a outra de furo ø27 ou de A36."""
    def monta(a):
        _portico(a)
        for i in (0, 1):
            aco, d = ("A36" if i and o_que == "aço" else "A572"), (27.0 if i and o_que == "furo" else 21.0)
            _viga(a, 2000 * i, props=si._marcas("OB-VG1", "OB-2", W, aco) if marcada else {"Grade": aco})
            a.corpo("IfcPlate", "PLATE 290x79x10", si._ret(290, 79), 10, (1655, 2000 * i + 43, 2745), X, Z,
                    si._marcas("OB-VG1", "OB-30", "PLATE 290x79x10", "A36") if marcada else {"Grade": "A36"}, [(0, 0)], d)
    f = fb.fabricacao(_lido_de(tmp_path, monta)[0])
    if marcada or o_que == "aço":                    # sem marca de conjunto, a chapa é uma peça à parte
        assert [m.quantidade for m in f.vigas] == [1, 1] and len({m.marca for m in f.vigas}) == 2
    if o_que == "furo":
        assert sorted((round(c.furos[0][2]), n) for c, n in f.quantas.items()) == [(21, 1), (27, 1)]
    else:
        assert {m.peca.aco for m in f.vigas} == {"A572", "A36"}


def test_chapas_dobradas_com_abas_diferentes_sao_duas(tmp_path):
    """Cantoneiras dobradas de 10 mm: 100 × 100 e 60 × 140 têm o mesmo desenvolvimento e são chapas diferentes; a 140 × 60 é a segunda."""
    def cantoneira(a, b, t=10):
        return [(0, 0), (a, 0), (a, t), (t, t), (t, b), (0, b)]

    def monta(a):
        _portico(a)
        for i, abas in enumerate(((100, 100), (60, 140), (140, 60))):
            a.corpo("IfcPlate", "PLATE 300x190x10", cantoneira(*abas), 300, (1000 + 1000 * i, 900, 1000), Z, X, {"Grade": "A36"})
    f = fb.fabricacao(_lido_de(tmp_path, monta)[0])
    assert sorted(f.quantas.values()) == [1, 2] and all(c.dobra for c in f.chapas)


def test_chapa_grossa_de_aco_sem_marca_nao_e_grout(tmp_path):
    def monta(a):
        _portico(a)
        a.corpo("IfcPlate", "PLATE 400x300x50", si._ret(400, 300), 50, (0, 0, -50), Z, X, {"Grade": "A36"})
        a.corpo("IfcPlate", "PLATE 600x600x50", si._ret(600, 600), 50, (0, 0, -100), Z, X, {"Grade": "C30"})
    e, _ = _lido_de(tmp_path, monta)
    assert [(c.largura, c.altura, c.t) for c in fb.fabricacao(e).chapas] == [(400.0, 300.0, 50.0)]
    assert [x.tipo for p in e.detalhamentos_metalicos[0].pecas for x in p.partes].count(pd.GROUT) == 1


def _dobrada_com(furos, secao=((0, 0), (100, 0), (100, 10), (10, 10), (10, 100), (0, 100)), comp=300.0):
    n = len(secao)
    faces = [[(x, y, 0.0) for x, y in secao[::-1]], [(x, y, comp) for x, y in secao],
             *([(*secao[k], 0.0), (*secao[(k + 1) % n], 0.0), (*secao[(k + 1) % n], comp), (*secao[k], comp)] for k in range(n))]
    return pd.ParteDetalhada(pd.CHAPA, "Ch", "5", "A36", faces, furos, espessura=10.0)


def test_chapa_dobrada_leva_os_furos_ao_desenvolvimento():
    """L 100 × 100 × 10 com 300 de comprimento: aberta tem (100 + 90) = 190. O furo na aba deitada a x = 70 fica a 30 da ponta dela; o da aba em
    pé a y = 60, a 40 da outra ponta, ou 150 da primeira."""
    c = px.chapa(_dobrada_com([(70.0, 0.0, 50.0, 0.0, 1.0, 0.0, 21.0), (70.0, 0.0, 250.0, 0.0, 1.0, 0.0, 21.0), (0.0, 60.0, 150.0, 1.0, 0.0, 0.0, 27.0)]))
    assert (c.largura, c.altura) == (300.0, 190.0)
    lidos = sorted(c.furos)
    if lidos[0][1] > 100:                            # a ponta de que se mede pode ser qualquer uma das duas
        lidos = sorted((x, round(190 - y, 1), d) for x, y, d in lidos)
    assert lidos == [(50.0, 30.0, 21.0), (150.0, 150.0, 27.0), (250.0, 30.0, 21.0)]
    assert c.peso == pytest.approx((300 * 190 - 2 * math.pi * 21 ** 2 / 4 - math.pi * 27 ** 2 / 4) * 10 * 7850e-9, rel=1e-6)
    # a dobrada estreita, com o desenvolvimento maior que o comprimento, e o perfil em U de 100 × 60: 100 + 2 × 50 = 200
    u = ((0, 0), (100, 0), (100, 60), (90, 60), (90, 10), (10, 10), (10, 60), (0, 60))
    c = px.chapa(_dobrada_com([(50.0, 0.0, 30.0, 0.0, 1.0, 0.0, 18.0), (0.0, 45.0, 30.0, 1.0, 0.0, 0.0, 18.0)], u, 80.0))
    assert (c.largura, c.altura) == (200.0, 80.0) and {(x, y) for x, y, _d in c.furos} in ({(100.0, 30.0), (15.0, 30.0)}, {(100.0, 30.0), (185.0, 30.0)})


@pytest.mark.parametrize("t, dita", [(12.7, 12.5), (12.7, 12.7), (6.35, 6.3), (15.875, 16.0)])
def test_dobra_em_arco_com_a_espessura_do_nome_arredondada(t, dita):
    """L com raio interno t e a dobra em 8 facetas: aba reta de 80 e de 60, furo a 30 mm da ponta da primeira. O desenvolvimento, pela área, é
    (80 + 60) t + a coroa de 90° em facetas, 8 · sen(π/16)/2 · ((2t)² − t²), dividida pela espessura do desenho, e não
    pela do nome (decisão do Eng. Rodrigo, 25/12/2026; D-3272)."""
    n, r0, r1 = 8, t, 2 * t
    arco = lambda r: [(r1 - r * math.sin(k * math.pi / 2 / n), r1 - r * math.cos(k * math.pi / 2 / n)) for k in range(n + 1)]       # noqa: E731
    fora, dentro = arco(r1), arco(r0)
    secao = [(r1 + 80.0, 0.0), (r1 + 80.0, t), *dentro, (0.0, r1 + 60.0)][:-1] + [(t, r1 + 60.0), (0.0, r1 + 60.0), *reversed(fora)]
    chapa = _dobrada_com([(r1 + 50.0, 0.0, 100.0, 0.0, 1.0, 0.0, 14.0)], tuple(secao), 400.0)
    chapa.espessura = dita
    c = px.chapa(chapa)
    total = (140.0 * t + n * math.sin(math.pi / 2 / n) / 2 * (r1 ** 2 - r0 ** 2)) / t
    assert c.altura == pytest.approx(total, abs=0.3)
    assert min(c.furos[0][1], total - c.furos[0][1]) == pytest.approx(30.0, abs=0.3)
    assert c.t == dita


def test_dobradas_com_furos_diferentes_sao_chapas_diferentes():
    def furos(d, *s):
        return [(70.0, 0.0, x, 0.0, 1.0, 0.0, d) for x in s]
    unicas = px._Unicas()
    vistas = [unicas(px.chapa(_dobrada_com(f))) for f in ([], furos(21.0, 50.0, 250.0), furos(27.0, 50.0, 250.0), furos(21.0, 150.0), furos(21.0, 50.0, 250.0))]
    assert len({id(c) for c in vistas}) == 4 and vistas[1] is vistas[4]


# --- vazios que não são furos ---------------------------------------------------------------------------------------------
def _lida(fora, dentro, h):
    """O corpo extrudado de z = 0 a h, com os vazios ligados ao contorno como no arquivo, já lido."""
    import numpy as np
    faces = [la.ligar_aneis([np.array([(x, y, z) for x, y in a], float) for a in (fora, *dentro)]) for z in (0.0, h)]
    for a in (fora, *dentro):
        faces += [np.array([(*p, 0), (*q, 0), (*q, h), (*p, h)], float) for p, q in zip(a, [*a[1:], a[0]])]
    return la._parte(la._Corpo("IfcPlate", "Ch", {}, np.eye(4), faces), np.eye(3), np.zeros(3))


def _circulo(r, x=0.0, y=0.0, n=24):
    return [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _retangulo(a, b):
    return [(-a, -b), (a, -b), (a, b), (-a, b)]


def test_boca_do_tubo_e_furo_oblongo_nao_sao_furos_redondos():
    tubo = _lida(_retangulo(50, 50), [_retangulo(45, 45)], 1000.0)
    redondo = _lida(_circulo(50), [_circulo(45)], 1000.0)
    assert not tubo.furos and len(tubo.vazios) == 2 and len(tubo.faces) == 10
    assert not redondo.furos and len(redondo.vazios) == 2
    # fora do catálogo o peso é o da coroa: (100² − 90²) · 7850e-9 por mm
    assert px.perfil(tubo).peso == pytest.approx((100 ** 2 - 90 ** 2) * 7850e-9 * 1000, rel=1e-6)
    # chapa 120 × 120 × 10 com um recorte de 60 × 20 e um furo ø22: o furo é furo, e o recorte desconta a área dele
    chapa = _lida(_retangulo(60, 60), [_retangulo(30, 10), _circulo(11, 40, 40)], 10.0)
    c = px.chapa(chapa)
    assert len(c.furos) == len(c.vazios) == 1
    assert c.area == pytest.approx(120 * 120 - 60 * 20 - math.pi * 11 ** 2, rel=1e-3)
    assert c != px.chapa(_lida(_retangulo(60, 60), [_circulo(11, 40, 40)], 10.0))


def _de_cantos_redondos(a, b, r, n=5):
    cantos = ((1, 1), (-1, 1), (-1, -1), (1, -1))
    return [(sx * (a - r) + r * math.cos(math.pi / 2 * (q + k / (n - 1))), sy * (b - r) + r * math.sin(math.pi / 2 * (q + k / (n - 1))))
            for q, (sx, sy) in enumerate(cantos) for k in range(n)]


def _area_de(c):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, [*c[1:], c[0]]))) / 2


@pytest.mark.parametrize("fora, vazio, furos", [
    (_retangulo(100, 100), _de_cantos_redondos(45, 45, 5), 0), (_retangulo(150, 50), _de_cantos_redondos(100, 30, 10), 0),
    *((_retangulo(100, 100), _de_cantos_redondos(45, 45, r, n), 0) for r in (15, 16, 18, 20, 30) for n in (3, 5, 9)), (_retangulo(60, 60), _circulo(11, n=6), 1),
    (_retangulo(60, 60), _de_cantos_redondos(13, 11, 11, 9), 0),
    (_de_cantos_redondos(100, 50, 10), _circulo(11), 1), (_circulo(100), _circulo(11), 1), (_retangulo(60, 60), _circulo(10.5, n=8), 1)])
def test_o_que_e_furo_redondo(fora, vazio, furos):
    """Recorte de cantos arredondados e oblongo curto (22 × 26) são vazios; o furo no meio da chapa redonda ou de cantos arredondados é furo."""
    p = _lida(fora, [vazio], 10.0)
    c = px.chapa(p)
    assert (len(c.furos), len(c.vazios)) == (furos, 1 - furos)
    assert c.area == pytest.approx(_area_de(fora) - (_area_de(vazio) if not furos else math.pi * c.furos[0][2] ** 2 / 4), rel=2e-3)


def test_vertice_repetido_nao_desloca_o_furo():
    """ø21 de 8 lados com um vértice repetido a 0,01 mm, como nos cortes somados do arquivo."""
    c = _circulo(10.5, n=8)
    p = _lida(_retangulo(60, 60), [[*c[:6], (c[5][0] + 0.02, c[5][1]), *c[6:]]], 10.0)
    assert [f[6] for f in p.furos] == [21.0] and p.furos[0][:2] == pytest.approx((0, 0), abs=0.02)


def test_anel_do_furo_so_na_parede_furada():
    """Tubo 50 × 50: com o furo guardado numa face só, o anel sai só nela; com as duas, nas duas."""
    import numpy as np

    from estructo.aplicacoes import metalica_cena as mc
    from estructo.geometria import vista_de_solidos as vs
    c = vs.prisma(_retangulo(25, 25), 0, 1000, np.column_stack([(0, 1, 0), (0, 0, 1), (1, 0, 0)]).astype(float), np.zeros(3))
    for onde, zs in (((0.0,), {25.0}), ((0.0, -50.0), {25.0, -25.0})):
        q = mc.Peca("a", "Viga", "", np.eye(3), np.zeros(3), [c])
        q.furados = [(c, np.array([500.0, 0.0, 25.0]), np.array([0.0, 0.0, 1.0]), 14.0, onde)]
        assert {round(float(v), 6) for _c, s in mc.aneis_dos_furos(q) for v in s[..., 2].ravel()} == zs


def test_projeto_antigo_sem_o_corpo_do_parafuso_nem_os_vazios(lido):
    """Os campos novos vazios e o lugar do parafuso com 6 números, como se gravava: a cena monta e os parafusos ganham o corpo padrão."""
    from estructo.aplicacoes import metalica_cena as mc
    from estructo.aplicacoes import metalica_plantas as mp
    e = copy.deepcopy(lido[0] if isinstance(lido, tuple) else lido)
    d = e.detalhamentos_metalicos[0]
    for b in d.parafusos:
        b.faces, b.lugares = [], [x[:6] for x in b.lugares]
    for p in d.pecas:
        for x in p.partes:
            x.vazios, x.furos = [], [f[:7] for f in x.furos]
    cena = mc.montar(e)
    assert cena.parafusos and all(len(mc.corpos_do_parafuso(b, 20.0)) == 3 for b in cena.parafusos)
    assert mp.dos_furos(cena.pecas) and all(p.forma is not None for p in cena.pecas)
