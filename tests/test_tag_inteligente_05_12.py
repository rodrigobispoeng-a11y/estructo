"""Tag inteligente (CD.2, pedido do Eng. Rodrigo de 04/12/2026 19h17–19h24 Cuiabá): clicar no pilar, na viga, na laje ou
no ferro insere a descrição dele, como a tag do Detalhe BIM da vista 3D.

Oráculos à mão:
- modelo `test_elementos_fisicos._modelo` (pavimento Tipo): P1 no ponto (0; 0), seção do lance 20 × 40 cm, que a planta
  escreve «20/40»; V1 de (0; 0) a (6; 0), seção padrão 14 × 40 cm, «14/40»; L1 com o contorno em L de (0; 0) a (6; 6),
  h = 12 cm, «h=12», e um furo quadrado de (1; 1) a (2; 2).
  · (0; 0) cai no P1 e no começo da V1 e da L1: vale o de cima, o pilar → «P1» / «20/40» (dimensão na 2ª linha também no pilar, pedido de 05/12/2026 04h20 UTC);
  · (1,5; 0) cai no eixo da V1, a 1,5 m do P1 (a seção dele tem no máximo 0,4 m) → «V1» / «14/40» (viga e laje com
    a dimensão na 2ª linha, pedido de 05/12/2026 03h09 UTC);
  · (2,5; 2,5) cai na L1, fora do furo → «L1» / «h=12»; (1,5; 1,5) cai no furo → nada; (10; 10) fora de tudo → nada.
- ferro N1 reto de (0,5; 0,5) a (3,5; 0,5), ø 10, 2 barras, desenho 1:50: o clique aceita até 3 mm de papel
  = 0,15 m do eixo; (2,0; 0,52) está a 0,02 m → N1, com a ponta da seta no eixo, (2,0; 0,5); a chamada do escritório
  é «quantidade N marca ø bitola C=comprimento»: 2 barras, 3,00 m = 300 cm → «2 N1 ø 10 C=300».
- ampliado da região (1,0; 0,0)–(3,0; 1,0) do mesmo desenho: (2,0; 0,52) está dentro e acha o N1 do original;
  (3,4; 0,5) está sobre o ferro, mas fora da região (x > 3,0) → nada.
"""
from __future__ import annotations

import pytest

from estructo.desenho import chamada_detalhe as ch
from estructo.desenho import comandos_documento as cdoc
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import folha as fl
from estructo.desenho import tag_inteligente as ti
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo.emissao import Folha


def _modelo():
    from tests.test_elementos_fisicos import _modelo as m
    from tests.test_elementos_fisicos import _pav
    e = m()
    return e, _pav(e, "Tipo")


def _doc_ferro(tipo="armadura_viga"):
    n1 = dd.ObjetoDesenho(ferro=Ferro(pontos=[(0.5, 0.5), (3.5, 0.5)], bitola=10.0, marca=1, quantidade=2),
                          conjunto="N1")
    forma = dd.ObjetoDesenho(primitiva=dt.Primitiva("Polilinha", [(0.0, 0.0), (4.0, 0.0), (4.0, 1.0), (0.0, 1.0)],
                                                    fechada=True))
    return dd.DocumentoDesenho(tipo=tipo, nome="V1", escala=50, objetos=[forma, n1])


def _planta(pavimento_id):
    import ezdxf

    from estructo.desenho import planta_folha as plf
    dxf = ezdxf.new("R2018")
    dxf.modelspace().add_line((0.0, 0.0), (6000.0, 6000.0))
    return plf.documento(plf.TIPO_PLANTA, "Planta de fôrmas — Tipo", dxf, 50, pavimento_id)


def _projeto(doc, edificio=None):
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    if edificio is None:
        from tests.test_elementos_fisicos import _edificio
        edificio = _edificio()
    ed = adicionar_edificio(projeto, edificio)
    ed.folhas.append(Folha("Detalhes", "Armação", "A1", fase="Liberado para obra"))
    hist = cm.Historico(projeto)
    hist.executar(fl.documento_no_projeto(ed, doc))
    hist.executar(fl.inserir_vista(ed, ed.folhas[0].id, doc.id, posicao=(100.0, 300.0)))
    return ed, hist, ed.vistas_folha[0]


@pytest.mark.parametrize("ponto, tipo, texto", [((0.0, 0.0), "Pilar", "P1\n20/40"), ((1.5, 0.0), "Viga", "V1\n14/40"),
                                                ((2.5, 2.5), "Laje", "L1\nh=12")])
def test_planta_reconhece_pilar_viga_e_laje(ponto, tipo, texto):
    e, tipo_pav = _modelo()
    r = ti.reconhecer(_planta(tipo_pav.id), ponto, e)
    assert r is not None and (r.tipo, r.texto) == (tipo, texto)
    assert r.ponta == pytest.approx(ponto) and r.elemento_id and r.conjunto == ""


@pytest.mark.parametrize("ponto", [(1.5, 1.5), (10.0, 10.0)])
def test_planta_furo_e_vazio_nada(ponto):
    e, tipo_pav = _modelo()
    assert ti.reconhecer(_planta(tipo_pav.id), ponto, e) is None


def test_ferro_do_proprio_desenho():
    r = ti.reconhecer(_doc_ferro(), (2.0, 0.52))
    assert (r.tipo, r.texto, r.conjunto) == ("Ferro", "2 N1 ø 10 C=300", "N1")
    assert r.ponta == pytest.approx((2.0, 0.5))
    assert ti.reconhecer(_doc_ferro(), (2.0, 0.8)) is None       # 0,3 m do eixo, longe da forma: sem elemento


def test_ampliado_acha_o_ferro_do_original_so_na_regiao():
    doc = _doc_ferro()
    ed, hist, v = _projeto(doc)
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.0, 3.0, 1.0)))
    amp = ed.documentos[-1]
    assert ch.e_ampliado(amp) and not any(o.ferro is not None for o in amp.objetos)
    r = ti.reconhecer(amp, (2.0, 0.52), ed)
    assert (r.tipo, r.texto) == ("Ferro", "2 N1 ø 10 C=300")
    assert r.conjunto == ""                         # o ferro mora no original: a tag do ampliado não entra no conjunto
    assert ti.reconhecer(amp, (3.4, 0.5), ed) is None


def test_ampliado_da_planta_acha_o_elemento():
    e, tipo_pav = _modelo()
    planta = _planta(tipo_pav.id)
    ed, hist, v = _projeto(planta, e)
    hist.executar(ch.criar_chamada(ed, v.id, (-0.5, -0.5, 2.0, 1.0)))
    amp = ed.documentos[-1]
    assert ti.reconhecer(amp, (1.5, 0.0), ed).texto == "V1\n14/40"
    assert ti.reconhecer(amp, (0.0, 0.0), ed).texto == "P1\n20/40"
    assert ti.reconhecer(amp, (2.5, 2.5), ed) is None              # L1 existe ali, mas fora da região


def test_detalhe_do_elemento_pelo_traco():
    e, tipo_pav = _modelo()
    v1 = next(x for x in tipo_pav.vigas if x.nome == "V1")
    doc = _doc_ferro()
    doc.pavimento_id = tipo_pav.id
    doc.posicao_modelo = {"elementos": [{"id": v1.id, "x": 3.0, "y": 0.0, "angulo": 0.0, "z": 0.0}]}
    r = ti.reconhecer(doc, (4.0, 0.3), e)                          # no traço da forma (lado x = 4)
    assert (r.tipo, r.texto, r.elemento_id) == ("Viga", "V1\n14/40", v1.id)
    assert ti.reconhecer(doc, (2.0, 0.8), e) is None               # no meio, sem traço nem ferro perto
    assert ti.reconhecer(doc, (2.0, 0.52), e).tipo == "Ferro"      # o ferro vem antes do elemento


def test_ferramenta_dois_cliques_cria_a_chamada():
    e, tipo_pav = _modelo()
    doc = _planta(tipo_pav.id)
    f = fd.nova(ti.NOME, edificio=e)
    assert f.pedido.startswith("Clique no pilar")
    with pytest.raises(cdoc.ComandoRecusado):
        f.clicar(doc, [], (10.0, 10.0))
    assert not f.pontos
    assert f.clicar(doc, [], (1.5, 0.0)) is None and f.pedido == "Onde vai a descrição"
    with pytest.raises(cdoc.ComandoRecusado):                        # o texto não pode ficar na ponta
        f.clicar(doc, [], (1.5, 0.0))
    dif = f.clicar(doc, [], (2.5, -1.0))
    assert f.terminou
    tag = dif.criados[0].objeto.anotacao
    assert tag.tipo == "Chamada" and tag.texto == "V1\n14/40"
    assert tag.pontos == [pytest.approx((1.5, 0.0)), pytest.approx((2.5, -1.0))]


def test_ferramenta_tag_de_ferro_vai_ao_conjunto():
    doc = _doc_ferro()
    f = fd.nova(ti.NOME)
    f.clicar(doc, [], (2.0, 0.52))
    dif = f.clicar(doc, [], (2.5, 1.5))
    o = dif.criados[0].objeto
    assert o.conjunto == "N1" and o.anotacao.estilo == "tag" and o.anotacao.texto == "2 N1 ø 10 C=300"


def test_editor_tem_o_botao_e_passa_o_edificio(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.folha.edicao_documento import FERRAMENTA_DO_ID, ribbon_do_editor
    assert FERRAMENTA_DO_ID["tag_inteligente"] == ti.NOME
    r = ribbon_do_editor(tipo_documento="ampliado_formas")
    assert "editor.tag_inteligente" in r.botoes
    e, tipo_pav = _modelo()
    v = VistaDocumento(_planta(tipo_pav.id))
    qtbot.addWidget(v)
    v.edificio_perspectiva = e
    assert v.iniciar_ferramenta(ti.NOME)
    assert v.ferramenta.edificio is e


def test_quebra_de_linha_no_duplo_clique():
    """Pedido de 05/12/2026 00h41 UTC: texto numa linha, com a possibilidade de quebrar. O duplo clique em
    «V1 14/40» depois do «V1» desce «14/40» para a 2ª linha (a quebra cai no único espaço); de novo, junta."""
    from estructo.desenho.ferramentas_ferro import quebrar_tag_no_ponto
    e, tipo_pav = _modelo()
    doc = _planta(tipo_pav.id)
    f = fd.nova(ti.NOME, edificio=e)
    f.clicar(doc, [], (1.5, 0.0))
    o = f.clicar(doc, [], (2.5, -1.0)).criados[0].objeto
    doc.objetos.append(o)
    assert o.anotacao.estilo == "tag"
    assert o.anotacao.texto == "V1\n14/40"           # viga: a dimensão já sai na 2ª linha (05/12 03h09)
    dif = quebrar_tag_no_ponto(doc, o.id, (2.7, -1.1))  # duplo clique na 2ª linha: junta
    assert dif.alterados[0].depois.anotacao.texto == "V1 14/40"
    o.anotacao = dif.alterados[0].depois.anotacao
    assert quebrar_tag_no_ponto(doc, o.id, (2.7, -1.0)).alterados[0].depois.anotacao.texto == "V1\n14/40"


@pytest.mark.parametrize("onde, alinhar, x_texto", [((2.5, -1.0), "esquerda", 2.5 + (2.0 + 1.0) * 0.05),
                                                    ((0.5, -1.0), "direita", 0.5 - (2.0 + 1.0) * 0.05)])
def test_texto_alinhado_pelo_lado_da_chamada(onde, alinhar, x_texto):
    """Pedido de 05/12/2026 00h51 UTC: «alinhe à esquerda ou à direita, dependendo da orientação da linha de chamada».
    Chamada para a direita: as duas linhas começam no mesmo x, o fim do patamar (2 mm) mais a folga (1 mm), a 1:50
    = 0,15 m depois do ponto do texto; para a esquerda, as duas terminam 0,15 m antes dele. Nada de centrar."""
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho.ferramentas_ferro import FOLGA_CHAMADA_MM, PATAMAR_CHAMADA_MM
    assert (PATAMAR_CHAMADA_MM, FOLGA_CHAMADA_MM) == (2.0, 1.0)
    e, tipo_pav = _modelo()
    doc = _planta(tipo_pav.id)
    f = fd.nova(ti.NOME, edificio=e)
    f.clicar(doc, [], (1.5, 0.0))
    an = f.clicar(doc, [], onde).criados[0].objeto.anotacao
    an.texto = "V1\n14/40"
    linhas = dx.textos_da_chamada(an, 50)
    assert [t for t, _p, _a in linhas] == ["V1", "14/40"]
    assert {a for _t, _p, a in linhas} == {alinhar}
    assert [p[0] for _t, p, _a in linhas] == [pytest.approx(x_texto)] * 2


def test_tag_da_vista_3d_pelo_solido():
    """3D (comum a todos os editores, 05/12/2026): o sólido «<elemento>:<pavimento>:…» dá a descrição numa linha."""
    e, tipo_pav = _modelo()
    v1 = next(x for x in tipo_pav.vigas if x.nome == "V1")
    assert ti.descricao_do_solido(e, f"{v1.id}:{tipo_pav.id}:0:0") == "V1 14/40"
    assert ti.descricao_do_solido(e, "barra-solta") is None


def test_modelador_tem_a_tag_inteligente(qtbot):
    """Modelador: «Tag inteligente» na aba Desenho; o 1º clique no pilar, o 2º onde vai o texto; grava um texto com
    chamada de estilo «tag» com a descrição do pilar e a ponta no ponto clicado."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    p = next(x for x in ed.pilares if ti.elemento_na_planta(ed, tipo.id, (x.x, x.y)) is not None
             and ti.elemento_na_planta(ed, tipo.id, (x.x, x.y)).tipo == "Pilar")
    janela.registro.executar("desenho.tag_inteligente")
    planta.ponto_escolhido((p.x, p.y))
    planta.ponto_escolhido((p.x + 1.0, p.y + 1.0))
    d = tipo.desenhos[-1]
    assert (d.tipo, d.estilo) == ("Chamada", "tag") and d.texto.startswith(p.nome + "\n")
    assert d.pontos[0] == pytest.approx((p.x, p.y)) and d.pontos[1] == pytest.approx((p.x + 1.0, p.y + 1.0))
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_tag_na_viga_continua_reconhece_qualquer_vao():
    """MA.2: o pilar do meio corta a viga em dois contornos; no segundo vão a tag saía da laje."""
    from estructo.modelo import Edificio, Laje, Pavimento, Pilar, Viga
    from estructo.modelo.elementos import LancePilar
    pv = Pavimento("Tipo", 3.0, 3.0, "Tipo")
    e = Edificio("E", pavimentos=[Pavimento("Fundação", 0.0, 0.0, "Fundação"), pv])
    e.pilares = [Pilar(f"P{k}", x=x, y=0.0, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=pv.id,
                       lances=[LancePilar(pv.id)]) for k, x in enumerate((0.0, 5.0, 10.0), 1)]
    pv.vigas.append(Viga("V1", pontos=[(0.0, 0.0), (10.0, 0.0)]))
    pv.lajes.append(Laje("L1", contorno=[(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (0.0, 5.0)]))
    assert [ti.elemento_na_planta(e, pv.id, (x, 0.0)).tipo for x in (2.5, 7.5)] == ["Viga", "Viga"]
    assert ti.elemento_na_planta(e, pv.id, (7.5, 2.0)).tipo == "Laje"
