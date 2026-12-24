"""Pedidos do Eng. Rodrigo (22/11/2026), editor de armaduras de lajes como o do TQS: grupo «Visualizar» (armaduras ou
vigotas, faixas positivas ou negativas em cada direção, diagramas de momento fletor sobre as barras da grelha), grupo
«Faixas» (explodir, juntar, cortar, restaurar, propriedades) e o seletor das plantas do pavimento na mesma janela.

Oráculos: o zero do momento entre duas estações por interpolação linear feita à mão; o valor escrito em cada barra
refeito aqui pela definição (m = −Σ f·My / b, a combinação de maior módulo em cada estação, a estação de maior módulo
da barra), independente do código de `lajes.visualizar`."""
from __future__ import annotations

import pytest

from estructo.desenho import documento as dc
from estructo.lajes import visualizar as lv

from test_fatia_laje_continuidade import caso_duas

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("faixas_d444", "plastificado_antes_d2239")   # D-2239: ponta antiga



@pytest.fixture(scope="module")
def caso():
    from estructo.lajes import processamento as lp
    from estructo.vigas import processamento as vp
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    g = vp.resolver_grelha(proj, ed, ter.id)
    return proj, ed, ter, g, lp.processar_pavimento(proj, ed, ter.id, proc=g)


def test_trechos_pelo_sinal_com_zero_interpolado():
    # m = −2 em x=0 e +2 em x=1: zero em x = 0 + 2/(2+2)·1 = 0,5
    t = lv.trechos_por_sinal([(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)], [-2.0, 2.0, 4.0])
    assert t == [([(0.0, 0.0), (0.5, 0.0)], -1), ([(0.5, 0.0), (1.0, 0.0), (2.0, 0.0)], 1)]
    assert lv.trechos_por_sinal([(0, 0), (1, 0)], [1.0, 3.0]) == [([(0, 0), (1, 0)], 1)]


@pytest.mark.parametrize("ms, trechos, faixas", [
    # ponta livre: o zero do começo é do trecho negativo, sem voltar para antes da ponta
    ([0.0, -3.0, -5.0], [([0, 1, 2], -1)], [(0, 2)]),
    # zero numa estação do meio: a cor troca nela, e cada lado tem o seu valor escrito
    ([5.0, 3.0, 0.0, -3.0, -5.0], [([0, 1, 2], 1), ([2, 3, 4], -1)], [(0, 2), (3, 4)]),
    # o nó repetido de duas barras, com zero nas duas
    ([2.0, 0.0, 0.0, -2.0], [([0, 1, 2], 1), ([2, 3], -1)], [(0, 2), (3, 3)]),
    ([0.0, 0.0], [([0, 1], 1)], [(0, 1)]),
])
def test_momento_nulo_numa_estacao(ms, trechos, faixas):
    """AUD (24/12/2026): com zero exato numa estação, a linha voltava para trás e o valor do trecho seguinte sumia."""
    pts = [(float(i), 0.0) for i in range(len(ms))]
    assert lv.trechos_por_sinal(pts, ms) == [([(float(i), 0.0) for i in xs], sg) for xs, sg in trechos]
    assert lv._faixas_de_sinal(ms) == faixas


def test_diagramas_valor_e_cor_de_cada_barra(caso):
    from estructo.analitico import combinacoes as cm
    _proj, _ed, ter, g, _res = caso
    ids = [la.id for la in ter.lajes]
    s = lv.diagramas(g, ids, "x")
    snap = g.snapshot
    elu = [c for c in g.combinacoes if c.finalidade == "ELU"]
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id in ids
              and b.origem[0].motivo.startswith("malha_x") and (b.largura_tributaria or 0) > 0]
    assert barras
    todos, por_barra = [], []
    for b in barras:
        por_barra.append([])
        for e in cm.estacoes(snap, b.id):
            vals = []
            for c in elu:
                vals.append(-sum(f * float(cm.esforcos_na_estacao(snap, g.resultados[caso], e)[4])
                                 for caso, f in c.parcelas) / b.largura_tributaria)
            todos.append(max(vals, key=abs))
            por_barra[-1].append(todos[-1])
    lidos = [float(t[0].removesuffix("kN·m/m").replace(",", ".")) for t in s.textos]
    # um valor por trecho de mesmo sinal; o maior positivo e o maior negativo do pavimento estão entre eles
    assert len(lidos) == len(s.linhas)
    assert max(lidos) == pytest.approx(round(max(todos), 2), abs=0.006)
    assert min(lidos) == pytest.approx(round(min(todos), 2), abs=0.006)
    cores = {cor for _p, cor in s.linhas}
    assert cores == {lv.COR_POSITIVO, lv.COR_NEGATIVO}     # duas lajes contínuas: há positivo e negativo
    assert all(abs(t[2]) < 1e-12 for t in s.textos)       # barras em x: texto horizontal
    # «Máximo/mínimo» (pedido de 23/11/2026; 11h56: «cada barra da grelha», não o alinhamento): em cada barra, o
    # máximo positivo e o mínimo negativo (o que existir), recontados à mão das estações acima
    e = lv.diagramas(g, ids, "x", so_extremos=True)
    ext = sorted(float(t[0].removesuffix("kN·m/m").replace(",", ".")) for t in e.textos)
    esperado = sorted([round(max(ms), 2) for ms in por_barra if max(ms) > 1e-12]
                      + [round(min(ms), 2) for ms in por_barra if min(ms) < -1e-12])
    assert ext == pytest.approx(esperado, abs=0.006)
    assert lv.indices_extremos([1.0, -2.0, 3.0, -0.5]) == [2, 1] and lv.indices_extremos([1.0, 2.0]) == [1]


def test_faixas_positivas_ou_negativas_nas_duas_direcoes(caso):
    from estructo.lajes import planta_faixas as pf
    _proj, ed, ter, _g, res = caso
    for tipo in (pf.POSITIVOS, pf.NEGATIVOS):
        for d in ("x", "y"):
            s = lv.faixas(ed, ter, res, tipo, d)
            c = pf.cena(ed, ter, res, tipo, d)
            assert len(s.linhas) == len(s.textos) == len(c.faixas)
            assert all(r.negativo == (tipo == pf.NEGATIVOS) and r.direcao == d for r in s.cena.faixas)


def test_armaduras_e_vigotas_saem_da_vista():
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.aplicacoes import trelicada_desenho as td
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="x")
    doc.aplicacao = {"tipo": "laje", "formato": "montagem"}
    assert lv.niveis_das_armaduras(doc) == {ld.N_FERRO, td.N_VIGOTA, td.N_TIPO_VIGOTA}
    doc.aplicacao = {"tipo": "laje", "face": "inferior"}
    assert lv.niveis_das_armaduras(doc) == {ld.N_FERRO}


def _editor(qtbot, proj, ed, ter, objetos=()):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo.aplicacoes import laje_desenho as ld
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="Térreo - Armadura positiva", objetos=list(objetos),
                              niveis=[dc.NivelDesenho(n, t) for n, t in ld.NIVEIS])
    doc.aplicacao = {"tipo": "laje", "lajes": [la.id for la in ter.lajes], "face": "inferior"}
    j = JanelaDocumentoProjeto(doc, projeto=proj, edificio=ed)
    qtbot.addWidget(j)
    return j


def test_botoes_visualizar_no_editor(qtbot, caso):
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho.detalhes_tipicos import Primitiva
    proj, ed, ter, _g, _res = caso
    ferro = dc.ObjetoDesenho(ld.N_FERRO, primitiva=Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]))
    forma = dc.ObjetoDesenho(ld.N_FORMA, primitiva=Primitiva("Linha", [(0.0, 1.0), (1.0, 1.0)]))
    j = _editor(qtbot, proj, ed, ter, (ferro, forma))
    for b in ("ver_armaduras", "ver_faixas", "ver_diagramas", "momentos_positivos", "momentos_negativos",
              "direcao_x", "direcao_y", "explodir_faixa", "juntar_faixas", "cortar_faixa", "restaurar_faixas",
              "propriedades_faixa"):
        assert f"editor.{b}" in j.ribbon.botoes
    assert ferro.id in j.vista.itens
    j.alternar_armaduras()
    assert ferro.id not in j.vista.itens and forma.id in j.vista.itens
    j.alternar_armaduras()
    assert ferro.id in j.vista.itens
    j._laje_cache["grelha"], j._laje_cache["lajes"] = caso[3], caso[4]
    j.alternar_faixas()
    assert j.vista.sobreposicao_ativa("faixas") and all(not r.negativo for r in j._faixas.faixas)
    j.escolher_tipo("M-")
    assert j._faixas.faixas and all(r.negativo for r in j._faixas.faixas)
    j.escolher_direcao("y")
    assert all(r.direcao == "y" for r in j._faixas.faixas)
    j.alternar_diagramas()
    assert j.vista.sobreposicao_ativa("diagramas")
    j.alternar_faixas()
    assert not j.vista.sobreposicao_ativa("faixas")


def test_explodir_e_restaurar_faixa_pelo_clique(qtbot):
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    j = _editor(qtbot, proj, ed, ter)
    j.ferramenta_faixa("explodir_faixa")
    laje = ter.lajes[0]
    r = next(x for x in j._faixas.faixas if x.laje_id == laje.id and len(x.alinhamentos) > 1)
    x0, y0, x1, y1 = r.retangulo
    assert j._clique_faixa(((x0 + x1) / 2, (y0 + y1) / 2), False)
    assert laje.faixas_editadas
    partes = [x for x in j._faixas.faixas if x.laje_id == laje.id]
    assert len(partes) == len(r.alinhamentos)
    j.ferramenta_faixa("restaurar_faixas")
    p = partes[0]
    assert j._clique_faixa(((p.retangulo[0] + p.retangulo[2]) / 2, (p.retangulo[1] + p.retangulo[3]) / 2), False)
    assert laje.faixas_editadas == []


def test_seletor_de_plantas_do_pavimento(qtbot, caso):
    from estructo.aplicacoes import laje_desenho as ld
    proj, ed, ter, _g, _res = caso
    docs, _avisos = ld.documentos(proj, ed)
    docs = [d for d in docs if (d.aplicacao or {}).get("tipo") == "laje"]
    ed.documentos.extend(docs)
    try:
        plantas = lv.plantas_do_pavimento(ed, docs[0])
        assert [r for r, _i in plantas][:2] == ["Armaduras positivas", "Armaduras negativas"]
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        j = JanelaDocumentoProjeto(docs[0], projeto=proj, edificio=ed)
        qtbot.addWidget(j)
        assert j.seletor_planta is not None and j.seletor_planta.count() == len(plantas)
        j.seletor_planta.setCurrentIndex(1)
        j.trocar_planta()
        assert j.trocar_planta_pedido == plantas[1][1]
        # na mesma janela (pedido de 23/11/2026 19h41): quem abriu grava a edição e a outra planta entra no lugar,
        # com o mesmo zoom e centro; a janela não fecha
        j2 = JanelaDocumentoProjeto(docs[0], projeto=proj, edificio=ed)
        qtbot.addWidget(j2)
        j2.show()
        gravados = []
        j2.gravar_para_trocar = lambda jan: gravados.append(jan.original.id) or True
        j2.vista.restaurar_vista((37.0, (1.5, 2.5)))
        zoom = j2.vista.estado_da_vista()
        j2.seletor_planta.setCurrentIndex(1)
        j2.trocar_planta()
        assert gravados == [docs[0].id] and j2.trocar_planta_pedido is None and j2.isVisible()
        assert j2.original.id == plantas[1][1] and j2.vista.doc.id == plantas[1][1]
        assert j2.vista.estado_da_vista()[0] == pytest.approx(zoom[0])
        assert j2.vista.estado_da_vista()[1] == pytest.approx(zoom[1], abs=2.0 / zoom[0])     # até 2 pixels
        j2.seletor_planta.setCurrentIndex(0)
        j2.gravar_para_trocar = lambda jan: False                # desistiu de gravar: fica na planta
        j2.trocar_planta()
        assert j2.original.id == plantas[1][1] and j2.seletor_planta.currentData() == plantas[1][1]
    finally:
        for d in docs:
            ed.documentos.remove(d)
