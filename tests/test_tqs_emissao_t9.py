"""T.9: emissão dos detalhes importados do TQS como os nativos (PLANEJAMENTO 13.8, riscos R15 e R16).

- A importação grava a assinatura da fôrma de cada elemento com armadura do TQS (`tqs.forma_importada.registrar`).
- Fôrma alterada depois: o detalhe importado fica marcado ⚠ (na árvore logo, e no Detalhar), o Detalhar não põe a
  armadura do TQS na fôrma nova sozinho; «Manter a armadura do TQS na fôrma nova» grava a fôrma de agora e o próximo
  Detalhar refaz; a emissão avisa (e a tela pede confirmação).
- Origem «TQS» na tabela da prancha (título «B1   (TQS)» e a legenda sob a tabela) e no memorial (pendência).
- O detalhe importado entra nas folhas como o nativo: puxar por pavimento, relação e resumo, lista de emissão.

Dados sintéticos com os números do B1 do Mod-Padrão (`test_tqs_armadura_blocos.DADOS`, `test_tqs_blocos_ldf`);
nenhum arquivo do TQS no repositório. Oráculos à mão (abaixo, em cada teste): a assinatura muda com 1 mm de geometria
e não muda com 0,01 mm nem com campos que não são da fôrma; o desenho do detalhe marcado é o de antes da mudança.
"""
from __future__ import annotations

import copy

import pytest
from test_faixa_estribos_viga import janela  # noqa: F401 (fixture)
from test_tqs_armadura_blocos import DADOS
from test_tqs_blocos_ldf import _edificio

from estructo.aplicacoes import detalhar as dtl
from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import relacao_prancha as rp
from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from estructo.tqs import forma_importada as fi


def _caso(registrar: bool = True):
    e, _ = _edificio()
    pav = e.pavimentos[0]
    b1 = next(b for b in pav.blocos if b.nome == "B1")
    b1.armadura_tqs = copy.deepcopy(DADOS)
    if registrar:
        assert fi.registrar(e) == 1
    proj = Projeto(obra=Obra("x"), edificios=[e])
    r = dtl.detalhar(proj, e, ("blocos",))
    cm.aplicar(e, r.diferenca)
    doc = next(d for d in e.documentos if d.nome == "B1")
    return proj, e, b1, doc


def _na_folha(e, doc):
    f = em.Folha("Det. blocos", "Armação de fundações", "A1", "")
    e.folhas.append(f)
    cm.aplicar(e, ad.puxar(e, f.id, [doc.id]).diferenca)
    return f


def test_assinatura_so_da_forma():
    proj, e, b1, doc = _caso()
    assert b1.armadura_tqs[fi.CHAVE] == fi.assinatura("bloco", b1, e.pavimentos[0], e)
    assert not fi.forma_mudou(e, doc)
    # oráculo: fck e o nome não são da fôrma; 0,01 mm some no arredondamento a 0,1 mm
    cm.aplicar(e, cm.alterar(e, b1.id, fck=40.0, altura=b1.altura + 1e-5))
    assert not fi.forma_mudou(e, doc)
    # o cobrimento não é fôrma, mas a armadura do TQS foi desenhada com o dela (D-1015): marca
    cm.aplicar(e, cm.alterar(e, b1.id, cobrimento=0.05))
    assert fi.forma_mudou(e, doc)
    cm.aplicar(e, cm.alterar(e, b1.id, cobrimento=None))
    assert not fi.forma_mudou(e, doc)
    # 1 mm na altura muda a fôrma; voltar à altura da importação tira a marca
    altura = b1.altura
    cm.aplicar(e, cm.alterar(e, b1.id, altura=altura + 0.001))
    assert fi.forma_mudou(e, doc)
    cm.aplicar(e, cm.alterar(e, b1.id, altura=altura))
    assert not fi.forma_mudou(e, doc)


def test_pilar_que_nasce_no_bloco_entra_na_forma():
    proj, e, b1, doc = _caso()
    pa = next(p for p in e.pilares if p.nome == "PA")
    lances = copy.deepcopy(pa.lances)
    lances[0].b += 0.05                                # o pilar do bloco 5 cm mais largo: arranque e fôrma mudam
    cm.aplicar(e, cm.alterar(e, pa.id, lances=lances))
    assert fi.forma_mudou(e, doc)


def test_sem_assinatura_nao_confere():
    """Importado antes da T.9 (sem a fôrma gravada): não há referência, nada fica marcado."""
    proj, e, b1, doc = _caso(registrar=False)
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    assert not fi.forma_mudou(e, doc)
    assert dtl.detalhar(proj, e, ("blocos",)).forma_tqs_alterada == {}


def test_forma_alterada_marca_e_nao_refaz():
    proj, e, b1, doc = _caso()
    antes = copy.deepcopy(doc.objetos)
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    # a árvore marca ⚠ logo, antes do Detalhar
    assert next(x for x in ad.detalhes_da_pasta(e, "fundacoes") if x.documento_id == doc.id).desatualizado
    r = dtl.detalhar(proj, e, ("blocos",))
    assert r.forma_tqs_alterada == {doc.id: "B1"} and "B1" not in r.refeitos
    assert "fôrma alterada" in r.resumo()
    cm.aplicar(e, r.diferenca)
    assert doc.desatualizado and doc.objetos == antes          # o desenho é o de antes (o Estructo não refaz sozinho)
    # «Manter a armadura do TQS na fôrma nova»: a marca sai e o próximo Detalhar refaz com a altura nova
    dif, lajes = fi.confirmar(e, [doc.id])
    assert lajes == []
    cm.aplicar(e, dif)
    assert not doc.desatualizado and not fi.forma_mudou(e, doc)
    r = dtl.detalhar(proj, e, ("blocos",))
    assert r.refeitos == ["B1"] and r.forma_tqs_alterada == {}
    cm.aplicar(e, r.diferenca)
    assert doc.objetos != antes
    # um Ctrl+Z da confirmação volta a assinatura antiga
    cm.reverter(e, dif)
    assert fi.forma_mudou(e, doc)


def test_lajes_confirmadas_por_pavimento():
    e, _ = _edificio()
    pav = e.pavimentos[0]
    pav.armadura_lajes_tqs = {"inferior": {"origem": "TQS", "arquivos": ["ARP0001.DWG"], "ferros": []},
                              "superior": {"origem": "TQS", "arquivos": ["ARN0001.DWG"], "ferros": []}}
    assert fi.registrar(e) == 2
    docs = []
    from estructo.desenho import documento as dd
    for face in ("inferior", "superior"):
        d = dd.DocumentoDesenho(tipo="armadura_laje", nome=f"Lajes {face}", escala=50.0, niveis=[], objetos=[])
        d.pavimento_id, d.aplicacao = pav.id, {"face": face}
        e.documentos.append(d)
        docs.append(d)
    assert not any(fi.forma_mudou(e, d) for d in docs)
    from estructo.modelo.elementos import Viga
    pav.vigas.append(Viga("V9", pontos=[(0.0, 0.0), (3.0, 0.0)]))
    assert all(fi.forma_mudou(e, d) for d in docs)      # viga nova no pavimento: as duas faces marcadas
    dif, lajes = fi.confirmar(e, [d.id for d in docs])
    assert dif.vazia and len(lajes) == 1                  # um valor novo por pavimento, com as duas faces
    pav_l, valor = lajes[0]
    assert pav_l is pav and set(valor) == {"inferior", "superior"}
    pav.armadura_lajes_tqs = valor
    assert not any(fi.forma_mudou(e, d) for d in docs)


def test_origem_na_tabela_e_legenda_da_prancha():
    proj, e, b1, doc = _caso()
    f = _na_folha(e, doc)
    assert [b.titulo for b in rp.relacao(e, f.id)] == ["B1   (TQS)"]
    d = rp.desenho(e, f)
    textos = [t.texto for t in d.textos]
    assert fi.LEGENDA_PRANCHA in textos and "B1   (TQS)" in textos
    from estructo.desenho import tabela_aco as ta
    from estructo.desenho.fonte_romans import largura_do_texto
    assert largura_do_texto(fi.LEGENDA_PRANCHA, ta.TEXTO_MM) <= ta.LARGURA_MM      # cabe na largura da tabela
    # a legenda fica sob a tabela e o resumo
    y_leg = next(t.pontos[0][1] for t in d.textos if t.texto == fi.LEGENDA_PRANCHA)
    assert y_leg < min(p[1] for l in d.linhas for p in l.pontos)
    # elemento liberado (armação do Estructo): sem a marca nem a legenda
    cm.aplicar(e, cm.alterar(e, b1.id, armadura_tqs={}))
    assert [b.titulo for b in rp.relacao(e, f.id)] == ["B1"]
    assert rp.legenda_importados(e, f.id) == ""


def test_origem_no_memorial():
    from estructo import memoria as me
    proj, e, b1, doc = _caso()
    m = me.Memoria(b1.id, "Bloco B1", "Fundações", "")
    outra = me.Memoria("outro", "Bloco B4", "Fundações", "")
    assert fi.marcar_memorias(e, [m, outra]) == 1
    assert m.pendencias == [fi.PENDENCIA_MEMORIAL.format(arquivo="0001B001.DWG")] and outra.pendencias == []
    from estructo.desenho.memorial_pdf import importados_do_tqs
    assert importados_do_tqs([m, outra]) == ["Bloco B1"]
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    m2 = me.Memoria(b1.id, "Bloco B1", "Fundações", "")
    fi.marcar_memorias(e, [m2])
    assert fi.PENDENCIA_FORMA in m2.pendencias
    # a pendência vai à conclusão condicionada do memorial
    from estructo.aplicacoes.memorias import conclusao
    assert any("importada do TQS" in p for p in conclusao([m2])[2])


def test_emissao_avisa_forma_alterada(tmp_path):
    from estructo.desenho import emitir as emt
    proj, e, b1, doc = _caso()
    f = _na_folha(e, doc)
    assert fi.detalhes_alterados_nas_folhas(e, [f.id]) == []
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    assert fi.detalhes_alterados_nas_folhas(e, [f.id]) == [doc]
    r = emt.emitir(proj, e, [f.id], str(tmp_path), "05/12/2026", ["dxf"])
    assert r.arquivos and any("fôrma alterada" in a and "B1" in a for a in r.avisos)
    # a revisão sai como a do nativo (lista de emissão)
    assert f.id in r.emitidas


def test_tela_confirma_ao_detalhar_e_ao_emitir(janela, qtbot, tmp_path):  # noqa: F811
    proj, e, b1, doc = _caso()
    janela.definir_projeto(proj)
    f = _na_folha(e, doc)
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    perguntas = []
    janela.confirmar_detalhar = lambda texto: perguntas.append(texto) or False
    janela.detalhar_elementos(("blocos",))
    assert len(perguntas) == 1 and "B1" in perguntas[0] and "importação do TQS" in perguntas[0]
    assert doc.desatualizado                                       # recusou: fica marcado
    # emitir pela janela pergunta; recusado, não emite
    pedidos = []
    janela.confirmar_emissao_tqs = lambda texto: pedidos.append(texto) or False
    janela.executar_janela_emitir = lambda j: (j.pasta.setText(str(tmp_path)) or True)
    assert janela.emitir_folhas() is None and len(pedidos) == 1 and "B1" in pedidos[0]
    # aceitou manter: a marca sai e o detalhe é refeito na fôrma nova
    janela.confirmar_detalhar = lambda texto: True
    res = janela.detalhar_elementos(("blocos",))
    assert "B1" in res.refeitos and not doc.desatualizado and not fi.forma_mudou(e, doc)


@pytest.mark.parametrize("campo", ["b", "h", "pontos", "dfs"])
def test_viga_e_os_apoios(campo):
    """Viga: a seção, o eixo e o desnível; e a seção do pilar de apoio (o vão livre muda)."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import LancePilar, Pilar, Viga
    pav = Pavimento("Tipo", cota=3.0)
    p1 = Pilar("P1", lances=[LancePilar(pav.id, 0.20, 0.40)])
    v = Viga("V1", b=0.14, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)], apoios=[p1.id], armadura_tqs={"origem": "TQS"})
    pav.vigas.append(v)
    e = Edificio("E", pavimentos=[pav], pilares=[p1])
    fi.registrar(e)
    ref = v.armadura_tqs[fi.CHAVE]
    novo = {"b": 0.15, "h": 0.51, "pontos": [(0.0, 0.0), (4.001, 0.0)], "dfs": 0.01}[campo]
    setattr(v, campo, novo)
    assert fi.assinatura("viga", v, pav, e) != ref
    v2 = copy.deepcopy(v)
    setattr(v2, campo, getattr(Viga("x", b=0.14, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]), campo))
    v2.apoios = [p1.id]
    assert fi.assinatura("viga", v2, pav, e) == ref
    p1.lances[0].b = 0.25
    assert fi.assinatura("viga", v2, pav, e) != ref


def test_assinatura_sobrevive_a_salvar_e_abrir(tmp_path):
    """A fôrma gravada e a de agora têm de bater depois de salvar e abrir (listas × tuplas, floats do JSON)."""
    from estructo.modelo import arquivo
    proj, e, b1, doc = _caso()
    caminho = arquivo.salvar(proj, tmp_path / "t9.estr")
    e2 = arquivo.abrir(caminho).edificios[0]
    doc2 = next(d for d in e2.documentos if d.nome == "B1")
    assert fi.e_importado(e2, doc2) and not fi.forma_mudou(e2, doc2)


def test_detalhe_novo_com_forma_alterada_fica_pendente():
    """O detalhe que ainda não existe (apagado, ou grupo de iguais que se dividiu) não nasce com a armadura do TQS na
    fôrma nova: fica pendente até a confirmação, que o cria."""
    proj, e, b1, doc = _caso()
    cm.aplicar(e, cm.Diferenca("apagar", e.id, apagados=(cm.Entrada(doc.id, "DocumentoDesenho", "",
                                                                     e.documentos.index(doc), doc),)))
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    r = dtl.detalhar(proj, e, ("blocos",))
    assert "B1" not in r.novos and [d.nome for d in r.pendentes_tqs] == ["B1"]
    assert not any(x.objeto.nome == "B1" for x in r.diferenca.criados)
    dif, _ = fi.confirmar(e, list(r.pendentes_tqs))
    cm.aplicar(e, dif)
    r = dtl.detalhar(proj, e, ("blocos",))
    assert "B1" in r.novos and r.pendentes_tqs == []


def test_refazer_pelo_calculo_recusa_sem_confirmar():
    proj, e, b1, doc = _caso()
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    with pytest.raises(cm.ComandoRecusado, match="fôrma mudou"):
        dtl.refazer_pelo_calculo(proj, e, doc.id)
    cm.aplicar(e, fi.confirmar(e, [doc.id])[0])
    dif = dtl.refazer_pelo_calculo(proj, e, doc.id)
    assert dif.alterados and not dif.alterados[0].depois.desatualizado


def test_grupo_de_iguais_confere_todos():
    """No detalhe «B1=B4» a fôrma do B4 também conta (não só a do primeiro do nome)."""
    proj, e, b1, doc = _caso()
    pav = e.pavimentos[0]
    b4 = next(b for b in pav.blocos if b.nome == "B4")
    b4.armadura_tqs = copy.deepcopy(DADOS)
    fi.registrar(e)
    doc.nome = "B1=B4"
    assert not fi.forma_mudou(e, doc)
    cm.aplicar(e, cm.alterar(e, b4.id, altura=b4.altura + 0.10))
    assert fi.forma_mudou(e, doc)
    cm.aplicar(e, fi.confirmar(e, [doc.id])[0])
    assert not fi.forma_mudou(e, doc)


def test_furo_e_nivel_auxiliar_da_viga():
    from estructo.modelo import Edificio, NivelAuxiliar, Pavimento
    from estructo.modelo.elementos import FuroViga, Viga
    pav = Pavimento("Tipo", cota=3.0, niveis_auxiliares=[NivelAuxiliar(1, 1.5)])
    v = Viga("V1", pontos=[(0.0, 0.0), (4.0, 0.0)], nivel_auxiliar=1, armadura_tqs={"origem": "TQS"})
    pav.vigas.append(v)
    e = Edificio("E", pavimentos=[pav])
    fi.registrar(e)
    ref = v.armadura_tqs[fi.CHAVE]
    pav.furos_viga.append(FuroViga("F1", viga_id=v.id, posicao=2.0))
    assert fi.assinatura("viga", v, pav, e) != ref
    pav.furos_viga.clear()
    assert fi.assinatura("viga", v, pav, e) == ref
    pav.niveis_auxiliares[0].desnivel = 1.4
    assert fi.assinatura("viga", v, pav, e) != ref


def test_pilares_e_aberturas_nas_lajes():
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Abertura, LancePilar, Pilar
    pav = Pavimento("Tipo", cota=3.0)
    p1 = Pilar("P1", lances=[LancePilar(pav.id, 0.20, 0.40)])
    pav.aberturas.append(Abertura("A1", contorno=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]))
    pav.armadura_lajes_tqs = {"superior": {"origem": "TQS"}}
    e = Edificio("E", pavimentos=[pav], pilares=[p1])
    fi.registrar(e)
    ref = pav.armadura_lajes_tqs["superior"][fi.CHAVE]
    pav.aberturas[0].nome = "SHAFT"                        # o nome da abertura não é fôrma
    assert fi.assinatura("laje", pav, pav, e) == ref
    p1.lances[0].b = 0.30                                  # o pilar da laje lisa: negativos e punção mudam
    assert fi.assinatura("laje", pav, pav, e) != ref


def test_mcp_manter_armadura_tqs():
    from estructo.aplicacao import catalogo as cat
    proj, e, b1, doc = _caso()
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    cm.aplicar(e, dtl.detalhar(proj, e, ("blocos",)).diferenca)
    assert doc.desatualizado
    cm.aplicar(e, cat.CATALOGO["manter_armadura_tqs"].funcao(e, [doc.id]))
    assert not doc.desatualizado and not fi.forma_mudou(e, doc)


def test_puxar_por_pavimento_e_sem_relacao_sem_legenda():
    from estructo.modelo.pranchas import CriteriosPranchas
    proj, e, b1, doc = _caso()
    assert doc.id in [d.documento_id for d in ad.detalhes_para_puxar(e, pasta="fundacoes")]
    f = _na_folha(e, doc)
    c = CriteriosPranchas(so_resumo=True)                  # só o resumo: a marca some, a legenda também
    assert rp.relacao(e, f.id, c) == [] and rp.legenda_importados(e, f.id, c) == ""


def test_grupo_que_se_divide_com_parte_pendente():
    """«B1=B4» antigo e a fôrma do B1 mudou: o B1 novo fica pendente, o B4 novo também (senão o B4 sairia detalhado
    duas vezes), e o «B1=B4» antigo fica, marcado ⚠."""
    from estructo.desenho import documento as dd
    proj, e, b1, doc = _caso()
    pav = e.pavimentos[0]
    b4 = next(b for b in pav.blocos if b.nome == "B4")
    b4.armadura_tqs = copy.deepcopy(DADOS)
    fi.registrar(e)
    grupo = copy.deepcopy(doc)
    grupo.id, grupo.nome = "grupo", "B1=B4"
    e.documentos[:] = [d for d in e.documentos if d.nome not in ("B1", "B4")] + [grupo]
    cm.aplicar(e, cm.alterar(e, b1.id, altura=b1.altura + 0.10))
    r = dtl.detalhar(proj, e, ("blocos",))
    assert sorted(d.nome for d in r.pendentes_tqs) == ["B1", "B4"]
    assert r.forma_tqs_alterada.get("grupo") == "B1=B4" and "B1=B4" not in r.divididos
    cm.aplicar(e, r.diferenca)
    nomes = [d.nome for d in e.documentos if isinstance(d, dd.DocumentoDesenho) and d.nome.startswith("B")]
    assert nomes == ["B1=B4"] and grupo.desatualizado


def test_laje_sem_detalhe_no_memorial():
    from estructo import memoria as me
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje
    pav = Pavimento("Tipo", cota=3.0)
    laje = Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)])
    pav.lajes.append(laje)
    pav.armadura_lajes_tqs = {"inferior": {"origem": "TQS", "arquivos": ["ARP0001.DWG"]}}
    e = Edificio("E", pavimentos=[pav])
    m = me.Memoria(laje.id, "Laje L1", "Lajes", pav.id)
    assert fi.marcar_memorias(e, [m]) == 1
    assert m.pendencias == [fi.PENDENCIA_MEMORIAL.format(arquivo="ARP0001.DWG")]


def test_puxar_pelo_pavimento_do_detalhe():
    proj, e, b1, doc = _caso()
    assert doc.pavimento_id == e.pavimentos[0].id                  # o bloco B1 é da planta Fundação
    ids_pav = [d.documento_id for d in ad.detalhes_para_puxar(e, pavimento_id=doc.pavimento_id)]
    ids_outro = [d.documento_id for d in ad.detalhes_para_puxar(e, pavimento_id=e.pavimentos[1].id)]
    assert doc.id in ids_pav and doc.id not in ids_outro
