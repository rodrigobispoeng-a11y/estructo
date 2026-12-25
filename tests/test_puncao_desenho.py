"""P.6d2 (fatia 1 de punção, 22/11/2026): o detalhe de punção é o desenho do PunçãoCalc importado no documento do
Estructo, com a tabela de ferros pelo módulo único.

Oráculos: o próprio CalcPunc (a regra do Eng. Rodrigo é que o detalhe saia exatamente como o app gera):
- as posições na relação de ferros são as linhas da tabela de aço do app (`detalhamento.tabela_aco`: POS, BIT, QUANT,
  UNIT), sem desenhar a tabela dele;
- as linhas do desenho do app (pilar, estribos, porta-estribos, cotas) entram todas, cada camada num nível; os
  estribos tracejados saem em traços com o ritmo do app (`detalhamento.tracejado`): mesma soma de traços;
- textos: os mesmos do app, na base à esquerda (o texto centrado do app tem o meio no mesmo ponto).
"""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import puncao_desenho as pd
from estructo.desenho import saida_folha as sf
from estructo.puncao import do_modelo as dm
from estructo.puncao.calcpunc import detalhamento as cdt

from test_puncao_do_modelo import caso

# oráculos escritos com a altura útil da camada real (antes da D-3020)
pytestmark = pytest.mark.usefixtures("puncao_altura_util_camadas")


@pytest.fixture(scope="module")
def p5():
    proj, ed, tipo = caso(carga=3.0)
    res, _ = dm.processar_pavimento(proj, ed, tipo.id)
    return next(r for r in res if r.nome == "P5")


@pytest.fixture(scope="module")
def doc(p5):
    return pd.documento(p5, 15)


def test_relacao_de_ferros_e_a_tabela_do_calcpunc(p5, doc):
    tab = cdt.tabela_aco(p5.detalhamento)
    oraculo = [(int(l[1]), float(l[2]), int(l[3]), float(l[4].replace(",", "."))) for l in tab.linhas]
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert [(f.marca, f.bitola, f.quantidade, float(f.comprimento_cm)) for f in ferros] == oraculo
    assert all(f.so_relacao and f.aco == "50A" for f in ferros)
    assert not doc.nivel(pd.N_RELACAO).visivel


def test_niveis_nas_camadas_do_escritorio(doc):
    cat = {n.nome: sf.categoria_do_nivel(n.nome) for n in doc.niveis}
    assert cat["Armadura de punção"] == "ferro" and cat["Armadura porta-estribos"] == "ferro"
    assert cat["Título"] == "titulos" and cat["Pilar"] == "pilar" and cat["Cotas"] == "textos"
    assert not doc.nivel(pd.NIVEL_DA_CAMADA[pd.CAMADA_NOTAS][0]).visivel
    assert doc.tipo == "puncao" and doc.aplicacao["tipo"] == "puncao" and doc.pavimento_id


def test_titulo_sem_traco_que_a_romans_nao_tem(doc):
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.nivel == 6]
    assert textos == ["ARMADURA DE PUNÇÃO - P5"]
    # a escala sem negrito: fora do nível Título, na camada de textos (Eng. Rodrigo, 22/11/2026)
    escala = [o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "ESCALA 1:15"]
    assert len(escala) == 1 and sf.categoria_do_nivel(doc.nivel(escala[0].nivel).nome) == "textos"


def test_nome_e_dimensoes_do_pilar_so_no_titulo(doc):
    """Pedido do Eng. Rodrigo (22/11/2026): a planta não repete «P5» nem «40/30»; o pilar fica só no título."""
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "P5" not in textos and not any("40/30" in x for x in textos)
    assert "ARMADURA DE PUNÇÃO - P5" in textos
    assert not [o for o in doc.objetos if o.anotacao is not None and o.nivel == 1 and o.anotacao.texto]


def test_chamada_dos_estribos_quebra_depois_do_espacamento(doc):
    """Pedido do Eng. Rodrigo (22/11/2026): «4x8 N1 Ø8 C/11» numa linha e «C=70» na de baixo, à mesma esquerda."""
    textos = {o.anotacao.texto: o.anotacao for o in doc.objetos if o.anotacao is not None}
    estribos = [x for x in textos if " C/" in x]
    assert estribos and all("C=" not in x for x in estribos)
    for x in estribos:
        pos = x.split()[1]
        assert any(t.startswith("C=") for t in textos), pos
    assert "4x8 N1 Ø8 C/11" in textos and "C=70" in textos
    a, b = textos["4x8 N1 Ø8 C/11"], textos["C=70"]
    assert a.pontos[0][0] == pytest.approx(b.pontos[0][0]) and b.pontos[0][1] < a.pontos[0][1]


def test_estribos_tracejados_no_ritmo_do_calcpunc(p5, doc):
    des = pd.desenho_do_app(p5.resultado, p5.detalhamento, 15)
    t = des.altura_texto
    tracejadas = [i for i in des.itens if isinstance(i, cdt.Linha) and i.tracejada]
    assert tracejadas
    esperado = 0.0
    for i in tracejadas:
        comp = math.hypot(i.x2 - i.x1, i.y2 - i.y1)
        traco, vao = cdt.tracejado(comp, t)
        n = round((comp + vao) / (traco + vao))
        esperado += n * traco
    continuas = sum(math.hypot(i.x2 - i.x1, i.y2 - i.y1) for i in des.itens
                    if isinstance(i, cdt.Linha) and not i.tracejada and i.camada == cdt.ARMADURA)
    obtido = 0.0
    for o in doc.objetos:
        if o.nivel == 2 and o.primitiva is not None and o.primitiva.tipo == "Linha":
            (x0, y0), (x1, y1) = o.primitiva.pontos
            obtido += math.hypot(x1 - x0, y1 - y0) * 100.0
    assert obtido == pytest.approx(esperado + continuas, rel=1e-6)


def test_sem_sobreposicoes_na_escala_padrao(puncao_laje_borda_na_face_d490):
    """Pedido do Eng. Rodrigo (22/11/2026): armaduras, textos e linhas de chamada sem sobreposição. Os 9 pilares da
    laje lisa (cantos, bordas e interno), com carga moderada e com carga alta (estribos estreitos, 8 cm), na escala
    padrão 1:15: nenhum texto sobre linha e nenhum texto encostado em outro (puncao_colisoes)."""
    for carga in (3.0, 8.0):
        proj, ed, tipo = caso(carga=carga)
        res, _ = dm.processar_pavimento(proj, ed, tipo.id)
        detalhados = [r for r in res if r.detalhamento is not None]
        assert len(detalhados) == 9
        for r in detalhados:
            assert pd.colisoes(r, 15) == [], (carga, r.nome)


def test_sem_sobreposicoes_com_o_contorno_aberto():
    """O mesmo com a regra da D-2736, padrão do programa (na carga alta, os cantos ficam sem solução e sem detalhe)."""
    detalhados = []
    for carga in (3.0, 8.0):
        proj, ed, tipo = caso(carga=carga)
        res, _ = dm.processar_pavimento(proj, ed, tipo.id)
        detalhados += [r for r in res if r.detalhamento is not None]
    assert len(detalhados) >= 9
    for r in detalhados:
        assert pd.colisoes(r, 15) == [], r.nome


def test_conferencia_de_colisoes_acha_sobreposicao():
    """A conferência não é cega: um texto sobre uma barra e dois textos encostados aparecem."""
    from estructo.aplicacoes import puncao_colisoes as pc
    des = cdt.Desenho("P", [cdt.Linha(cdt.ARMADURA, 0.0, 1.0, 20.0, 1.0),
                            cdt.Texto(cdt.TEXTOS, 0.0, 0.0, "N1", 3.0),
                            cdt.Texto(cdt.TEXTOS, 30.0, 0.0, "N2", 3.0),
                            cdt.Texto(cdt.TEXTOS, 30.0 + 6.0, 0.0, "N3", 3.0)], (0, 0, 40, 5), 15, 3.0, None)
    c = pc.colisoes(des)
    assert any("«N1» sobre Linha" in x for x in c) and any("«N2» sobre o texto «N3»" in x for x in c)


def test_um_croqui_por_posicao_e_marca_nas_faixas(p5, doc):
    """Pedidos do Eng. Rodrigo (22/11/2026): as posições repetidas no detalhe num croqui só; a marca do estribo sobre
    as faixas; sem a cota da largura do estribo na planta (só no croqui)."""
    des = pd.desenho_do_app(p5.resultado, p5.detalhamento, 15)
    rotulos = [i.texto for i in des.itens if isinstance(i, cdt.Texto) and " C/" in i.texto]
    nomes = [r.split()[1] for r in rotulos]
    assert sorted(nomes) == sorted(set(nomes)) == sorted(
        p.nome for p in p5.detalhamento.posicoes if p.forma == cdt.F_FECHADO)
    marcas = [i for i in des.itens if getattr(i, "camada", "") == pd.CAMADA_MARCAS]
    assert {m.texto for m in marcas} == set(nomes)
    larguras = {cdt._br(p.segmentos[0]) for p in p5.detalhamento.posicoes if p.forma == cdt.F_FECHADO}
    sem = cdt.desenho(p5.resultado, p5.detalhamento, 15, tabela=False)
    cotas = [i.texto for i in des.itens if isinstance(i, cdt.Cota)]
    cotas_app = [i.texto for i in sem.itens if isinstance(i, cdt.Cota)]
    assert any(x in larguras for x in cotas_app) and len(cotas) < len(cotas_app)


def test_croqui_alinhado_com_a_faixa(p5):
    """Pedido do Eng. Rodrigo (22/11/2026): o croqui do estribo fica no eixo da faixa que detalha; nas faixas a 45°,
    girado como elas."""
    des = pd.desenho_do_app(p5.resultado, p5.detalhamento, 15)
    croquis = [i for i in des.itens if isinstance(i, cdt.Polilinha) and i.camada == cdt.ARMADURA]
    assert len(croquis) == 3
    girados = 0
    for c in croquis:
        cantos = c.pontos[2:6]                                           # o retângulo, sem o gancho
        cx, cy = sum(x for x, _ in cantos) / 4.0, sum(y for _, y in cantos) / 4.0
        lados = [math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 90.0
                 for p, q in zip(cantos, cantos[1:])]
        if all(abs(a - 45.0) < 1.0 for a in lados):
            girados += 1
            b, h = p5.entrada.pilar.b, p5.entrada.pilar.h               # na diagonal a partir do canto do pilar
            assert abs((abs(cx) - b / 2.0) - (abs(cy) - h / 2.0)) < 0.5 * des.altura_texto
        else:
            assert min(abs(cx), abs(cy)) < 0.5 * des.altura_texto        # no eixo de uma face (pilar centrado)
    assert girados == 1


def test_texto_centrado_continua_centrado(p5):
    """«P5» do app é centrado; na base à esquerda, o meio da largura Romans cai no ponto do app."""
    from estructo.desenho.fonte_romans import largura_do_texto
    i = cdt.Texto(cdt.TEXTOS, 10.0, 20.0, "4x2 N5 Ø8", 5.0, "centro", "topo")
    j = pd._na_base_esquerda(i)
    assert j.x + largura_do_texto("4x2 N5 Ø8", 5.0) / 2.0 == pytest.approx(10.0)
    assert j.y + 5.0 == pytest.approx(20.0)
    k = pd._na_base_esquerda(cdt.Texto(cdt.TEXTOS, 0.0, 0.0, "15", 4.0, "direita", "meio", 90.0))
    assert (k.x, k.y) == pytest.approx((2.0, -largura_do_texto("15", 4.0)))


def test_detalhar_elementos_e_emissao(tmp_path):
    """O fluxo pelo modelo: Detalhar (punção) → folha «Armação de lajes» A1 → emitir DXF e PDF; o detalhe vai como
    bloco com os ferros na camada FERRO e o título em TITULOS; a tabela geral conta as posições."""
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, tipo = caso(carga=3.0)
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("puncao",))
    assert "P5" in res.novos, res.resumo()
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "puncao"]
    assert {d.pavimento_id for d in docs} == {tipo.id}
    assert dt.detalhar(proj, ed, ("puncao",)).novos == []            # de novo: nada muda
    folha = em.Folha("Det. punção", "Armação de lajes", "A1", tipo.id)
    ed.folhas.append(folha)
    p5 = next(d for d in docs if d.nome == "P5")
    r = ad.puxar_com_continuacao(ed, folha.id, [p5.id], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "22/11/2026")
    assert sorted(p[-3:].lower() for p in saida.arquivos) == ["dxf", "pdf"]
    dxf = ezdxf.readfile(next(p for p in saida.arquivos if p.lower().endswith(".dxf")))
    camadas = {e.dxf.layer for b in dxf.blocks if b.name.endswith("_P5") for e in b}
    assert {"FERRO", "TITULOS"} <= camadas


def test_puncao_recusada_sai_sem_armadura_e_com_a_tarja():
    """Elemento recusado (Eng. Rodrigo, 07/12/2026): só a geometria e a tarja. Com 12 kN/m² o P5 passa de τRd2 no contorno C (biela), que armadura
    nenhuma resolve, embora a de C′ tenha solução: saía desenhado armado. O P1 (sem solução em C″) não saía."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.desenho.tarja_igualado import TEXTO_IMPOSSIVEL
    proj, ed, tipo = caso(carga=12.0)
    res, _ = dm.processar_pavimento(proj, ed, tipo.id)
    p5 = next(r for r in res if r.nome == "P5")
    assert not p5.resultado.c.ok and p5.detalhamento is not None
    docs, avisos = pd.documentos(proj, ed)
    por_nome = {d.nome: d for d in docs}
    assert {r.nome for r in res if not r.ok} == {n for n, d in por_nome.items() if imp.eh_impossivel(d)}
    for nome in ("P1", "P5"):
        d = por_nome[nome]
        textos = [o.anotacao.texto for o in d.objetos if o.anotacao is not None]
        assert TEXTO_IMPOSSIVEL in textos and f"ARMADURA DE PUNÇÃO - {nome}" in textos
        assert not [o for o in d.objetos if o.ferro is not None or o.nivel in (2, 3)]
        assert dt.chave(d) == ("puncao", "puncao", tipo.id, nome)              # toma o lugar do detalhe armado
        assert any(nome in a and "NÃO atende" in a for a in avisos)


def test_radier_nao_junta_a_puncao_recusada_com_as_armadas(p5):
    from dataclasses import replace
    from types import SimpleNamespace

    from estructo.aplicacoes import radier_desenho as rd
    ruim = replace(p5, pilar_id="x", erros_capitel=["não atende"])
    assert not ruim.ok
    grupos = rd._pilares_iguais(SimpleNamespace(puncao=[p5, ruim, replace(p5, pilar_id="y")], estacas=[]))
    assert [[p.pilar_id for p in g] for g in grupos] == [[p5.pilar_id, "y"], ["x"]]
