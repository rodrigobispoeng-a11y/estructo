"""Fatia de blocos (21/11/2026): bloco sobre 2 estacas sob o pilar, do pórtico ao detalhe e à emissão.

Caso: o da fatia 2 de pilares (`test_fatia_pilar_2.caso`): P1 e P2 50 × 20, dois lances de 3,00 m, V1 no Térreo e na
Cobertura com 30 kN/m permanentes, sem peso próprio. As sapatas saem e cada pilar ganha um bloco de 2 estacas ø40 em
linha (arranjo «2 em linha», espaçamento 3·D = 1,20 m, folga de borda 0,15 m: 1,90 × 0,70), h = 0,60 m (fixa),
embutimento 0,05 m, carga admissível 400 kN por estaca. C30, CA-50, CAA II (cobrimento 3 cm).

Oráculos à mão (sem o código):
- carga característica no pé do pilar (CAR1 = G): 165 kN (o mesmo da fatia de sapatas: qL/2 por nível, duas vigas e o
  peso próprio dos lances);
- peso próprio do bloco (NBR 6120:2019, tabela 1, 25 kN/m³): 25·1,90·0,70·0,60 = 19,95 kN;
- reações do bloco rígido sobre estacas verticais (D-211; estática do corpo rígido): o momento no plano das cabeças é
  My + Vx·(h − embutimento) (a força horizontal sobe do topo do bloco às cabeças) e
  R = (N + PP)/2 ± M/e, e = 1,20 m; a estaca do lado comprimido pelo momento leva o sinal +;
- carga admissível (NBR 6122:2022): R,k máx / 400;
- tirante inferior: As,ef da faixa sobre as estacas (4 ø10 = 3,14 cm²) ≥ T/fyd do tirante da treliça;
- ancoragem do tirante na estaca (NBR 6118:2023, 9.4.2.4 e 9.4.2.5), ø10, boa aderência, α = 1:
  fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa; fbd = 2,25·1,448 = 3,258 MPa; ℓb = (10/4)·(434,8/3,258) = 333,6 mm;
  ℓb,nec = ℓb·As,calc/As,ef; disponível = raio da estaca (0,20) + distância do eixo à face (0,35) − c (0,03) = 0,52 m.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from test_fatia_pilar_2 import caso

# D-2238: oráculos com a carga da viga inteira no trecho deformável (padrão anterior)
pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430", "fundacoes_materiais_classe_antes_d2430", "carga_viga_no_rigido_antes_d2238")

H_BLOCO, D_EST, EMB, ADM = 0.60, 0.40, 0.05, 400.0
LX, LY = 1.90, 0.70
E = 3 * D_EST                                               # 1,20 m entre eixos
NK = 2 * 30.0 * 5.0 / 2 + 25.0 * 0.50 * 0.20 * 3.0 * 2      # 165 kN
PP_BLOCO = 25.0 * LX * LY * H_BLOCO                         # 19,95 kN
FYD = 500 / 1.15 / 10                                       # kN/cm²
FCTD = 0.7 * 0.3 * 30.0 ** (2 / 3) / 1.4
LB_10 = 10.0 / 4 * (500 / 1.15) / (2.25 * FCTD) / 1000      # m
A_10 = math.pi * 1.0 ** 2 / 4


def _caso():
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo import blocos as mb
    # oráculos à mão sem o γn da D-704 e com o tirante da treliça (D-2365: o MBT do TQS é o padrão)
    proj, ed = caso((("blocos_gama_n", 1.0), ("blocos_tirante_principal", "treliça do Estructo")))
    fund = ed.pavimentos[0]
    fund.sapatas.clear()
    for i, p in enumerate(ed.pilares, start=1):
        b = mb.bloco_sob_pilares(ed, fund.id, [p.id], ar.CATALOGO[2][0], D_EST, nome=f"B{i}", altura=H_BLOCO,
                                 embutimento=EMB)
        b.estacas = [replace(e, adm_compressao=ADM) for e in b.estacas]
        fund.blocos.append(b)
    return proj, ed


@pytest.fixture(scope="module")
def processado():
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed = _caso()
    return proj, ed, pb.processar(proj, ed)


def test_geometria_do_lancamento():
    _proj, ed = _caso()
    b = ed.pavimentos[0].blocos[0]
    xs = [x for x, _ in b.contorno]
    ys = [y for _, y in b.contorno]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((LX, LY))
    assert sorted(e.x for e in b.estacas) == pytest.approx([-E / 2, E / 2])


def test_cargas_do_portico_no_bloco(processado):
    _proj, _ed, proc = processado
    assert [b.nome for b in proc.ordenados()] == ["B1", "B2"]
    b1 = proc.ordenados()[0]
    car = next(c for c in b1.combinacoes if c.nome == "CAR1")
    elu = next(c for c in b1.combinacoes if c.nome == "ELU1")
    (e,) = car.carregamento.esforcos.values()
    assert list(car.carregamento.esforcos) == ["P1"]          # o pilar pelo nome, como na planta
    assert e.N == pytest.approx(NK, abs=1e-6)
    assert next(iter(elu.carregamento.esforcos.values())).N == pytest.approx(1.4 * NK, abs=1e-6)
    assert elu.carregamento.fator_peso_proprio == pytest.approx(1.4)
    assert car.carregamento.fator_peso_proprio == pytest.approx(1.0)


def test_reacoes_e_carga_admissivel_contra_a_conta_a_mao(processado):
    from estructo.fundacoes.blocos import processamento as pb
    _proj, _ed, proc = processado
    for b in proc.ordenados():
        car = next(c for c in b.combinacoes if c.nome == "CAR1")
        (e,) = car.carregamento.esforcos.values()
        m = e.My + e.Vx * (H_BLOCO - EMB)
        reac = b.resultado.envoltoria.por_combinacao["CAR1"]
        r1, r2 = (reac.reacao(i).normal for i in ("E1", "E2"))
        x1 = next(s.x for s in b.resultado.bloco.estacas if s.id == "E1")
        sinal = 1.0 if x1 > 0 else -1.0                       # My > 0 comprime o lado +x
        assert r1 == pytest.approx((NK + PP_BLOCO) / 2 + sinal * m / E, rel=1e-6)
        assert r2 == pytest.approx((NK + PP_BLOCO) / 2 - sinal * m / E, rel=1e-6)
        rk, adm = pb.reacao_caracteristica_maxima(b)
        assert rk == pytest.approx(max(r1, r2), rel=1e-9) and adm == ADM
        assert b.estacas_atendem is True


def test_tirante_e_ancoragem_contra_a_conta_a_mao(processado):
    _proj, _ed, proc = processado
    for b in proc.ordenados():
        assert b.ok, b.erro
        faixa = next(p for p in b.armacao.pecas if p.familia == "faixa x")
        as_ef = faixa.quantidade * A_10
        assert faixa.bitola == 10.0
        tracoes = [r.forca for c in b.resultado.combinacoes for r in c.trelica.barras
                   if r.barra.tipo == "tirante" and r.forca > 0]
        t_max = max(tracoes)
        assert as_ef >= t_max / FYD
        razao = (t_max / FYD) / as_ef
        ancs = [a for c in b.resultado.combinacoes for a in c.nos.ancoragens]
        pior = max(ancs, key=lambda a: a.lb_nec)
        assert pior.phi_mm == 10.0
        assert pior.lb_nec == pytest.approx(LB_10 * razao, rel=1e-3)
        assert pior.lb_disp == pytest.approx(D_EST / 2 + LY / 2 - 0.03, abs=1e-9)
        assert b.nos_atendem is True


def test_tabela_de_resultados(processado):
    from estructo.fundacoes.blocos import processamento as pb
    _proj, ed, proc = processado
    (l1, l2) = pb.linhas(ed, proc)
    assert l1[:4] == ("B1", "P1", "2 ø40", "190 × 70 × 60")
    assert l1[4] == pytest.approx(NK, abs=1e-6)
    assert l1[5].endswith("/ 400")
    assert "ø10" in l1[6] and l1[-1] == "OK"


def test_janela_de_resultados(processado, qtbot):
    from estructo_ui.janelas.resultados_blocos import JanelaResultadosBlocos
    _proj, ed, proc = processado
    j = JanelaResultadosBlocos(proc, ed)
    qtbot.addWidget(j)
    assert j.tabela.rowCount() == 2
    assert j.lista.count() > 0


def test_fluxo_detalhar_verificar_emitir(processado, tmp_path):
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, proc = processado
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("blocos",), blocos=proc)
    assert not [a for a in res.avisos if "partida" in a], res.avisos
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_fundacao" and "B" in d.nome]
    assert docs, [d.nome for d in ed.documentos]
    for d in docs:
        hist.executar(vf.verificar(ed, d.id))
    folha = em.Folha("Det. arm. blocos", "Armação de blocos", "A1", "")
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "21/11/2026")
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    textos = [e.dxf.text for b in ezdxf.readfile(dxf).blocks for e in b.query("TEXT")]
    assert any("B1" in t for t in textos)


def test_sem_processamento_sai_a_armacao_de_partida():
    from estructo.aplicacoes import detalhar as dt
    proj, ed = _caso()
    docs, avisos = dt.gerar(proj, ed, ("blocos",))
    assert any(d.nome.startswith("B1") for d in docs) and not avisos


def _caso_altura_automatica():
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo import blocos as mb
    proj, ed = caso((("blocos_braco_bielas", "β·d"),))   # oráculo com β·d (D-202), D-706
    fund = ed.pavimentos[0]
    fund.sapatas.clear()
    for i, p in enumerate(ed.pilares, start=1):
        b = mb.bloco_sob_pilares(ed, fund.id, [p.id], ar.CATALOGO[2][0], D_EST, nome=f"B{i}", embutimento=EMB)
        b.estacas = [replace(e, adm_compressao=ADM) for e in b.estacas]
        fund.blocos.append(b)
    return proj, ed


def test_altura_automatica_sobe_5_cm_ate_a_trelica_fechar():
    """D-428 (aprovada pelo Eng. Rodrigo, 21/11/2026): a altura automática do lançamento (D-247, carga centrada) dá
    0,55 m; com o momento do pórtico a biela até a estaca do lado tracionado fica com tg θ = 0,566 < 0,57 (conta da
    D-428) e a treliça não fecha; com a altura automática ligada o Dimensionar sobe 5 cm (0,60 m, que fecha: o caso
    dos testes acima) e leva a altura ao modelo pelo comando de domínio, com desfazer."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.modelo import comandos as cmd
    proj, ed = _caso_altura_automatica()
    fund = ed.pavimentos[0]
    assert [b.altura for b in fund.blocos] == pytest.approx([0.55, 0.55])
    assert all(b.altura_automatica for b in fund.blocos)
    # com a altura fixa de 0,55 a treliça não fecha (recusa da D-247)
    for b in fund.blocos:
        b.altura_automatica = False
    fixa = pb.processar(proj, ed)
    assert all("BLO-04" in b._codigos("erro") and not b.ok for b in fixa.ordenados())
    for b in fund.blocos:
        b.altura_automatica = True
    proc = pb.processar(proj, ed)
    for item in proc.ordenados():
        assert item.altura_ajustada == pytest.approx(0.60)
        assert item.ok, item.erro
        assert any("55 para 60 cm" in a for a in item.avisos)
    assert pb.linhas(ed, proc)[0][3] == "190 × 70 × 60"
    # o detalhe com o modelo ainda em 0,55 não usa a armação de 0,60
    _docs, avisos = dt.gerar(proj, ed, ("blocos",), blocos=proc)
    assert any("dimensionado com h = 60 cm" in a for a in avisos)
    hist = cmd.Historico(proj)
    difs = pb.diferencas_das_alturas(ed, proc)
    assert len(difs) == 2
    for d in difs:
        hist.executar(d)
    assert [b.altura for b in fund.blocos] == pytest.approx([0.60, 0.60])
    _docs, avisos = dt.gerar(proj, ed, ("blocos",), blocos=proc)
    assert not [a for a in avisos if "partida" in a or "dimensionado com" in a], avisos
    assert pb.diferencas_das_alturas(ed, proc) == []
    hist.desfazer()
    assert sorted(b.altura for b in fund.blocos) == pytest.approx([0.55, 0.60])


def test_fissuracao_com_a_armacao_adotada(processado):
    """Q.6e na Central: as combinações frequentes da análise chegam ao bloco (sem entrar na envoltória) e a abertura
    de fissuras da faixa adotada (4 ø10) sai pela 17.3.3.2 com a tração da treliça de serviço. Oráculo à mão da
    tensão: σs = T/(4·0,785) e wk2 = φ/(12,5·2,25)·σs/Es·3σs/fctm, C30 (fctm = 0,3·30^(2/3) = 2,8965 MPa); limite
    0,3 mm da CAA II."""
    from estructo.fundacoes.blocos import fissuracao as fs
    _proj, _ed, proc = processado
    for b in proc.ordenados():
        assert b.frequentes and all(c.finalidade == "frequente" for c in b.frequentes)
        assert all(c.nome not in b.resultado.envoltoria.por_combinacao for c in b.frequentes)
        conf = b.fissuracao
        assert conf is not None and len(conf.tirantes) == 1, conf
        t = conf.tirantes[0]
        t_freq = fs.tracoes_frequentes(b.resultado.bloco, b.frequentes)
        assert t.t == pytest.approx(max(v for v, _c in t_freq.values()), rel=1e-9)
        assert (t.n, t.phi, t.wk_lim) == (4, 10.0, 0.3)
        sigma = t.t / (4 * A_10)
        assert t.sigma_s == pytest.approx(sigma, rel=1e-9)
        assert t.wk2 == pytest.approx(10 / (12.5 * 2.25) * sigma / 21000 * 3 * sigma / 0.28965, rel=1e-4)
        assert t.ok and "BLO-21" not in {a.codigo for a in b.avisos_central()}
