"""G.10 (DOC-12): folha «PERSPECTIVAS DA ESTRUTURA» (pedido do Eng. Rodrigo de 26/11/2026 23h20 Cuiabá, prancha 001
do escritório como referência) e o estilo das perspectivas (23h22: cores e realismo).

Oráculos por cálculo manual:
- Arranjo de quatro figuras de 20 × 40 m numa área de 500 × 700 mm, 15 mm entre elas, escala livre de 5 em 5:
  1 coluna: largura 20 000/500 = 40; altura 4·40 m em 700 − 3·15 = 655 mm → 160 000/655 = 244,3 → 1:245.
  2 colunas: largura 40 000/(500 − 15) = 82,5; altura 80 000/(700 − 15) = 116,8 → 1:120.
  3 colunas: largura 60 000/470 = 127,7; altura 80 000/685 = 116,8 → 1:130. 4 colunas: 80 000/455 = 175,8 → 1:180.
  A menor escala (figuras maiores) é a de 2 colunas, 1:120. Uma figura de 60 × 20 m: 60 000/500 = 120 → 1:120.
- A caixa de cada figura no documento é a extensão projetada do edifício na vista (mesma conta de
  `test_perspectiva`), em m: largura × 1000/N dá o tamanho no papel.
"""
import io
from dataclasses import replace

import pytest

from estructo import perspectiva as pv
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import perspectivas_folha as pf
from estructo.desenho import saida_folha as sf
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas
from tests.test_cena3d import _edificio


# o padrão (folha 001 do escritório) vem sem chamadas, pavimento isolado nem NOTA: estes testes partem da referência G.10
REF = pv.estilo_pre_definido(pv.REFERENCIA_G10)
CRIT_REF = CriteriosPranchas(estilo_perspectiva=REF.para_dict())


def test_arranjo_pela_menor_escala():
    assert pf.arranjo([(20.0, 40.0)] * 4, 500.0, 700.0) == (2, 120)
    # uma figura só, larga: uma coluna
    assert pf.arranjo([(60.0, 20.0)], 500.0, 700.0) == (1, 120)
    with pytest.raises(ValueError):
        pf.arranjo([(1.0, 1.0)] * 2, 10.0, 10.0, espaco_mm=20.0)


def test_documento_com_as_quatro_quinas_e_o_titulo():
    e = _edificio()
    doc = pf.documento(e, 500.0, 700.0, REF)
    assert dd.validar(doc) == []
    assert pf.e_perspectiva(doc) and doc.tipo == "perspectiva"
    figs = pf.figuras(doc)
    assert [f.vista for f in figs] == list(pv.VISTAS_PADRAO)
    pontos = pv.vertices_dos_prismas(pv.prismas_da_perspectiva(e))
    for f in figs:
        u0, v0, u1, v1 = pv.extensao_projetada(pontos, f.vista)
        x0, y0, x1, y1 = f.caixa
        assert (x1 - x0, y1 - y0) == pytest.approx((u1 - u0, v1 - v0))
    molduras = [o for o in doc.objetos if o.nivel == pf.NIVEL_MOLDURA]
    assert [o.id for o in molduras] == doc.aplicacao["objetos"] and len(molduras) == 4
    titulo = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.nivel == pf.NIVEL_TITULO]
    assert [t.texto for t in titulo] == [pf.TITULO]
    # o título acima das figuras, alinhado com a primeira (x = 0)
    assert titulo[0].pontos[0][0] == 0.0 and titulo[0].pontos[0][1] > max(f.caixa[3] for f in figs)
    # cabe na área pedida na escala escolhida
    c = dd.caixa(doc)
    assert (c[2] - c[0]) * 1000 / doc.escala <= 500.0 and (c[3] - c[1]) * 1000 / doc.escala <= 700.0
    # volta do dicionário igual (o documento mora no projeto)
    assert pf.figuras(dd.de_dict(dd.para_dict(doc))) == figs


def _projeto():
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    return projeto, ed


def _gerar(projeto, ed, criterios=None):
    r = gf.gerar(ed, {gf.PERSPECTIVAS}, criterios=criterios)
    for f in r.novas:
        ed.folhas.append(f)
    cm.aplicar(ed, r.diferenca)
    return r


def test_gerar_detalhamento_cria_a_folha_de_perspectivas_uma_vez():
    projeto, ed = _projeto()
    assert (gf.PERSPECTIVAS, "Perspectivas da estrutura") in gf.CATEGORIAS
    r = _gerar(projeto, ed, CRIT_REF)
    assert len(r.novas) == 1 and r.novas[0].conteudo == "Perspectivas"
    folha = r.novas[0]
    vistas = fl.vistas_da_folha(ed, folha.id)
    nomes = sorted(d.nome for d in ed.documentos if d.id in {v.documento_id for v in vistas})
    # G.10b2: a perspectiva isolada do pavimento (automático: o Térreo), no alto da coluna do carimbo
    # 28/11/2026: cada perspectiva e o título são desenhos próprios (arrastar e trocar a escala de cada um)
    assert nomes == ["Nota das perspectivas", "Perspectiva do pavimento Térreo", "Perspectiva frontal direita",
                     "Perspectiva frontal esquerda", "Perspectiva posterior direita",
                     "Perspectiva posterior esquerda", "Título - Perspectivas da estrutura"]
    assert fl.conflitos_da_folha(ed, folha) == [] and fl.fora_do_papel(ed, folha) == []
    # perspectivas encostadas no alto à esquerda da área útil (o conjunto)
    p = fl.papel_da_folha(folha)
    docs = {d.id: d for d in ed.documentos}
    partes = [v for v in vistas if docs[v.documento_id].nome.startswith(("Perspectiva ", "Título"))
              and "pavimento" not in docs[v.documento_id].nome]
    assert len({v.escala for v in partes}) == 1
    x0 = min(fl.caixa_no_papel(v, docs[v.documento_id])[0] for v in partes)
    assert x0 == pytest.approx(p.moldura[0] + CriteriosPranchas().afastamento_moldura)
    # gerar de novo não repete a folha
    assert _gerar(projeto, ed, CRIT_REF).novas == []


@pytest.fixture
def renderizador_falso():
    """Um PNG cinza do tamanho pedido, no lugar do VTK (o teste não depende de OpenGL)."""
    from PIL import Image
    pedidos = []

    def falso(prismas, vista, estilo, largura, altura, elevacao, extensao):
        pedidos.append((vista, estilo.estilo, largura, altura))
        buf = io.BytesIO()
        Image.new("RGB", (largura, altura), (200, 190, 170)).save(buf, "PNG")
        return buf.getvalue()
    antes = pv._renderizador
    pv.registrar_renderizador(falso)
    yield pedidos
    pv.registrar_renderizador(antes)


def test_imagens_no_dxf_e_no_pdf(tmp_path, renderizador_falso):
    projeto, ed = _projeto()
    realista = replace(pv.estilo_pre_definido("Realista"), pavimento_isolado="Automático", bloco_viewer=False)
    c = CriteriosPranchas(estilo_perspectiva=realista.para_dict())
    folha = _gerar(projeto, ed, c).novas[0]
    caminho = tmp_path / "PER.dxf"
    dxf = sf.exportar_dxf(projeto, ed, folha, caminho, c)
    imagens = [e for e in dxf.modelspace() if e.dxftype() == "IMAGE"]
    assert len(imagens) == 5                    # as quatro quinas e o pavimento isolado (G.10b2)
    # G.10b1: as imagens embaixo de tudo na ordem de desenho (as chamadas que entram na figura ficam por cima)
    ordem = dict(dxf.modelspace().get_redraw_order())
    chave = {e.dxf.handle: int(ordem.get(e.dxf.handle, e.dxf.handle), 16) for e in dxf.modelspace()}
    outros = [chave[e.dxf.handle] for e in dxf.modelspace() if e.dxftype() != "IMAGE"]
    assert max(chave[i.dxf.handle] for i in imagens) < min(outros)
    # na resolução do estilo (300 dpi): pixels = mm de papel / 25,4 · 300
    assert {p[1] for p in renderizador_falso} == {"Realista"}
    doc = next(d for d in ed.documentos if pf.e_perspectiva(d) and pf.figuras(d))
    f0 = pf.figuras(doc)[0]
    lmm = (f0.caixa[2] - f0.caixa[0]) * 1000 / doc.escala
    assert renderizador_falso[0][2] == pv.pixels(lmm, 300)
    # a imagem ocupa no papel a caixa da figura; as molduras não ficam no bloco da vista
    assert imagens[0].dxf.image_size.x == pytest.approx(renderizador_falso[0][2])
    for b in dxf.blocks:
        if b.name.startswith("VISTA_"):
            assert not [e for e in b if e.dxftype() == "LWPOLYLINE"]
    # os PNGs vão para a pasta do DXF e o DXF aponta para eles pelo nome
    for d in dxf.objects.query("IMAGEDEF"):
        assert (tmp_path / d.dxf.filename).exists()
    pdf = tmp_path / "PER.pdf"
    sf.exportar_pdf(projeto, ed, folha, pdf, c)
    assert pdf.stat().st_size > 20_000 and pdf.read_bytes().count(b"/Subtype /Image") >= 5


def test_sem_renderizador_a_moldura_fica_com_o_nome(tmp_path, monkeypatch):
    projeto, ed = _projeto()
    folha = _gerar(projeto, ed).novas[0]
    monkeypatch.setattr(pv, "renderizador", lambda: None)
    # 28/11/2026: uma perspectiva por documento; as quatro gerais, cada uma com a moldura e o nome dela
    gerais = [d for d in ed.documentos if pf.figuras(d) and "pavimento" not in d.nome]
    assert len(gerais) == 4
    textos = []
    for doc in gerais:
        origem = sf.dxf_da_vista(doc, edificio=ed)
        textos += [e.dxf.text for e in origem.modelspace() if e.dxftype() == "TEXT"]
        assert not [e for e in origem.modelspace() if e.dxftype() == "IMAGE"]
        assert len([e for e in origem.modelspace() if e.dxftype() == "LWPOLYLINE"]) == 1
    assert "PERSPECTIVA FRONTAL ESQUERDA" in textos
    sf.exportar_dxf(projeto, ed, folha, tmp_path / "x.dxf")            # emite sem imagem, sem erro


def test_estilo_nos_criterios_validado():
    assert validar_criterios_pranchas(CriteriosPranchas()) == []
    bom = CriteriosPranchas(estilo_perspectiva=pv.estilo_pre_definido("Realista").para_dict())
    assert validar_criterios_pranchas(bom) == []
    ruim = CriteriosPranchas(estilo_perspectiva={"estilo": "Aquarela"})
    assert [c for c, _ in validar_criterios_pranchas(ruim)] == ["estilo_perspectiva"]
    # o estilo dos critérios vale para a folha já montada; sem ele, o do documento
    doc = pf.documento(_edificio(), 500.0, 700.0, pv.estilo_pre_definido("Esquemático"))
    assert pf.estilo_do_documento(doc, bom).estilo == "Realista"
    assert pf.estilo_do_documento(doc, CriteriosPranchas()).estilo == "Esquemático"


def test_cada_perspectiva_se_move_e_troca_de_escala_sozinha():
    """Pedido de 28/11/2026 15h30 Cuiabá: mover as vistas 3D na prancha e trocar a escala de cada uma.
    Oráculo: conta à mão no papel. Escala 1:N → 1:2N: a imagem fica com metade do tamanho no papel (mm = m·1000/N)
    e o texto da chamada com a mesma altura impressa (altura em mm do papel, na escala do documento)."""
    from estructo.modelo import comandos as cm2
    projeto, ed = _projeto()
    folha = _gerar(projeto, ed).novas[0]
    docs = {d.id: d for d in ed.documentos}
    vistas = {docs[v.documento_id].nome: v for v in fl.vistas_da_folha(ed, folha.id)}
    v = vistas["Perspectiva frontal esquerda"]
    doc = docs[v.documento_id]
    largura = (pf.figuras(doc)[0].caixa[2] - pf.figuras(doc)[0].caixa[0]) * 1000.0 / v.escala
    alturas = [o.anotacao.altura_texto for o in doc.objetos if o.anotacao is not None]
    n = v.escala
    cm2.aplicar(ed, pf.trocar_escala(ed, v.id, 2 * n))
    v2 = next(x for x in ed.vistas_folha if x.id == v.id)
    assert v2.escala == 2 * n and doc.escala == 2 * n
    assert (pf.figuras(doc)[0].caixa[2] - pf.figuras(doc)[0].caixa[0]) * 1000.0 / v2.escala == \
        pytest.approx(largura / 2)
    assert [o.anotacao.altura_texto for o in doc.objetos if o.anotacao is not None] == alturas
    # só ela mudou: as outras perspectivas ficam na escala de antes
    assert {x.escala for k, x in vistas.items() if k.startswith("Perspectiva ") and k != "Perspectiva frontal esquerda"
            and "pavimento" not in k} == {n}
    # mover: a vista anda sozinha; a imagem de uma sobre a da outra é conflito, a chamada passando não
    w = vistas["Perspectiva frontal direita"]
    cw = fl.caixa_no_papel(w, docs[w.documento_id])
    cm2.aplicar(ed, fl.alterar_vista(ed, w.id, posicao=(w.posicao[0] + 10.0, w.posicao[1])))
    assert fl.caixa_no_papel(next(x for x in ed.vistas_folha if x.id == w.id), docs[w.documento_id])[0] == \
        pytest.approx(cw[0] + 10.0)
    alvo = next(x for x in ed.vistas_folha if x.id == v.id)
    assert fl.conflitos_da_posicao(ed, folha, w.id, alvo.posicao)        # em cima da outra: conflito


def test_chamada_desenhada_a_mao_igual_as_da_folha():
    """Pedido de 28/11/2026 15h31 Cuiabá: «adicionar linhas de chamada». A chamada nova no documento da perspectiva
    sai como as automáticas: linha sem seta com ponto na ponta e a altura de texto do estilo."""
    from estructo.desenho import ferramentas_anotacao as fa
    projeto, ed = _projeto()
    _gerar(projeto, ed, CRIT_REF)
    doc = next(d for d in ed.documentos if d.nome == "Perspectiva frontal esquerda")
    campos = pf.campos_da_chamada(doc)
    assert campos == {"terminacao": "Ponto", "altura_texto": pv.EstiloPerspectiva().altura_chamada}
    auto = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Chamada")
    assert (auto.terminacao, auto.altura_texto) == (campos["terminacao"], campos["altura_texto"])
    f = fa.TextoComChamada(nivel=pf.NIVEL_CHAMADAS, texto="PILAR DE CANTO", **campos)
    f.clicar(doc, [], (1.0, 1.0))
    dif = f.clicar(doc, [], (3.0, 2.0))
    nova = dif.criados[0].objeto.anotacao
    assert nova.tipo == "Chamada" and nova.texto == "PILAR DE CANTO" and nova.terminacao == "Ponto"
    assert nova.pontos == [(1.0, 1.0), (3.0, 2.0)]


def test_detalhe_ampliado_no_vazio_da_coluna_do_carimbo():
    """28/11/2026: com o pavimento isolado no alto da coluna do carimbo, o vazio entre ele e a NOTA recebe o detalhe
    ampliado (no exemplo, a moldura do reservatório na escala maior não cabe entre as quatro quinas). Oráculo: a
    imagem do detalhe no papel (posição da vista + (ponto − referência)·1000/escala) fica à direita da faixa das
    quatro quinas, dentro da coluna das notas; a folha não tem conflito."""
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    ed = projeto.edificios[0]
    folha = _gerar(projeto, ed, CRIT_REF).novas[0]
    p = fl.papel_da_folha(folha, CRIT_REF)
    coluna = p.reservas["notas"]
    docs = {d.id: d for d in ed.documentos}
    no_vazio = []
    for v in fl.vistas_da_folha(ed, folha.id):
        d = docs[v.documento_id]
        if not pf.e_perspectiva(d) or pf.e_titulo(d):
            continue
        k = 1000.0 / d.escala
        ref = fl._referencia(d)
        for f in pf.figuras(d):
            if f.recorte:
                x0 = v.posicao[0] + (f.caixa[0] - ref[0]) * k
                x1 = v.posicao[0] + (f.caixa[2] - ref[0]) * k
                if x0 >= coluna[0] - 1e-6 and x1 <= coluna[2] + 1e-6:
                    no_vazio.append(d.nome)
    assert no_vazio
    assert fl.conflitos_da_folha(ed, folha, CRIT_REF) == []
