"""MET.38f: tampa de perfil, duas vigas no mesmo apoio, tubos parafusados na chapa de nó e o bisel da diagonal do joelho. As medidas esperadas se calculam aqui,
pelas dos perfis no catálogo: W 200 × 46,1 (h 203), W 310 × 38,7 (tw 5,8), W 410 × 38,8 (tw 6,4), TQ 150 × 6,30, TQ 80 × 4,75. O modelo de cada figura já passa
pela conferência de choques em `test_mais_ligacoes_met38d`."""
import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import cnc_pecas
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import numeracao as nu
from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import ligar_pecas as lp
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo_ui.vista_trabalho import figura_da_ligacao as fg

TUBO = "TQ 150 × 6,30"


def ligar(ident, monkeypatch=None, perfil="", **valores):
    if perfil:
        monkeypatch.setattr(fg, "H", perfil)
    m = ct.POR_ID[ident]
    projeto, e, ids = fg.exemplo(m)
    historico = cm.Historico(projeto)
    historico.executar(lm.lancar(e, lp.candidatas(e, m.tipo, ids, {**m.parametros(), **valores})))
    return e, e.ligacoes_metalicas[0], ids, historico


def recusa(ident, monkeypatch=None, perfil="", **valores) -> str:
    try:
        return ligar(ident, monkeypatch, perfil, **valores)[1].problema
    except (lm.LigacaoInvalida, cm.ComandoRecusado) as erro:
        return str(erro)


def chapa(e, x, chave):
    return next(c for c in e.chapas_metalicas if c.id == x.criadas[chave])


def cantos(c) -> np.ndarray:
    """mm, no modelo, no meio da espessura."""
    return 1000 * np.array([c.ponto(*q) for q in c.contorno])


def caixa(c):
    q = cantos(c)
    return q.min(axis=0), q.max(axis=0)


# --- a tampa ------------------------------------------------------------------------------------------------------------
def test_tampa_do_tubo_fica_dentro_do_comprimento_da_peca():
    """Pilar de 1.200 mm. A chapa é de 6,3 mm (lado até 150) e passa 10 mm de cada lado: o cordão de 5 mm e mais 5."""
    e, x, (pilar,), h = ligar("tampa")
    c = chapa(e, x, "CH")
    a, b = caixa(c)
    assert c.espessura == 6.3 and np.allclose(a[:2], -85.0) and np.allclose(b[:2], 85.0)
    assert a[2] == pytest.approx(1200.0 - 6.3 / 2)                                   # a face de cima dela no topo lançado
    q = pa.prismas(e, {pilar})[0]
    assert 1000 * (q.s1 - q.s0) == pytest.approx(1200.0 - 6.3)
    assert [s.principal for s in e.soldas_metalicas] == [pilar] and e.soldas_metalicas[0].uniao == ps.FABRICA
    h.desfazer()
    assert not e.chapas_metalicas and 1000 * (pa.prismas(e, {pilar})[0].s1) == pytest.approx(1200.0)


def test_tampa_por_fora_nas_duas_pontas_e_a_redonda(monkeypatch):
    e, x, (pilar,), _h = ligar("tampa-duas", encurtar=False, sobra=0.0, espessura=8.0)
    assert sorted(caixa(c)[0][2] for c in e.chapas_metalicas) == pytest.approx([-4.0, 504.0])
    assert not x.cortes
    monkeypatch.setattr(fg, "TUBO", "TC 73,00 × 4,75")
    e, x, _ids, _h = ligar("tampa", sobra=5.0)
    r = np.linalg.norm(cantos(chapa(e, x, "CH"))[:, :2], axis=1)
    assert np.allclose(r, 73.0 / 2 + 5.0, atol=0.05)


def test_o_furo_de_respiro_e_o_que_a_tampa_recusa(monkeypatch):
    e, x, _ids, _h = ligar("tampa-respiro")
    assert chapa(e, x, "CH").furos == [(0.0, 0.0, 16.0)]
    e, x, _ids, _h = ligar("tampa-respiro", respiro="2", d_respiro=20.0)
    assert sorted(abs(k) for f in chapa(e, x, "CH").furos for k in f[:2]) == pytest.approx([0.0, 0.0, 0.0375, 0.0375])      # a 1/4 do lado
    assert "não cabe" in recusa("tampa-respiro", d_respiro=100.0, respiro="2")
    monkeypatch.setattr(fg, "TUBO", "W 200 × 46,1")
    assert "não é tubo" in recusa("tampa-respiro")


def test_a_mesma_ponta_nao_leva_duas_tampas():
    e, x, ids, h = ligar("tampa")
    com = lambda onde: lp.candidatas(e, lm.TAMPA, ids, {**lm.padroes(lm.TAMPA), "ponta": onde})  # noqa: E731
    with pytest.raises((lm.LigacaoInvalida, cm.ComandoRecusado), match="já é de TP1"):
        h.executar(lm.lancar(e, com(lm.NO_FIM)))
    h.executar(lm.lancar(e, com(lm.NO_INICIO)))
    assert len(e.chapas_metalicas) == 2


# --- as duas vigas ------------------------------------------------------------------------------------------------------
def test_duas_vigas_uma_chapa_para_cada_uma_do_mesmo_lado():
    e, x, (pilar, viga, outra), _h = ligar("duas-vigas-pilar")
    assert x.pecas == [viga, pilar, outra]
    a, b = caixa(chapa(e, x, "CH")), caixa(chapa(e, x, "CHV"))
    assert a[0][0] == pytest.approx(203.0 / 2) and b[1][0] == pytest.approx(-203.0 / 2)            # cada uma na mesa dela
    assert a[0][1] == pytest.approx(b[0][1])                                         # e as duas do mesmo lado das almas
    assert abs(a[0][1]) == pytest.approx((5.8 + chapa(e, x, "CH").espessura) / 2, abs=0.1)
    assert sorted(len(g.lugares) for g in e.parafusos_metalicos) == [3, 3]
    assert not lp.candidatas(e, lm.SIMPLES, [pilar, viga, outra])                    # as duas pontas já têm ligação


def test_chapa_que_atravessa_o_tubo():
    e, x, _ids, _h = ligar("duas-vigas-atravessa")
    c = chapa(e, x, "CH")
    a, b = caixa(c)
    assert len(e.chapas_metalicas) == 1 and a[0] == pytest.approx(-b[0]) and b[0] > 75.0 + 50.0
    assert len(x.rasgos) == 2
    for lado, (_i, p, q, _n, largura) in zip((1, -1), x.rasgos):
        assert 1000 * p[0] == pytest.approx(lado * 75.0) and largura == pytest.approx(c.espessura + gl.RASGO)
        assert (1000 * p[2], 1000 * q[2]) == pytest.approx((a[2], b[2]))
    assert "«Soldas»" in " ".join(gl.gerar(e, x).avisos)


def test_o_que_as_duas_vigas_recusam(monkeypatch):
    assert "não é tubo" in recusa("duas-vigas-pilar", atravessa=True)
    assert "é uma só" in recusa("duas-vigas-atravessa", lado=lm.DOIS_LADOS)
    _projeto, e, ids = fg.exemplo(ct.POR_ID["duas-vigas-pilar"])
    e.barras_metalicas[2].fim = (0.0, 1.6, 1.2)                                       # em esquadro, e não do outro lado
    assert not lp.candidatas(e, lm.DUAS, ids)


def test_o_tubo_rasgado_continua_com_as_linhas_ao_longo():
    """De cima a baixo, fora da altura dos rasgos: onde cada dobra dos quatro cantos começa e acaba."""
    from estructo.geometria.solidos import solidos_do_elemento
    e, x, ids, _h = ligar("duas-vigas-atravessa")
    s = solidos_do_elemento(e, ids[0])[0]
    v, topo = np.array(s.vertices), max(q[2] for _i, _p, q, _n, _l in x.rasgos)
    assert sum(1 for a, b in s.arestas if {round(v[a, 2], 6), round(v[b, 2], 6)} == {round(topo, 6), 2.4}) == 8


def test_no_pilar_lancado_em_planta_a_chapa_nao_atravessa(monkeypatch):
    """Achado da revisão: o rasgo só se abre no tubo lançado como barra."""
    from estructo.geometria.ligacoes_duas_vigas import fazer
    from estructo.geometria import ligacoes_duas_vigas as dv
    _projeto, e, ids = fg.exemplo(ct.POR_ID["duas-vigas-atravessa"])
    x = lp.candidatas(e, lm.DUAS, ids, {"atravessa": True})[0]
    obra = gl._Obra(e, x)                                                            # noqa: SLF001
    monkeypatch.setattr(obra, "tipo", lambda i: ps.PILAR)
    monkeypatch.setattr(dv.gl, "_encontros", gl._encontros)                          # noqa: SLF001
    with pytest.raises(lm.LigacaoInvalida, match="como barra"):
        fazer(obra, lm.conferir(lm.DUAS, x.parametros), gl.Feito())


def _cruz(perfil=TUBO, y=0.0):
    """Um pilar e quatro vigas em cruz; as duas primeiras a `y` do eixo dele."""
    m = ct.POR_ID["duas-vigas-atravessa"]
    projeto, e, ids = fg.exemplo(m)
    for k, fim in enumerate(((0.0, 1.6, 1.2), (0.0, -1.6, 1.2)), 4):
        b = replace(e.barras_metalicas[1], nome=f"B{k}", id=f"b{k}", inicio=(0.0, 0.0, 1.2), fim=fim)
        e.barras_metalicas.append(b)
    for b in e.barras_metalicas[1:3]:
        b.inicio, b.fim = (b.inicio[0], y, b.inicio[2]), (b.fim[0], y, b.fim[2])
    return projeto, e, [b.id for b in e.barras_metalicas]


def test_quatro_vigas_em_cruz_dao_duas_ligacoes():
    projeto, e, ids = _cruz()
    novas = lp.candidatas(e, lm.DUAS, ids)
    assert [sorted(x.pecas) for x in novas] == [sorted([ids[0], *ids[1:3]]), sorted([ids[0], *ids[3:]])]
    h = cm.Historico(projeto)
    um = lambda pecas: lp.candidatas(e, lm.DUAS, pecas, {"atravessa": True})  # noqa: E731
    h.executar(lm.lancar(e, um(ids[:3])))
    with pytest.raises((lm.LigacaoInvalida, cm.ComandoRecusado), match="DV1 já atravessa"):
        h.executar(lm.lancar(e, um([ids[0], *ids[3:]])))


def test_na_mesma_acao_a_segunda_chapa_ve_o_rasgo_da_primeira():
    projeto, e, ids = _cruz()
    novas, puladas = lp.candidatas(e, lm.DUAS, ids, {"atravessa": True}), []
    cm.Historico(projeto).executar(lm.lancar(e, novas, puladas=puladas))
    assert len(novas) == 2 and [x.nome for x in e.ligacoes_metalicas] == ["DV1"] and "DV1 já atravessa" in puladas[0]


def test_subir_as_quatro_vigas_leva_as_duas_chapas():
    """A 1,20 e a 1,70 m; meio metro acima, a primeira vai para onde a segunda estava, e a segunda também subiu."""
    projeto, e, ids = _cruz()
    e.barras_metalicas[0].fim = (0.0, 0.0, 4.0)
    for b in e.barras_metalicas[3:]:
        b.inicio, b.fim = (*b.inicio[:2], 1.7), (*b.fim[:2], 1.7)
    h = cm.Historico(projeto)
    for tres in (ids[:3], [ids[0], *ids[3:]]):
        h.executar(lm.lancar(e, lp.candidatas(e, lm.DUAS, tres, {"atravessa": True})))
    sobem = tuple(cm.Entrada(b.id, "BarraMetalica", "", antes=b, depois=replace(b, inicio=(*b.inicio[:2], b.inicio[2] + 0.5), fim=(*b.fim[:2], b.fim[2] + 0.5)))
                  for b in e.barras_metalicas[1:])
    h.executar(lm.ajustar_ligacoes(e, cm.Diferenca("subir", e.id, alterados=sobem)))
    assert [(x.problema, len(x.rasgos)) for x in e.ligacoes_metalicas] == [("", 2), ("", 2)]


def test_no_pilarete_a_tampa_de_cima_deixa_a_base():
    projeto, e, ids = _cruz()
    e.barras_metalicas[0].fim = (0.0, 0.0, 0.3)
    del e.barras_metalicas[1:]
    h = cm.Historico(projeto)
    for tipo in (lm.TAMPA, lm.BASE):
        h.executar(lm.lancar(e, lp.candidatas(e, tipo, ids[:1])))
    assert [x.tipo for x in e.ligacoes_metalicas] == [lm.TAMPA, lm.BASE]


def test_a_chapa_no_canto_do_tubo_se_recusa():
    """Tubo de 150: a face vai até 75 mm do eixo, e o canto toma 3 paredes de 6,3. A 60 mm, com meia alma e a chapa, passa de 56."""
    projeto, e, ids = _cruz(y=0.06)
    with pytest.raises((lm.LigacaoInvalida, cm.ComandoRecusado), match="canto do tubo"):
        cm.Historico(projeto).executar(lm.lancar(e, lp.candidatas(e, lm.DUAS, ids[:3], {"atravessa": True})))


def test_a_ponta_com_tampa_nao_recebe_outra_ligacao():
    e, x, ids, h = ligar("tampa-duas")
    with pytest.raises((lm.LigacaoInvalida, cm.ComandoRecusado), match="já é da tampa TP1"):
        h.executar(lm.lancar(e, lp.candidatas(e, lm.BASE, ids) or [lm.LigacaoMetalica("PB1", lm.BASE, ids)]))


def test_o_lugar_das_duas_vigas_e_o_da_tampa_na_copia():
    from estructo.modelo import ligacoes_iguais as lgi
    duas = lm.LigacaoMetalica(tipo=lm.DUAS, pecas=["v", "p", "w"])
    simples = lambda viga, apoio="p": lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[viga, apoio])  # noqa: E731
    mesmo = lambda a, b: lgi._mesmo_lugar(None, a, b)  # noqa: E731, SLF001
    assert mesmo(duas, simples("w")) and mesmo(simples("v"), duas) and not mesmo(duas, simples("v", "q"))
    tampa = lambda onde: lm.LigacaoMetalica(tipo=lm.TAMPA, pecas=["p"], parametros={"ponta": onde})  # noqa: E731
    assert not mesmo(tampa(lm.NO_INICIO), tampa(lm.NO_FIM)) and mesmo(tampa(lm.NAS_DUAS_PONTAS), tampa(lm.NO_FIM))
    virada = lm.LigacaoMetalica(tipo=lm.TAMPA, pecas=["p"], parametros={"ponta": lm.NO_INICIO}, invertidas=["p"])
    assert mesmo(virada, tampa(lm.NO_FIM)) and not mesmo(virada, tampa(lm.NO_INICIO))                # a viga espelhada passou a começar na outra ponta


def test_duas_vigas_em_u_espelhadas_se_refazem_com_o_recorte_na_mesma_mesa():
    """D-4241: o espelho deixa o U de cabeça para baixo na seção dele, e o recorte de cima não pode ir para a mesa de baixo quando a ligação se refaz."""
    from estructo.geometria.pecas_de_aco import prismas
    from estructo.modelo import barras_metalicas as bm
    projeto, e, _ids = fg.exemplo(ct.POR_ID["duas-vigas-pilar"])
    h = cm.Historico(projeto)
    barra = lambda nome, a, b, perfil: bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil)  # noqa: E731
    apoio = barra("AP", (50.0, 0.0, 9.0), (56.0, 0.0, 9.0), "W 310 × 38,7")
    us = [barra(n, (53.0, 0.0, 9.0), (53.0, y, 9.0), "U 200 × 75 × 4,75") for n, y in (("U1", 3.0), ("U2", -3.0))]
    e.barras_metalicas += [apoio, *us]
    [x] = lp.candidatas(e, lm.DUAS, [us[0].id, apoio.id, us[1].id], {"recorte_cima": 50.0, "recorte_baixo": 0.0})
    h.executar(lm.lancar(e, [x]))

    def recortes():
        x = e.ligacoes_metalicas[-1]
        assert not x.problema
        pecas = {i: prismas(e, {i}, inteiras=True)[0] for i in {r[0] for r in x.recortes}}
        return sorted(round(float((r[1][2] + r[2][2]) / 2 + (r[3] + r[4]) / 2 * pecas[r[0]].R[2, 2]), 4) for r in x.recortes)
    antes = recortes()
    assert len(antes) == 2 and min(antes) > 9.0                                      # os dois na mesa de cima
    h.executar(cm.espelhar(e, [apoio.id, *(u.id for u in us), e.ligacoes_metalicas[-1].id], (60.0, 0.0), (60.0, 1.0), apagar_originais=True))
    h.executar(lm.ajustar_ligacoes(e, cm.alterar(e, us[0].id, perfil="U 200 × 75 × 3,00")))
    assert recortes() == pytest.approx(antes, abs=0.003)


# --- os tubos na chapa de nó --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("ident, chapas", [("no-tubo-rasgada", 1), ("no-tubo-sanduiche", 3)])
def test_tubo_parafusado(ident, chapas):
    """TQ 80 × 4,75: a chapa entra 120 mm no rasgo (1,5 × 80). Encostada na de nó, ou no plano dela entre duas."""
    e, x, ids, _h = ligar(ident)
    nome = {i: k for k, i in x.criadas.items()}
    do_tubo = [c for c in e.chapas_metalicas if nome[c.id].startswith(("CR", "CS"))]
    assert len(do_tubo) == 2 * chapas
    no = next(c for c in e.chapas_metalicas if nome[c.id] == "CH")
    n = np.array(no.normal)
    longe = {nome[c.id]: 1000 * float((np.array(c.origem) - np.array(no.origem)) @ n) for c in do_tubo}
    lingua = next(c for c in do_tubo if nome[c.id] == "CR1")
    if chapas == 1:
        assert abs(longe["CR1"]) == pytest.approx((no.espessura + lingua.espessura) / 2)
    else:
        fora = next(c for c in do_tubo if nome[c.id] == "CS1A").espessura
        assert longe["CR1"] == pytest.approx(0.0) and longe["CS1A"] == pytest.approx(-longe["CS1B"])
        assert abs(longe["CS1A"]) == pytest.approx((no.espessura + fora) / 2)
    dela = [r for r in x.rasgos if r[0] == ids[1]]
    assert len(dela) == 2
    for _i, p, q, _n, largura in dela:
        assert 1000 * math.dist(p, q) == pytest.approx(120.0) and largura == pytest.approx(lingua.espessura + gl.RASGO)


# --- o bisel ------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def joelho():
    return ligar("joelho-reforco-diagonal")


def test_a_diagonal_do_joelho_encosta_sem_entrar(joelho):
    """O pilar é o W 310 × 38,7 (tf 9,7): a face de dentro da mesa de fora fica em x = −145,3, e a borda da diagonal toda nela."""
    e, x, _ids, _h = joelho
    diagonais = [c for c in e.chapas_metalicas if c.biseis]
    assert len(diagonais) == 2
    for c in diagonais:
        pontos = 1000 * np.array([c.ponto(*q, z) for f, z in zip(c.nas_faces, c.faixa) for q in f])
        assert np.isclose(pontos[:, 0], -145.3, atol=0.02).sum() == 4                # os dois cantos de cada face
        assert np.isclose(pontos[:, 2], pontos[:, 2].min(), atol=0.02).sum() == 4    # a outra ponta, deitada no enrijecedor de baixo
        # o bisel sai do ângulo da diagonal com a mesa
        subindo = max((abs(float(np.array(k)[2])) for k in (c.u, c.v)))
        a = math.asin(subindo)                                                       # da horizontal
        assert sorted(b for _k, b in c.biseis) == pytest.approx(sorted(math.degrees(k) for k in (a, math.pi / 2 - a)), abs=0.01)


def test_o_bisel_sai_no_desenho_e_no_arquivo_da_maquina(joelho):
    from estructo.aplicacoes import metalica_desenho as md
    e, _x, _ids, _h = joelho
    c = next(c for c in e.chapas_metalicas if c.biseis)
    docs, _avisos = md.documentos(e)
    exata = cs.chapa_exata(e, c)
    textos = [o.anotacao.texto for d in docs for o in d.objetos if o.anotacao is not None]
    assert sum("Bisel" in t for t in textos) == 4                                    # uma por ponta: com os cantos chanfrados, a direita e a esquerda
    peca, _av = cnc_pecas.da_chapa("CH3", exata, cs._da_chapa(e, c))                  # noqa: SLF001
    angulos = sorted({round(abs(p.chanfro[0])) for k in peca.contornos for p in k.pontos if any(p.chanfro)})
    assert angulos == sorted(round(abs(b)) for _k, b in c.biseis)


def test_a_diagonal_livra_a_concordancia_e_guarda_o_bisel_com_o_reforco_da_alma():
    from estructo.aco import conferencia_modelo as cf
    e, _x, ids, h = ligar("joelho-reforco-diagonal")
    antes = next(c for c in e.chapas_metalicas if c.biseis)
    assert len(antes.contorno) == 6 and not list(cf.conferir(e))                     # os dois cantos da alma, chanfrados
    h.executar(lm.ajustar_ligacoes(e, lm.lancar(e, lp.candidatas(e, lm.REFORCO, ids[:1]))))
    assert not list(cf.conferir(e))
    for c in (c for c in e.chapas_metalicas if c.biseis):                            # encurtada na face do reforço, com cada bisel ainda na ponta dele
        assert sorted(abs(g) for _k, g in c.biseis) == pytest.approx(sorted(abs(g) for _k, g in antes.biseis))
        for k, _g in c.biseis:
            a, b = c.contorno[k], c.contorno[(k + 1) % len(c.contorno)]
            assert a[1] == pytest.approx(b[1]) and abs(a[1]) == pytest.approx(0.178, abs=1e-4)


def test_o_joelho_espelhado_continua_encostado(joelho):
    """Achado da revisão: no espelho a normal da chapa troca de lado, e o bisel com ela."""
    e, x, ids, h = joelho
    h.executar(cm.espelhar(e, [*ids, x.id], (0.0, 5.0), (1.0, 5.0)))
    diagonais = [c for c in e.chapas_metalicas if c.biseis]
    assert len(diagonais) >= 2
    for c in diagonais:
        pontos = 1000 * np.array([c.ponto(*q, z) for f, z in zip(c.nas_faces, c.faixa) for q in f])
        assert np.isclose(pontos[:, 0], -145.3, atol=0.02).sum() == 4
    h.desfazer()


# --- na tela ------------------------------------------------------------------------------------------------------------
def _janela(qtbot, m):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    projeto, e, ids = fg.exemplo(m)
    h = cm.Historico(projeto)
    v = JanelaVistaTrabalho(projeto, e, lambda dif: h.executar(dif) or True)
    qtbot.addWidget(v)
    v.resize(1400, 900)
    v.abrir_3d()
    v.usar(m.id)
    v.quadro_3d.grab()
    return v, e, ids


@pytest.mark.parametrize("z, ponta", [(0.15, lm.NO_INICIO), (1.05, lm.NO_FIM)])
def test_a_tampa_vai_na_ponta_mais_perto_do_clique(qtbot, z, ponta):
    from PySide6.QtCore import QPointF
    v, e, ids = _janela(qtbot, ct.POR_ID["tampa"])
    v.quadro_3d.ultimo_clique = QPointF(*v.quadro_3d.camera.na_tela((0.0, 0.0, z)))
    v._peca_clicada(ids[0], False)                                                   # noqa: SLF001
    assert e.ligacoes_metalicas[0].parametros["ponta"] == ponta


def test_ligar_pecas_oferece_as_novas():
    _projeto, e, ids = fg.exemplo(ct.POR_ID["duas-vigas-pilar"])
    assert lp.servem(e, ids)[:3] == [lm.TOPO, lm.SIMPLES, lm.DUAS]
    m = ct.POR_ID["tampa"]
    _projeto, e, ids = fg.exemplo(replace(m, valores={}))
    assert lm.TAMPA not in lp.servem(e, ids) and lp.candidatas(e, lm.TAMPA, ids)      # a tampa se pede pelo nome
