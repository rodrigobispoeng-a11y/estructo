"""P.15d2: conferência da armadura adotada × calculada dos blocos, por marca, pelos ferros do desenho.

Oráculos à mão (ø em cm, área π·ø²/4, NBR 7480):
- 2 estacas (BE25 da prancha 007: 170 × 70, h = 70, faces 1,5 cm²/m, tirante 8 cm²): N2 tirante 4 ø16 = 8,042 ≥ 8,00;
  3 ø16 = 6,032 < 8,00;
- 6 estacas (geometria do B10): a marca N2 reúne as duas linhas em x, todas pela maior, 45 cm² em 10 ø25 (49,09); a
  exigência da marca é 2·45 = 90,00 e a adotada 20 ø25 = 98,17; N3, a gaiola x, tem ∩ e U com 5,00 cm² cada: 10,00;
  N4: 3 linhas em y de 15 cm² = 45,00;
- 1 estaca: o N1 tem dois ramos, então o As do fendilhamento se confere por ramo: T = 0,25·400·(1 − 0,2) = 80 kN, As = 80/43,48 = 1,840, por ramo 0,920;
- 4 estacas (modelo de 14/11), N3 = malha x 7 ø10 (3,00), malha y 6 ø10 (3,00) e duas linhas de tirantes 8 ø10 (6,00 cada):
  pedida 3 + 3 + 2·6 = 18,00; 15 barras nas duas linhas deixam uma com 7 ø10 = 5,50 < 6,00, embora a soma (28 ø10 =
  21,99) passe de 18,00; malha x com 3 ø10 = 2,36 < 3,00, soma 24 ø10 = 18,85 ≥ 18,00;
- triângulo de ø50 (poligonal), 5,00 cm² pedidos em y: as barras desenhadas, sem as que não cabem no bico, têm de somar 5,00;
- marca que junta peças de exigências diferentes: 6 cm² em 4 barras e 3 cm² em 4 barras → 6/4·8 = 12 cm².
"""
from __future__ import annotations

import copy
import math

import pytest

from estructo.aplicacoes import blocos_do_modelo as bm
from estructo.aplicacoes import conferencia_armadura as ca
from estructo.fundacoes.blocos import armacao as ar


def _area(phi):
    return math.pi * (phi / 10) ** 2 / 4


def _doc(bloco, arm):
    _a, desenhar = bm._armar(bloco, 4, arm)
    doc = desenhar(bloco, arm)
    bm._guardar_exigido(doc, [arm])
    return doc


def _duas():
    from test_blocos_duas_estacas import NEC, _be25
    b = _be25()
    return b, ar.armar_duas_estacas(b, NEC, ar.Parametros(bitola_min_inferior=16))


def _maior():
    from test_blocos_maior import NEC, _b10
    return _b10(), ar.armar_bloco(_b10(), NEC)


def _uniforme():
    from test_blocos_malha_uniforme import NEC, _b1
    return _b1(), ar.armar_bloco(_b1(), NEC)


def _poligonal():
    from test_blocos_poligonais import _arm
    r = _arm()
    return r if isinstance(r, tuple) else (None, r)


def _modelo_14_11():
    from test_blocos_armacao import _b4
    b = _b4()
    nec = ar.Necessidades(as_dist_x=3.0, as_dist_y=3.0, as_face=1.5,
                          faixas=tuple(ar.Faixa("x", v, 6.0) for v in sorted({round(e.y, 9) for e in b.estacas})))
    return b, ar.armar(b, nec)


def _uma():
    from test_blocos_uma_estaca_desenho import _doc as doc_uma
    from estructo.fundacoes.blocos import uma_estaca as ue
    b, _arm, _d = doc_uma()
    return b, ue.armar(b, 400.0)[0]


def test_duas_estacas_a_mao_e_barra_a_menos():
    doc = _doc(*_duas())
    linhas = {ln.chave: ln for ln in ca.conferir_documento(doc)}
    n2 = linhas["N2"]
    assert n2.descricao == "N2, tirante x" and n2.requerida == pytest.approx(8.0)
    assert n2.adotada == pytest.approx(4 * _area(16)) and n2.atende and n2.arranjo == "4 ø16"
    assert all(ln.atende for ln in linhas.values())
    for o in doc.objetos:
        if o.ferro is not None and o.ferro.marca == 2 and not o.ferro.vinculo:
            if o.ferro.faixa is not None:
                o.ferro.faixa = [*o.ferro.faixa[:3], 3]
            o.ferro.quantidade = 3
    n2 = next(ln for ln in ca.conferir_documento(doc) if ln.chave == "N2")
    assert n2.adotada == pytest.approx(3 * _area(16)) and n2.atende is False
    assert ca.avisos([n2]) == ["N2, tirante x: adotada 6,03 cm² < calculada 8,00 cm²"]


def test_seis_estacas_a_mao():
    exigido = ar.exigencias(_maior()[1])
    assert exigido["N2"]["req"] == pytest.approx(90.0) and exigido["N3"]["req"] == pytest.approx(10.0)
    assert exigido["N4"]["req"] == pytest.approx(45.0)
    n2 = next(ln for ln in ca.conferir_documento(_doc(*_maior())) if ln.chave == "N2")
    assert n2.adotada == pytest.approx(20 * _area(25))


def test_marca_com_pecas_de_exigencias_diferentes():
    pecas = (ar.Peca("faixa x", 16.0, 4, None, (10, 100, 10), marca=1, as_req=6.0),
             ar.Peca("faixa y", 16.0, 4, None, (10, 100, 10), marca=1, as_req=3.0),
             ar.Peca("arranque", 10.0, 4, None, (80,), marca=2))
    exigido = ar.exigencias(ar.ArmacaoBloco("B", pecas))
    assert list(exigido) == ["N1"] and exigido["N1"]["req"] == pytest.approx(12.0)
    assert exigido["N1"]["descricao"] == "N1, tirante x e tirante y"


def _muda(doc, marca, condicao, n):
    (f,) = [o.ferro for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.marca == marca
            and condicao(o.ferro)]
    if f.faixa is not None:
        f.faixa = [*f.faixa[:3], n]
    else:
        f.quantidade = n


def _n3(doc):
    return next(ln for ln in ca.conferir_documento(doc) if ln.chave == "N3")


def test_folga_de_uma_linha_nao_cobre_a_outra():
    doc = _doc(*_modelo_14_11())
    assert _n3(doc).requerida == pytest.approx(18.0) and _n3(doc).atende
    _muda(doc, 3, lambda f: f.faixa is None, 15)
    ln = _n3(doc)
    assert ln.atende is False and ln.arranjo == "7 ø10"
    assert (ln.adotada, ln.requerida) == (pytest.approx(7 * _area(10)), pytest.approx(6.0))


def test_folga_dos_tirantes_nao_cobre_a_malha():
    doc = _doc(*_modelo_14_11())
    _muda(doc, 3, lambda f: f.faixa is not None and f.faixa[3] == 7, 3)
    ln = _n3(doc)
    assert ln.atende is False and (ln.arranjo, ln.requerida) == ("3 ø10", pytest.approx(3.0))


def test_reforco_na_marca_de_uma_direcao_cobre():
    """2 estacas: 3 ø16 = 6,03 < 8,00; mais 1 ø16 lançado pelo engenheiro na mesma marca = 8,04."""
    doc = _doc(*_duas())
    _muda(doc, 2, lambda f: True, 3)
    n2 = lambda: next(ln for ln in ca.conferir_documento(doc) if ln.chave == "N2")      # noqa: E731
    assert n2().atende is False
    novo = copy.deepcopy(next(o for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.marca == 2))
    novo.id, novo.ferro.quantidade = "novo", 1
    doc.objetos.append(novo)
    assert n2().atende and n2().adotada == pytest.approx(4 * _area(16))


@pytest.mark.parametrize("nec", [{"as_dist_y": 5.0}, {"as_dist_y": 8.0}, {"as_superior_y": 6.0}, {"as_dist_x": 8.0},
                                 {"as_face": 1.5, "as_dist_y": 3.5}])
def test_malha_do_triangulo_soma_o_pedido_com_as_barras_que_cabem(nec):
    from test_blocos_poligonais import _tri
    pedido = max(v for k, v in nec.items() if k != "as_face")
    d = "y" if any(k.endswith("_y") for k in nec) else "x"
    (p,) = [p for p in ar.armar_bloco(_tri(), ar.Necessidades(**nec)).pecas if p.familia == f"malha {d}"]
    assert p.quantidade == len(p.variaveis) and p.as_req == pytest.approx(pedido)
    assert p.quantidade * _area(p.bitola) >= pedido


def _exigencia(x, y):
    return {"N1": {"req": x + y, "ferros": {"x": {"lotes": [x], "familia": "inferior x"},
                                            "y": {"lotes": [y], "familia": "inferior y"}}}}


def test_igualados_pela_maior_de_cada_ferro():
    """Um pede 4,6 em x e 3,0 em y; o outro 3,0 e 4,5: o detalhe comum pede 4,6 e 4,5 = 9,1."""
    j = ca.juntar(_exigencia(4.6, 3.0), _exigencia(3.0, 4.5))
    assert j["N1"]["ferros"] == _exigencia(4.6, 4.5)["N1"]["ferros"] and j["N1"]["req"] == pytest.approx(9.1)


def test_extra_de_marca_com_duas_direcoes_nao_cobre():
    """Malha x com 2 ø10 = 1,57 < 3,00; a cópia da malha y na mesma marca não a cobre."""
    doc = _doc(*_modelo_14_11())
    _muda(doc, 3, lambda f: f.faixa is not None and f.faixa[3] == 7, 2)
    novo = copy.deepcopy(next(o for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.marca == 3
                              and o.ferro.faixa is not None and o.ferro.faixa[3] == 6))
    novo.id = "novo"
    doc.objetos.append(novo)
    assert _n3(doc).atende is False


def test_renumerar_troca_de_marca_e_apagar():
    """A exigência acompanha o ferro: trocar as marcas não muda o resultado, e a falta aparece com a marca nova."""
    doc = _doc(*_maior())
    antes = [(ln.adotada, ln.requerida, ln.atende) for ln in ca.conferir_documento(doc)]
    for o in doc.objetos:
        if o.ferro is not None:
            o.ferro.marca = {1: 3, 2: 1, 3: 2}.get(o.ferro.marca, o.ferro.marca)
    depois = ca.conferir_documento(doc)
    assert [(ln.adotada, ln.requerida, ln.atende) for ln in depois] == antes
    assert depois[1].descricao == "N1, tirante x"
    doc.objetos = [o for o in doc.objetos if o.ferro is None or o.ferro.marca != 3]           # a pele
    ruins = [ln for ln in ca.conferir_documento(doc) if not ln.atende]
    assert [(ln.chave, ln.adotada) for ln in ruins] == [("N1", 0.0)]


def test_ferro_construtivo_que_herda_a_marca_nao_cobre():
    """1 estaca sem o estribo horizontal: o vertical, sem exigência, passa a N1 e não vale por ele."""
    doc = _doc(*_uma())
    doc.objetos = [o for o in doc.objetos if o.ferro is None or o.ferro.marca != 1]
    for o in doc.objetos:
        if o.ferro is not None:
            o.ferro.marca -= 1
    (ln,) = ca.conferir_documento(doc)
    assert ln.atende is False and ln.adotada == 0.0


def test_copia_do_ferro_que_herdou_a_marca_nao_cobre_o_apagado():
    """Malha uniforme: apagada a malha x (N2), a gaiola x vira N2; copiá-la não repõe a malha."""
    from estructo.desenho import comandos_documento as cd
    doc = _doc(*_uniforme())
    malha = next(o.id for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.marca == 2)
    cd.aplicar(doc, cd.apagar_e_renumerar(doc, [malha]))
    gaiola = next(o.id for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.marca == 2)
    cd.aplicar(doc, cd.copiar(doc, [gaiola], 0.0, 1.0))
    n2 = next(ln for ln in ca.conferir_documento(doc) if ln.chave == "N2")
    assert n2.atende is False and n2.adotada == 0.0


def test_ferro_a_mais_nao_serve_a_duas_exigencias():
    """Triângulo: dois lados com 4 ø10 = 3,14 < 4,20 na mesma marca e um só ferro de 2 ø10 a mais: não cobre nenhum."""
    doc = _doc(*_poligonal())
    _muda(doc, 2, lambda f: True, 4)
    _muda(doc, 3, lambda f: True, 4)
    lado = next(o for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.marca == 2)
    novo = copy.deepcopy(lado)
    novo.id, novo.ferro.quantidade = "novo", 2
    doc.objetos.append(novo)
    for o in doc.objetos:
        if o.ferro is not None and o.ferro.marca == 3:
            o.ferro.marca = 2
    assert [ln.atende for ln in ca.conferir_documento(doc) if ln.chave in ("N2", "N3")] == [False, False]


def test_seis_estacas_uma_barra_a_menos_numa_linha():
    """19 ø25 em duas linhas: uma fica com 9 ø25 = 44,18 < 45,00, embora a soma passe de 90,00."""
    doc = _doc(*_maior())
    _muda(doc, 2, lambda f: True, 19)
    n2 = next(ln for ln in ca.conferir_documento(doc) if ln.chave == "N2")
    assert n2.atende is False and n2.adotada == pytest.approx(9 * _area(25)) and n2.requerida == pytest.approx(45.0)


def test_lados_do_triangulo_com_quantidades_diferentes():
    """1,8 cm² → 3 ø10 (2,36) e 2,5 cm² → 4 ø10 (3,14) num ferro de 7: com 6 barras (4,71 ≥ 4,30) um lado sempre falta."""
    from test_blocos_poligonais import _tri
    from estructo.fundacoes.blocos import poligonal as pg
    b = _tri()
    lados = tuple(ar.Lado(b.estacas[i].x, b.estacas[i].y, b.estacas[j].x, b.estacas[j].y, v)
                  for (i, j), v in zip(pg.envoltoria_estacas(b), (4.9, 1.8, 2.5)))
    doc = _doc(b, ar.armar_bloco(b, ar.Necessidades(lados=lados)))
    assert all(ln.atende for ln in ca.conferir_documento(doc))
    (id_,) = [i for e in doc.aplicacao["exigido"].values() for i, r in e["ferros"].items() if r["lotes"] == [1.8, 2.5]]
    f = next(o.ferro for o in doc.objetos if o.id == id_)
    assert f.quantidade == 7
    f.quantidade = 6
    assert [ln.atende for ln in ca.conferir_documento(doc) if ln.chave == f"N{f.marca}"] == [False]


@pytest.mark.parametrize("caso", [_duas, _maior, _uniforme, _poligonal, _modelo_14_11, _uma])
def test_desenho_sem_edicao_atende_em_todos_os_arranjos(caso):
    """A contagem dos ferros do desenho é a da armação; sem edição nenhuma posição fica abaixo do cálculo."""
    bloco, arm = caso()
    doc = _doc(bloco, arm)
    total = {}
    for p in arm.pecas:
        total[f"N{p.marca}"] = total.get(f"N{p.marca}", 0.0) + p.quantidade * p.grupos * _area(p.bitola)
    linhas = ca.conferir_documento(doc)
    assert linhas
    for ln in linhas:
        assert ln.adotada == pytest.approx(total[ln.chave]) and ln.atende, ln


def test_uma_estaca_por_ramo():
    from estructo.fundacoes.blocos import uma_estaca as ue
    b, arm = _uma()
    f = ue.fendilhamento(b, 400.0)
    assert ar.exigencias(arm)["N1"]["req"] == pytest.approx(f.as_nec / 2)
    assert f.as_nec / 2 == pytest.approx(0.25 * 400 * (1 - 0.2) / (50 / 1.15) / 2, abs=1e-3)      # 80 kN; 0,920 cm²


def test_gerar_de_novo_sem_mudar_o_calculo_e_o_mesmo():
    """Os ids dos ferros são sorteados a cada geração: o detalhe não pode sair como mudado nem o editado como desatualizado;
    exigência diferente, sim."""
    from estructo.aplicacoes import detalhar as dtl
    b, arm = _modelo_14_11()
    a, c = _doc(b, arm), _doc(b, arm)
    assert a.aplicacao["exigido"] != c.aplicacao["exigido"]
    assert dtl.mesmo_desenho(a, c) and dtl.mesmo_calculo(a, c)
    next(iter(c.aplicacao["exigido"]["N3"]["ferros"].values()))["lotes"][0] += 0.5
    assert not dtl.mesmo_calculo(a, c)


def test_do_processamento_a_central():
    """O detalhe do processamento leva a exigência; sem processamento não. Ferro do tirante apagado: ARM-01 no bloco."""
    from estructo import avisos as av
    from estructo.fundacoes.blocos import processamento as pb
    from test_fatia_bloco import _caso
    proj, ed = _caso()
    fund = ed.pavimentos[0]
    docs, _ = bm.documentos(ed, fund, proj.criterios, pb.processar(proj, ed))
    doc = next(d for d in docs if d.nome == "B1")
    assert "as_req" not in doc.aplicacao["pecas"][0]
    assert all(ln.atende for ln in ca.conferir_documento(doc)) and doc.aplicacao["exigido"]
    ed.documentos = [doc]
    assert ca.avisos_de_detalhes(proj, ed) == []
    chave = next(k for k, e in doc.aplicacao["exigido"].items() if "tirante" in e["descricao"])
    doc.objetos = [o for o in doc.objetos if o.ferro is None or f"N{o.ferro.marca}" != chave]
    (a,) = ca.avisos_de_detalhes(proj, ed)
    assert (a.codigo, a.gravidade, a.elemento_id) == ("ARM-01", av.ERRO, next(b.id for b in fund.blocos if b.nome == "B1"))
    partida, _ = bm.documentos(ed, fund, proj.criterios)
    assert all("exigido" not in d.aplicacao for d in partida)


def test_editor_mostra_a_tabela_e_pede_confirmacao(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    doc = _doc(*_duas())
    j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(j)
    assert not j.tabela_adotada.isHidden() and "todas atendem" in j.titulo_adotada.text()
    novo = copy.deepcopy(j.vista.doc)
    novo.objetos = [o for o in novo.objetos if o.ferro is None or o.ferro.marca != 2]
    j.vista.doc.objetos = novo.objetos
    j.vista.documentoMudou.emit()
    assert "1 abaixo" in j.titulo_adotada.text()
    perguntas = []
    j.confirmar = lambda texto: perguntas.append(texto) or False
    j.accept()
    assert j.result() == 0 and "N2, tirante x" in perguntas[0]
    j.confirmar = lambda texto: True
    j.accept()
    assert j.result() == 1
