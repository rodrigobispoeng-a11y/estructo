"""T.5N2d: vigas importadas do TQS com as marcas, as posições e os aços do desenho do TQS (Guilherme-Anna, 02-TERREO).

Oráculo: a tabela de ferros que o próprio TQS emitiu para as vigas do Guilherme-Anna (`*_TB.LST`, prancha 017 a 020),
com as contas à mão abaixo; os campos do DWG nos arquivos sintéticos são os lidos nos desenhos reais (inventário
docs/inventario/TQS-DWG-FERROS.md, só leitura, nada do TQS no repositório):

- V204 N9 grampo 2x1 ø8 no fim da viga: sinal −1 em 0x178, reto 75,5 e dobra 14 → C = 2·⌈75,5⌉ + 14 = 166 (tabela: 166);
  V202 N8 (sinal +1, 75 e 25) → C = 175 (tabela: 175);
- V202 N4 U ø12,5 reto 9, dobras 43 e 43 e −15 em 0xB4 → C = 9 + 43 + 43 + 15 = 110 (tabela: 110; sem a 2ª dobra, 95);
- V212 N3 estribo ø5 de 45/30, 1 em 0x11C, cobrimento 2 do desenho: dois estribos por posição (4 ramos): 8 + 20
  posições → 56 peças (tabela: 56); externas 45 − 4 = 41 e 30 − 4 = 26; cada estribo dos 4 ramos (D-406)
  ⌈(41 − 0,5)·2/3 + 0,5⌉ = ⌈27,5⌉ = 28 de largura; ponta 135° de ø5 = 6,25 cm (9.4.6.1);
  C = ⌈2·(28 + 26) + 2·6,25⌉ = ⌈120,5⌉ = 121 (tabela: 121);
- V204 N10 ø5 «60B» e N11 ø6,3 «50A», V207 N2 barra ø5 «60B»: cada posição com o aço da tabela (o «60B» do TQS é o 60A
  do Estructo, D-791); um aço só por viga derrubava o Detalhar («ø 6,3 não é bitola nominal do 60A»);
- V207 N3: faixa desenhada da direita para a esquerda (129,9 → 29,9 c/28) → ⌈100/28⌉ = 4 (tabela: 4);
- suspensão: a viga que recebe outra não ganha estribos nem renumera as posições do TQS (V204: o U N6 ø12,5 virava N8);
- D-1013: a viga do TQS que o Estructo não dimensiona (torção das vigas de 12 cm) sai com a armadura do TQS e aviso.
"""
from __future__ import annotations

import struct
from dataclasses import replace

import pytest
from test_fatia_viga_grelha import caso
from test_tqs_armadura_vigas import DADOS, _f
from test_tqs_dwg_ferros import _dwg, _ferro

from estructo.aplicacoes import detalhar as dtl
from estructo.tqs import editor as ed
from estructo.tqs.dwg_ferros import ler_dwg_tqs
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import processamento as pr


def _com(bloco: bytes, **campos) -> bytes:
    b = bytearray(bloco)
    for desl, (fmt, valor) in campos.items():
        struct.pack_into(fmt, b, int(desl, 16), valor)
    return bytes(b)


# ------------------------------------------------------------------------------------------------- leitura do DWG
def test_grampo_do_fim_da_viga_com_sinal_menos_um():
    f = _com(_ferro(9, 3, 1, 2, 8.0, grampo=(75.5, 14.0), linhas=((1007.1, 660.0),)), **{"0x178": ("<i", -1)})
    (n9,) = ler_dwg_tqs(_dwg([f])).ferros
    assert (n9.grampo_reto, n9.grampo_dobra, n9.grampo_sentido) == (75.5, 14.0, -1)
    inicio = _ferro(8, 3, 1, 3, 8.0, grampo=(75.0, 25.0))
    (n8,) = ler_dwg_tqs(_dwg([inicio])).ferros
    assert n8.grampo_sentido == 1
    sem = _com(inicio, **{"0x178": ("<i", 0)})
    (n0,) = ler_dwg_tqs(_dwg([sem])).ferros
    assert (n0.grampo_reto, n0.grampo_sentido) == (None, 0)


def test_estribo_de_quatro_ramos_e_segunda_dobra():
    est = _com(_ferro(3, 2, 8, 1, 5.0, secao=(45.0, 30.0), faixas=((0.0, 115.0, 500.0, 15.0),)),
               **{"0x11C": ("<i", 1)})
    (n3,) = ler_dwg_tqs(_dwg([est])).ferros
    assert n3.estribo_ramos == 4
    (n3b,) = ler_dwg_tqs(_dwg([_ferro(3, 2, 8, 1, 5.0, secao=(19.0, 45.0))])).ferros
    assert n3b.estribo_ramos == 2
    u = _com(_ferro(4, 0, 2, 1, 12.5, reto=9.0, dobras=(43.0, 43.0)), **{"0xB4": ("<d", -15.0)})
    (n4,) = ler_dwg_tqs(_dwg([u])).ferros
    assert n4.ponta_fim == -15.0 and n4.ponta_inicio == 0.0
    assert n4.comprimento_total == pytest.approx(110.0)        # tabela do TQS: V202 N4 C=110


# ------------------------------------------------------------------------------------------------- armação importada
def _processado(ferros, tabela=None):
    proj, edf, ter, v = caso(q=20.0)
    v.armadura_tqs = {**DADOS, "ferros": ferros, **({"tabela": tabela} if tabela else {})}
    vp = pr.processar_pavimento(proj, edf, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    return proj, edf, vp


FERROS_V204 = [
    _f(1, "reto", 2, 10.0, reto=514.0, dobra_ini=15.0, dobra_fim=15.0, x=-7.0),
    _f(2, "reto", 2, 5.0, reto=119.0, dobra_fim=10.0, x=8.0),                                   # V207 N2 ø5 CA-60
    _f(3, "reto", 2, 12.5, reto=9.0, dobra_ini=43.0, dobra_fim=43.0, ponta_fim=-15.0, x=480.0),  # V202 N4
    _f(4, "grampo", 1, 8.0, mult=2, grampo_reto=75.5, grampo_dobra=14.0, grampo_sentido=-1, x=507.0),   # V204 N9
    _f(5, "estribo", 10, 5.0, b=20.0, h=50.0, faixas=[[10.0, 160.0, 15.0]]),                      # V204 N10
    _f(6, "estribo", 25, 6.3, b=20.0, h=50.0, faixas=[[160.0, 410.0, 10.0]]),                     # V204 N11
    _f(7, "estribo", 4, 5.0, b=20.0, h=50.0, faixas=[[490.0, 390.0, 28.0]]),                      # V207 N3 invertida
]
TABELA_V204 = [["50A", 1, 10.0, 2, 544, 1088], ["60B", 2, 5.0, 2, 129, 258], ["50A", 3, 12.5, 2, 110, 220],
               ["50A", 4, 8.0, 2, 166, 332], ["60B", 5, 5.0, 10, 0, 0], ["50A", 6, 6.3, 25, 0, 0],
               ["60B", 7, 5.0, 4, 0, 0]]


def test_acos_por_posicao_grampo_do_fim_segunda_dobra_e_faixa_invertida():
    _p, _e, vp = _processado(FERROS_V204, TABELA_V204)
    arm = vp.armacao
    assert arm.origem == "TQS"
    pos = {p.marca: p for p in arm.posicoes()}
    assert sorted(pos) == [1, 2, 3, 4, 5, 6, 7]                    # os números do TQS, nenhum faltando
    assert {n: p.aco for n, p in pos.items()} == {1: "50A", 2: "60A", 3: "50A", 4: "50A", 5: "60A", 6: "50A",
                                                  7: "60A"}
    assert pos[3].comprimento_cm == 110                             # 9 + 43 + 43 + 15
    (g,) = arm.grampos_ancoragem
    assert (g.sentido, g.perna, g.largura, g.comprimento, g.qtd) == (-1, 76, 14, 166, 2)
    assert g.s1 < g.s0                                              # pernas entrando no vão, à esquerda
    assert pos[7].quantidade == 4


def test_detalhe_sai_com_o_aco_de_cada_posicao_e_tudo_vai_ao_editor():
    proj, edf, _vp = _processado(FERROS_V204, None)
    v = edf.pavimentos[1].vigas[0]
    # C dos estribos pelo Estructo (D-524), aceito com ressalva (D-1010): a tabela leva o C do próprio detalhe
    tabela = [list(t) for t in TABELA_V204]
    docs, _av = dtl.gerar(proj, edf, ("vigas",), None, None, None, {}, {})
    (doc,) = docs
    ferros = {o.ferro.marca: o.ferro for o in doc.objetos if o.ferro is not None}
    assert {n: f.aco for n, f in ferros.items()} == {1: "50A", 2: "60A", 3: "50A", 4: "50A", 5: "60A", 6: "50A",
                                                     7: "60A"}
    c = {p["marca"]: p["comprimento_cm"] for p in doc.aplicacao["posicoes"]}
    for linha in tabela:
        if not linha[4]:
            linha[4] = linha[5] = c[linha[1]]
    v.armadura_tqs["tabela"] = tabela
    edf.documentos = docs
    res = ed.levar_ao_editor(edf)
    assert (res.detalhes, res.posicoes, res.travadas) == (1, 7, 0)


def test_estribo_de_quatro_ramos_como_a_v212():
    est = _f(3, "estribo", 28, 5.0, b=45.0, h=30.0, cobrimento=2.0, ramos=4,
             faixas=[[10.0, 130.0, 15.0], [130.0, 430.0, 15.0]])
    _p, _e, vp = _processado([est])
    arm = vp.armacao
    assert {(e.ramos, e.b, e.h) for e in arm.estribos} == {(4, 28.0, 26.0)}
    (p,) = arm.posicoes()
    assert (p.quantidade, p.comprimento_cm) == (2 * (8 + 20), 121)       # tabela do TQS: 56 ø5 C=121


def test_suspensao_nao_renumera_a_viga_do_tqs(monkeypatch):
    proj, edf, ter, v = caso(q=20.0)
    v.armadura_tqs = {**DADOS, "ferros": FERROS_V204}
    proc = pr.processar_pavimento(proj, edf, ter.id, servico=False)
    vp = proc.vigas[v.id]
    antes = dict(vp.armacao.marcas)
    pecas = len(vp.armacao.estribos)
    carga = am.CargaIndireta("V9", 2.5, 80.0, 0.14, 0.40)
    monkeypatch.setattr(pr, "cargas_indiretas", lambda _proc: {v.id: [carga]})
    pr._suspensoes(proc)
    assert vp.armacao.marcas == antes and len(vp.armacao.estribos) == pecas
    assert any("suspensão: a do desenho do TQS" in a and "V9" in a for a in vp.avisos)
    # a mesma armação sem a origem do TQS ganha as peças da suspensão (grampos, D-405) e é renumerada (o que trocava
    # as marcas)
    vp.armacao = replace(vp.armacao, origem="", marcas=dict(antes))
    pr._suspensoes(proc)
    assert len(vp.armacao.estribos) + len(vp.armacao.grampos) > pecas
    assert vp.armacao.marcas != antes


def test_viga_do_tqs_que_o_estructo_nao_dimensiona_sai_com_aviso(monkeypatch):
    original = dm.dimensionar_viga
    chamadas = []

    def falha_com_torcao(entrada, esforco, par):
        chamadas.append(all(not d.t for d in esforco.diagramas))
        if len(chamadas) == 1:
            raise dm.ErroDimensionamento("A/u maior que bw − 2·c1 (17.5.1.4.1)")
        return original(entrada, esforco, par)

    monkeypatch.setattr(dm, "dimensionar_viga", falha_com_torcao)
    monkeypatch.setattr(pr, "_tem_torcao", lambda _esf: True)
    _p, _e, vp = _processado(FERROS_V204)
    assert chamadas[1] is True                                     # 2ª vez sem a torção, só para o desenho
    assert any("não dimensionada pelo Estructo" in a and "D-1013" in a for a in vp.avisos)
    # o erro continua no resultado (Central) e o desenho não leva exigência do cálculo sem a torção
    central = vp.resultado_central("p")
    assert central.dimensionamento is None and "17.5.1.4.1" in central.erro
    assert vp.ok and not vp.calculada                              # desenha, mas não conta como dimensionada
    from types import SimpleNamespace as ns
    linhas = pr.linhas_resultados(ns(vigas={vp.viga_id: vp}))
    assert linhas[0][-1].startswith("Não dimensionada") and "17.5.1.4.1" in linhas[0][-1]
    from estructo.aplicacoes import viga_desenho as vd
    doc = vd.documento(vp.dimensionamento, vp.armacao, "V1", sem_calculo=True)
    assert {o.ferro.marca for o in doc.objetos if o.ferro is not None} == set(range(1, 8))
    assert all("por_ramo" not in f for f in doc.aplicacao[vd.ESTRIBOS_DA_APLICACAO])
    assert doc.aplicacao[vd.SECOES_DA_APLICACAO] == []
    chamadas.clear()
    proj, edf, ter, v = caso(q=20.0)                               # sem a armadura do TQS, o erro continua
    vp2 = pr.processar_pavimento(proj, edf, ter.id, servico=False).vigas[v.id]
    assert not vp2.ok and "17.5.1.4.1" in vp2.erro


def test_projeto_gravado_antes_continua_abrindo():
    """Armação gravada antes do T.5N2d (sem `origem` e `acos`): os padrões valem."""
    _p, _e, vp = _processado(FERROS_V204, TABELA_V204)
    estado = vp.armacao.__getstate__()
    estado.pop("origem")
    estado.pop("acos")
    velha = am.ArmacaoViga.__new__(am.ArmacaoViga)
    velha.__setstate__(estado)
    assert velha.origem == "" and velha.aco_de(velha.barras[0]) == "50A"


def test_origem_do_desenho_na_ponta_do_balanco():
    """D-1014: x = 0 no eixo do primeiro apoio (V204: N1 a −12,5 fica a 2,5 da face do P4 de 30 com eixo em 0,055) ou
    na ponta livre da viga que começa em balanço (V202: balanço até a face do P2 em 1,511; a N2 reto 917 em x = 160
    termina a 10,77 m, junto da ponta de 10,73, e não 1,6 m além dela)."""
    from types import SimpleNamespace as ns

    from estructo.tqs.armadura_vigas import origem_do_desenho
    v204 = ns(s_inicio=-0.095, apoios=[ns(s0=-0.095, centro=0.055), ns(s0=1.655, centro=1.75)])
    assert origem_do_desenho(v204) == pytest.approx(0.055)
    assert origem_do_desenho(v204) - 0.125 == pytest.approx(-0.07)
    v202 = ns(s_inicio=0.0, apoios=[ns(s0=1.511, centro=1.606), ns(s0=3.261, centro=3.356)])
    assert origem_do_desenho(v202) == 0.0
    assert origem_do_desenho(v202) + (160.2 + 917.0) / 100 == pytest.approx(10.772)
