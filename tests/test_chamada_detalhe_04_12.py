"""Chamada de detalhe ampliado nas folhas (pedido do Eng. Rodrigo de 04/12/2026 18h58–19h04 Cuiabá).

Oráculos à mão:
- escala do ampliado com a ampliação 2 (critério): 1:50 → 1:25; 1:75 → 37,5, a usual abaixo é 1:25; 1:100 → 1:50;
  1:20 → 1:10; ampliação 4 em 1:50 → 12,5 → 1:10;
- região de (1,0; 0,5) a (2,0; 1,0) m a 1:25: 1000 × 500 mm do modelo / 25 = 40 × 20 mm de papel;
- título do escritório (imagens do Eng. Rodrigo de 04/12/2026 19h14–19h17): a 1:25, 1 mm = 0,025 m; círculo de raio
  6 mm = 0,15 m com o centro 5 mm + raio abaixo da região: (1,0 + 0,15; 0,5 − 0,125 − 0,15) = (1,15; 0,225);
  «DET. A - PILAR P6» (4 mm) a 1,5 mm à direita do círculo e 1,2 mm acima da linha: (1,3375; 0,255);
  «1:25» (2,5 mm) com a base 1,2 + 2,5 mm abaixo da linha: y = 0,225 − 0,0925 = 0,1325;
- hexágono da planta (13 × 10 mm, a 9 × 7 mm do canto) a 1:50: canto de cima à direita (2000, 1000) mm →
  centro (2000 + 450 + 325; 1000 + 350 + 250) = (2775, 1600); letra de 4 mm = 200 e folha de 2,5 mm = 125 mm do modelo;
- texto de 2,5 mm do original a 1:50 (125 mm do modelo) vale 62,5 mm do modelo no ampliado a 1:25 (2,5 mm impressos);
- vista do original 1:50 na posição (100, 300) mm com origem (0, 0): a região de 1 m de lado cai entre 100 + 20 = 120 e
  140 mm; o retângulo desenhado de (120, 310) a (140, 320) mm volta a (1,0; 0,5)–(2,0; 1,0) m
  (10 mm × 50 = 0,5 m).
"""
from __future__ import annotations

import pytest

from estructo.desenho import chamada_detalhe as ch
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import DesenhoPlanta
from estructo.modelo.emissao import Folha


def _original():
    objetos = [dd.ObjetoDesenho(primitiva=dt.Primitiva("Linha", [(0.0, 0.0), (4.0, 2.0)])),
               dd.ObjetoDesenho(primitiva=dt.Primitiva("Polilinha", [(0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.0, 2.0)],
                                                       fechada=True)),
               dd.ObjetoDesenho(anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.2, 0.7)], texto="V1 15x40",
                                                       altura_texto=2.5))]
    return dd.DocumentoDesenho(tipo="armadura_laje", nome="L1", escala=50, objetos=objetos)


def _projeto():
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Lajes", "Armação de lajes", "A1", fase="Liberado para obra"))
    hist = cm.Historico(projeto)
    doc = _original()
    hist.executar(fl.documento_no_projeto(ed, doc))
    hist.executar(fl.inserir_vista(ed, ed.folhas[0].id, doc.id, posicao=(100.0, 300.0)))
    return projeto, ed, hist, doc, ed.vistas_folha[0]


@pytest.mark.parametrize("n, fator, esperado", [(50, 2, 25), (75, 2, 25), (100, 2, 50), (20, 2, 10), (50, 4, 10),
                                                (3, 2, 1)])
def test_escala_ampliada(n, fator, esperado):
    assert ch.escala_ampliada(n, fator) == esperado


def test_regiao_do_papel_volta_ao_documento():
    _, ed, _, doc, v = _projeto()
    r = ch.regiao_do_papel(v, doc, (140.0, 320.0), (120.0, 310.0))      # cantos em qualquer ordem
    assert r == pytest.approx((1.0, 0.5, 2.0, 1.0))
    # o retângulo que passa da caixa do desenho é cortado nela (4 × 2 m)
    r = ch.regiao_do_papel(v, doc, (90.0, 290.0), (130.0, 400.0))
    assert r[0] == pytest.approx(0.0) and r[1] == pytest.approx(0.0) and r[3] <= 2.0 + 1e-9


def test_documento_ampliado_limite_titulo_e_escala():
    a = ch.documento_ampliado(_original(), (1.0, 0.5, 2.0, 1.0), 25, 1, "pilar  p6", "006")
    assert a.tipo == "ampliado_armaduras" and a.escala == 25 and ch.e_ampliado(a) and ch.numero(a) == 1
    assert not any(o.ferro is not None for o in a.objetos)                   # nada de ferro em duplicidade
    limite = a.objetos[0].primitiva
    assert limite.fechada and limite.pontos == [(1.0, 0.5), (2.0, 0.5), (2.0, 1.0), (1.0, 1.0)]
    circ = next(o.primitiva for o in a.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo")
    assert circ.pontos[0] == pytest.approx((1.15, 0.225)) and circ.raio == pytest.approx(0.15)
    textos = {o.anotacao.texto: o for o in a.objetos if o.anotacao is not None}
    t = textos["DET. A - PILAR P6"]
    assert t.nivel == ch.NIVEL_TITULO and t.anotacao.altura_texto == 4.0
    assert t.anotacao.pontos[0] == pytest.approx((1.3375, 0.255))
    e = textos["1:25"]
    assert e.nivel == ch.NIVEL_ESCALA and e.anotacao.altura_texto == 2.5
    assert e.anotacao.pontos[0][1] == pytest.approx(0.1325)
    assert textos["A"].nivel == ch.NIVEL_TITULO and textos["006"].nivel == ch.NIVEL_ESCALA
    assert dd.validar(a) == []
    assert ch.titulo(1) == "DET. A" and ch.letra(26) == "Z" and ch.letra(27) == "AA"


def test_criar_chamada_um_desfazer_e_mesma_folha():
    projeto, ed, hist, doc, v = _projeto()
    dif = ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0))
    assert hist.executar(dif)
    amp = ed.documentos[-1]
    va = ed.vistas_folha[-1]
    assert ch.origem_id(amp) == doc.id and va.documento_id == amp.id and va.folha_id == v.folha_id
    assert va.escala == 25 and amp.nome == "Det. A (L1)"
    assert fl.problemas_da_folha(ed, ed.folhas[0]) == []                 # lugar livre: sem sobrepor nada
    caixa = fl.caixa_no_papel(va, amp)
    assert caixa[2] - caixa[0] == pytest.approx(40.0)                     # 1 m a 1:25
    # a segunda chamada ganha o número 2
    assert hist.executar(ch.criar_chamada(ed, v.id, (2.5, 1.0, 3.5, 1.8)))
    assert [ch.numero(d) for d in ch.ampliados_de(ed, doc.id)] == [1, 2]
    hist.desfazer()
    hist.desfazer()
    assert len(ed.documentos) == 1 and len(ed.vistas_folha) == 1


def test_criar_chamada_recusas():
    _, ed, hist, doc, v = _projeto()
    with pytest.raises(cm.ComandoRecusado, match="pequena"):
        ch.criar_chamada(ed, v.id, (1.0, 0.5, 1.1, 1.0))                   # 0,1 m a 1:50 = 2 mm
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    va = ed.vistas_folha[-1]
    with pytest.raises(cm.ComandoRecusado, match="já é um detalhe ampliado"):
        ch.criar_chamada(ed, va.id, (1.0, 0.5, 2.0, 1.0))
    # sem lugar (4 m a 1:1 = 4000 mm): fica fora do papel, à direita, e a folha acusa o conflito
    dif = ch.criar_chamada(ed, v.id, (0.0, 0.0, 4.0, 2.0), escala=1)
    assert dif.descricao.endswith(ch.FORA_DA_FOLHA)
    hist.executar(dif)
    assert ed.vistas_folha[-1].posicao[0] == pytest.approx(841.0 + 20.0)       # A1 + espaçamento dos critérios
    assert ed.vistas_folha[-1].id in fl.vistas_em_conflito(ed, ed.folhas[0])


def test_dxf_do_ampliado_recorta_o_original_e_mantem_o_texto_impresso():
    from ezdxf import xclip

    from estructo.desenho import saida_folha as sf
    _, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    amp = ed.documentos[-1]
    dxf = sf.dxf_da_vista(amp, edificio=ed)
    ins = [e for e in dxf.modelspace() if e.dxftype() == "INSERT"]
    assert len(ins) == 1
    clip = xclip.XClip(ins[0])
    assert clip.has_clipping_path
    caminho = [tuple(round(c, 6) for c in p) for p in clip.get_block_clipping_path().vertices]
    assert (1000.0, 500.0) in caminho and (2000.0, 1000.0) in caminho
    textos = [e for e in dxf.blocks[ins[0].dxf.name] if e.dxftype() == "TEXT"]
    assert [t.dxf.text for t in textos] == ["V1 15x40"]
    assert textos[0].dxf.height == pytest.approx(62.5)                     # 2,5 mm impressos a 1:25
    # vivo: o original muda, o ampliado muda junto (sem refazer a chamada)
    novo = list(doc.objetos) + [dd.ObjetoDesenho(anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.5, 0.8)],
                                                                        texto="NOVO", altura_texto=2.5))]
    hist.executar(cm.alterar(ed, doc.id, objetos=novo))
    dxf = sf.dxf_da_vista(amp, edificio=ed)
    bloco = dxf.blocks[[e for e in dxf.modelspace() if e.dxftype() == "INSERT"][0].dxf.name]
    assert "NOVO" in [t.dxf.text for t in bloco if t.dxftype() == "TEXT"]
    assert ch.assinatura(amp, ed) != ()


def _textos(dxf, layout=None):
    return [e for e in (layout if layout is not None else dxf.modelspace()) if e.dxftype() == "TEXT"]


def _so_uma_linha_acima_a_direita(ed, hist, doc):
    # o original só com um traço curto dentro da região e um traço em y = 1,6 m de x = 2,3 a 3,3 m, que passa no
    # hexágono de cima à direita (y de 1350 a 1850 mm, x de 2450 a 3100): o hexágono vai para cima à esquerda,
    # centro (1000 − 450 − 325; 1600) = (225, 1600)
    objetos = [dd.ObjetoDesenho(primitiva=dt.Primitiva("Linha", [(1.2, 0.6), (1.4, 0.6)])),
               dd.ObjetoDesenho(primitiva=dt.Primitiva("Linha", [(2.3, 1.6), (3.3, 1.6)]))]
    hist.executar(cm.alterar(ed, doc.id, objetos=objetos))


def test_marca_no_original_e_na_emissao():
    from ezdxf import xclip

    from estructo.desenho import saida_folha as sf
    projeto, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    dxf = sf.dxf_da_vista(doc, edificio=ed)
    retangulos = [e for e in dxf.modelspace() if e.dxftype() == "LWPOLYLINE" and
                  [tuple(p[:2]) for p in e.get_points()] == [(1000, 500), (2000, 500), (2000, 1000), (1000, 1000)]]
    assert len(retangulos) == 1
    # tracejado pelo critério (pedido de 04/12/2026 19h38), padrão de papel levado ao modelo pela escala 1:50
    assert retangulos[0].dxf.linetype == "CHAMADA_DASHED" and retangulos[0].dxf.ltscale == pytest.approx(50.0)
    assert dxf.linetypes.get("CHAMADA_DASHED").pattern_tags.tags[2].value == pytest.approx(4.0)     # 2,5 + 1,5 mm
    hexagonos = [e for e in dxf.modelspace() if e.dxftype() == "LWPOLYLINE" and len(e) == 6]
    assert len(hexagonos) == 1
    setas = [e for e in dxf.modelspace() if e.dxftype() == "SOLID"]
    assert len(setas) == 1 and (2000.0, 1000.0) in [tuple(round(c, 6) for c in p)[:2] for p in setas[0].vertices()]
    textos = {t.dxf.text: t for t in _textos(dxf)}
    assert textos["A"].dxf.height == pytest.approx(200.0) and textos["001"].dxf.height == pytest.approx(125.0)
    # a folha emitida leva a planta com a marca e o ampliado recortado
    folha = sf.dxf_da_folha(projeto, ed, ed.folhas[0])
    # só os blocos das vistas: o carimbo também escreve «001» (número da folha)
    textos = [e.dxf.text for b in folha.blocks if b.name.upper().startswith("VISTA") for e in b
              if e.dxftype() == "TEXT"]
    assert "DET. A" in textos and "1:25" in textos and textos.count("001") == 2
    recortados = [e for b in folha.blocks for e in b if e.dxftype() == "INSERT" and xclip.XClip(e).has_clipping_path]
    assert len(recortados) == 1


def test_hexagono_desvia_das_linhas():
    from estructo.desenho import saida_folha as sf
    _, ed, hist, doc, v = _projeto()
    _so_uma_linha_acima_a_direita(ed, hist, doc)
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    doc = next(d for d in ed.documentos if d.id == doc.id)
    dxf = sf.dxf_da_vista(doc, edificio=ed)
    hexa = next(e for e in dxf.modelspace() if e.dxftype() == "LWPOLYLINE" and len(e) == 6)
    xs = [p[0] for p in hexa.get_points()]
    ys = [p[1] for p in hexa.get_points()]
    assert (min(xs) + max(xs)) / 2 == pytest.approx(225.0) and (min(ys) + max(ys)) / 2 == pytest.approx(1600.0)


def test_numero_da_folha_segue_a_folha_do_ampliado():
    from estructo.desenho import saida_folha as sf
    _, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    amp = ed.documentos[-1]
    ed.folhas.insert(0, Folha("Outra", "Armação de lajes", "A1"))       # a folha do detalhe passa a ser a 002
    assert "002" in [t.dxf.text for t in _textos(sf.dxf_da_vista(amp, edificio=ed))]
    assert "002" in [t.dxf.text for t in _textos(sf.dxf_da_vista(doc, edificio=ed))]


def test_descricao_editada():
    _, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0), desc="pilar p6"))
    va = ed.vistas_folha[-1]
    amp = ed.documentos[-1]
    assert any(o.anotacao is not None and o.anotacao.texto == "DET. A - PILAR P6" for o in amp.objetos)
    hist.executar(ch.alterar_chamada(ed, va.id, desc="encontro V2 x V5"))
    amp = ed.documentos[-1]
    assert ch.descricao(amp) == "encontro V2 x V5"
    assert any(o.anotacao is not None and o.anotacao.texto == "DET. A - ENCONTRO V2 X V5" for o in amp.objetos)
    assert next(x for x in ed.vistas_folha if x.id == va.id).escala == 25


def test_trocar_escala_do_ampliado_refaz_o_titulo_e_mantem_as_anotacoes():
    _, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    amp, va = ed.documentos[-1], ed.vistas_folha[-1]
    nota = dd.ObjetoDesenho(ch.NIVEL_ANOTACOES, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.1, 0.6)],
                                                                         texto="VER NOTA 3", altura_texto=2.5))
    hist.executar(cm.alterar(ed, amp.id, objetos=list(amp.objetos) + [nota]))
    hist.executar(ch.trocar_escala(ed, va.id, 20))
    amp = next(d for d in ed.documentos if d.id == amp.id)
    textos = {o.anotacao.texto: o.anotacao for o in amp.objetos if o.anotacao is not None}
    assert amp.escala == 20 and "1:20" in textos and "1:25" not in textos
    # a 1:20: centro do círculo 0,5 − (5 + 6) × 0,020 = 0,28; o título 1,2 mm acima: 0,304
    assert textos["DET. A"].pontos[0][1] == pytest.approx(0.304)
    assert textos["VER NOTA 3"].altura_texto == 2.5
    assert next(x for x in ed.vistas_folha if x.id == va.id).escala == 20
    hist.desfazer()
    assert next(d for d in ed.documentos if d.id == amp.id).escala == 25


def test_aviso_quando_o_original_sai_do_projeto():
    _, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    ed.vistas_folha.remove(v)
    ed.documentos.remove(doc)
    assert any("desenho de origem" in a for a in fl.problemas_da_folha(ed, ed.folhas[0]))
    assert ch.avisos(ed)


def test_primitivas_do_recorte_para_os_snaps():
    # o original tem a diagonal (0,0)–(4,2) e o retângulo 4 × 2; a região (1,0; 0,5)–(2,0; 1,0) toca a diagonal
    # (em x = 1..2 ela vai de y = 0,5 a 1,0) e não toca o retângulo (as arestas ficam em x = 0 e 4, y = 0 e 2)
    _, ed, hist, doc, v = _projeto()
    prims = ch.primitivas_do_recorte(doc, (1.0, 0.5, 2.0, 1.0))
    assert len(prims) == 1 and prims[0].tipo == "Linha"
    assert prims[0].pontos == [pytest.approx((0.0, 0.0)), pytest.approx((4.0, 2.0))]


def test_cruzamentos_e_linha_de_ruptura_a_mao():
    """Linha de interrupção (pedido de 04/12/2026 19h37: «linhas de interrupção cinza médio»; NBR 8403 ruptura longa).
    Limite 100 × 100 mm do modelo; a reta y = 50 atravessa só o lado direito (a ponta em x = 0 encosta no lado
    esquerdo e não conta); a reta x = 50 de y = −10 a 10 atravessa o de baixo; a que corre sobre o lado não conta.
    Com k = 1: zigue-zague de 4 de largura e 2,5 para cada lado, centrado em 50: no lado de baixo (para a direita,
    normal para baixo) os pontos (48, 0), (50 − 4/6, −2,5), (50 + 4/6, 2,5), (52, 0)."""
    segs = [((0.0, 50.0), (200.0, 50.0)), ((50.0, -10.0), (50.0, 10.0)), ((0.0, 0.0), (100.0, 0.0))]
    cr = ch.cruzamentos_do_limite(segs, (0.0, 0.0, 100.0, 100.0))
    assert cr == {"baixo": [50.0], "direita": [50.0], "cima": [], "esquerda": []}
    pts = ch.linha_de_ruptura((0.0, 0.0, 100.0, 100.0), {"baixo": [50.0]}, 1.0)
    esperado = [(0, 0), (48, 0), (50 - 4 / 6, -2.5), (50 + 4 / 6, 2.5), (52, 0), (100, 0), (100, 100), (0, 100)]
    assert pts == [pytest.approx(p) for p in esperado]
    # no lado de cima (volta para a esquerda, normal para cima) o zigue-zague sobe primeiro: (52, 100), (50,67; 102,5)
    pts = ch.linha_de_ruptura((0.0, 0.0, 100.0, 100.0), {"cima": [50.0]}, 1.0)
    assert pts[3:7] == [pytest.approx(p) for p in [(52, 100), (50 + 4 / 6, 102.5), (50 - 4 / 6, 97.5), (48, 100)]]
    # dois cruzamentos a 10 (≤ 15 mm de papel) ganham um zigue-zague só, no meio deles
    pts = ch.linha_de_ruptura((0.0, 0.0, 100.0, 100.0), {"baixo": [40.0, 50.0]}, 1.0)
    assert len(pts) == 8 and pts[1] == pytest.approx((43.0, 0.0))


def test_ampliado_com_linha_de_interrupcao_cinza():
    """Região (1,5; 0,5)–(2,5; 1,0) m: a diagonal y = x/2 do original atravessa o lado esquerdo em y = 0,75 m e o de
    cima em x = 2,0 m. A 1:25 (k = 25): zigue-zague de 100 × 62,5 mm do modelo; no lado esquerdo (descendo, normal
    para fora = −x) os pontos (1500, 800), (1437,5; 766,67), (1562,5; 733,33), (1500, 700)."""
    from estructo.desenho import saida_folha as sf
    _, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.5, 0.5, 2.5, 1.0)))
    amp = ed.documentos[-1]
    dxf = sf.dxf_da_vista(amp, edificio=ed)
    polis = [e for e in dxf.modelspace() if e.dxftype() == "LWPOLYLINE"]
    retangulo = [(1500, 500), (2500, 500), (2500, 1000), (1500, 1000)]
    assert not any([tuple(round(c, 6) for c in p[:2]) for p in e.get_points()] == retangulo for e in polis)
    cinzas = [e for e in polis if e.dxf.color == ch.COR_RUPTURA]
    assert len(cinzas) == 1 and cinzas[0].closed and len(cinzas[0]) == 12
    assert cinzas[0].dxf.layer == ch.CAMADA_RUPTURA and sf.colorida(cinzas[0], "FERRO")   # sai cinza no PDF e na tela
    pts = [tuple(p[:2]) for p in cinzas[0].get_points()]
    for p in [(1500, 800), (1437.5, 750 + 50 / 3), (1562.5, 750 - 50 / 3), (1500, 700), (2050, 1000), (1950, 1000)]:
        assert any(q == pytest.approx(p) for q in pts), p
    # o recorte do original segue a mesma linha (pedido de 04/12/2026 20h10)
    from ezdxf import xclip
    ins = next(e for e in dxf.modelspace() if e.dxftype() == "INSERT")
    caminho = [(p.x, p.y) for p in xclip.XClip(ins).get_block_clipping_path().vertices]
    assert len(caminho) == 12 and all(any(q == pytest.approx(p) for q in pts) for p in caminho)


def test_ltscale_do_tracejado_com_ltscale_global():
    """A planta da tela vem com $LTSCALE 500 (1:50 em cm, como o TQS): o retângulo a 1:50 leva 50/500 = 0,1 na vista
    (padrão de 4 mm × 0,1 × 500 = 200 mm do modelo = 4 mm de papel) e, no bloco da folha ($LTSCALE 1), 0,1 × 500 = 50."""
    import ezdxf
    origem = ezdxf.new()
    origem.header["$LTSCALE"] = 500.0
    t = ch.tipo_de_linha(origem, "Tracejada")
    e = origem.modelspace().add_lwpolyline([(0, 0), (1000, 0)], dxfattribs={"linetype": t,
                                                                           "ltscale": 50 / ch._ltscale_global(origem)})
    assert e.dxf.ltscale == pytest.approx(0.1)
    folha = ezdxf.new()
    bloco = folha.blocks.new("VISTA")
    bloco.add_lwpolyline([(0, 0), (1000, 0)], dxfattribs={"linetype": "CHAMADA_DASHED", "ltscale": 0.1})
    ch.ltscale_na_folha(origem, bloco)
    assert next(iter(bloco)).dxf.ltscale == pytest.approx(50.0)


def test_rotulo_do_original_se_aproxima_no_ampliado():
    """Pedido de 04/12/2026 20h10: título e dimensão do elemento juntos no ampliado como na planta. Original 1:50:
    «P6» (3,2 mm = 160 mm do modelo) em (1000, 800) e «30/60» (2,4 mm = 120) em (1000, 621,3), a 178,7 mm (3,57 mm
    de papel) do título. No ampliado 1:25 (fator 0,5): alturas 80 e 60, e o «30/60» a 89,35 mm do título
    (os mesmos 3,57 mm de papel), em (1000, 710,65); o «L1» longe, sozinho, fica onde estava."""
    import ezdxf
    dxf = ezdxf.new()
    msp = dxf.modelspace()
    p6 = msp.add_text("P6", height=160.0, dxfattribs={"insert": (1000.0, 800.0)})
    dim = msp.add_text("30/60", height=120.0, dxfattribs={"insert": (1000.0, 621.3)})
    l1 = msp.add_text("L1", height=160.0, dxfattribs={"insert": (3000.0, 800.0)})
    ch._textos_na_escala(dxf, 0.5, (0.0, 0.0, 4000.0, 2000.0))
    assert p6.dxf.height == pytest.approx(80.0) and dim.dxf.height == pytest.approx(60.0)
    assert tuple(p6.dxf.insert)[:2] == pytest.approx((1000.0, 800.0))
    assert tuple(dim.dxf.insert)[:2] == pytest.approx((1000.0, 710.65))
    assert tuple(l1.dxf.insert)[:2] == pytest.approx((3000.0, 800.0))
