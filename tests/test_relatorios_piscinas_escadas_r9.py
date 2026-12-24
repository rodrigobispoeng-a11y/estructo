"""R.9 (23/12/2026): relatórios de piscinas e de escadas na janela única de Relatórios.

As páginas só LEEM o que o detalhamento calculou. Oráculos à mão:
- escada E1 do edifício-modelo com h = 12 cm (conta de `test_escada_dimensionamento_p12c`): principal As,nec = 10,465 com
  ø12,5 c/10 = 12,272 cm²/m → 0,8528; distribuição 0,2·12,272 = 2,4544 com ø6,3 c/12,5 = 2,4938 → 0,9842; negativo do pé
  1,206 com ø6,3 c/20 = 1,5586 → 0,7738;
- viga do balanço, conta de `test_escada_viga_d575` com o estribo ø8 do detalhe: c1 = 2,5 + 0,8 + 0,4 = 3,7; Ae = 12,6·32,6 =
  410,76 cm²; TRd2 = 0,45·1,7857·410,76·6,667 = 2200,5 kN·cm; VRd2 = 0,243·1,7857·20·36,3 = 315,0 kN; interação 29,641/315,0
  + 1498,1/2200,5 = 0,0941 + 0,6808 = 0,7749; A90/s = 1498,1/(2·410,76·43,478) = 0,041942 → ΔAsl = 0,5285 cm²; As da flexão
  ≈ 3405,1/(34,69·43,478) = 2,258; soma 2,786 com 4 ø10 = 3,1416 → 0,887;
- piscina elevada (conta de `test_piscina_elevada`): cheia = 246,8 kN = 25,17 tf na soma das vigas;
- piscina de `test_piscina_ps3_modelo` (C30, fundo h = 25 cm no exemplo): As,retração 6,00 cm²/m com ø16 c/17,5 =
  2,0106/0,175 = 11,489 → 0,5222; σadm reduzida a 5 kPa (a média só da água já é 9,09) reprova;
- unidades: 9,80665 kN = 1 tf.
"""
from __future__ import annotations

import math

import pytest

from estructo import execucao_global as eg
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo import resumos_piscinas_escadas as rpe
from estructo.aplicacoes import detalhar as dt


def _resultado(projeto, ed, tipo):
    piscinas, escadas = {}, {}
    docs, avisos = dt.gerar(projeto, ed, (tipo,), piscinas=piscinas, escadas=escadas)
    r = eg.ResultadoGlobal((eg.DETALHAR,))
    r.piscinas, r.escadas, r.tipos_detalhados, r.detalhes, r.avisos_detalhes = piscinas, escadas, (tipo,), docs, avisos
    return r


@pytest.fixture()
def escada():
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    ed = projeto.edificios[0]
    pav = next(p for p in ed.pavimentos if p.escadas)
    pav.escadas[0].espessura = 0.12
    return projeto, ed, pav, pav.escadas[0]


def test_escada_lisa_a_mao_e_paginas(escada):
    projeto, ed, _pav, e = escada
    r = _resultado(projeto, ed, "escadas")
    x = r.escadas[e.id]
    assert x.vao == pytest.approx(4.50) and x.tipo == "Lisa" and not x.viga
    assert x.armadura("Principal").texto == "ø12,5 c/10"
    assert x.armadura("Principal").razao == pytest.approx(0.8528, abs=5e-4)
    assert x.armadura("Distribuição").razao == pytest.approx(0.9842, abs=5e-4)
    assert x.armadura("Negativo do pé").razao == pytest.approx(0.7738, abs=5e-4)
    (g,) = [g for g in rgp.grupos(ed, r) if g.chave == rgp.ESCADAS]
    assert g.elementos[0].nome == e.nome
    ctx = rr.Contexto(ed, r)
    pagina = rr.pagina("grupo/escadas", ctx)
    assert f"estructo:escada/{e.id}" in pagina and "ø12,5 c/10" in pagina
    assert rr.endereco_do_elemento(ctx, e.id) == f"escada/{e.id}"
    assert [t for t, _a in rr.trilha(f"escada/{e.id}", ctx)] == ["Relatórios", "Escadas", f"Escada {e.nome}"]
    detalhe = rr.pagina(f"escada/{e.id}", ctx)
    assert "Armaduras do detalhe" in detalhe and "tf·m/m" in detalhe and "≤?" not in detalhe and "kN" not in detalhe


def test_escada_que_nao_cabe_reprova(escada):
    projeto, ed, pav, e = escada
    e.espessura = 0.07
    r = _resultado(projeto, ed, "escadas")
    x = r.escadas[e.id]
    assert x.erro is None and not x.ok
    (g,) = rgp.grupos(ed, r)
    assert g.elementos[0].situacao == rgp.NAO_ATENDE
    assert "Não atende" in rr.pagina(f"escada/{e.id}", rr.Contexto(ed, r))


def test_escada_de_tipo_sem_calculo_nao_sai_como_atendida(escada):
    projeto, ed, pav, e = escada
    e.tipo = "Plissada"
    x = rpe.resumo_da_escada(ed, pav, e)
    assert x.erro == rpe.SEM_CALCULO and not x.ok
    r = eg.ResultadoGlobal((eg.DETALHAR,))
    r.escadas = {e.id: x}
    (g,) = rgp.grupos(ed, r)
    assert g.elementos[0].situacao == rgp.SEM_DIMENSIONAMENTO
    assert "Sem cálculo" in rr.pagina(f"escada/{e.id}", rr.Contexto(ed, r))


def test_viga_do_balanco_a_mao():
    from test_escada_viga_d575 import _caso
    esc, apoios, par, c = _caso("Balanço")
    x = rpe._da_viga(esc, apoios, c, 25.0, {"escada_id": "e", "nome": "E", "tipo": "Balanço"}, par)
    inf = x.armadura("Inferior")
    assert inf.texto == "4 ø10" and inf.as_ef == pytest.approx(4 * math.pi / 4, rel=1e-9)
    assert inf.razao == pytest.approx(0.887, abs=2e-3)
    assert x.vao == pytest.approx(4.595) and x.md == pytest.approx(34.051, abs=1e-3)
    assert x.verificacao("Cortante").nome == "Cortante com torção"          # a de maior η
    assert x.verificacao("Cortante").eta == pytest.approx(0.7749, abs=1e-3) and x.ok


def test_piscina_no_solo_a_mao_e_paginas():
    from test_piscina_ps3_modelo import _edificio
    ed, pav, pis = _edificio()
    r = _resultado(None, ed, "piscinas")
    x = r.piscinas[pis.id]
    fundo = next(a for a in x.armaduras if a.posicao.startswith("LF1 x, superior"))
    assert fundo.texto == "ø16 c/17,5" and fundo.razao == pytest.approx(0.5222, abs=5e-4)
    assert any("vertical" in a.posicao for a in x.armaduras) and x.ok
    (g,) = rgp.grupos(ed, r)
    assert (g.chave, g.elementos[0].situacao) == (rgp.PISCINAS, rgp.ATENDE)
    ctx = rr.Contexto(ed, r)
    assert f"estructo:piscina/{pis.id}" in rr.pagina("grupo/piscinas", ctx)
    detalhe = rr.pagina(f"piscina/{pis.id}", ctx)
    assert "Armaduras por face" in detalhe and "sem lençol" in detalhe and "kPa" not in detalhe
    # σadm de 5 kPa: reprova, e o aceite do engenheiro cai (a assinatura muda)
    pis.tensao_admissivel = 5.0
    r2 = _resultado(None, ed, "piscinas")
    (g2,) = rgp.grupos(ed, r2)
    assert g2.elementos[0].situacao == rgp.NAO_ATENDE and "tensão máxima no solo" in g2.elementos[0].motivos[0]
    assert g2.assinatura != g.assinatura


def test_piscina_elevada_mostra_as_reacoes():
    from test_piscina_elevada import _modelo_elevado
    ed, _pav, pis = _modelo_elevado()
    r = _resultado(None, ed, "piscinas")
    x = r.piscinas[pis.id]
    assert x.elevada and x.verificacao("Tensão máxima") is None and x.verificacao("Flutuação") is None
    assert sum(kn for comb, _a, kn in x.reacoes if comb == "Cheia") == pytest.approx(246.8, rel=1e-3)
    pagina = rr.pagina(f"piscina/{pis.id}", rr.Contexto(ed, r))
    assert "Reações nos apoios" in pagina and "Cheia (tf)" in pagina and "V4" in pagina


def test_resultado_antigo_sem_os_campos_nao_traz_os_grupos():
    from test_piscina_ps3_modelo import _edificio
    ed, _pav, _pis = _edificio()
    r = eg.ResultadoGlobal((eg.DETALHAR,))
    del r.__dict__["piscinas"], r.__dict__["escadas"]
    assert rgp.grupos(ed, r) == []


def test_memorial_dos_grupos_pelos_detalhes_gravados(escada):
    """«Memorial de cálculo do grupo»: a escada lisa calculada deixa de sair «NÃO VERIFICADA»; ajustada à mão para uma
    principal de ø8 c/20 (2,513 < 10,465 cm²/m), a memória reprova."""
    import dataclasses

    from estructo import memoria as me
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.aplicacoes import memorias as mm
    from test_piscina_ps3_modelo import _edificio
    _projeto, ed, pav, e = escada
    dados = ea.dados_da_escada(ed, pav, e)
    ed.documentos = [ea.novo(dados)]
    (m,) = mm.memorias_do_grupo(ed, {}, "escadas")
    v = {b.nome: b for b in m.secoes[0].blocos}
    assert v["Armadura principal"].razao == pytest.approx(0.8528, abs=5e-4) and m.situacao != me.NAO_VERIFICADO
    dados.parametros = dataclasses.replace(dados.parametros, bitola_principal=8.0, espacamento_principal=0.20,
                                           calculado=False)
    ed.documentos = [ea.novo(dados)]
    (m,) = mm.memorias_do_grupo(ed, {}, "escadas")
    assert m.situacao == me.NAO_ATENDE
    ed2, _pav, _pis = _edificio()
    ed2.documentos = _resultado(None, ed2, "piscinas").detalhes
    (mp,) = mm.memorias_do_grupo(ed2, {}, "piscinas")
    assert mp.elemento == "Piscina PIS1"


def _ajustada(ed, pav, e, **barras):
    """O detalhe da escada ajustado à mão (`calculado` falso), gravado no edifício."""
    import dataclasses

    from estructo.aplicacoes import escada_aplicacao as ea
    dados = ea.dados_da_escada(ed, pav, e)
    dados.parametros = dataclasses.replace(dados.parametros, calculado=False, **barras)
    ed.documentos = [ea.novo(dados)]
    ed.documentos[0].verificacao = "Editada"                  # só o editado ou verificado sobrevive ao global


def _memoria(ed, chave="escadas", nome=None):
    from estructo.aplicacoes import memorias as mm
    return next(m for m in mm.memorias_do_grupo(ed, {}, chave) if nome is None or m.elemento == nome)


def test_topo_engastado_sem_barra_reprova(escada):
    """A rotina não põe barra em cima no topo sem patamar superior: com a ponta engastada há momento e As,ef = 0."""
    from estructo import memoria as me
    projeto, ed, pav, e = escada
    e.espessura = 0.17
    next(a for a in e.apoios if a.extremo == "Fim").ligacao = "Engastada"
    r = _resultado(projeto, ed, "escadas")
    x = r.escadas[e.id]
    assert x.verificacao("Negativo do topo").estado == rpe.NAO_ATENDE and not x.armadura("Negativo do topo").ok
    assert rgp.grupos(ed, r)[0].elementos[0].situacao == rgp.NAO_ATENDE
    ed.documentos = r.detalhes
    assert _memoria(ed).situacao == me.NAO_ATENDE


def test_topo_apoiado_sem_barra_fica_nao_verificado_no_memorial(escada):
    from estructo import memoria as me
    projeto, ed, _pav, e = escada
    e.espessura = 0.17
    r = _resultado(projeto, ed, "escadas")
    assert r.escadas[e.id].ok and r.escadas[e.id].armadura("Negativo do topo").texto == rpe.SEM_BARRA
    ed.documentos = r.detalhes
    m = _memoria(ed)
    assert m.situacao == me.NAO_VERIFICADO and "sem barra em cima" in m.pendencias[0]


def test_recusado_nao_some_do_memorial(escada):
    """Duas escadas, a segunda com h = 7 cm (recusada): as duas no memorial. A piscina com σadm de 5 kPa também."""
    import copy

    from estructo import memoria as me
    from test_piscina_ps3_modelo import _edificio
    projeto, ed, pav, e = escada
    e.espessura = 0.17
    ruim = copy.deepcopy(e)
    ruim.id, ruim.nome, ruim.espessura = "e2", "E2", 0.07
    pav.escadas.append(ruim)
    ed.documentos = _resultado(projeto, ed, "escadas").detalhes
    m = _memoria(ed, nome="Escada E2")
    assert m.situacao == me.NAO_ATENDE and m.elemento_id == "e2" and "impossível dimensionar" in m.pendencias[0]
    assert _memoria(ed, nome=f"Escada {e.nome}").situacao != me.NAO_ATENDE
    ed2, _pav, pis = _edificio()
    pis.tensao_admissivel = 5.0
    ed2.documentos = _resultado(None, ed2, "piscinas").detalhes
    m = _memoria(ed2, "piscinas", "Piscina PIS1")
    assert m.situacao == me.NAO_ATENDE and m.elemento_id == pis.id


def test_barras_ajustadas_a_mao_sao_conferidas_com_o_d_delas(escada):
    """h = 12 cm, ø16 c/19: d = 12 − c − 0,8. Bloco retangular (NBR 6118:2023, 17.2.2): x = 1,25·d·(1 − √(1 − 2Md/(0,85·fcd·b·d²))),
    As = Md/(fyd·(d − 0,4x)), acima dos 2,0106/0,19 = 10,582 cm²/m; h/8 = 15 mm também recusa o ø16."""
    projeto, ed, pav, e = escada
    _ajustada(ed, pav, e, bitola_principal=16.0, espacamento_principal=0.19)
    x = _resultado(projeto, ed, "escadas").escadas[e.id]                     # a página lê o detalhe preservado
    from estructo.aplicacoes import escada_lisa as el
    c, fck = el.cobrimento_da_escada(ed), float(ed.fck_do_pavimento(pav))
    d = 0.12 - c - 0.008
    fcd, fyd = 0.85 * fck * 1000 / 1.4, 500e3 / 1.15
    xln = 1.25 * d * (1 - math.sqrt(1 - 2 * x.md / (fcd * d ** 2)))
    as_mao = x.md / (fyd * (d - 0.4 * xln)) * 1e4
    a = x.armadura("Principal")
    assert a.texto == "ø16 c/19" and a.as_ef == pytest.approx(10.582, abs=1e-3)
    assert a.as_nec == pytest.approx(as_mao, rel=2e-3) and as_mao > 10.582 and not a.ok
    assert x.verificacao("Armadura principal, bitola").estado == rpe.NAO_ATENDE


def test_espacamento_maximo_das_barras_ajustadas(escada):
    """NBR 6118:2023, 20.1: principal até mín(2h; 20 cm), distribuição até 33 cm, mesmo com área de sobra."""
    from estructo import memoria as me
    projeto, ed, pav, e = escada
    e.espessura = 0.17
    _ajustada(ed, pav, e, bitola_principal=20.0, espacamento_principal=0.40, bitola_distribuicao=12.5,
              espacamento_distribuicao=0.50)
    x = _resultado(projeto, ed, "escadas").escadas[e.id]
    assert x.verificacao("Armadura principal, espaçamento").eta == pytest.approx(2.0)
    assert x.verificacao("Armadura de distribuição, espaçamento").eta == pytest.approx(50 / 33)
    assert not x.ok and _memoria(ed).situacao == me.NAO_ATENDE


@pytest.mark.parametrize("tipo", ["Balanço", "Espinha de peixe"])
def test_escada_de_viga_fora_do_arranjo_fica_sem_dimensionamento(escada, tipo):
    from estructo import memoria as me
    projeto, ed, _pav, e = escada
    e.tipo, e.viga_desnivel_inicio, e.viga_desnivel_fim = tipo, 0.05, 0.05
    r = _resultado(projeto, ed, "escadas")
    assert r.detalhes == [] and "não tem arranjo" in r.escadas[e.id].erro
    assert rgp.grupos(ed, r)[0].elementos[0].situacao == rgp.SEM_DIMENSIONAMENTO
    assert _memoria(ed).situacao == me.NAO_VERIFICADO


def test_verificado_e_conferido_com_as_cargas_de_agora(escada):
    """h = 17 cm, detalhe verificado com ø10 c/10 = 7,854 cm²/m; depois permanente 1,5 e variável 4,0 kN/m² pedem mais do que
    isso: o global preserva o detalhe, e a página reprova as barras dele em vez de mostrar as do cálculo novo."""
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.modelo.elementos import CargaAplicada
    projeto, ed, pav, e = escada
    e.espessura = 0.17
    ed.documentos = [ea.novo(ea.dados_da_escada(ed, pav, e))]
    ed.documentos[0].verificacao = "Verificada"
    e.cargas = [CargaAplicada(natureza="Permanente", valor=1.5), CargaAplicada(natureza="Variável", valor=4.0)]
    a = _resultado(projeto, ed, "escadas").escadas[e.id].armadura("Principal")
    assert a.texto == "ø10 c/10" and a.as_ef == pytest.approx(7.854, abs=1e-3) and a.as_nec > 7.854 and not a.ok


def test_gerado_nao_prende_a_pagina_nas_barras_antigas(escada):
    """O detalhe «Gerada» é refeito pelo global, mesmo sem a marca de calculado (o padrão): vale o cálculo, ø12,5 c/10."""
    projeto, ed, pav, e = escada
    _ajustada(ed, pav, e, bitola_principal=8.0, espacamento_principal=0.15)
    ed.documentos[0].verificacao = "Gerada"
    x = _resultado(projeto, ed, "escadas").escadas[e.id]
    assert x.armadura("Principal").texto == "ø12,5 c/10"
