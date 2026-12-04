"""Chamada de detalhe ampliado nas folhas (pedido do Eng. Rodrigo de 04/12/2026 18h58–19h04 Cuiabá).

Oráculos à mão:
- escala do ampliado com a ampliação 2 (critério): 1:50 → 1:25; 1:75 → 37,5, a usual abaixo é 1:25; 1:100 → 1:50;
  1:20 → 1:10; ampliação 4 em 1:50 → 12,5 → 1:10;
- região de (1,0; 0,5) a (2,0; 1,0) m a 1:25: 1000 × 500 mm do modelo / 25 = 40 × 20 mm de papel;
- o título «DETALHE 1» (4 mm) fica 4 + 4 = 8 mm de papel abaixo da região: y = 0,5 − 8 × 25/1000 = 0,30 m;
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
    a = ch.documento_ampliado(_original(), (1.0, 0.5, 2.0, 1.0), 25, 1)
    assert a.tipo == "ampliado_armaduras" and a.escala == 25 and ch.e_ampliado(a) and ch.numero(a) == 1
    assert not any(o.ferro is not None for o in a.objetos)                   # nada de ferro em duplicidade
    limite = a.objetos[0].primitiva
    assert limite.fechada and limite.pontos == [(1.0, 0.5), (2.0, 0.5), (2.0, 1.0), (1.0, 1.0)]
    textos = {o.anotacao.texto: o for o in a.objetos if o.anotacao is not None}
    t = textos["DETALHE 1"]
    assert t.nivel == ch.NIVEL_TITULO and t.anotacao.altura_texto == 4.0
    assert t.anotacao.pontos[0] == pytest.approx((1.0, 0.30))
    assert textos["ESCALA 1:25"].nivel == ch.NIVEL_ESCALA and textos["ESCALA 1:25"].anotacao.altura_texto == 2.0
    assert dd.validar(a) == []


def test_criar_chamada_um_desfazer_e_mesma_folha():
    projeto, ed, hist, doc, v = _projeto()
    dif = ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0))
    assert hist.executar(dif)
    amp = ed.documentos[-1]
    va = ed.vistas_folha[-1]
    assert ch.origem_id(amp) == doc.id and va.documento_id == amp.id and va.folha_id == v.folha_id
    assert va.escala == 25 and amp.nome == "Detalhe 1 (L1)"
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
    with pytest.raises(cm.ComandoRecusado, match="não cabe"):
        ch.criar_chamada(ed, v.id, (0.0, 0.0, 4.0, 2.0), escala=1)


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


def test_marca_no_original_e_na_emissao():
    import ezdxf  # noqa: F401
    from ezdxf import xclip

    from estructo.desenho import saida_folha as sf
    projeto, ed, hist, doc, v = _projeto()
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.5, 2.0, 1.0)))
    dxf = sf.dxf_da_vista(doc, edificio=ed)
    marcas = [e for e in dxf.modelspace() if e.dxftype() == "TEXT" and e.dxf.text == "DETALHE 1"]
    assert len(marcas) == 1 and marcas[0].dxf.height == pytest.approx(125.0)        # 2,5 mm a 1:50
    assert marcas[0].dxf.insert[1] > 1000.0                                          # acima da região, afastado
    retangulos = [e for e in dxf.modelspace() if e.dxftype() == "LWPOLYLINE" and
                  [tuple(p[:2]) for p in e.get_points()] == [(1000, 500), (2000, 500), (2000, 1000), (1000, 1000)]]
    assert len(retangulos) == 1
    # a folha emitida leva a planta com a marca e o ampliado recortado
    folha = sf.dxf_da_folha(projeto, ed, ed.folhas[0])
    textos = [e.dxf.text for b in folha.blocks for e in b if e.dxftype() == "TEXT"]
    assert "DETALHE 1" in textos and "ESCALA 1:25" in textos
    recortados = [e for b in folha.blocks for e in b if e.dxftype() == "INSERT" and xclip.XClip(e).has_clipping_path]
    assert len(recortados) == 1
