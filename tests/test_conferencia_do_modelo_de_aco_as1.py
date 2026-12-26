"""AS.1: a conferência do modelo de aço, com chapas e parafusos postos em medidas que se conferem à mão.

Parafuso de 3/4": d = 19,05 mm. Entre centros, 2,7·d = 51,4 mm (NBR 8800:2024, 6.3.9). Borda mínima, 25 mm (6.3.11, Tabela 16).
Chave: 1,5·d + 3 = 31,6 mm do eixo (D-3480).
"""
from __future__ import annotations

import pytest
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.aco import conferencia_modelo as cf
from estructo.modelo import Edificio, Projeto
from estructo.modelo import arquivo_provisorio as ap
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps


def chapa(nome, x, y, z, a, b, t, v=(0.0, 1.0, 0.0)):
    """a × b × t mm a partir do canto (x, y, z) mm: deitada, com t para cima; com v = z, em pé, com t para −y."""
    return ps.ChapaMetalica(nome, origem=(x / 1000, y / 1000, z / 1000), v=v, espessura=t, posicao=ps.FRENTE,
                            contorno=[(0, 0), (a / 1000, 0), (a / 1000, b / 1000), (0, b / 1000)])


def parafusos(nome, *xy, z=0.0, **valores):
    return ps.ParafusosMetalicos(nome, lugares=[(x / 1000, y / 1000, z / 1000) for x, y in xy], direcao=(0.0, 0.0, 1.0), **valores)


def edificio(*pecas) -> Edificio:
    e = Edificio("Aço")
    e.chapas_metalicas += [x for x in pecas if isinstance(x, ps.ChapaMetalica)]
    e.parafusos_metalicos += [x for x in pecas if isinstance(x, ps.ParafusosMetalicos)]
    e.soldas_metalicas += [x for x in pecas if isinstance(x, ps.SoldaMetalica)]
    e.barras_metalicas += [x for x in pecas if isinstance(x, bm.BarraMetalica)]
    return e


def achados(e, *fora) -> list:
    """Sem as chapas soltas, que não têm perfil nestes modelos."""
    return [c for c in cf.conferir(e) if c.tipo not in (cf.SOLTA, *fora)]


EM_PE = (0.0, 0.0, 1.0)


# --- choques e repetidas ------------------------------------------------------------------------------------------------
def test_choque_de_duas_chapas_mede_a_parte_em_comum():
    # a chapa em pé, de 100 × 10, entra 5 mm na deitada: V = 5000 mm³, A = 2·(100·10 + 100·5 + 10·5) = 3100 mm², 2V/A = 3,2 mm
    e = edificio(chapa("C1", 0, 0, 0, 200, 200, 10), chapa("C2", 50, 100, 5, 100, 150, 10, EM_PE))
    [c] = achados(e)
    assert (c.tipo, c.nomes) == (cf.CHOQUE, ("C1", "C2"))
    assert c.medida == pytest.approx(2 * 5000 / 3100, abs=1e-3)
    assert c.ponto == pytest.approx((0.100, 0.095, 0.0075), abs=1e-6)
    assert len(c.linhas) == 12                                               # as arestas da caixa em comum


@pytest.mark.parametrize("entra, casos", [(0.0, 0), (0.4, 0), (2.0, 1)])
def test_encostar_nao_e_choque(entra, casos):
    # a 0,4 mm, 2V/A = 0,8 mm: dentro da tolerância de 1 mm; a 2 mm, 3,3 mm
    e = edificio(chapa("C1", 0, 0, 0, 200, 200, 10), chapa("C2", 0, 0, 10 - entra, 200, 200, 10))
    assert len(achados(e)) == casos


def test_peca_repetida():
    e = edificio(chapa("C1", 0, 0, 0, 200, 200, 10), chapa("C2", 0, 0, 0, 200, 200, 10))
    [c] = achados(e)
    assert c.tipo == cf.REPETIDA and set(c.nomes) == {"C1", "C2"}


def test_barra_lancada_duas_vezes_mesmo_com_a_ligacao_em_uma_so():
    from dataclasses import replace
    g = galpao()
    fazer(g, lgm.NO, g.p1, g.d1)                                             # encurta e afasta a D1 do eixo
    g.h.executar(cm.criar(g.e, replace(g.d1, id="d2", nome="D2", inicio=g.d1.fim, fim=g.d1.inicio)))
    assert [c.nomes for c in cf.conferir(g.e) if c.tipo == cf.REPETIDA] == [("D1", "D2")]


@pytest.mark.parametrize("lado, tipos", [(0.20, []), (0.0, [cf.REPETIDA])])
def test_barras_na_mesma_linha_uma_ao_lado_da_outra(lado, tipos):
    # o tubo de 80 mm deslocado 200 mm da linha não toca no que está sobre ela
    e = edificio(*(bm.BarraMetalica(n, inicio=(0, 0, 3), fim=(4, 0, 3), perfil="TQ 80 × 3,00", desloc_lateral=d) for n, d in (("B1", 0.0), ("B2", lado))))
    assert [c.tipo for c in achados(e, cf.SEM_LIGACAO)] == tipos


def test_chapa_menor_dentro_de_outra_e_choque_e_nao_repetida():
    e = edificio(chapa("C1", 0, 0, 0, 200, 200, 10), chapa("C2", 50, 50, 0, 100, 100, 10))
    assert [c.tipo for c in achados(e)] == [cf.CHOQUE]


def test_o_tubo_e_oco():
    # TQ 80 × 3: o vão livre tem 74 mm. Uma chapa de 60 mm passa por dentro; uma de 78 mm entra 2 mm em cada parede
    tubo = bm.BarraMetalica("B1", inicio=(0, 0, 0), fim=(1, 0, 0), perfil="TQ 80 × 3,00")
    for largura, casos in ((60, 0), (78, 1)):
        e = edificio(tubo, chapa("C1", 400, -largura / 2, -5, 100, largura, 10))
        assert [c.tipo for c in cf.conferir(e)].count(cf.CHOQUE) == casos


@pytest.mark.parametrize("t", [0.95, 2.0])
def test_chapas_finas(t):
    igual = edificio(chapa("C1", 0, 0, 0, 200, 200, t), chapa("C2", 0, 0, 0, 200, 200, t))
    assert [c.tipo for c in achados(igual)] == [cf.REPETIDA]
    cruzadas = edificio(chapa("C1", 0, 0, 0, 200, 200, t), chapa("C2", 50, 100, -50, 100, 100, t, EM_PE))
    assert [c.tipo for c in achados(cruzadas)] == [cf.CHOQUE]
    assert achados(edificio(chapa("C1", 0, 0, 0, 200, 200, t), chapa("C2", 0, 0, t, 200, 200, t))) == []


def test_soldar_nao_esconde_o_choque_na_ponta():
    g = galpao()
    b = bm.BarraMetalica("B1", inicio=(0, 0, 2), fim=(3, 0, 2), perfil="W 200 × 15,0")          # entra na alma do P1
    g.h.executar(cm.criar(g.e, b))
    assert cf.CHOQUE not in {c.tipo for c in cf.conferir(g.e)}                                  # sem ligação, é encontro
    g.h.executar(ps.soldar(g.e, g.p1.id, [b.id]))
    assert [c.nomes for c in cf.conferir(g.e) if c.tipo == cf.CHOQUE] == [("B1", "P1")]


def test_cruzamento_perto_da_ponta_e_choque():
    # a B2 passa a 200 mm da ponta da B1: não chega nela
    e = edificio(bm.BarraMetalica("B1", inicio=(0, 0, 0), fim=(4, 0, 0), perfil="CS 150 × 25"),
                 bm.BarraMetalica("B2", inicio=(0.2, -2, 0), fim=(0.2, 2, 0), perfil="CS 150 × 25"))
    assert [c.nomes for c in cf.conferir(e) if c.tipo == cf.CHOQUE] == [("B1", "B2")]


def test_viga_inclinada_tambem_se_encontra_com_os_pilares():
    g = galpao()
    antes = {c.nomes for c in cf.conferir(g.e)}
    g.v1.dfs_fim = 0.5
    assert {c.nomes for c in cf.conferir(g.e)} >= {n for n in antes if any(x.startswith("V1") for x in n) and any(x in ("P1", "P3") for x in n)}


# --- parafusos ----------------------------------------------------------------------------------------------------------
def duas(*mais, lado=300):
    return edificio(chapa("C1", 0, 0, 0, lado, lado, 10), chapa("C2", 0, 0, 10, lado, lado, 10), *mais)


def test_parafuso_certo_nao_da_caso():
    assert achados(duas(parafusos("PF1", (100, 150), (200, 150)))) == []


def test_parafuso_sem_pega():
    e = edificio(chapa("C1", 0, 0, 0, 300, 300, 10), parafusos("PF1", (150, 150)), parafusos("PF2", (900, 150)))
    casos = achados(e)
    assert [(c.tipo, c.nomes, c.texto) for c in casos] == [(cf.PEGA, ("C1", "PF1"), "prende só C1"), (cf.PEGA, ("PF2",), "não atravessa peça nenhuma")]


def test_parafuso_curto():
    # 2 × 25 = 50 mm de pega; 1 1/2" tem 38,1 mm: não chega nem à outra face
    e = edificio(chapa("C1", 0, 0, 0, 300, 300, 25), chapa("C2", 0, 0, 25, 300, 300, 25), parafusos("PF1", (150, 150), comprimento='1 1/2"'))
    [c] = achados(e, cf.CHAVE)
    assert c.tipo == cf.PEGA and "curto para 50 mm" in c.texto
    assert c.medida > 50 - 38.1


@pytest.mark.parametrize("borda, casos", [(26, 0), (22, 2)])
def test_borda_minima(borda, casos):
    achado = achados(duas(parafusos("PF1", (borda, 150))))
    assert len(achado) == casos                                              # uma por chapa
    for c in achado:
        assert c.tipo == cf.BORDA and c.medida == pytest.approx(3.0, abs=1e-3) and c.texto == "furo a 22 mm da borda; mínimo 25 mm"


def test_borda_de_outro_furo_nao_e_borda_da_chapa():
    e = duas(parafusos("PF1", (100, 150), (152, 150)))                       # centros a 52 mm ≥ 51,4
    assert achados(e, cf.CHAVE) == []


def test_furos_proximos():
    [c] = achados(duas(parafusos("PF1", (100, 150), (145, 150))), cf.CHAVE)
    assert c.tipo == cf.ESPACAMENTO and c.medida == pytest.approx(2.7 * 19.05 - 45, abs=1e-3)


def test_dois_parafusos_no_mesmo_furo():
    casos = achados(duas(parafusos("PF1", (150, 150)), parafusos("PF2", (150, 150))), cf.CHAVE)
    assert [(c.tipo, c.nomes) for c in casos] == [(cf.REPETIDA, ("PF1", "PF2"))]


@pytest.mark.parametrize("livre, casos", [(33, 0), (28, 1)])
def test_espaco_da_chave(livre, casos):
    """Uma chapa em pé dos dois lados do conjunto, a `livre` mm do eixo; a chave precisa de 31,6 mm e a cabeça, de 17,5 mm."""
    paredes = (chapa("C3", 0, 150 + livre + 10, 20, 300, 200, 10, EM_PE), chapa("C4", 0, 150 + livre + 10, -200, 300, 200, 10, EM_PE))
    achado = achados(duas(parafusos("PF1", (150, 150)), *paredes))
    assert [c.tipo for c in achado] == [cf.CHAVE] * casos
    # com um lado livre dá para apertar por ele
    assert achados(duas(parafusos("PF1", (150, 150)), paredes[0])) == []


def test_parafuso_que_atravessa_outro():
    deitado = ps.ParafusosMetalicos("PF2", lugares=[(0.150, 0.0, 0.010)], direcao=(0.0, 1.0, 0.0), comprimento='14"')
    e = duas(parafusos("PF1", (150, 150)), deitado)
    assert (cf.CHOQUE, ("PF1", "PF2")) in {(c.tipo, c.nomes) for c in cf.conferir(e)}


# --- soldas e peças sem ligação -----------------------------------------------------------------------------------------
def test_solda_sem_contato():
    a, b = chapa("C1", 0, 0, 0, 200, 200, 10), chapa("C2", 0, 0, 14, 200, 200, 10)
    [c] = achados(edificio(a, b, ps.SoldaMetalica(principal=a.id, secundarias=[b.id])))
    assert c.tipo == cf.SEM_CONTATO and c.medida == pytest.approx(4.0, abs=1e-6)


def test_chapa_solta_e_perfil_solto():
    g = galpao()
    g.h.executar(cm.criar(g.e, chapa("C9", 20000, 0, 0, 200, 200, 10)))
    g.h.executar(cm.criar(g.e, bm.BarraMetalica("B9", inicio=(20, 5, 1), fim=(23, 5, 1), perfil="CS 150 × 25")))
    soltas = {c.nomes: c.texto for c in cf.conferir(g.e) if c.tipo == cf.SOLTA}
    assert soltas == {("C9",): "nenhum perfil recebe esta chapa", ("B9",): "nada encosta nela"}


def test_encontro_sem_ligacao_e_um_caso_por_no_e_sai_com_a_ligacao():
    g = galpao()
    casos = cf.conferir(g.e)
    assert {c.tipo for c in casos} == {cf.SEM_LIGACAO}                       # perfis no mesmo nó não são choque
    p1, *_x = g.e.pilares
    em_p1 = [c for c in casos if p1.id in c.pecas and any(n.startswith("V1") for n in c.nomes)]
    assert len({c.nomes for c in em_p1}) == len(em_p1) == 2                    # a V1 do mezanino e a da cobertura, com o pavimento no nome
    assert any(c.nomes == ("P1",) for c in casos)
    fazer(g, lgm.BASE, g.p1)
    depois = cf.conferir(g.e)
    assert not any(c.nomes == ("P1",) for c in depois)
    assert {c.tipo for c in depois} == {cf.SEM_LIGACAO}                      # a macro não cria choque
    fazer(g, lgm.TOPO, g.v1, g.p1, g.p2)
    assert {c.tipo for c in cf.conferir(g.e)} == {cf.SEM_LIGACAO}


def test_perfis_que_se_cruzam_no_meio_se_chocam():
    e = edificio(bm.BarraMetalica("B1", inicio=(0, 0, 0), fim=(4, 0, 0), perfil="CS 150 × 25"),
                 bm.BarraMetalica("B2", inicio=(2, -2, 0), fim=(2, 2, 0), perfil="CS 150 × 25"))
    [c] = [c for c in cf.conferir(e) if c.tipo == cf.CHOQUE]
    assert c.nomes == ("B1", "B2") and c.ponto == pytest.approx((2, 0, 0), abs=0.08)


def test_so_as_pecas_escolhidas():
    e = duas(parafusos("PF1", (22, 150)))
    c2 = e.chapas_metalicas[1].id
    assert {c.nomes for c in cf.conferir(e, [c2]) if c.tipo == cf.BORDA} == {("C2", "PF1")}


# --- ignorar ------------------------------------------------------------------------------------------------------------
@pytest.fixture
def choque():
    p = Projeto(edificios=[edificio(chapa("C1", 0, 0, 0, 200, 200, 10), chapa("C2", 50, 100, 5, 100, 150, 10, EM_PE))])
    return p, p.edificios[0], cm.Historico(p)


def _do_choque(e):
    [c] = [c for c in cf.conferir(e) if c.tipo == cf.CHOQUE]
    return c


def _descer(e, h, *nomes, mm=0.0, x=0.0):
    from dataclasses import replace
    pares = [(c, replace(c, origem=(c.origem[0] + x / 1000, c.origem[1], c.origem[2] - mm / 1000))) for c in e.chapas_metalicas if c.nome in nomes]
    h.executar(cm.Diferenca("Mover", e.id, (), tuple(cm.Entrada(a.id, "ChapaMetalica", "", antes=a, depois=d) for a, d in pares)))


def test_ignorar_desfazer_e_voltar(choque):
    _p, e, h = choque
    h.executar(cf.ignorar(e, cf.conferir(e)))
    assert _do_choque(e).ignorado
    with pytest.raises(cm.ComandoRecusado):
        cf.ignorar(e, [_do_choque(e)])
    h.desfazer()
    assert not _do_choque(e).ignorado
    h.refazer()
    h.executar(cf.reconsiderar(e, cf.conferir(e)))
    assert not _do_choque(e).ignorado and not e.casos_ignorados
    with pytest.raises(cm.ComandoRecusado):
        cf.reconsiderar(e, cf.conferir(e))


def test_o_ignorado_volta_quando_piora_e_fica_quando_a_estrutura_anda_junto(choque):
    _p, e, h = choque
    h.executar(cf.ignorar(e, [_do_choque(e)]))
    _descer(e, h, "C1", "C2", mm=3000.0, x=500.0)
    assert _do_choque(e).ignorado                                            # as duas andaram juntas
    _descer(e, h, "C2", mm=4.0)                                              # agora entra 9 mm
    assert not _do_choque(e).ignorado
    h.executar(cf.ignorar(e, [_do_choque(e)]))
    assert len(e.casos_ignorados) == 1                                       # o aceite antigo saiu
    _descer(e, h, "C2", x=80.0)
    assert not _do_choque(e).ignorado


def test_todos_os_lugares_do_caso_se_guardam():
    from dataclasses import replace
    e = duas(parafusos("PF1", (22, 60), (22, 240), (150, 150)))                # dois furos a 22 mm da borda, empatados
    e.casos_ignorados += [x.objeto for x in cf.ignorar(e, cf.conferir(e)).criados]
    for k in range(6):
        d = (0.37 * k, 1.13 * k, 0.071 * k)
        x = Edificio("Aço", chapas_metalicas=[replace(c, origem=tuple(a + b for a, b in zip(c.origem, d))) for c in e.chapas_metalicas],
                     parafusos_metalicos=[replace(g, lugares=[tuple(a + b for a, b in zip(p, d)) for p in g.lugares]) for g in e.parafusos_metalicos],
                     casos_ignorados=e.casos_ignorados)
        assert all(c.ignorado for c in cf.conferir(x))
    e.parafusos_metalicos[0].lugares[2] = (0.150, 0.278, 0.0)                  # um terceiro furo, a 22 mm da outra borda
    assert [c.tipo for c in cf.conferir(e) if not c.ignorado] == [cf.BORDA] * 2


def test_nao_ignora_caso_de_peca_apagada(choque):
    _p, e, _h = choque
    casos = cf.conferir(e)
    e.chapas_metalicas.pop()
    with pytest.raises(cm.ComandoRecusado, match="não existe mais"):
        cf.ignorar(e, casos)


def test_o_ignorado_vai_no_arquivo_e_na_copia_do_edificio(choque, tmp_path):
    p, e, h = choque
    h.executar(cf.ignorar(e, [_do_choque(e)]))
    ap.salvar(p, tmp_path / "a.estructo")
    lido = ap.abrir(tmp_path / "a.estructo")
    assert _do_choque(lido.edificios[0]).ignorado


# --- janela -------------------------------------------------------------------------------------------------------------
def test_janela_lista_mostra_no_3d_e_ignora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    g = galpao()
    j.definir_projeto(g.projeto)
    e = j.projeto.edificios[0]
    for x in (chapa("C8", 3000, 2000, 0, 200, 200, 10), chapa("C9", 3050, 2100, 5, 100, 150, 10, EM_PE)):
        assert j._executar_dominio(cm.criar(e, x))
    janela = j.conferir_modelo_de_aco()
    vista = j.vistas_de_trabalho[-1]
    assert vista.em_3d and janela is j.conferir_modelo_de_aco()              # uma janela só
    primeiro = janela.arvore.topLevelItem(0)
    assert primeiro.text(0) == "Choque (1)"
    caso = primeiro.child(0)
    janela.arvore.setCurrentItem(caso)
    c = caso.data(0, cf_papel())
    assert vista.selecao == set(c.pecas) and vista.quadro_3d.destaque == (c.linhas, c.ponto)
    assert vista.quadro_3d.camera.alvo == pytest.approx((3.1, 2.095, 0.0075))
    n = len([x for x in janela.casos if not x.ignorado])
    assert janela.ignorar() and len(e.casos_ignorados) == 1
    assert janela.resumo.text() == f"{n - 1} casos para ver. 1 ignorado." and "Choque" not in janela.arvore.topLevelItem(0).text(0)
    janela.com_ignorados.setChecked(True)
    janela.arvore.setCurrentItem(janela.arvore.topLevelItem(0).child(0))
    assert janela.reconsiderar() and not e.casos_ignorados
    j.desfazer_modelo()
    assert len(e.casos_ignorados) == 1 and any(x.ignorado for x in janela.casos) and janela.velho.isHidden()
    j._executar_dominio(cm.criar(e, chapa("C7", 9000, 9000, 0, 200, 200, 10)))
    assert not janela.velho.isHidden()
    assert janela.conferir() and janela.velho.isHidden() and any(x.nomes == ("C7",) for x in janela.casos)
    vista.recarregar()                                                       # a janela Edifício troca o modelo inteiro
    assert not janela.velho.isHidden()
    janela.reject()
    assert vista.conferencia is None and vista.quadro_3d.destaque is None


def cf_papel():
    from estructo_ui.janelas.conferir_modelo_aco import PAPEL
    return PAPEL
