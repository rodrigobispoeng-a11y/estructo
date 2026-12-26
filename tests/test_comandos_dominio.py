"""H.2: comandos de domínio transacionais com diferença, rollback, desfazer e refazer.

Oráculo: o estado esperado depois de cada passo é escrito à mão no teste (coordenadas
transladadas somadas à mão, listas de IDs esperadas), e o desfazer tem de devolver o projeto
igual, campo a campo, ao estado guardado antes (cópia profunda tirada antes do comando).
"""
import copy

import pytest

from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from tests.test_elementos_fisicos import L, _modelo, _pav, _pilar, _quadrado


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return proj, e, cmd.Historico(proj)


def _ids(e, nome_pav="Tipo"):
    pav = _pav(e, nome_pav)
    return {x.nome: x.id for x in (*pav.vigas, *pav.lajes, *pav.aberturas)} | {p.nome: p.id for p in e.pilares}


def test_criar_desfazer_refazer(ctx):
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    antes = copy.deepcopy(e)
    rev0 = proj.revisao
    v3 = el.Viga("V3", pontos=[(0.0, 4.0), (3.0, 4.0)])
    dif = h.executar(cmd.criar(e, v3, tipo.id))
    assert dif.ids() == {"criados": [v3.id], "alterados": [], "apagados": []}
    assert tipo.vigas[-1] is v3 and proj.revisao == rev0 + 1
    h.desfazer()
    assert e == antes
    h.refazer()
    assert tipo.vigas[-1] is v3          # o mesmo objeto volta (a interface guarda a referência)


def test_alterar_guarda_antes_e_depois(ctx):
    _, e, h = ctx
    tipo = _pav(e, "Tipo")
    v1 = tipo.vigas[0]
    dif = h.executar(cmd.alterar(e, v1.id, h=0.60, nome="V12"))
    (entrada,) = dif.alterados
    assert (entrada.antes.h, entrada.depois.h) == (0.40, 0.60)
    assert sorted(dif.campos_alterados(v1.id)) == ["h", "nome"]
    assert (v1.h, v1.nome) == (0.60, "V12")
    h.desfazer()
    assert (v1.h, v1.nome) == (0.40, "V1")   # o próprio objeto volta aos valores de antes


def test_alterar_nasce_morre_sincroniza_lances(ctx):
    _, e, h = ctx
    p1 = e.pilares[0]
    cob, tipo = _pav(e, "Cobertura"), _pav(e, "Tipo")
    # D-590: P1 chega à Cobertura (lances no Térreo, no Tipo e na Cobertura); encurtado até o Tipo, perde um
    h.executar(cmd.alterar(e, p1.id, morre_pavimento_id=tipo.id))
    assert [lc.pavimento_id for lc in p1.lances][-1] == tipo.id and len(p1.lances) == 2
    h.desfazer()
    assert len(p1.lances) == 3 and p1.lances[-1].pavimento_id == cob.id


def test_alterar_campo_desconhecido_ou_id_e_recusado(ctx):
    _, e, _ = ctx
    with pytest.raises(cmd.ComandoRecusado):
        cmd.alterar(e, e.pilares[0].id, inventado=1)
    with pytest.raises(cmd.ComandoRecusado):
        cmd.alterar(e, e.pilares[0].id, id="outro")


def test_mover_translada_toda_a_geometria(ctx):
    _, e, h = ctx
    ids = _ids(e)
    # V1 junto: a L1 tem o contorno pela V1 e não se move sozinha (pedido de 10/11/2026 00h00)
    h.executar(cmd.mover(e, [ids["L1"], ids["A1"], ids["V1"], ids["V2"], ids["P2"]], 0.5, -1.0))
    tipo = _pav(e, "Tipo")
    # oráculo: cada vértice + (0,5; −1,0)
    assert tipo.lajes[0].contorno[2] == (6.5, 3.0)
    assert tipo.lajes[0].furos[0][0] == (1.5, 0.0)
    assert tipo.aberturas[0].contorno[0] == (4.5, 0.0)
    assert tipo.vigas[1].pontos == [(3.5, -1.0), (3.5, 3.0)]
    assert (e.pilares[1].x, e.pilares[1].y) == (6.5, -1.0)
    h.desfazer()
    assert tipo.lajes[0].contorno == L


def test_copiar_religa_relacoes_internas(ctx):
    _, e, h = ctx
    ids = _ids(e)
    dif = h.executar(cmd.copiar(e, [ids["L1"], ids["A1"]], 10.0, 0.0))
    tipo = _pav(e, "Tipo")
    laje2, ab2 = tipo.lajes[1], tipo.aberturas[1]
    assert (laje2.nome, ab2.nome) == ("L1'", "A1'")
    assert ab2.laje_id == laje2.id                       # relação interna vai para a cópia
    assert laje2.vigas_contorno == [ids["V1"]]           # relação externa fica
    assert laje2.contorno[1] == (16.0, 0.0)              # oráculo: 6 + 10
    assert {x.id for x in dif.criados} == {laje2.id, ab2.id}
    assert not {laje2.id, ab2.id} & {ids["L1"], ids["A1"]}
    h.desfazer()
    assert len(tipo.lajes) == 1 and len(tipo.aberturas) == 1


def test_apagar_com_dependentes_e_recusado_sem_propagar(ctx):
    _, e, h = ctx
    ids = _ids(e)
    with pytest.raises(cmd.ComandoRecusado, match="L1, V2"):
        cmd.apagar(e, [ids["V1"]])


def test_apagar_propagando(ctx):
    _, e, h = ctx
    ids = _ids(e)
    antes = copy.deepcopy(e)
    tipo = _pav(e, "Tipo")
    # apagar V2 e L1: a A1 vai junto (hospedada na laje); ninguém mais depende deles
    dif = h.executar(cmd.apagar(e, [ids["L1"], ids["V2"]], propagar=True))
    assert sorted(dif.ids()["apagados"]) == sorted([ids["L1"], ids["V2"], ids["A1"]])
    assert dif.alterados == ()
    assert [v.nome for v in tipo.vigas] == ["V1"] and tipo.lajes == [] and tipo.aberturas == []
    h.desfazer()
    assert e == antes


def test_apagar_pilar_propagando_tira_o_apoio(ctx):
    _, e, h = ctx
    ids = _ids(e)
    antes = copy.deepcopy(e)
    dif = h.executar(cmd.apagar(e, [ids["P2"]], propagar=True))
    v1 = _pav(e, "Tipo").vigas[0]
    assert v1.apoios == [ids["P1"]]
    assert dif.ids()["alterados"] == [ids["V1"]] and dif.campos_alterados(ids["V1"]) == ["apoios"]
    h.desfazer()
    assert e == antes


def test_rollback_quando_a_validacao_recusa(ctx):
    proj, e, h = ctx
    ids = _ids(e)
    antes = copy.deepcopy(e)
    rev = proj.revisao
    tipo = _pav(e, "Tipo")
    with pytest.raises(cmd.ComandoRecusado, match="sai do contorno"):
        h.executar(cmd.mover(e, [ids["A1"]], 20.0, 0.0))      # abertura sai da laje
    with pytest.raises(cmd.ComandoRecusado, match="nome de viga repetido"):
        h.executar(cmd.criar(e, el.Viga("V1", pontos=[(0, 0), (1, 0)]), tipo.id))
    with pytest.raises(cmd.ComandoRecusado, match="espessura"):
        h.executar(cmd.alterar(e, ids["L1"], espessura=0.0))
    assert e == antes and proj.revisao == rev and not h.pode_desfazer


def test_novo_comando_limpa_o_refazer(ctx):
    _, e, h = ctx
    ids = _ids(e)
    h.executar(cmd.alterar(e, ids["V1"], b=0.20))
    h.desfazer()
    assert h.pode_refazer
    h.executar(cmd.alterar(e, ids["V1"], b=0.25))
    assert not h.pode_refazer


def test_sequencia_longa_desfaz_tudo(ctx):
    _, e, h = ctx
    ids = _ids(e)
    tipo = _pav(e, "Tipo")
    _pilar(e, "P3", "Fundação", "Tipo", 11.5, 11.5)     # apoio da L2 (C-03), dentro dela antes e depois de mover
    antes = copy.deepcopy(e)
    # cópia 6 m à direita, com a V1' apoiada no P2 (C-02/C-04, 10/11/2026)
    h.executar(cmd.criar(e, el.Laje("L2", contorno=_quadrado(10, 10, 3)), tipo.id))
    h.executar(cmd.copiar(e, [ids["V1"], ids["V2"]], 6.0, 0.0))
    h.executar(cmd.mover(e, [tipo.lajes[1].id], 1.0, 1.0))
    h.executar(cmd.apagar(e, [ids["P2"]], propagar=True))
    h.executar(cmd.alterar(e, ids["P1"], nome="P10"))
    while h.pode_desfazer:
        h.desfazer()
    assert e == antes
    while h.pode_refazer:
        h.refazer()
    assert e.pilares[0].nome == "P10" and len(e.pilares) == 2 and len(tipo.vigas) == 4


def test_ligacao_com_qundostack(qapp, ctx):
    from PySide6.QtGui import QUndoStack

    from estructo_ui.desfazer import ComandoDominio
    _, e, h = ctx
    ids = _ids(e)
    pilha = QUndoStack()
    pilha.push(ComandoDominio(h, cmd.alterar(e, ids["V1"], h=0.70)))
    v1 = _pav(e, "Tipo").vigas[0]
    assert v1.h == 0.70 and pilha.undoText() == "Alterar V1"
    pilha.undo()
    assert v1.h == 0.40 and h.pode_refazer
    pilha.redo()
    assert v1.h == 0.70 and h.pode_desfazer


def test_desfazer_depois_de_trocar_o_objeto_do_edificio(ctx):
    """A janela Dados do edifício troca o objeto inteiro (cópia profunda); o desfazer acha o
    edifício pelo ID e continua valendo."""
    proj, e, h = ctx
    ids = _ids(e)
    h.executar(cmd.alterar(e, ids["V1"], h=0.55))
    proj.edificios[0] = copy.deepcopy(e)
    h.desfazer()
    assert _pav(proj.edificios[0], "Tipo").vigas[0].h == 0.40


# --- achados do revisor (rodada 1) --------------------------------------------------------------
def test_validacao_que_quebra_faz_rollback(ctx):
    proj, e, h = ctx
    p1 = e.pilares[0]
    lances = p1.lances
    antes = copy.deepcopy(e)
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(e, p1.id, lances=None))
    assert e == antes and p1.lances is lances and not h.pode_desfazer


def test_diferenca_obsoleta_e_recusada_sem_mexer(ctx):
    proj, e, h = ctx
    ids = _ids(e)
    d_apaga = cmd.apagar(e, [ids["V2"]], propagar=True)
    d_mov = cmd.mover(e, [ids["V1"], ids["V2"]], 1.0, 0.0)
    h.executar(d_apaga)
    depois = copy.deepcopy(e)
    rev = proj.revisao
    with pytest.raises(cmd.ComandoRecusado, match="não existe"):
        h.executar(d_mov)
    assert e == depois and proj.revisao == rev and len(h.desfazer_pilha) == 1


def test_revisao_nao_se_altera_por_comando(ctx):
    _, e, _ = ctx
    with pytest.raises(cmd.ComandoRecusado):
        cmd.alterar(e, e.pilares[0].id, revisao=99)


def test_desfazer_sem_nada_e_recusado(ctx):
    _, _, h = ctx
    with pytest.raises(cmd.ComandoRecusado):
        h.desfazer()
    with pytest.raises(cmd.ComandoRecusado):
        h.refazer()


def test_intercalado_com_alterar_valor_no_qundostack(qapp, ctx):
    from PySide6.QtGui import QUndoStack

    from estructo_ui.desfazer import AlterarValor, ComandoDominio
    _, e, h = ctx
    ids = _ids(e)
    v1 = _pav(e, "Tipo").vigas[0]
    antes = copy.deepcopy(e)
    pilha = QUndoStack()
    pilha.push(ComandoDominio(h, cmd.mover(e, [ids["V1"]], 0.05, 0.0)))   # fica no P1 (C-04)
    pilha.push(AlterarValor("b", "v1.b", lambda: v1.b, lambda x: setattr(v1, "b", x), 0.30))
    pilha.push(ComandoDominio(h, cmd.alterar(e, ids["V1"], h=0.80)))
    assert (v1.pontos[0], v1.b, v1.h) == ((0.05, 0.0), 0.30, 0.80)
    while pilha.canUndo():
        pilha.undo()
    assert e == antes
    while pilha.canRedo():
        pilha.redo()
    assert (v1.pontos[0], v1.b, v1.h) == ((0.05, 0.0), 0.30, 0.80)


# --- J.1k: copiar/aplicar propriedades e ponto fixo do pilar (PLA-38, PLA-42) ---------------------------------
def _edificio_pilares():
    from tools.exemplo_3d import edificio_exemplo
    return edificio_exemplo()


def test_aplicar_propriedades_entre_pilares_e_recusa_tipo_diferente():
    e = _edificio_pilares()
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    origem, alvo = e.pilares[5], e.pilares[0]
    origem.fck, origem.revestimento = 40.0, 0.02
    origem.insercao, alvo.angulo = "Canto 1", 1.5707963267948966      # revisão M1: ângulo e ponto fixo não vão
    pos = (alvo.x, alvo.y, alvo.nome, alvo.angulo, alvo.insercao)
    dif = cmd.aplicar_propriedades(e, origem.id, [alvo.id, origem.id])
    assert [x.id for x in dif.alterados] == [alvo.id]                    # a própria origem não entra
    cmd.aplicar(e, dif)
    assert (alvo.fck, alvo.revestimento) == (40.0, 0.02)
    assert (alvo.x, alvo.y, alvo.nome, alvo.angulo, alvo.insercao) == pos   # posição, giro, ponto fixo e nome ficam
    so = {lc.pavimento_id: (lc.b, lc.h) for lc in origem.lances}
    assert all((lc.b, lc.h) == so[lc.pavimento_id] for lc in alvo.lances if lc.pavimento_id in so)
    cmd.reverter(e, dif)
    assert alvo.fck != 40.0
    with pytest.raises(cmd.ComandoRecusado):
        cmd.aplicar_propriedades(e, origem.id, [tipo.vigas[0].id])


def test_ponto_fixo_mantem_o_pilar_e_o_canto_parado():
    from estructo.geometria.solidos import retangulo_pilar
    e = _edificio_pilares()
    p = e.pilares[0]
    pav = p.lances[0].pavimento_id
    p.x, p.y, p.angulo, p.insercao = 0.0, 0.0, 0.0, "Centro"
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.40
    antes = sorted(retangulo_pilar(p.x, p.y, 0.20, 0.40, p.angulo, p.insercao))
    cmd.aplicar(e, cmd.fixar_canto_pilar(e, p.id, "Canto 1", pav))
    # manual: canto 1 (x e y locais mínimos) de um 20 × 40 centrado na origem = (−0,10; −0,20)
    assert (p.x, p.y, p.insercao) == (pytest.approx(-0.10), pytest.approx(-0.20), "Canto 1")
    depois = sorted(retangulo_pilar(p.x, p.y, 0.20, 0.40, p.angulo, p.insercao))
    assert [c for q in depois for c in q] == pytest.approx([c for q in antes for c in q])
    # a seção cresce para 30 × 60 e o canto 1 continua em (−0,10; −0,20)
    assert min(retangulo_pilar(p.x, p.y, 0.30, 0.60, p.angulo, p.insercao)) == (pytest.approx(-0.10), pytest.approx(-0.20))
    # girado 90°: o x local aponta para o +y global; canto 3 (+b/2; +h/2) local = (0,10; 0,20) → global (−0,20; 0,10)
    import math
    p.x, p.y, p.angulo, p.insercao = 0.0, 0.0, math.pi / 2, "Centro"
    cmd.aplicar(e, cmd.fixar_canto_pilar(e, p.id, "Canto 3", pav))
    assert (p.x, p.y) == (pytest.approx(-0.20), pytest.approx(0.10))
    cmd.aplicar(e, cmd.fixar_canto_pilar(e, p.id, "Centro", pav))       # tira o ponto fixo sem mover
    assert (p.x, p.y, p.insercao) == (pytest.approx(0.0, abs=1e-12), pytest.approx(0.0, abs=1e-12), "Centro")


def test_laje_de_contorno_por_vigas_nao_se_move_sozinha(ctx):
    """Pedido de 10/11/2026 00h00: a laje formada por vigas não existe sem elas; sozinha, Mover, Girar e Espelhar
    recusam; junto com outros elementos, ela fica e os outros vão. Oráculo: coordenadas somadas à mão."""
    import math
    _, e, h = ctx
    ids = _ids(e)
    tipo = _pav(e, "Tipo")
    for fazer in (lambda s: cmd.mover(e, s, 1.0, 0.0), lambda s: cmd.girar(e, s, (0.0, 0.0), math.pi / 2),
                  lambda s: cmd.espelhar(e, s, (0.0, 0.0), (0.0, 1.0), apagar_originais=True)):
        with pytest.raises(cmd.ComandoRecusado, match="L1: o contorno vem das vigas"):
            fazer([ids["L1"]])
    assert cmd.lajes_presas(e, [ids["L1"], ids["A1"]]) == [ids["L1"]]
    assert cmd.lajes_presas(e, [ids["L1"], ids["V1"]]) == []
    h.executar(cmd.mover(e, [ids["L1"], ids["A1"]], 1.0, 0.0))
    assert tipo.lajes[0].contorno == L                                   # a laje ficou
    assert tipo.aberturas[0].contorno[0] == (5.0, 1.0)                   # a abertura: (4; 1) + (1; 0)
    # as cópias continuam valendo (a laje copiada é outra laje)
    assert cmd.espelhar(e, [ids["L1"]], (0.0, 0.0), (0.0, 1.0)).criados
