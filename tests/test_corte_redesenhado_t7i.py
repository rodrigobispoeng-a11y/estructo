"""T.7i (01/01/2027): o corte do pilar se redesenha com a quantidade de barras mudada na elevação.

Oráculos, todos à mão ou independentes do redesenho:
- o arranjo: seção 50 × 20 cm, 4 × 2 barras; 10 barras são 5 × 2 (2 · 5 + 2 · 2 − 4); os eixos das barras de canto ficam a
  2,5 cm do cobrimento + 0,63 do estribo + 0,625 de meia barra = 3,755 cm da face, e as de cima a 42,49 / 4 = 10,6225 cm;
- o grampo (NBR 6118, 18.2.4): o estribo ø6,3 protege até 20 · 0,63 = 12,6 cm do canto: a 2ª e a 4ª barras (10,6 cm) estão protegidas
  e só a do meio (21,2 cm) pede grampo;
- o desenho inteiro: o que o detalhe gera do zero para o pilar já com a quantidade nova.
"""
from __future__ import annotations

import copy
import math
import re

import pytest
from test_corte_acompanha_quantidade_t7g import _barra, _conferir, _doc

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.pecas_do_ferro import lances_das_pecas
from estructo.pilares import armacao as ar
from estructo.pilares import editor_secao as es
from estructo.pilares.redesenhar_corte import NaoRedesenha, arranjo_novo, por_que_nao
from estructo.pilares.verificar_secao import barras_do_desenho


def _editar(doc, ident, q):
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.editar_ferro(doc, ident, quantidade=q))
    return h


def _mapa(doc, lance):
    return {k: v for k, v in doc.aplicacao["barras_secao"].items() if v["lance"] == lance}


def _gerado(b, h, quantidades, arranjos, phi=12.5, estribo=5.0, modelo=pdt.MODELO_PRUMADA, altura=3.0, forma="retangular",
            embutimento=None, **armacao):
    aco = "CA-50" if estribo > 6 else "CA-60"
    lances = [ar.LanceArmacao(f"N{k + 1}", altura * k, altura * (k + 1), b, h, n, phi, estribo, 0.12, arranjo=a, forma=forma)
              for k, (n, a) in enumerate(zip(quantidades, arranjos))]
    arm = ar.armar_pilar(lances, fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, aco_estribo=aco, embutimento_arranque=embutimento,
                         estribos_fundacao=bool(embutimento), **armacao)
    return pdt.documentos("P1", lances, arm, nivel_base="FUND", cobrimento=0.025, aco_estribo=aco, embutimento_arranque=embutimento,
                          modelo=modelo)


# --- o arranjo ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("n, antes, larguras, lado, esperado", [
    (10, (4, 2), (0.4249, 0.1249), 0.20, (5, 2)),        # a face de 12,5 cm entre cantos continua só com eles
    (16, (6, 2), (0.4249, 0.1249), 0.20, (8, 2)),
    (16, (2, 6), (0.1249, 0.4249), 0.20, (2, 8)),
    (16, (4, 4), (0.325, 0.325), 0.40, (5, 5)),          # quadrada: os mesmos espaçamentos nas duas direções
    (8, (2, 2), (0.325, 0.325), 0.40, (3, 3)),
    (6, (2, 2), (0.325, 0.325), 0.40, (3, 2)),           # empate: a 1ª direção
    (4, (4, 4), (0.325, 0.325), 0.40, (2, 2)),
    (14, (4, 3), (0.525, 0.325), 0.40, (5, 4)),          # antes 17,5 / 16,25 = 1,08; 13,1 / 10,8 = 1,21 e 10,5 / 16,25 = 0,65
])
def test_arranjo_novo(n, antes, larguras, lado, esperado):
    assert arranjo_novo(n, antes, larguras, 12.5, lado) == esperado


def test_a_face_de_cantos_recebe_barras_quando_as_outras_enchem():
    """Passo mínimo do ø12,5: 2,28 + 1,25 = 3,53 cm. Em 42,49 cm cabem 12 espaços (3,54): 13 barras por face, 26 no total; com 28, a face
    de 12,49 cm passa a receber: 13 × 3."""
    assert arranjo_novo(26, (12, 2), (0.4249, 0.1249), 12.5, 0.20) == (13, 2)
    assert arranjo_novo(28, (12, 2), (0.4249, 0.1249), 12.5, 0.20)[1] > 2


@pytest.mark.parametrize("n, motivo", [(9, "ímpar"), (2, "4 barras"), (60, "não cabem")])
def test_o_que_nao_tem_arranjo(n, motivo):
    with pytest.raises(NaoRedesenha, match=motivo):
        arranjo_novo(n, (4, 2), (0.4249, 0.1249), 12.5, 0.20)


# --- o pilar importado ------------------------------------------------------------------------------------------------
def test_dez_barras_no_corte_e_um_grampo_no_meio():
    doc = _doc()
    antes_l2 = _mapa(doc, "L2")
    _editar(doc, _barra(doc, 1).id, 10)
    assert _conferir(doc) == []
    barras = sorted(barras_do_desenho(doc, "L1", pdt.N_BARRA_CORTE))
    xs = [-0.21245 + 0.106225 * k for k in range(5)]
    assert [(round(x, 6), round(y, 6), f) for x, y, f in barras] == [(round(x, 6), y, 12.5) for x in xs for y in (-0.06245, 0.06245)]
    assert {(v["nx"], v["ny"]) for v in _mapa(doc, "L1").values()} == {(5, 2)}
    assert _mapa(doc, "L2") == antes_l2
    (g,) = [o for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"]
    assert (g.ferro.marca, g.ferro.bitola, g.ferro.quantidade, g.ferro.grupos, g.ferro.faixa[3]) == (4, 6.3, 1, 1, 20)
    textos = [o.anotacao.texto for o in doc.objetos if o.conjunto == "N4" and o.anotacao is not None]
    assert sorted(textos) == sorted(["15", "20", "N4", "ø 6.3", "C/15", f"C={g.ferro.comprimento_cm}"])
    faixa = [o.anotacao.texto for o in doc.objetos if o.conjunto == "N2|N4"]
    assert sorted(faixa) == sorted(["N2", "N4", "20", "ø 6.3", "C/15"])
    assert pdt.sobreposicoes(doc) == [] and dd.validar(doc) == []


def test_o_grampo_sai_quando_as_barras_voltam_a_quatro():
    doc = _doc()
    n = len([o for o in doc.objetos if o.nivel == pdt.N_NA_SECAO])
    _editar(doc, _barra(doc, 1).id, 12)
    (g,) = [o for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"]
    assert g.ferro.quantidade == 2                       # 6 × 2, passo de 8,5 cm: 3ª e 4ª barras a 17 cm do canto
    assert {"2x20", "2XN4"} <= {o.anotacao.texto for o in doc.objetos if o.anotacao is not None}
    _editar(doc, _barra(doc, 1).id, 4)
    assert _conferir(doc) == [] and len(_mapa(doc, "L1")) == 4
    assert not [o for o in doc.objetos if "N4" in (o.conjunto or "") or (o.ferro is not None and o.ferro.marca == 4)]
    assert len([o for o in doc.objetos if o.nivel == pdt.N_NA_SECAO]) == n
    vivos = {o.id for o in doc.objetos}
    assert set(doc.aplicacao["objetos"]) == vivos and set(lances_das_pecas(doc)) <= vivos


def test_um_desfazer_so_volta_tudo():
    doc = _doc()
    antes = copy.deepcopy((doc.objetos, doc.aplicacao))
    h = _editar(doc, _barra(doc, 1).id, 10)
    depois = copy.deepcopy((doc.objetos, doc.aplicacao))
    assert depois != antes
    h.desfazer()
    assert (doc.objetos, doc.aplicacao) == antes
    h.refazer()
    assert (doc.objetos, doc.aplicacao) == depois


def test_quantidade_impar_deixa_o_corte_e_diz_o_motivo():
    doc = _doc()
    _editar(doc, _barra(doc, 1).id, 9)
    assert [x[1:] for x in _conferir(doc)] == [(9, 8)]
    assert "ímpar" in por_que_nao(doc, "L1") and por_que_nao(doc, "L2") == ""


def test_o_circulo_do_usuario_fica_e_conta():
    """8 barras mais 1 acrescentada à mão no corte; 11 na elevação: 10 do detalhe e a dele."""
    doc = _doc()
    ids = [o for o in doc.objetos if o.id in _mapa(doc, "L1")]
    (x0, y0), (x1, y1) = (ids[0].primitiva.pontos[0], ids[3].primitiva.pontos[0])
    dele = copy.deepcopy(ids[0])
    dele.id, dele.primitiva.pontos = "doUsuario", [((x0 + x1) / 2, (y0 + y1) / 2)]
    doc.objetos.append(dele)
    _editar(doc, _barra(doc, 1).id, 11)
    assert _conferir(doc) == [] and len(_mapa(doc, "L1")) == 10
    assert any(o.id == "doUsuario" for o in doc.objetos)


def test_as_marcas_e_os_simbolos_ficam_perto_de_onde_estavam():
    """12 barras de duas posições (8 que sobem e 4 que morrem, ●); mais 2 nas que morrem: 8 e 6, cada uma com os 9 traços do ●."""
    doc = _gerado(0.50, 0.20, [12, 8], [(6, 2), (4, 2)])[0]
    por_id = {o.id: o for o in doc.objetos}
    ids = {por_id[k].ferro.quantidade: k for k in doc.aplicacao["barras_do_corte"]["N1"]}
    _editar(doc, ids[4], 6)
    assert _conferir(doc) == []
    por_id = {o.id: o for o in doc.objetos}
    donos = [por_id[k].conjunto for k in _mapa(doc, "N1")]
    n_morre = f"N{por_id[ids[4]].ferro.marca}"
    assert sorted((donos.count(c) for c in set(donos))) == [6, 8] and donos.count(n_morre) == 6
    for k in _mapa(doc, "N1"):
        c = por_id[k].primitiva
        tracos = [o for o in doc.objetos if o.nivel == pdt.N_BARRA_CORTE and o.primitiva.tipo == "Linha"
                  and all(math.dist(p, c.pontos[0]) <= c.raio * 1.001 for p in o.primitiva.pontos)]
        assert len(tracos) == (9 if por_id[k].conjunto == n_morre else 0)


def test_as_duas_posicoes_uma_de_cada_vez():
    """8 → 9 deixa 13 (ímpar: o corte espera); 4 → 5 fecha 14 e o corte se redesenha com 9 e 5."""
    doc = _gerado(0.50, 0.20, [12, 8], [(6, 2), (4, 2)])[0]
    por_id = {o.id: o for o in doc.objetos}
    ids = {por_id[k].ferro.quantidade: k for k in doc.aplicacao["barras_do_corte"]["N1"]}
    _editar(doc, ids[8], 9)
    assert len(_conferir(doc)) == 1
    _editar(doc, ids[4], 5)
    por_id = {o.id: o for o in doc.objetos}
    donos = [por_id[k].conjunto for k in _mapa(doc, "N1")]
    assert _conferir(doc) == [] and sorted(donos.count(c) for c in set(donos)) == [5, 9]


# --- contra o detalhe gerado do zero ------------------------------------------------------------------------------------
def _retrato(doc, lance):
    """As peças do corte do lance, no referencial do centro da seção (m): (tipo, pontos)."""
    (ox, oy), _k = es.ajuste_da_secao(doc, lance)
    ids = [la["lance"] for la in doc.aplicacao["lances"]]
    pecas = lances_das_pecas(doc)
    saida = []
    for o in doc.objetos:
        if pecas and pecas.get(o.id) != ids.index(lance):
            continue
        rel = None if o.primitiva is None else [(x - ox, y - oy) for x, y in o.primitiva.pontos]
        if o.nivel == pdt.N_BARRA_CORTE and o.id in doc.aplicacao["barras_secao"]:
            v = doc.aplicacao["barras_secao"][o.id]
            saida.append((f"barra {v['i']} {v['j']} {v['nx']} {v['ny']} {v['phi']}", [*rel, (v["x"], v["y"]), (v["dx"], v["dy"])]))
        elif o.nivel == pdt.N_NA_SECAO:
            saida.append((f"na seção {o.primitiva.tipo}", rel))
        elif o.ferro is not None and o.ferro.uso == "estribo":
            f = o.ferro
            # a altura do croqui na seção e a faixa; a abscissa depende da largura da legenda
            saida.append((f"ferro {f.tipo} {f.quantidade} {f.grupos} {f.bitola} {f.aco} {f.comprimento_cm} {f.faixa[3]}",
                          [(0.0, y - oy) for _x, y in f.pontos] + [(0.0, y) for _x, y in f.faixa[:2]]))
        elif o.anotacao is not None and o.nivel == pdt.N_TEXTOS_ARMACAO:
            saida.append((f"texto {o.anotacao.texto}", [(0.0, o.anotacao.pontos[0][1] - oy)]))
        elif o.anotacao is not None and "|" in (o.conjunto or ""):
            saida.append((f"faixa {o.anotacao.texto}", [(0.0, o.anotacao.pontos[0][1])]))
    return saida


def _iguais(a, b, tol=2e-4):
    assert len(a) == len(b), (sorted({n for n, _p in a} ^ {n for n, _p in b}))
    livres = list(b)
    for nome, pontos in a:
        par = next((x for x in livres if x[0] == nome and len(x[1]) == len(pontos)
                    and all(math.dist(p, q) <= tol for p, q in zip(pontos, x[1]))), None)
        assert par is not None, (nome, pontos, [x for x in livres if x[0] == nome])
        livres.remove(par)


SECOES = [
    (0.50, 0.20, 8, (4, 2), 10, (5, 2), {}),
    (0.50, 0.20, 8, (4, 2), 12, (6, 2), {}),
    (0.20, 0.50, 8, (2, 4), 12, (2, 6), {}),                                        # em pé na planta, deitada no corte
    (1.20, 0.25, 16, (8, 2), 12, (6, 2), {"phi": 16.0, "estribo": 6.3}),
    (0.40, 0.40, 12, (4, 4), 16, (5, 5), {}),                                       # grampos nos dois sentidos, uma posição
    (0.40, 0.40, 4, (2, 2), 8, (3, 3), {}),
    (0.60, 0.40, 10, (4, 3), 14, (5, 4), {}),                                       # duas posições de grampo
    (0.60, 0.40, 14, (5, 4), 8, (3, 3), {}),
    (1.65, 0.19, 20, (10, 2), 24, (12, 2), {"estribo_parede": ar.ESTRIBO_PAREDE_ABERTO}),
    (0.50, 0.20, 8, (4, 2), 12, (6, 2), {"grampos": ar.GRAMPO_TODAS}),
    (0.50, 0.20, 8, (4, 2), 10, (5, 2), {"embutimento": 0.6}),
    (0.50, 0.20, 8, (4, 2), 12, (6, 2), {"altura": 1.0}),
    (0.50, 0.50, 8, (0, 0), 10, (0, 0), {"forma": "circular"}),
]


@pytest.mark.parametrize("b, h, n0, a0, n1, a1, kw", SECOES)
def test_igual_ao_detalhe_gerado_com_a_quantidade_nova(b, h, n0, a0, n1, a1, kw):
    (doc,) = _gerado(b, h, [n0], [a0], **kw)
    (certo,) = _gerado(b, h, [n1], [a1], **kw)
    _editar(doc, next(iter(doc.aplicacao["barras_do_corte"]["N1"])), n1)
    assert _conferir(doc) == []
    _iguais(_retrato(doc, "N1"), _retrato(certo, "N1"))
    assert pdt.sobreposicoes(doc) == pdt.sobreposicoes(certo) == []


@pytest.mark.parametrize("b, h, phi, n0, a0, n1, a1, por_camada", [
    # eixo da barra de canto a 2,5 + 0,8 + 0,8 = 4,1 cm da face (ø16) ou 4,3 (ø20); o estribo ø8 protege até 16 cm do canto, e no
    # máximo duas barras nesse trecho (18.2.4)
    (0.60, 0.40, 16.0, 12, (3, 5), 18, (4, 7), {35.0: 2, 55.0: 5}),     # em x, 51,8 / 3 = 17,3: as 2; em y, 31,8 / 6 = 5,3: 3 em 15,9
    (0.40, 0.40, 16.0, 4, (2, 2), 10, (4, 3), {}),                      # 31,8 / 3 = 10,6 e 31,8 / 2 = 15,9: todas protegidas
    (1.20, 0.25, 20.0, 14, (7, 2), 16, (8, 2), {20.0: 4}),              # 111,4 / 7 = 15,91: a 2ª e a 7ª protegidas, as 4 do meio não
])
def test_os_grampos_contam_pelos_eixos_reais(b, h, phi, n0, a0, n1, a1, por_camada):
    """O símbolo da barra no papel fica alguns milímetros fora do eixo dela; perto do limite de 20 vezes a bitola do estribo a conta
    pelo símbolo mudava o número de grampos na tabela de ferros."""
    (doc,) = _gerado(b, h, [n0], [a0], phi=phi, estribo=8.0)
    _editar(doc, next(iter(doc.aplicacao["barras_do_corte"]["N1"])), n1)
    v = next(iter(_mapa(doc, "N1").values()))
    assert (v["nx"], v["ny"]) == a1 and _conferir(doc) == []
    grampos = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"]
    (_ox, _oy), k = es.ajuste_da_secao(doc, "N1")
    medidas = {float(round(max(math.dist(p, q) for p, q in zip(f.pontos, f.pontos[1:])) / k * 100)): f.quantidade for f in grampos}
    assert medidas == por_camada
    assert {f.faixa[3] for f in grampos} <= {25}


@pytest.mark.parametrize("b, h, arranjo, altura", [(0.40, 0.40, (2, 2), 1.0), (0.30, 0.90, (3, 2), 0.8), (0.14, 0.40, (2, 2), 0.8)])
def test_lance_muito_baixo_nao_barra_a_edicao(b, h, arranjo, altura):
    """A seção é mais alta que o lance: o redesenho não pode impedir a mudança da quantidade."""
    n = 2 * sum(arranjo) - 4
    doc = _gerado(b, h, [n] * 2, [arranjo] * 2, altura=altura, estribo=6.3)[0]
    for lance in ("N1", "N2"):
        _editar(doc, next(iter(doc.aplicacao["barras_do_corte"][lance])), 10)
        assert por_que_nao(doc, lance) == ""
    assert _conferir(doc) == [] and dd.validar(doc) == []


def test_falha_no_redesenho_deixa_a_edicao_passar(monkeypatch):
    from estructo.pilares import redesenhar_corte as rc

    def quebra(*_a):
        raise ValueError("inesperado")
    monkeypatch.setattr(rc, "_grampos", quebra)
    doc = _doc()
    _editar(doc, _barra(doc, 1).id, 10)
    assert _barra(doc, 1).ferro.quantidade == 10 and len(_mapa(doc, "L1")) == 8
    assert por_que_nao(doc, "L1") != ""


@pytest.mark.parametrize("apagar", ["comando do Delete", "só o ferro"])
@pytest.mark.parametrize("n, vezes", [(10, 1), (4, 0)])
def test_grampo_apagado_a_mao_antes(apagar, n, vezes):
    doc = _doc()
    h = _editar(doc, _barra(doc, 1).id, 12)
    g = next(o.id for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo")
    h.executar((cd.apagar if apagar == "só o ferro" else cd.apagar_e_renumerar)(doc, [g]))
    _editar(doc, _barra(doc, 1).id, n)
    grampos = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"]
    assert [f.quantidade for f in grampos] == [1] * vezes
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "2XN4" not in textos and "2x20" not in textos
    assert textos.count("N4") == 2 * vezes                  # a chamada do croqui e a faixa
    riscos = [o for o in doc.objetos if o.nivel == pdt.N_NA_SECAO and "N2" not in cd.chaves_do_conjunto(o)]
    assert len(riscos) == 5 * vezes


def test_texto_da_faixa_mudado_de_lugar_acompanha():
    doc = _doc()
    _editar(doc, _barra(doc, 1).id, 12)
    o = next(o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "2XN4")
    for x in [x for x in doc.objetos if x.anotacao is not None and x.anotacao.texto in ("N2", "2XN4") and "|" in x.conjunto]:
        x.anotacao.pontos = [(x.anotacao.pontos[0][0] + 1.0, x.anotacao.pontos[0][1])]
    _editar(doc, _barra(doc, 1).id, 14)
    assert next(x for x in doc.objetos if x.id == o.id).anotacao.texto == "3XN4"


def test_barra_mudada_de_lugar_a_mao_fica():
    doc = _doc()
    o = next(o for o in doc.objetos if o.id in _mapa(doc, "L1"))
    o.primitiva.pontos = [(o.primitiva.pontos[0][0] + 0.03, o.primitiva.pontos[0][1])]
    _editar(doc, _barra(doc, 1).id, 10)
    assert len(_mapa(doc, "L1")) == 8 and "à mão" in por_que_nao(doc, "L1")


def test_a_bitola_menor_que_passa_a_caber_redesenha():
    """24 ø20 em duas faces de 50 cm não cabem (12 por face: 41,7 / 11 = 3,8 cm, menos que 2,28 + 2); ø10 cabem."""
    (doc,) = _gerado(0.50, 0.14, [8], [(4, 2)], phi=20.0)
    ident = next(iter(doc.aplicacao["barras_do_corte"]["N1"]))
    _editar(doc, ident, 24)
    assert len(_conferir(doc)) == 1 and "não cabem" in por_que_nao(doc, "N1")
    cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, ident, bitola=10.0))
    assert _conferir(doc) == [] and {v["phi"] for v in _mapa(doc, "N1").values()} == {10.0}


def _trocar(doc, lance, **campos):
    ident = next(iter(doc.aplicacao["barras_do_corte"][lance]))
    cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, ident, **campos))
    return next(o.ferro for o in doc.objetos if o.id == ident)


def _conjuntos(doc, lance):
    return {o.conjunto for o in doc.objetos if o.id in _mapa(doc, lance)}


@pytest.mark.parametrize("junto", [True, False])
def test_bitola_trocada_em_posicao_repetida(junto):
    """Três lances iguais: ao mudar a bitola do lance do meio o ferro ganha N nova, e as barras do corte também. 40 × 40 com ø20 e
    estribo ø8: 31,4 / 6 = 5,23 cm; três barras do meio até 15,7 cm do canto, dentro dos 16: as 5 pedem grampo (18.2.4)."""
    doc = _gerado(0.40, 0.40, [6] * 3, [(3, 2)] * 3, estribo=8.0)[0]
    antes = _conjuntos(doc, "N1")
    f = _trocar(doc, "N2", bitola=20.0, quantidade=18) if junto else (_trocar(doc, "N2", bitola=20.0), _trocar(doc, "N2", quantidade=18))[1]
    assert _conjuntos(doc, "N2") == {f"N{f.marca}"} != antes == _conjuntos(doc, "N1")
    assert {v["phi"] for v in _mapa(doc, "N2").values()} == {20.0} and _conferir(doc) == []
    assert sum(o.ferro.grupos for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"
               and abs(o.ferro.faixa[0][1] - 3.0) < 1e-6) == 5                 # a faixa começa na base do lance do meio
    assert max(v["x"] for v in _mapa(doc, "N2").values()) == pytest.approx(0.20 - 0.043)


def test_bitola_trocada_que_nao_cabe_e_recusada():
    doc = _gerado(0.50, 0.14, [8] * 3, [(4, 2)] * 3)[0]
    _trocar(doc, "N2", bitola=20.0)
    _trocar(doc, "N2", quantidade=24)
    assert len(_conferir(doc)) == 1 and "não cabem" in por_que_nao(doc, "N2")


def test_so_a_bitola_chega_ao_verificar_secao():
    """Eixo da barra de canto do ø10: 25 − 2,5 − 0,5 − 0,5 = 21,5 cm; os símbolos não andam."""
    doc = _gerado(0.50, 0.20, [8] * 3, [(4, 2)] * 3, phi=20.0)[0]
    onde = [(v["dx"], v["dy"]) for v in _mapa(doc, "N2").values()]
    _trocar(doc, "N2", bitola=10.0)
    barras = barras_do_desenho(doc, "N2", pdt.N_BARRA_CORTE)
    assert {f for _x, _y, f in barras} == {10.0} and max(x for x, _y, _f in barras) == pytest.approx(0.215)
    assert max(y for _x, y, _f in barras) == pytest.approx(0.065)
    assert onde == [(v["dx"], v["dy"]) for v in _mapa(doc, "N2").values()]
    assert {f for _x, _y, f in barras_do_desenho(doc, "N1", pdt.N_BARRA_CORTE)} == {20.0}


def test_duas_posicoes_e_bitola_trocada():
    doc = _gerado(0.50, 0.20, [12, 8, 8], [(6, 2), (4, 2), (4, 2)])[0]
    ident = next(o.id for o in doc.objetos if o.id in doc.aplicacao["barras_do_corte"]["N1"] and o.ferro.quantidade == 8)
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.editar_ferro(doc, ident, bitola=16.0))
    h.executar(cd.editar_ferro(doc, ident, quantidade=10))
    assert _conferir(doc) == [] and sorted(v["phi"] for v in _mapa(doc, "N1").values()) == [12.5] * 4 + [16.0] * 10


@pytest.mark.parametrize("comando", ["editar_forma_ferro", "editar_ferros"])
def test_os_outros_comandos_que_mudam_a_barra(comando):
    """A janela do duplo clique no ferro e a edição de vários ferros."""
    doc = _gerado(0.50, 0.20, [8] * 3, [(4, 2)] * 3)[0]
    ident = next(iter(doc.aplicacao["barras_do_corte"]["N2"]))
    h = cd.HistoricoDocumento(doc)
    if comando == "editar_forma_ferro":
        h.executar(cd.editar_forma_ferro(doc, ident, quantidade=12))
        assert len(_mapa(doc, "N2")) == 12
    else:
        h.executar(cd.editar_ferros(doc, [ident], bitola=16.0))
        assert {v["phi"] for v in _mapa(doc, "N2").values()} == {16.0}
    assert _conferir(doc) == []


def _marcas_batem(doc):
    """A N de cada texto e de cada barra do corte existe num ferro do mesmo lance."""
    lances = lances_das_pecas(doc)
    do_lance: dict = {}
    for o in doc.objetos:
        if o.ferro is not None:
            do_lance.setdefault(lances.get(o.id), set()).add(f"N{o.ferro.marca}")
    for o in doc.objetos:
        if o.conjunto and o.id in doc.aplicacao["objetos"]:
            chaves = set(o.conjunto.split("|"))
            assert chaves <= do_lance[lances.get(o.id)], (o.conjunto, do_lance)
            if o.anotacao is not None:
                no_texto = set(re.findall(r"N\d+", o.anotacao.texto))      # também o da faixa, «N2 2XN4»
                assert no_texto <= chaves, o.anotacao.texto


@pytest.mark.parametrize("b, h, n, arranjo, estribo, lances", [
    (0.50, 0.20, 8, (4, 2), 6.3, 1), (0.50, 0.20, 8, (4, 2), 6.3, 3), (0.30, 0.90, 8, (3, 3), 5.0, 1), (0.60, 0.40, 10, (4, 3), 6.3, 1)])
@pytest.mark.parametrize("antes", [False, True])
def test_renumerar_e_depois_mudar_a_quantidade(b, h, n, arranjo, estribo, lances, antes):
    doc = _gerado(b, h, [n] * lances, [arranjo] * lances, estribo=estribo)[0]
    (ident,) = doc.aplicacao["barras_do_corte"]["N1"]
    h_ = cd.HistoricoDocumento(doc)
    if antes:
        h_.executar(cd.editar_ferro(doc, ident, bitola=16.0, quantidade=14))
    marca = next(o.ferro.marca for o in doc.objetos if o.id == ident)
    inicio = copy.deepcopy((doc.objetos, doc.aplicacao))
    h_.executar(cd.renumerar_ferros(doc))
    assert next(o.ferro.marca for o in doc.objetos if o.id == ident) != marca or antes or lances > 1
    _marcas_batem(doc)
    for q in (12, 16):
        h_.executar(cd.editar_ferro(doc, ident, quantidade=q))
        assert _conferir(doc) == [] and next(o.ferro.quantidade for o in doc.objetos if o.id == ident) == q
        _marcas_batem(doc)
    for _ in range(3):
        h_.desfazer()
    assert (doc.objetos, doc.aplicacao) == inicio


def test_renumerar_o_importado():
    """N1 e N3 são o mesmo ferro nos dois lances: «use Renumerar», da conferência, junta os dois."""
    doc = _doc()
    l2 = _barra(doc, 3).id
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.renumerar_ferros(doc))
    _marcas_batem(doc)
    assert next(o.ferro.marca for o in doc.objetos if o.id == l2) == next(
        o.ferro.marca for o in doc.objetos if o.id == next(iter(doc.aplicacao["barras_do_corte"]["L1"])))
    for lance, q in (("L1", 10), ("L2", 12), ("L1", 16)):
        h.executar(cd.editar_ferro(doc, next(iter(doc.aplicacao["barras_do_corte"][lance])), quantidade=q))
        assert _conferir(doc) == [] and len(_mapa(doc, lance)) == q
        _marcas_batem(doc)


def test_so_a_bitola_refaz_os_grampos():
    """120 × 25, 8 × 2, estribo ø8. ø20: passo de 111,4 / 7 = 15,91 cm, a 1ª do meio protegida (16 cm), 4 grampos. ø10: eixo a 3,8 cm,
    112,4 / 7 = 16,06 cm, nenhuma protegida: 6."""
    doc = _gerado(1.20, 0.25, [16], [(8, 2)], phi=20.0, estribo=8.0)[0]

    def grupos():
        return [o.ferro.grupos for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"]
    assert grupos() == [4]
    _trocar(doc, "N1", bitola=10.0)
    assert grupos() == [6] and _conferir(doc) == []


def test_renumerar_acerta_o_texto_da_faixa():
    """50 × 20, 8 ø12,5: N1 longitudinal, N2 estribo, N3 dois grampos. Renumerar: estribo N1, grampo N2, longitudinal N3."""
    doc = _gerado(0.50, 0.20, [8], [(4, 2)])[0]

    def faixa():
        return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and "XN" in o.anotacao.texto]
    assert faixa() == ["2XN3"]
    cd.aplicar(doc, cd.renumerar_ferros(doc))
    assert faixa() == ["2XN2"]
    importado = _doc()
    _trocar(importado, "L1", quantidade=12)
    cd.aplicar(importado, cd.renumerar_ferros(importado))
    _marcas_batem(importado)


@pytest.mark.parametrize("extra", [(("h", 1),), (("d", 2, 0, 4, 1),)])
def test_bitola_nova_com_grampos_escolhidos(extra):
    """A bitola chega ao corte (o «Verificar seção» lê de lá) mesmo quando os grampos não se refazem, e a conferência avisa: 6 precisos."""
    from estructo.pilares.redesenhar_corte import grampos_a_conferir
    lance = ar.LanceArmacao("N1", 0.0, 3.0, 1.20, 0.25, 16, 20.0, 8.0, 0.12, arranjo=(8, 2), grampos_extra=extra)
    arm = ar.armar_pilar([lance], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, aco_estribo="CA-50")
    doc = pdt.documentos("P1", [lance], arm, nivel_base="F", cobrimento=0.025, aco_estribo="CA-50")[0]
    grampos = [o.ferro.grupos for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"]
    antes = copy.deepcopy((doc.objetos, doc.aplicacao))
    h = cd.HistoricoDocumento(doc)
    (ident,) = doc.aplicacao["barras_do_corte"]["N1"]
    h.executar(cd.editar_ferro(doc, ident, bitola=10.0))
    assert {v["phi"] for v in doc.aplicacao["barras_secao"].values()} == {10.0}
    assert [o.ferro.grupos for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "grampo"] == grampos
    (aviso,) = grampos_a_conferir(doc)
    assert aviso[0] == "N1" and aviso[2] == sum(grampos) < aviso[3] == 6
    h.executar(cd.editar_ferro(doc, ident, bitola=12.5))                  # ainda pede 6: o aviso continua
    assert [a[2:4] for a in grampos_a_conferir(doc)] == [(sum(grampos), 6)]
    h.executar(cd.editar_ferro(doc, ident, bitola=16.0))                  # pede 4
    assert grampos_a_conferir(doc) == []
    h.desfazer()
    h.desfazer()
    h.desfazer()
    assert (doc.objetos, doc.aplicacao) == antes


def test_bitola_nova_em_secao_que_nao_se_redesenha():
    doc = _gerado(0.50, 0.20, [10], [(5, 2)])[0]
    for v in doc.aplicacao["barras_secao"].values():
        v["nx"] = v["ny"] = 0                          # como a seção em L, sem arranjo de faces
    _trocar(doc, "N1", bitola=20.0)
    assert {v["phi"] for v in doc.aplicacao["barras_secao"].values()} == {20.0}


def test_lance_isolado():
    docs = _gerado(0.50, 0.20, [8, 8], [(4, 2)] * 2, modelo=pdt.MODELO_LANCE)
    certo = _gerado(0.50, 0.20, [8, 10], [(4, 2), (5, 2)], modelo=pdt.MODELO_LANCE)[1]
    doc = docs[1]
    _editar(doc, next(iter(doc.aplicacao["barras_do_corte"]["N2"])), 10)
    assert _conferir(doc) == [] and pdt.sobreposicoes(doc) == []
    _iguais([x for x in _retrato(doc, "N2") if x[0].startswith(("barra", "na seção"))],
            [x for x in _retrato(certo, "N2") if x[0].startswith(("barra", "na seção"))])


@pytest.mark.parametrize("modelo", pdt.MODELOS)
@pytest.mark.parametrize("b, h, arranjo", [(0.14, 0.40, (2, 2)), (0.40, 0.40, (2, 2)), (0.25, 1.20, (3, 2))])
def test_o_croqui_novo_nao_cai_em_cima_de_nada(b, h, arranjo, modelo):
    """O croqui do grampo abre a coluna quando não há lugar entre a seção e as linhas dos níveis."""
    n = 2 * sum(arranjo) - 4
    docs = _gerado(b, h, [n] * 2, [arranjo] * 2, modelo=modelo, embutimento=0.6)
    for doc in docs:
        for lance in doc.aplicacao["barras_do_corte"]:
            ident = next(iter(doc.aplicacao["barras_do_corte"][lance]))
            _editar(doc, ident, 12)
        assert _conferir(doc) == [] and pdt.sobreposicoes(doc) == [] and dd.validar(doc) == []


def test_as_secoes_em_l_continuam_com_o_aviso():
    doc = _doc()
    for v in doc.aplicacao["barras_secao"].values():
        v["nx"] = v["ny"] = 0                       # como o mapa das seções compostas
    _editar(doc, _barra(doc, 1).id, 10)
    assert len(_conferir(doc)) == 1 and "retangulares" in por_que_nao(doc, "L1")


def test_o_editor_redesenha_e_diz_por_que_nao():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import Edificio, Obra, Projeto
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    app = QApplication.instance() or QApplication([])
    doc = _doc()
    ed = Edificio("E", "Residencial")
    ed.documentos.append(doc)
    dlg = JanelaDocumentoProjeto(doc, None, Projeto(edificios=[ed], obra=Obra("O", autores=["A"])), ed)

    def avisos():
        return [t for i in range(dlg.conferencia.count()) if "no corte" in (t := dlg.conferencia.item(i).text())]
    ident = _barra(dlg.vista.doc, 1).id
    dlg.vista.comando_documento(cd.editar_ferro, ident, quantidade=10)
    dlg._conferir()
    assert avisos() == [] and len(_mapa(dlg.vista.doc, "L1")) == 10
    dlg.vista.comando_documento(cd.editar_ferro, ident, quantidade=11)
    dlg._conferir()
    (aviso,) = avisos()
    assert "11 barras na elevação e 10 no corte" in aviso and "ímpar" in aviso
    dlg.deleteLater()
    app.processEvents()
