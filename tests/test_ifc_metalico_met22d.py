"""MET.22d: a estrutura metálica do IFC de fabricação no modelo, com as peças exatas. O arquivo é sintético (`ifc_metalico_sintetico`) e os
oráculos são contas de mão com as medidas dele."""
from __future__ import annotations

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
    import copy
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
    import copy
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
    assert j.registro.implementado("bim.edificio_do_ifc")
    assert edificio_do_ifc.importar(j) and edificio_do_ifc.importar(j)
    novos = j.projeto.edificios[n:]
    assert [e.nome for e in novos] == ["portico", "portico 2"]
    assert len(novos[0].pilares) == 2 and novos[0].detalhamentos_metalicos
    ruim = caminho.with_name("vazio.ifc")
    ruim.write_text("nada", encoding="utf-8")
    monkeypatch.setattr(edificio_do_ifc, "escolher_arquivo", lambda _j: str(ruim))
    assert not edificio_do_ifc.importar(j) and len(j.projeto.edificios) == n + 2
