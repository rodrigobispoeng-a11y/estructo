"""G.18a e G.16 (pedido do Eng. Rodrigo, 05/12/2026): título de fôrma replicado em todas as plantas, na mesma posição,
apagável um a um. Oráculos à mão: o edifício-exemplo tem 5 plantas (Fundação, Térreo, Tipo ×6, Cobertura e
Reservatório)."""
import math

import pytest

from estructo.modelo import DesenhoPlanta, Projeto, arquivo
from estructo.modelo import comandos as cm
from estructo.modelo import titulos_planta as tp


@pytest.fixture
def cenario():
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    proj = Projeto(edificios=[ed])
    return proj, ed, cm.Historico(proj)


def _titulo(texto="PLANTA DE FÔRMAS DO {PAVIMENTO}", ponto=(1.0, 12.0)):
    return DesenhoPlanta("Título", "Título 1", pontos=[ponto], texto=texto, altura_texto=8.0)


def _inst(ed, g):
    return {p.nome: d for p, d in tp.instancias(ed, g.id)}


def test_inserir_numa_planta_gera_uma_instancia_por_planta_na_mesma_posicao(cenario):
    _proj, ed, hist = cenario
    terreo = next(p for p in ed.pavimentos if p.nome == "Térreo")
    hist.executar(tp.criar_em_todos(ed, terreo.id, _titulo()))
    assert len(ed.grupos_titulos) == 1
    g = ed.grupos_titulos[0]
    inst = _inst(ed, g)
    # 5 plantas: o Tipo (6 ocorrências) tem uma instância só
    assert sorted(inst) == ["Cobertura", "Fundação", "Reservatório", "Tipo", "Térreo"]
    assert all(d.pontos == [(1.0, 12.0)] and d.texto == g.texto and d.altura_texto == 8.0 for d in inst.values())
    hist.desfazer()
    assert ed.grupos_titulos == [] and not any(d.grupo_titulo for p in ed.pavimentos for d in p.desenhos)


def test_apagar_numa_planta_deixa_as_outras_e_a_regeneracao_nao_recria(cenario):
    _proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    g = ed.grupos_titulos[0]
    alvo = _inst(ed, g)["Tipo"]
    hist.executar(cm.apagar(ed, [alvo.id]))          # o Delete comum da planta
    assert sorted(_inst(ed, g)) == ["Cobertura", "Fundação", "Reservatório", "Térreo"]
    assert g.apagados == [pavs["Tipo"].id]
    assert tp.completar_pavimentos(ed).vazia            # regenerar não recria a apagada
    hist.desfazer()                                     # Ctrl+Z: volta a instância e o grupo esquece o apagado
    assert "Tipo" in _inst(ed, g) and g.apagados == []


def test_mover_uma_vinculada_move_as_vinculadas_e_a_desvinculada_fica(cenario):
    _proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    g = ed.grupos_titulos[0]
    solta = _inst(ed, g)["Cobertura"]
    hist.executar(tp.desvincular(ed, solta.id))
    assert solta.desvinculado
    hist.executar(cm.mover(ed, [_inst(ed, g)["Tipo"].id], 2.0, -0.5))
    # (1; 12) + (2; −0,5) = (3; 11,5) no grupo e nas vinculadas; a desvinculada fica em (1; 12)
    inst = _inst(ed, g)
    assert g.pontos == [(3.0, 11.5)]
    for nome in ("Fundação", "Térreo", "Tipo", "Reservatório"):
        assert inst[nome].pontos == [(3.0, 11.5)], nome
    assert inst["Cobertura"].pontos == [(1.0, 12.0)]
    hist.desfazer()                                     # um passo volta o grupo e todas as vinculadas
    assert g.pontos == [(1.0, 12.0)] and all(d.pontos == [(1.0, 12.0)] for d in _inst(ed, g).values())
    hist.desfazer()
    assert not solta.desvinculado


def test_editar_o_texto_de_uma_vinculada_propaga_e_o_grip_tambem(cenario):
    _proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    g = ed.grupos_titulos[0]
    d = _inst(ed, g)["Fundação"]
    hist.executar(cm.alterar(ed, d.id, texto="FÔRMAS {PAVIMENTO}", altura_texto=6.0))
    assert g.texto == "FÔRMAS {PAVIMENTO}" and g.altura_texto == 6.0
    assert all(x.texto == "FÔRMAS {PAVIMENTO}" and x.altura_texto == 6.0 for x in _inst(ed, g).values())
    # Texto replicado: o grip do ponto de inserção também leva as vinculadas
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, DesenhoPlanta("Texto", "T", pontos=[(5.0, 5.0)],
                                                                           texto="NOTA")))
    g2 = ed.grupos_titulos[1]
    t = _inst(ed, g2)["Fundação"]
    hist.executar(cm.mover_vertice(ed, t.id, 0, (0.0, 13.0), pavs["Fundação"].id))
    assert all(x.pontos == [(0.0, 13.0)] for x in _inst(ed, g2).values()) and g2.pontos == [(0.0, 13.0)]


def test_apagar_em_todos_e_desfazer(cenario):
    _proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    g = ed.grupos_titulos[0]
    hist.executar(tp.apagar_em_todos(ed, g.id))
    assert ed.grupos_titulos == [] and not tp.instancias(ed, g.id)
    hist.desfazer()
    assert ed.grupos_titulos == [g] and len(tp.instancias(ed, g.id)) == 5


def test_copia_de_uma_instancia_vira_texto_solto(cenario):
    _proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    g = ed.grupos_titulos[0]
    hist.executar(cm.copiar(ed, [_inst(ed, g)["Térreo"].id], 0.0, -2.0))
    copias = [d for d in pavs["Térreo"].desenhos if d.tipo == "Título" and d.pontos == [(1.0, 10.0)]]
    assert len(copias) == 1 and copias[0].grupo_titulo == ""
    assert len(tp.instancias(ed, g.id)) == 5


def test_pavimento_novo_recebe_as_instancias(cenario):
    from estructo.modelo import Pavimento
    _proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    ed.pavimentos.append(Pavimento("Ático", 30.0, 3.0, "Ático"))      # criado depois (Dados do edifício)
    dif = tp.completar_pavimentos(ed)
    assert [e.pavimento_id for e in dif.criados] == [ed.pavimentos[-1].id]
    hist.executar(dif)
    assert len(tp.instancias(ed, ed.grupos_titulos[0].id)) == 6


def test_gravar_e_ler_preserva_grupo_instancias_e_apagados(cenario, tmp_path):
    proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    g = ed.grupos_titulos[0]
    hist.executar(cm.apagar(ed, [_inst(ed, g)["Tipo"].id]))
    hist.executar(tp.desvincular(ed, _inst(ed, g)["Cobertura"].id))
    caminho = arquivo.salvar(proj, tmp_path / "t.estr")
    lido = arquivo.abrir(caminho).edificios[0]
    g2 = lido.grupos_titulos[0]
    assert (g2.id, g2.texto, g2.pontos, g2.apagados) == (g.id, g.texto, [(1.0, 12.0)], [pavs["Tipo"].id])
    inst = {p.nome: d for p, d in tp.instancias(lido, g2.id)}
    assert sorted(inst) == ["Cobertura", "Fundação", "Reservatório", "Térreo"] and inst["Cobertura"].desvinculado


def test_campos_resolvidos_em_cada_planta(cenario):
    """Tipo: cota 3,00 → «+3,00»; Fundação: −1,00 → «-1,00»; escala da vista 1:50 → «1/50»."""
    _proj, ed, _hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    texto = "FÔRMAS DO {PAVIMENTO} ({pavimento}) NÍVEL {nivel} ESC. {escala} {outro}"
    assert tp.resolver_campos(texto, pavs["Tipo"], 50) == "FÔRMAS DO TIPO (Tipo) NÍVEL +3,00 ESC. 1/50 {outro}"
    assert tp.resolver_campos("{nivel}", pavs["Fundação"]) == "-1,00"
    assert tp.resolver_campos("{nivel} {escala}", pavs["Térreo"]) == "0,00 {escala}"


def test_titulo_automatico_no_canto_superior_esquerdo(cenario):
    """G.16: acima e à esquerda de todas as plantas, a 15 mm de papel do contorno (1:50 → 0,75 m); com eixos, acima
    das bolhas (ponta do eixo + 2 × 8 mm = 0,80 m)."""
    _proj, ed, hist = cenario
    from tools.exemplo_3d import completar_modelo_de_teste
    completar_modelo_de_teste(ed)
    xmin, _ymin, _xmax, ymax = tp.caixa_das_plantas(ed)
    hist.executar(tp.criar_automatico(ed, ed.pavimentos[1].id, 50))
    g = ed.grupos_titulos[0]
    assert g.automatico and g.texto == tp.TEXTO_AUTOMATICO
    (x, y), = g.pontos
    topo_eixos = max(q[1] for e in ed.eixos for q in e.pontos)       # o modelo de teste tem eixos
    assert math.isclose(x, xmin) and math.isclose(y, max(ymax, topo_eixos + 0.80) + 0.75)
    with pytest.raises(cm.ComandoRecusado):
        tp.criar_automatico(ed, ed.pavimentos[1].id, 50)
    from estructo.modelo import Eixo
    hist.executar(tp.apagar_em_todos(ed, g.id))
    ed.eixos = [Eixo("A", pontos=[(0.0, -1.0), (0.0, ymax + 1.0)], orientacao="Vertical")]
    hist.executar(tp.criar_automatico(ed, ed.pavimentos[1].id, 50))
    (x, y), = ed.grupos_titulos[0].pontos
    assert math.isclose(y, ymax + 1.0 + 0.80 + 0.75)


def test_duplicar_edificio_religa_o_grupo_e_os_apagados(cenario):
    from estructo.modelo import duplicar_edificio
    proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    g = ed.grupos_titulos[0]
    hist.executar(cm.apagar(ed, [_inst(ed, g)["Tipo"].id]))
    novo = duplicar_edificio(proj, ed, "Cópia")
    g2 = novo.grupos_titulos[0]
    assert g2.id != g.id and g2.apagados == [next(p.id for p in novo.pavimentos if p.nome == "Tipo")]
    assert len(tp.instancias(novo, g2.id)) == 4 and not tp.instancias(novo, g.id)


def test_titulo_replicado_nao_muda_a_assinatura_do_modelo(cenario):
    """D-16: desenho não invalida o cálculo; o título solto já ficava fora, o replicado também."""
    from estructo.processamento import assinatura_edificio
    _proj, ed, hist = cenario
    antes = assinatura_edificio(ed)
    hist.executar(tp.criar_em_todos(ed, ed.pavimentos[1].id, _titulo()))
    hist.executar(cm.mover(ed, [tp.instancias(ed, ed.grupos_titulos[0].id)[0][1].id], 1.0, 0.0))
    assert assinatura_edificio(ed) == antes


def test_folha_de_formas_emitida_passa_a_atualizar_quando_o_grupo_muda(cenario):
    """G.18c: mover a instância do Térreo leva as outras; as folhas de fôrmas emitidas de cada planta passam a
    «Atualizar»."""
    from estructo.modelo import emissao as em
    _proj, ed, hist = cenario
    pavs = {p.nome: p for p in ed.pavimentos}
    hist.executar(tp.criar_em_todos(ed, pavs["Térreo"].id, _titulo()))
    folhas = [em.Folha(f"Fôrmas — {n}", pavimento_id=pavs[n].id) for n in ("Térreo", "Cobertura")]
    ed.folhas += folhas
    for f in folhas:
        em.emitir(f, "05/12/2026")
    g = ed.grupos_titulos[0]
    hist.executar(cm.mover(ed, [_inst(ed, g)["Térreo"].id], 0.5, 0.0))
    assert [f.status for f in folhas] == [em.ATUALIZAR, em.ATUALIZAR]


def test_comandos_do_mcp_dos_titulos(cenario):
    """Nomes estáveis no catálogo da IA (PLANEJAMENTO 10.1): criar em todos, desvincular, vincular e apagar em todos."""
    from estructo.aplicacao import catalogo as cat
    _proj, ed, hist = cenario
    pav = ed.pavimentos[1]
    hist.executar(cat.CATALOGO["criar_titulo_em_todos"].funcao(ed, pav.id, "FÔRMAS {PAVIMENTO}", [1.0, 2.0]))
    g = ed.grupos_titulos[0]
    assert g.pontos == [(1.0, 2.0)] and len(tp.instancias(ed, g.id)) == len(ed.pavimentos)
    d = tp.instancias(ed, g.id)[0][1]
    hist.executar(cat.CATALOGO["desvincular_titulo"].funcao(ed, d.id))
    assert d.desvinculado
    hist.executar(cat.CATALOGO["desvincular_titulo"].funcao(ed, d.id, vincular=True))
    assert not tp.instancias(ed, g.id)[0][1].desvinculado
    hist.executar(cat.CATALOGO["apagar_titulo_em_todos"].funcao(ed, g.id))
    assert ed.grupos_titulos == []
