"""P.12e1c2 (24/12/2026, D-2833): o consolo dimensionado com a reação da viga e desenhado no processamento global.

Oráculos à mão. Viga de um vão L com carga w e momentos M0 e M1 nas pontas: V0 = wL/2 + (M1 − M0)/L; articulada, wL/2. No pórtico da
PRE.5b, a viga 20 × 60 pesa 3 kN/m; no vão de 8 m entre eixos, a reação de cálculo é 1,4 · 3 · 4 = 16,8 kN.
"""
import pytest

from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import impossivel_dimensionar as imp
from estructo.concreto import consolo as cc
from estructo.vigas.diagramas import Apoio, Curva, DiagramasViga, Grandeza
from tests.test_apoio_viga_pre5b import com_consolos


def diagramas(m0: float, m1: float, w=10.0, vao=8.0, tipo="ELU"):
    xs = [vao * k / 80 for k in range(81)]
    v0 = w * vao / 2 + (m1 - m0) / vao
    v = [v0 - w * x for x in xs]
    m = [m0 + v0 * x - w * x * x / 2 for x in xs]
    g = {"V": Grandeza("V"), "M": Grandeza("M")}
    g["V"].curvas.append(Curva("C1", tipo, tuple(xs), tuple(v)))
    g["M"].curvas.append(Curva("C1", tipo, tuple(xs), tuple(m)))
    apoios = [Apoio("P1", "PILAR", -0.2, 0.2), Apoio("P2", "PILAR", vao - 0.2, vao + 0.2)]
    return DiagramasViga("v", "V1", vao, 0.2, 0.6, apoios, [("C1", tipo)], g)


@pytest.mark.parametrize("m0,m1,esq,dir_", (
    (0.0, 0.0, 40.0, 40.0),             # articulada: wL/2 = 40 dos dois lados
    (-80.0, 0.0, 50.0, 40.0),           # engaste à esquerda: 40 + 80/8 = 50; à direita o diagrama dá 30, e vale a articulada
    (0.0, -80.0, 40.0, 50.0)))
def test_reacao_e_a_maior_entre_o_diagrama_e_a_articulada(m0, m1, esq, dir_):
    d = diagramas(m0, m1)
    assert cm.reacao_da_peca(d, d.apoios[0], "depois") == pytest.approx(esq, abs=0.01)
    assert cm.reacao_da_peca(d, d.apoios[1], "antes") == pytest.approx(dir_, abs=0.01)


def test_so_as_combinacoes_do_elu():
    d = diagramas(0.0, 0.0, tipo="ELS-RARA")
    assert cm.reacao_da_peca(d, d.apoios[0], "depois") == 0.0


def test_consolo_com_a_reacao_da_viga():
    p, e, _v = com_consolos()
    a, b = cm.calcular(p, e, {})
    assert (a.vigas, b.vigas) == (("V1",), ("V1",)) and not (a.aviso or a.motivo or b.aviso or b.motivo)
    assert a.reacao == pytest.approx(16.8, rel=0.01) and b.reacao == pytest.approx(16.8, rel=0.01)
    d = a.dados
    # pilar de 40; carga a (2 + 40)/2 = 21 cm da face; Vd = γn · 16,8
    assert (d.pilar, d.a, d.b, d.h, d.gama_n) == (0.40, 0.21, 0.40, 0.40, 1.2)
    assert a.resultado.vd == pytest.approx(1.2 * 16.8, rel=0.01) and a.resultado.hd == pytest.approx(0.165 * 1.2 * 16.8, rel=0.01)


def test_carga_maior_pede_a_armadura_da_calculadora(monkeypatch):
    """Reação de 280 kN de cálculo: Fk = 200 kN, a mesma resposta da calculadora com os mesmos dados."""
    monkeypatch.setattr(cm, "reacao_da_peca", lambda *_: 280.0)
    p, e, _v = com_consolos()
    a, _b = cm.calcular(p, e, {})
    direto = cc.calcular(cc.DadosConsolo("C1", 0.4, 0.4, 0.2, 0.2, 0.21, 0.4, a.dados.cobrimento, a.dados.fck, fg=200.0, fq=0.0, hq=0.0,
                                         almofada=None))
    assert a.resultado.descricao == direto.descricao and a.resultado.as_tir == pytest.approx(direto.as_tir)
    assert a.resultado.as_tir > a.resultado.as_min


def test_desenho_igual_sai_uma_vez_e_o_global_o_pede():
    from estructo import execucao_global as eg
    p, e, _v = com_consolos()
    docs, avisos = dt.gerar(p, e, ("consolos",))
    doc, = docs
    assert (doc.nome, doc.multiplicador, doc.tipo, doc.pasta) == ("C1=C2", 2, "armadura_consolo", "pre_moldados") and not avisos
    assert doc.pavimento_id == e.pavimentos[1].id
    from estructo.aplicacoes import consolo_desenho as cd
    r = cm.calcular(p, e, {})[0].resultado
    totais = [str(2 * i.n * i.comprimento) for i in cd.itens(r)]           # a tabela soma os dois consolos
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "C1=C2 (x2)" in textos and set(totais) <= set(textos)
    assert "consolos" in eg.tipos_a_detalhar(("vigas",))


def test_consolo_que_nao_atende_sai_com_a_tarja(monkeypatch):
    monkeypatch.setattr(cm, "reacao_da_peca", lambda *_: 5000.0)
    p, e, _v = com_consolos()
    docs, avisos = dt.gerar(p, e, ("consolos",))
    assert len(docs) == 1 and imp.eh_impossivel(docs[0]) and docs[0].tipo == "armadura_consolo"
    assert len(avisos) == 2 and all("impossível dimensionar" in a for a in avisos)


def test_consolo_sem_viga_e_consolo_na_viga_ficam_com_aviso():
    p, e, v = com_consolos()
    e.pavimentos[1].consolos[0].direcao += 1.5707963267948966
    e.pavimentos[1].consolos[1].hospedeiro_id = v.id
    docs, avisos = dt.gerar(p, e, ("consolos",))
    assert not docs and len(avisos) == 2 and all("nenhuma viga" in a for a in avisos)


def test_edificio_sem_consolo_nao_calcula_nada(monkeypatch):
    from tests.test_apoio_viga_pre5a import vao
    from estructo.aplicacoes import vigas_do_modelo as vm
    monkeypatch.setattr(vm, "_dimensionadas", lambda *_a, **_k: pytest.fail("não devia processar"))
    p, e, _v = vao()
    assert dt.gerar(p, e, ("consolos",)) == ([], [])


def test_detalhar_troca_o_desenho_e_vai_para_a_folha_de_pre_moldados():
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.comandos import Historico
    p, e, _v = com_consolos()
    h = Historico(p)
    h.executar(dt.detalhar(p, e, ("consolos",)).diferenca)
    assert [d.nome for d in e.documentos] == ["C1=C2"]
    assert dt.detalhar(p, e, ("consolos",)).iguais == ["C1=C2"]
    r = gf.gerar(e, (gf.PRE_MOLDADOS,), None, p.criterios_pranchas)
    assert len(r.novas) == 1 and not r.nao_couberam
