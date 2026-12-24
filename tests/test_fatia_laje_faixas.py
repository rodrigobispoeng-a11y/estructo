"""Fatia 4 de lajes (22/11/2026, escolha do Eng. Rodrigo: «faixas como o TQS»): faixas da grelha, agrupamento dos
positivos por %M1/%M2 e memória passo a passo.

Oráculos (sem o código do Estructo):

1. Agrupamento, exemplo numérico do TQS (docs.tqs.com.br id 3598, leitura da D-444): faixas de 0,50 m com
   m = 1,80; 2,50; 3,20; 3,10; 2,95 (na ordem da coordenada).
   Mmáx = 3,20; média = (1,80 + 2,50 + 3,20 + 3,10 + 2,95)/5 = 13,55/5 = 2,71;
   M̄ = máx(0,90 × 3,20; 2,71) = 2,88; Mlim = 2,88 × 1,05 = 3,024.
   Acima de Mlim: 3,20 e 3,10 → zona do máximo = essas duas, Md = 3,20; demais 1,80; 2,50; 2,95 → Md = M̄ = 2,88
   (padrão, como o TQS) ou 2,95 com o critério «maior das demais».
2. Média governando: b = 1; 1; 1; 0,1 e m = 1; 1; 1; 0,5 → média = 3,05/3,1 = 0,98387 > 0,90;
   Mlim = 1,03306 > todas → zona = as três de m = 1, demais = a de 0,5.
4. Momento resistente de 1 m de laje (NBR 6118:2023 17.2.2, diagrama retangular, λ = 0,8, αc = 0,85):
   h = 10 cm, d = 7,7 cm, C30, CA-50, As = 1,56 cm²/m: fcd = 30/1,4 = 21,43 MPa, fyd = 500/1,15 = 434,8 MPa;
   As·fyd = 1,56e-4 × 434 783 = 67,83 kN; x = 67,83/(0,85 × 21 428,6 × 0,8 × 1,0) = 0,004655 m;
   MRd = 67,83 × (0,077 − 0,4 × 0,004655) = 5,097 kN·m/m.
3. Pico de uma faixa: refeito no teste pela superposição da biblioteca de combinações (`esforcos_combinados`, que
   combina caso a caso, outro caminho), m = −My/b, máximo entre as estações das barras do alinhamento e as ELU.
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx
from estructo.lajes import memoria as me
from estructo.lajes import processamento as lp

from test_fatia_laje_continuidade import caso_duas

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo", "faixas_d444")



def _f(coord, m, b=0.5):
    return fx.Faixa("x", coord, b, m)


def test_agrupamento_exemplo_tqs():
    g = fx.agrupar([_f(0, 1.80), _f(1, 2.50), _f(2, 3.20), _f(3, 3.10), _f(4, 2.95)], 0.90, 0.05)
    assert g.m_max == pytest.approx(3.20)
    assert g.media == pytest.approx(2.71)
    assert g.m_barra_media == pytest.approx(2.88)
    assert g.m_lim == pytest.approx(3.024)
    assert [f.m for f in g.zona_max] == [3.20, 3.10] and g.md_zona_max == pytest.approx(3.20)
    assert sorted(f.m for f in g.demais) == [1.80, 2.50, 2.95] and g.md_demais == pytest.approx(2.88)
    g2 = fx.agrupar(g.faixas, 0.90, 0.05, fx.DEMAIS_MAIOR)
    assert g2.md_demais == pytest.approx(2.95)
    assert g.faixa_zona() == pytest.approx((1.75, 3.25))


def test_agrupamento_zona_continua_e_media_governando():
    g = fx.agrupar([_f(0, 3.2), _f(1, 2.0), _f(2, 3.1)])
    assert len(g.zona_max) == 3 and not g.demais          # a do meio entra na zona
    g = fx.agrupar([_f(0, 1, 1), _f(1, 1, 1), _f(2, 1, 1), _f(3, 0.5, 0.1)])
    assert g.m_barra_media == pytest.approx(3.05 / 3.1)
    assert g.m_lim == pytest.approx(3.05 / 3.1 * 1.05)
    assert [f.m for f in g.zona_max] == [1, 1, 1] and [f.m for f in g.demais] == [0.5]


@pytest.fixture(scope="module")
def duas(padroes_antes_da_d2240_modulo):
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    return proj, ed, ter, lp.processar_pavimento(proj, ed, ter.id)


def test_pico_das_faixas_contra_superposicao(duas):
    _proj, _ed, ter, res = duas
    l1 = res.lajes[ter.lajes[0].id]
    snap, elu = res.grelha.snapshot, [c for c in res.grelha.combinacoes if c.finalidade == "ELU"]
    for d in ("x", "y"):
        g = l1.momentos.agrupamentos[d]
        assert g.m_max == pytest.approx(l1.momentos.positivo[d])          # o pico das faixas é o da laje
        pico = g.pico
        b = next(x for x in snap.barras if x.id == pico.barra_id)
        oraculo = max(-cm.esforcos_combinados(snap, res.grelha.resultados, c, e)[4] / b.largura_tributaria
                      for c in elu for e in cm.estacoes(snap, b.id))
        assert pico.m == pytest.approx(oraculo, rel=1e-9)
        assert pico.m_barra == pytest.approx(pico.m * pico.largura)
    # alinhamentos sem repetição e em ordem
    cs = [f.coord for f in l1.momentos.faixas["x"]]
    assert cs == sorted(set(cs))


def test_memoria_mostra_o_caminho_ate_a_armadura(duas):
    _proj, _ed, ter, res = duas
    l1 = res.lajes[ter.lajes[0].id]
    itens = me.memoria_laje(l1, res.lajes)
    assert itens[0].titulo == "L1: dados"
    p = next(i for i in itens if i.papel == dm.PRINCIPAL)
    cam = l1.dimensionamento.camada(dm.PRINCIPAL)
    txt = "\n".join(p.linhas)
    assert "D-444" in txt and l1.momentos.agrupamentos[cam.direcao].pico.barra_id in txt
    assert f"As,ef = {cam.as_efetiva:.2f}".replace(".", ",") in txt and "OK" in txt
    cont = next(i for i in itens if i.papel == dm.NEGATIVA_CONTINUIDADE)
    assert "L2" in cont.titulo and "D-443" in "\n".join(cont.linhas)
    assert len([i for i in itens if i.papel]) == len(l1.dimensionamento.camadas)


def test_desenho_das_faixas(duas):
    _proj, _ed, ter, res = duas
    l1 = res.lajes[ter.lajes[0].id]
    cam = l1.dimensionamento.camada(dm.PRINCIPAL)
    g = l1.momentos.agrupamentos[cam.direcao]
    # padrão (Eng. Rodrigo, 22/11: homogeneizar sempre que possível): as demais faixas da L1 dão ø6.3 c/15 contra
    # ø6.3 c/14 do máximo; economia = largura das demais × (As,ef máx − As,ef demais) / (largura total × As,ef máx)
    hom = fx.homogeneizar(g, cam, l1.painel, l1.dimensionamento.parametros)
    larg = sum(f.largura for f in g.demais)
    total = sum(f.largura for f in g.faixas)
    as_z, as_d = cam.as_efetiva, dm.area_barra(hom.bitola) / hom.espacamento
    assert hom.economia == pytest.approx(larg * (as_z - as_d) / (total * as_z), rel=1e-9) or not hom.separar
    assert hom.economia < 0.10 and hom.separar == ()
    regs = fx.desenho_da_laje(l1, 0.25)
    pos = [r for r in regs if r.chave == cam.direcao and not r.negativo]
    assert len(pos) == 1 and pos[0].zona == "máximo" and len(pos[0].alinhamentos) == len(g.faixas)
    assert pos[0].md == pytest.approx(g.m_max) and pos[0].as_ == pytest.approx(cam.as_necessaria)
    # sem as exigências de economia e largura, as demais faixas se separam, cobrindo tudo sem sobrepor
    import dataclasses
    solto = dataclasses.replace(l1.dimensionamento.parametros, faixas_economia_minima=0.0, faixas_largura_minima=0.0)
    l1.dimensionamento.parametros, guardado = solto, l1.dimensionamento.parametros
    try:
        regs2 = fx.desenho_da_laje(l1, 0.25)
    finally:
        l1.dimensionamento.parametros = guardado
    demais = [r for r in regs2 if r.chave == cam.direcao and r.zona == "demais"]
    assert demais and all(r.md == pytest.approx(g.md_demais) and r.as_ <= cam.as_necessaria + 1e-9 for r in demais)
    assert sum(len(r.alinhamentos) for r in regs2 if r.chave == cam.direcao and not r.negativo) == len(g.faixas)
    assert {r.chave for r in regs if r.zona == "negativo"} == {c.lado for c in l1.dimensionamento.camadas
                                                                if c.face == dm.SUPERIOR}


def test_faixas_separadas_nao_deixam_vao_sem_barra():
    """Faces em 0,10 e 5,90; a zona do máximo de 2,00 a 3,00 e as outras de 0,50 a 1,60 e de 3,00 a 5,20: as linhas que faltam não têm tração
    embaixo. As das pontas vão até as faces e o vão de 1,60 a 2,00 se divide no meio, 1,80."""
    assert fx._sem_vao([(2.0, 3.0), (0.5, 1.6), (3.0, 5.2)], (0.10, 5.90)) == [
        pytest.approx((1.8, 3.0)), pytest.approx((0.10, 1.8)), pytest.approx((3.0, 5.90))]
    assert fx._sem_vao([(0.5, 5.2)], (0.10, 5.90)) == [(0.5, 5.2)]


def test_esforco_resistente_contra_calculo_manual():
    linhas = fx.esforcos_resistentes(0.10, 0.077, 30.0, 500.0, (6.3,), espacamentos=(0.20,))
    (b, s, a, mrd), = linhas
    assert a == pytest.approx(1.5586, abs=1e-3)
    fyd, fcd = 500 / 1.15 * 1e3, 30 / 1.4 * 1e3
    x = a * 1e-4 * fyd / (0.85 * fcd * 0.8)
    assert mrd == pytest.approx(a * 1e-4 * fyd * (0.077 - 0.4 * x), rel=1e-3)
    assert mrd == pytest.approx(5.097, abs=0.01)


def test_rotulo_como_o_tqs(duas):
    _proj, _ed, ter, res = duas
    l1 = res.lajes[ter.lajes[0].id]
    regs = fx.desenho_da_laje(l1, 0.25, res.lajes)
    neg = next(r for r in regs if r.negativo)
    t = fx.rotulo(neg)
    assert t.startswith("-") and "B100" in t and f"ø{neg.bitola:g}c/" in t and "cm²/m" in t
    cont = next(r for r in regs if r.negativo and len(r.lajes) == 2)
    (a1, _c1), (a2, _c2) = cont.cotas
    assert a1[1] == pytest.approx(3.0) and a2[0] == pytest.approx(3.0)    # as duas cotas partem do eixo da V4
    # na L2 aparece a mesma faixa de continuidade (feita pela L1)
    l2 = res.lajes[ter.lajes[1].id]
    assert any(r.negativo and r.lajes == ("L1", "L2") for r in fx.desenho_da_laje(l2, 0.25, res.lajes))


def test_edicao_das_faixas_explodir_juntar_cortar_esticar():
    """Pedido de 22/11: explodir, juntar, cortar e grips, pelo comando de domínio (com desfazer). Oráculos:
    explodir dá uma faixa por alinhamento, cobrindo a largura original sem sobrepor; juntar devolve a largura toda e
    o Md = o maior pico entre os alinhamentos de dentro; cortar em t divide a largura em [t0, t] e [t, t1]; o grip
    a1 muda só o comprimento, e o Md não muda (os alinhamentos de dentro são os mesmos)."""
    from estructo.lajes import edicao_faixas as ef
    from estructo.lajes import planta_faixas as pf
    from estructo.modelo.comandos import Historico
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    res = lp.processar_pavimento(proj, ed, ter.id)
    hist = Historico(proj)
    laje = ter.lajes[0]

    def regs():
        return pf.cena(ed, ter, res, pf.POSITIVOS, "x", 0.25).faixas

    r = next(x for x in regs() if x.laje_id == laje.id)
    (a0, a1), (t0, t1) = r.intervalos
    hist.executar(ef.comando(ed, laje, r.chave, ef.explodir(regs(), r), "explodir"))
    partes = sorted((x for x in regs() if x.laje_id == laje.id), key=lambda x: x.intervalos[1][0])
    assert len(partes) == len(r.alinhamentos) and all(x.editada for x in partes)
    assert partes[0].intervalos[1][0] == pytest.approx(t0) and partes[-1].intervalos[1][1] == pytest.approx(t1)
    for p, q in zip(partes, partes[1:]):
        assert p.intervalos[1][1] == pytest.approx(q.intervalos[1][0])
    g = res.lajes[laje.id].momentos.agrupamentos["x"]
    pk = max(partes, key=lambda x: x.md)
    assert pk.md == pytest.approx(g.m_max)
    hist.executar(ef.comando(ed, laje, r.chave, ef.juntar(regs(), partes), "juntar"))
    (j,) = [x for x in regs() if x.laje_id == laje.id]
    assert j.intervalos[1] == pytest.approx((t0, t1)) and j.md == pytest.approx(g.m_max)
    tc = round((t0 + t1) / 2, 2)
    hist.executar(ef.comando(ed, laje, r.chave, ef.cortar(regs(), j, tc), "cortar"))
    dois = sorted((x for x in regs() if x.laje_id == laje.id), key=lambda x: x.intervalos[1][0])
    assert [x.intervalos[1] for x in dois] == [pytest.approx((t0, tc)), pytest.approx((tc, t1))]
    md_antes = dois[0].md
    hist.executar(ef.comando(ed, laje, r.chave, ef.esticar(regs(), dois[0], "a1", a1 - 0.50), "grip"))
    e = next(x for x in regs() if x.laje_id == laje.id and x.intervalos[1][0] == pytest.approx(t0))
    assert e.intervalos[0] == pytest.approx((a0, a1 - 0.50)) and e.md == pytest.approx(md_antes)
    with pytest.raises(ef.EdicaoRecusada):
        ef.cortar(regs(), e, t0 + 0.01)
    # desfazer tudo volta às automáticas; o modelo guarda as edições (arquivo) e restaurar as apaga
    for _ in range(4):
        hist.desfazer()
    assert laje.faixas_editadas == [] and not any(x.editada for x in regs())
    hist.refazer()
    assert laje.faixas_editadas and all(f["chave"] == "x" for f in laje.faixas_editadas)
    hist.executar(ef.comando(ed, laje, "x", None, "restaurar"))
    assert laje.faixas_editadas == []


def test_detalhe_segue_as_faixas_editadas():
    """O detalhe arma pelas faixas editadas. Oráculos: negativo de continuidade esticado 40 cm pelo grip → reta =
    comprimento da faixa em cm; positivo cortado ao meio → duas posições (ou uma marca com duas faixas), cada uma com
    n = quantidade(largura − s, s) barras na sua metade (regra da faixa, D-141)."""
    import math
    from estructo.desenho import distribuicao as ds
    from estructo.lajes import armacao as am
    from estructo.lajes import edicao_faixas as ef
    from estructo.lajes import planta_faixas as pf
    from estructo.modelo.comandos import Historico
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    res = lp.processar_pavimento(proj, ed, ter.id)
    hist = Historico(proj)
    laje = ter.lajes[0]
    neg = next(r for r in pf.cena(ed, ter, res, pf.NEGATIVOS, "x", 0.25).faixas if len(r.lajes) == 2)
    (n0, n1), _t = neg.intervalos
    hist.executar(ef.comando(ed, laje, neg.chave, ef.esticar([neg], neg, "a1", n1 + 0.40), "grip"))
    pos = next(r for r in pf.cena(ed, ter, res, pf.POSITIVOS, "x", 0.25).faixas if r.laje_id == laje.id)
    (_a0, _a1), (t0, t1) = pos.intervalos
    tc = round((t0 + t1) / 2, 2)
    hist.executar(ef.comando(ed, laje, "x", ef.cortar([pos], pos, tc), "cortar"))
    res2 = lp.processar_pavimento(proj, ed, ter.id, proc=res.grelha)
    l1 = res2.lajes[laje.id]
    cont = [p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE]
    assert len(cont) == 1 and cont[0].trechos[1] == math.ceil(round((n1 + 0.40 - n0) * 100, 6) - 1e-6)
    faixas_x = [f for p in l1.armacao.posicoes if p.face == dm.INFERIOR for f in p.faixas if f.chave == "x"]
    assert len(faixas_x) == 2
    s = next(p.espacamento for p in l1.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x")
    f0, f1 = l1.painel.faces("y")
    esperado = sorted(ds.quantidade(max(min(b, f1) - max(a, f0) - s, 0.0), s) for a, b in ((t0, tc), (tc, t1)))
    assert sorted(f.quantidade for f in faixas_x) == esperado


def test_usar_armadura_da_tabela_de_esforcos_resistentes():
    """Botão «Usar» das propriedades (como no TQS): a faixa passa a ter a bitola e o espaçamento escolhidos, o Md
    continua o da grelha, o detalhe e a memória seguem a escolha. Oráculos (cálculo manual): ø8 c/10 → As,ef =
    π·0,8²/4 / 0,10 = 5,03 cm²/m; recusa s acima do s máximo da camada, As abaixo da necessária e ø > h/8."""
    import math
    from estructo.lajes import edicao_faixas as ef
    from estructo.lajes import memoria as mem
    from estructo.lajes import planta_faixas as pf
    from estructo.modelo.comandos import Historico
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    res = lp.processar_pavimento(proj, ed, ter.id)
    hist = Historico(proj)
    laje = ter.lajes[0]

    def regs():
        return pf.cena(ed, ter, res, pf.POSITIVOS, "x", 0.25).faixas

    r = next(x for x in regs() if x.laje_id == laje.id)
    with pytest.raises(ef.EdicaoRecusada):
        ef.usar(regs(), r, 8.0, r.s_max + 0.05)
    with pytest.raises(ef.EdicaoRecusada):
        ef.usar(regs(), r, 5.0, (math.pi * 0.5 ** 2 / 4) / (r.as_ * 0.9))   # As,ef 10 % abaixo da necessária
    with pytest.raises(ef.EdicaoRecusada):
        ef.usar(regs(), r, r.h * 1000 / 8 + 2.0, 0.10)
    hist.executar(ef.comando(ed, laje, r.chave, ef.usar(regs(), r, 8.0, 0.10), "usar"))
    u = next(x for x in regs() if x.laje_id == laje.id)
    assert u.armadura_fixa and u.bitola == 8.0 and u.espacamento == pytest.approx(0.10)
    assert u.as_efetiva == pytest.approx(math.pi * 0.8 ** 2 / 4 / 0.10, rel=1e-3)
    assert u.md == pytest.approx(r.md) and u.retangulo == pytest.approx(r.retangulo)
    assert laje.faixas_editadas[0]["bitola"] == 8.0 and laje.faixas_editadas[0]["s"] == pytest.approx(0.10)
    # o grip mantém a armadura escolhida
    (a0, a1), _t = u.intervalos
    hist.executar(ef.comando(ed, laje, r.chave, ef.esticar(regs(), u, "a1", a1 - 0.30), "grip"))
    g = next(x for x in regs() if x.laje_id == laje.id)
    assert g.armadura_fixa and g.bitola == 8.0
    res2 = lp.processar_pavimento(proj, ed, ter.id, proc=res.grelha)
    l1 = res2.lajes[laje.id]
    px = [p for p in l1.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x"]
    assert px and all(p.bitola == 8.0 and p.espacamento == pytest.approx(0.10) for p in px)
    txt = mem.texto(mem.memoria_laje(l1, res2.lajes))
    assert "faixas editadas na planta (1)" in txt and "ø8 c/10,0 (escolhida no «Usar»)" in txt
