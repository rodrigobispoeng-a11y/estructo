"""Thread «Interface e funções» (15/11/2026), lote 4: os comandos de Lajes que estavam em construção (P.10).
Oráculos à mão no edifício de teste (`tools.exemplo_3d.edificio_exemplo`, pavimento Tipo). Eixos dos pilares em
x = 0; 4,5; 9,5; 14 e y = 0; 5; 10,5. Vigas do Tipo: V1 (y = 0), V2 (y = 5), V3 (y = 10,5), V4 (x = 0), V5 (x = 4,5),
V6 (x = 9,5), V7 (x = 14) e V8 (a da sacada). Lajes com o contorno nos eixos: L1 (0–4,5 × 0–5), L2 (0–4,5 × 5–10,5),
L3 (4,5–9,5 × 5–10,5), L6 (4,5–9,5 × 0–5) e a sacada L7 (4,5–9,5 × 10,5–12, rebaixo 5 cm).

L3 nervurada para os testes: fôrma CUB 80 bidirecional, intereixo 0,80 m nas duas direções, vazio de 0,70 m na base e
0,60 m no topo; a pegada em planta é a maior, 0,70 × 0,70 m. A distribuição dá centros em x = 5,0; 5,8; ...; 9,0 e
y = 5,35; 6,15; ...; 10,15 (6 × 7 = 42 vazios inteiros)."""
from __future__ import annotations

import pytest

from estructo.geometria import poligonos as pg
from estructo.modelo import comandos as cm
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo import consultas_planta as cq
from estructo.modelo import enchimentos as en
from estructo.modelo.elementos import NervuraLaje
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)
from tests.test_vista_planta import _pav

LOTE_4 = ("lajes.vinculacoes", "lajes.furo_capa", "lajes.capiteis", "lajes.nervuras", "lajes.copiar_nervuras",
          "lajes.radier")
FORMA = FormaNervura("CUB 80", "exemplo", "bidirecional", 0.20, 0.80, 0.70, 0.60, 0.80, 0.70, 0.60)


def _laje(pav, nome):
    return next(lj for lj in pav.lajes if lj.nome == nome)


def _nervurar(tipo):
    l3 = _laje(tipo, "L3")
    l3.tipo, l3.espessura = "Nervurada", 0.25
    l3.nervura = NervuraLaje(FORMA, 0.05, 0.0, 0.0, en.distribuir(l3.contorno, FORMA))
    assert len(l3.nervura.vazios) == 42
    assert all((v.medida_x, v.medida_y) == (0.0, 0.0) for v in l3.nervura.vazios)     # todos inteiros: pegada 0,70
    return l3


def test_lote_4_deixa_de_estar_em_construcao(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    assert all(janela.registro.implementado(i) for i in LOTE_4)


def test_capitel_tira_os_vazios_debaixo(janela_planta):  # noqa: F811
    """Capitel de (4,5; 5,0) a (5,7; 6,2). Um vazio sai se a pegada (centro ± 0,35) tem área comum com o retângulo:
    em x, cx − 0,35 < 5,7 → cx < 6,05 → cx = 5,0 e 5,8; em y, cy − 0,35 < 6,2 → cy < 6,55 → cy = 5,35 e 6,15. Saem
    2 × 2 = 4 vazios: ficam 38."""
    janela, planta, ed, tipo = janela_planta
    l3 = _nervurar(tipo)
    janela.registro.executar("lajes.capiteis")
    assert planta.comando == "capitel"
    planta.ponto_escolhido((4.5, 5.0))
    planta.ponto_escolhido((5.7, 6.2))
    assert planta.comando is None
    assert l3.nervura.capiteis == [[(4.5, 5.0), (5.7, 5.0), (5.7, 6.2), (4.5, 6.2)]]
    assert len(l3.nervura.vazios) == 38
    assert not any(round(v.centro[0], 3) in (5.0, 5.8) and round(v.centro[1], 3) in (5.35, 6.15)
                   for v in l3.nervura.vazios)
    janela.pilha_desfazer.undo()
    assert len(l3.nervura.vazios) == 42 and l3.nervura.capiteis == []
    with pytest.raises(cm.ComandoRecusado, match="não é nervurada"):          # L2 é maciça
        cmd.inserir_capitel(ed, _laje(tipo, "L2").id, (1.0, 6.0), (2.0, 7.0))
    with pytest.raises(cm.ComandoRecusado, match="fora"):
        cmd.inserir_capitel(ed, l3.id, (9.0, 10.0), (10.0, 11.0))


def test_capitel_poligonal_em_l(janela_planta):  # noqa: F811
    """L.10n6 (D-505): capitel em L pelos vértices e Enter. Parte de baixo [4,5; 6,5] × [5,0; 5,8] e braço
    [4,5; 5,3] × [5,8; 7,0]. Pegada ± 0,35: na parte de baixo cx < 6,85 (5,0; 5,8; 6,6) e cy < 6,15 (5,35; o de 6,15
    só encosta) → 3; no braço cx < 5,65 (5,0) e 5,45 < cy < 7,35 (6,15; 6,95) → 2. Saem 5: ficam 37."""
    janela, planta, ed, tipo = janela_planta
    l3 = _nervurar(tipo)
    assert janela.registro.implementado("lajes.capitel_poligonal")
    janela.registro.executar("lajes.capitel_poligonal")
    assert planta.comando == "capitel_poligono"
    for p in ((4.5, 5.0), (6.5, 5.0), (6.5, 5.8), (5.3, 5.8), (5.3, 7.0), (4.5, 7.0)):
        planta.ponto_escolhido(p)
    assert planta.comando == "capitel_poligono"          # continua pedindo vértices até o Enter
    assert planta.concluir_e_selecionar()
    assert planta.comando is None
    assert l3.nervura.capiteis == [[(4.5, 5.0), (6.5, 5.0), (6.5, 5.8), (5.3, 5.8), (5.3, 7.0), (4.5, 7.0)]]
    assert len(l3.nervura.vazios) == 37
    janela.pilha_desfazer.undo()
    assert len(l3.nervura.vazios) == 42 and l3.nervura.capiteis == []


def test_capitel_mostra_contorno_e_altura_na_planta(janela_planta):  # noqa: F811
    """P.17g (Eng. Rodrigo, 21/11/2026, D-392 item 11): o capitel aparece com o contorno e a altura. Capitel de
    (4,5; 5,0) a (5,7; 6,2): contorno com esses quatro cantos e centroide ((4,5 + 5,7)/2; (5,0 + 6,2)/2) = (5,1; 5,6).
    Altura = espessura da L3 nervurada = capa 0,05 + fôrma 0,20 = 0,25 m → "CAPITEL h=25"."""
    from estructo import planta as pl
    janela, planta, ed, tipo = janela_planta
    l3 = _nervurar(tipo)
    janela.registro.executar("lajes.capiteis")
    planta.ponto_escolhido((4.5, 5.0))
    planta.ponto_escolhido((5.7, 6.2))
    [(ident, contorno, centro, rotulo)] = pl.capiteis_do_pavimento(ed, tipo.id)
    assert ident == f"{l3.id}#capitel:0" and rotulo == "CAPITEL h=25"
    assert sorted(contorno) == [(4.5, 5.0), (4.5, 6.2), (5.7, 5.0), (5.7, 6.2)]
    assert centro == pytest.approx((5.1, 5.6))
    textos = [i for i in planta.itens_capitel if hasattr(i, "text")]
    assert [t.text() for t in textos] == ["CAPITEL h=25"]
    contornos = [i for i in planta.itens_capitel if not hasattr(i, "text")]
    assert len(contornos) == 1
    caixa = contornos[0].path().boundingRect()
    assert (caixa.left(), caixa.bottom(), caixa.right(), caixa.top()) == pytest.approx((4.5, 6.2, 5.7, 5.0))
    janela.pilha_desfazer.undo()
    assert pl.capiteis_do_pavimento(ed, tipo.id) == [] and planta.itens_capitel == []


def test_nervura_tira_a_fileira_que_a_linha_atravessa(janela_planta):  # noqa: F811
    """Linha y = 7,75 de x = 4,6 a 9,4: atravessa as pegadas da fileira cy = 7,75 (de 7,40 a 8,10); as vizinhas
    (6,95 → até 7,30; 8,55 → desde 8,20) ficam. Em x, as seis colunas (5,0 → 4,65 a 5,35; ...; 9,0 → 8,65 a 9,35)
    cruzam o trecho de 4,6 a 9,4: saem 6, ficam 36. A linha y = 7,35 passa entre as fileiras (7,30 a 7,40): recusa."""
    janela, planta, ed, tipo = janela_planta
    l3 = _nervurar(tipo)
    janela.registro.executar("lajes.nervuras")
    planta.ponto_escolhido((4.6, 7.75))
    planta.ponto_escolhido((9.4, 7.75))
    assert len(l3.nervura.vazios) == 36
    assert not any(round(v.centro[1], 3) == 7.75 for v in l3.nervura.vazios)
    with pytest.raises(cm.ComandoRecusado, match="não atravessa"):
        cmd.inserir_nervura(ed, l3.id, (4.6, 7.35), (9.4, 7.35))


def test_copiar_forma_de_nervura(janela_planta):  # noqa: F811
    """L3 → L2: L2 fica nervurada com a fôrma, a capa e o ângulo de L3; espessura = capa + altura = 0,05 + 0,20 =
    0,25 m. Os vazios são redistribuídos em L2 (0–4,5 × 5–10,5) fora das vigas de b = 15 cm (faces a 7,5 cm dos
    eixos), centralizados: em y, de 5,075 a 10,425 (5,35 m), 5,35/0,80 = 6,7 → 6 inteiros simétricos em volta de
    7,75 (5,75; 6,55; ...; 9,75); em x, de 0,075 a 4,425 (4,35 m), 5,4 → 5 inteiros em volta de 2,25 (0,65; 1,45;
    2,25; 3,05; 3,85). Os pilares dos cantos (até 30 × 60) não chegam nesses vazios: 5 × 6 = 30 inteiros, e as sobras
    junto das bordas recortadas (sem critério guardado, recorte livre). O capitel de L3 não vai."""
    janela, planta, ed, tipo = janela_planta
    l3 = _nervurar(tipo)
    l3.nervura.capiteis.append([(4.5, 5.0), (5.7, 5.0), (5.7, 6.2), (4.5, 6.2)])
    l2 = _laje(tipo, "L2")
    janela.registro.executar("lajes.copiar_nervuras")
    planta.ponto_escolhido((7.0, 7.0))
    planta.ponto_escolhido((2.0, 7.0))
    assert (l2.tipo, l2.espessura) == ("Nervurada", pytest.approx(0.25))
    assert (l2.nervura.forma, l2.nervura.capa, l2.nervura.angulo) == (FORMA, 0.05, 0.0)
    assert l2.nervura.capiteis == [] and l2.nervura.vazios
    inteiros = [v.centro for v in l2.nervura.vazios if (v.medida_x, v.medida_y) == (0.0, 0.0)]
    assert sorted({round(x, 3) for x, _ in inteiros}) == [0.65, 1.45, 2.25, 3.05, 3.85]
    assert sorted({round(y, 3) for _, y in inteiros}) == [5.75, 6.55, 7.35, 8.15, 8.95, 9.75]
    assert len(inteiros) == 30
    janela.pilha_desfazer.undo()
    assert l2.nervura is None and l2.tipo == "Maciça"
    with pytest.raises(cm.ComandoRecusado, match="não tem fôrma"):
        cmd.copiar_forma_nervura(ed, l2.id, [l3.id])


def test_vinculacoes_classicas_das_bordas(janela_planta):  # noqa: F811
    """L2: lado 1 (y = 5, sobre V2) contínuo com L1 → engastado; lado 2 (x = 4,5, V5) contínuo com L3 → engastado;
    lado 3 (y = 10,5, V3) sem vizinha (a sacada L7 começa em x = 4,5) → apoiado; lado 4 (x = 0, V4) → apoiado.
    L3, lado 3 (y = 10,5, V3): a vizinha L7 está 5 cm abaixo → apoiado."""
    janela, planta, ed, tipo = janela_planta
    l2, l3 = _laje(tipo, "L2"), _laje(tipo, "L3")
    v = cq.vinculacoes_da_laje(ed, l2.id)
    assert [(x.lado, x.condicao, x.apoio) for x in v] == [
        (1, "Engastada", "contínua com L1 sobre V2"), (2, "Engastada", "contínua com L3 sobre V5"),
        (3, "Apoiada", "V3"), (4, "Apoiada", "V4")]
    assert [x.comprimento for x in v] == pytest.approx([4.5, 5.5, 4.5, 5.5])
    assert cq.vinculacoes_da_laje(ed, l3.id)[2].apoio == "V3; L7 em outro nível"
    vistos = []
    janela.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": vistos.extend(linhas)
    janela._selecionar_do_3d(frozenset({l2.id}))
    assert janela.registro.executar("lajes.vinculacoes") is not False
    assert vistos[0] == ("L2, lado 1 (4,50 m)", "Engastada: contínua com L1 sobre V2")


def test_furo_em_capa_cria_abertura_do_tipo_furo(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    janela.registro.executar("lajes.furo_capa")
    assert janela._lancar_abertura([(6.0, 6.0), (6.5, 6.0), (6.5, 6.5), (6.0, 6.5)])
    assert tipo.aberturas[-1].tipo == "Furo em laje" and tipo.aberturas[-1].laje_id == _laje(tipo, "L3").id
    planta.cancelar()
    janela.registro.executar("modelagem.abertura")
    assert janela._lancar_abertura([(7.0, 7.0), (7.5, 7.0), (7.5, 7.5), (7.0, 7.5)])
    assert tipo.aberturas[-1].tipo == "Shaft"


def test_radier_na_planta_de_fundacao(janela_planta):  # noqa: F811
    """Dois cantos (−1; −1) e (15; 11,5) na Fundação: laje maciça 16 × 12,5 m com a espessura do critério (0,40 m,
    hipótese D-392). Sobre ela, outro radier é recusado; na planta Tipo, também."""
    janela, planta, ed, tipo = janela_planta
    fund = _pav(ed, "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    n = len(fund.lajes)
    janela.registro.executar("lajes.radier")
    planta.ponto_escolhido((-1.0, -1.0))
    planta.ponto_escolhido((15.0, 11.5))
    r = fund.lajes[n]
    assert r.contorno == [(-1.0, -1.0), (15.0, -1.0), (15.0, 11.5), (-1.0, 11.5)]
    assert (r.tipo, r.espessura) == ("Maciça", 0.40)
    assert pg.area(r.contorno) == pytest.approx(16.0 * 12.5)
    with pytest.raises(cm.ComandoRecusado, match="sobre"):
        cmd.lancar_radier(ed, fund.id, (0.0, 0.0), (2.0, 2.0), 0.4, "L99")
    with pytest.raises(cm.ComandoRecusado, match="fundação"):
        cmd.lancar_radier(ed, tipo.id, (20.0, 20.0), (22.0, 22.0), 0.4, "L99")
    janela.pilha_desfazer.undo()
    assert len(fund.lajes) == n
