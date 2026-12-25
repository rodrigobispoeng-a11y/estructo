"""VI.10e7: a rampa lançada no modelador (contorno, espessura e níveis do pé e do topo), ligada aos patamares.

Caso à mão: Fundação na cota 0,00 e Tipo na 3,00 com o patamar L1 no nível auxiliar 1 (desnível 1,20: cota 1,80), de
x = 4,00 a 5,00 e y = 0 a 1, e a viga VP 20 × 40 do mesmo nível em x = 5,00. Rampa de 1,00 m de largura do pé (x = 0,
cota 0,00, desnível 3,00) à borda do patamar (x = 4,00, desnível 1,20): inclinação 1,80/4,00 = 45 %; no meio, 2,10."""
import math

import pytest

from estructo.analitico import grelha, rampas
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacao import catalogo as cat
from estructo.modelo import Edificio, NivelAuxiliar, Pavimento, Projeto, arquivo_provisorio, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import niveis as nv
from estructo.modelo import rampas_lancamento as rl
from estructo.modelo.niveis import NivelVinculado

PE = [(0.0, 0.0), (0.0, 1.0)]


def _caso(repeticoes: int = 1):
    ed = Edificio("U", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=repeticoes)], modelo_estrutural="VI")
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    for nome, y in (("P1", -0.5), ("P2", 1.5)):
        p = el.Pilar(nome, id=nome, x=5.0, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.20, "Patamar")]
    tipo.vigas.append(el.Viga("VP", id="VP", b=0.20, h=0.40, pontos=[(5.0, -0.5), (5.0, 1.5)], nivel_auxiliar=1))
    tipo.lajes.append(el.Laje("L1", id="L1", contorno=[(4.0, 0.0), (5.0, 0.0), (5.0, 1.0), (4.0, 1.0)], espessura=0.12,
                              nivel_auxiliar=1))
    return proj, ed, fund, tipo


def _lancar(proj, inicio, fim, contorno, espessura=0.12):
    ed = proj.edificios[0]
    pav, laje, ligadas = rl.montar(ed, inicio, fim, contorno, espessura)
    h = cmd.Historico(proj)
    h.executar(cmd.criar(ed, laje, pav.id))
    return h, next(x for x in pav.lajes if x.id == laje.id), ligadas


def test_retangulo_pelo_pe_e_por_um_ponto_do_topo():
    assert rl.retangulo((0, 0), (0, 1), (4.0, 0.3)) == [(0, 0), (0, 1), (4, 1), (4, 0)]
    assert rl.retangulo((0, 0), (0, 1), (-2.0, 9.0)) == [(0, 0), (0, 1), (-2, 1), (-2, 0)]     # para o outro lado do pé
    with pytest.raises(ValueError):
        rl.retangulo((0, 0), (0, 1), (0.0, 5.0))


def test_desniveis_pelo_plano_do_pe_ao_topo():
    assert rl.desniveis([(0, 0), (0, 1), (4, 1), (4, 0)], 3.0, 1.2) == [3.0, 3.0, 1.2, 1.2]
    # canto cortado a 1/4 do topo: 1,20 + 1,80/4 = 1,65
    assert rl.desniveis([(0, 0), (0, 1), (3, 1), (4, 0.5), (4, 0)], 3.0, 1.2) == pytest.approx([3.0, 3.0, 1.65, 1.2, 1.2])
    with pytest.raises(ValueError, match="abaixo do topo"):
        rl.desniveis([(0, 0), (0, 1), (4, 1), (4, 0)], 1.2, 1.2)


def test_rampa_da_planta_de_baixo_ao_patamar():
    proj, ed, fund, tipo = _caso()
    _h, r, ligadas = _lancar(proj, None, NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (3.93, 0.5)))
    assert r.contorno == [(0, 0), (0, 1), (4, 1), (4, 0)] and ligadas == [None, "L1"]        # os 7 cm até o patamar
    assert r.rampa == [3.0, 3.0, 1.2, 1.2] and r.rampa_apoiada == [True, False]
    assert r.nivel_inicio is None and r.nivel_fim == NivelVinculado(None, 0.0, 1)
    assert rampas.desnivel_no_ponto(r, 2.0, 0.5) == pytest.approx(2.10)
    assert rampas.grupo(ed, tipo.id, 1) == {"VP": 1, "L1": 1}                                # ligada ao patamar
    assert rampas.ligacoes_perdidas(ed, tipo.id, 1) == {}
    (pe,) = rampas.pes_do_edificio(ed)                                                       # e o pé na planta de baixo
    assert pe.z == pytest.approx(0.0) and pe.grelha[0] == fund.id
    # viga quebrada de vão 5,00 em projeção, q = 3,00 kN/m: pé entre 3qL/8 = 5,63 (VP engasta) e qL/2 = 7,50 kN
    snap = grelha.carregada(proj, ed, tipo.id)
    assert snap.erros == []
    nos = {n.id: n for n in snap.nos}
    reacao = sum(v[2] for n, v in ss.resolver_snapshot(snap, "PP").reacoes.items() if abs(nos[n].x) < 1e-6)
    assert 5.63 * 0.97 <= reacao <= 7.50 * 1.01


def test_ponta_na_face_da_viga_vai_ao_eixo():
    """D-2916: VX 20 × 40 no nível da planta, eixo em x = 4,00; a rampa desenhada até a face (3,90) termina no eixo. A 3,80
    (20 cm do eixo, mais que b/2 + 5 cm) ela fica onde foi desenhada e a Central avisa."""
    proj, ed, _fund, tipo = _caso()
    tipo.vigas.append(el.Viga("VX", id="VX", b=0.20, h=0.40, pontos=[(4.0, 3.0), (4.0, 6.0)]))
    pe = [(0.0, 4.0), (0.0, 5.0)]
    _h, r, ligadas = _lancar(proj, None, NivelVinculado(tipo.id), rl.retangulo(*pe, (3.90, 4.5)))
    assert ligadas == [None, "VX"] and max(x for x, _y in r.contorno) == 4.0 and r.rampa == [3.0, 3.0, 0.0, 0.0]
    tipo.lajes.remove(r)
    _p, longe, ligadas = rl.montar(ed, None, NivelVinculado(tipo.id), rl.retangulo(*pe, (3.80, 4.5)), 0.12)
    assert ligadas == [None, None] and max(x for x, _y in longe.contorno) == 3.80
    tipo.lajes.append(longe)
    assert "o topo não encosta" in rampas.ligacoes_perdidas(ed, tipo.id, 1)[longe.id]


def test_lado_que_chega_enviesado_corre_por_ele():
    """Lado de cima inclinado (de y = 1,00 a 1,40 em x = 0 a 3,90): no eixo x = 4,00 a ordenada é 1 + 0,40·4,00/3,90."""
    proj, ed, _fund, tipo = _caso()
    tipo.vigas.append(el.Viga("VX", id="VX", b=0.20, h=0.40, pontos=[(4.0, -1.0), (4.0, 6.0)]))
    contorno, nomes = rl.ligar_pontas(tipo, [(0, 0), (0, 1), (3.9, 1.4), (3.9, 0)], None, 0.0)
    assert nomes[1] == "VX" and contorno[2] == pytest.approx((4.0, 1 + 0.4 * 4.0 / 3.9)) and contorno[3] == (4.0, 0.0)


def test_nivel_vinculado_acompanha_o_patamar_e_a_cota():
    """D-2917: patamar de 1,20 para 1,50 e o Tipo de 3,00 para 3,20, com o pé vinculado à Fundação (cota 0,00)."""
    proj, ed, fund, tipo = _caso()
    _h, r, _l = _lancar(proj, NivelVinculado(fund.id), NivelVinculado(tipo.id, 0.0, 1),
                        [(0, 0), (0, 1), (3, 1), (4, 0.5), (4, 0)])
    assert r.rampa == pytest.approx([3.0, 3.0, 1.65, 1.2, 1.2]) and r.nivel_inicio.pavimento == fund.id
    tipo.niveis_auxiliares[0].desnivel, tipo.cota = 1.50, 3.20
    assert nv.sincronizar_niveis(ed) == [r.id]
    assert r.rampa == pytest.approx([3.2, 3.2, 1.5 + 1.7 / 4, 1.5, 1.5])
    assert nv.sincronizar_niveis(ed) == []


def test_planta_que_se_repete():
    """Pé vinculado ao próprio Tipo com desnível 3,00: a mesma rampa nas três ocorrências; vinculado à Fundação, a altura
    mudaria a cada repetição e o lançamento é recusado."""
    proj, ed, fund, tipo = _caso(3)
    _h, r, _l = _lancar(proj, NivelVinculado(tipo.id, 3.0), NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)))
    assert r.rampa == [3.0, 3.0, 1.2, 1.2] and r.excecoes == {} and r.rampa_apoiada == [False, False]
    with pytest.raises(ValueError, match="se repete 3 vezes"):
        rl.montar(ed, NivelVinculado(fund.id), NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)), 0.12)


def test_editar_desnivel_solta_o_vinculo_e_desfaz():
    proj, ed, _fund, tipo = _caso()
    h, r, _l = _lancar(proj, None, NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)))
    h.executar(rl.mudar(ed, r.id, desnivel_topo=1.0))
    r = next(x for x in tipo.lajes if x.id == r.id)
    assert r.rampa == [3.0, 3.0, 1.0, 1.0] and r.nivel_fim is None
    h.desfazer()
    r = next(x for x in tipo.lajes if x.id == r.id)
    assert r.rampa == [3.0, 3.0, 1.2, 1.2] and r.nivel_fim == NivelVinculado(None, 0.0, 1)
    with pytest.raises(cmd.ComandoRecusado, match="abaixo do topo"):
        rl.mudar(ed, r.id, desnivel_pe=1.0)
    with pytest.raises(cmd.ComandoRecusado, match="não é uma rampa"):
        rl.mudar(ed, "L1", desnivel_pe=1.0)


def test_rampa_importada_sem_vinculo_se_edita():
    """A da importação só tem a lista de desníveis: o pé de 2,40 para 2,00 leva o meio de 1,80 para 1,60."""
    proj, ed, _fund, tipo = _caso()
    tipo.lajes.append(el.Laje("R1", id="R1", contorno=[(0, 0), (2, 0), (4, 0), (4, 1), (0, 1)], espessura=0.12,
                              rampa=[2.4, 1.8, 1.2, 1.2, 2.4]))
    cmd.Historico(proj).executar(rl.mudar(ed, "R1", desnivel_pe=2.0))
    assert next(x for x in tipo.lajes if x.id == "R1").rampa == pytest.approx([2.0, 1.6, 1.2, 1.2, 2.0])


def test_lugar_ocupado_e_recusado():
    proj, ed, _fund, tipo = _caso()
    fim = NivelVinculado(tipo.id, 0.0, 1)
    with pytest.raises(ValueError, match="entra na L1, na cota dela"):              # 50 cm para dentro do patamar
        rl.montar(ed, None, fim, rl.retangulo(*PE, (4.5, 0.5)), 0.12)
    laje = el.Laje("L9", id="L9", contorno=[(-1, -1), (4, -1), (4, 2), (-1, 2)], espessura=0.12)
    tipo.lajes.append(laje)
    with pytest.raises(ValueError, match="L9, que é da mesma planta"):
        rl.montar(ed, None, fim, rl.retangulo(*PE, (4, 0.5)), 0.12)
    tipo.aberturas.append(el.Abertura("S1", laje_id="L9", contorno=[(-0.1, -0.1), (3.99, -0.1), (3.99, 1.1), (-0.1, 1.1)]))
    assert rl.montar(ed, None, fim, rl.retangulo(*PE, (4, 0.5)), 0.12)[1].rampa      # com o vão aberto, cabe


def test_lados_sobre_vigas_inclinadas_pedem_o_comando_laje():
    """D-1673: com viga inclinada nos lados, a laje acompanha as vigas; a rampa de lados livres não entra ali."""
    _proj, ed, _fund, tipo = _caso()
    tipo.vigas.append(el.Viga("VR", id="VR", b=0.20, h=0.40, pontos=[(0.0, 0.0), (4.0, 0.0)], dfs=3.0, dfs_fim=1.2))
    with pytest.raises(ValueError, match="viga inclinada .VR.; use o comando Laje"):
        rl.montar(ed, None, NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)), 0.12)


def test_rampa_sem_apoio_em_nenhuma_ponta_e_recusada():
    """C-03: as duas pontas na própria planta e nenhuma encosta em nada do nível dela; com o topo no patamar, passa."""
    proj, ed, _fund, tipo = _caso()
    pe = NivelVinculado(tipo.id, 2.40)
    with pytest.raises(cmd.ComandoRecusado, match="C-03"):
        _lancar(proj, pe, NivelVinculado(tipo.id, 0.0, 1), rl.retangulo((0, 4), (0, 5), (3, 4.5)))
    _h, r, _l = _lancar(proj, pe, NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)))
    assert "o pé não encosta" in rampas.ligacoes_perdidas(ed, tipo.id, 1)[r.id]


def test_rampa_no_vao_aberto_da_laje():
    """C-08: o título da rampa pode ficar no vão da laje da planta."""
    proj, _ed, _fund, tipo = _caso()
    tipo.lajes.append(el.Laje("L9", id="L9", contorno=[(-1, -1), (4.5, -1), (4.5, 2), (-1, 2)], espessura=0.12))
    tipo.aberturas.append(el.Abertura("S1", laje_id="L9", contorno=[(-0.1, -0.1), (4.01, -0.1), (4.01, 1.1), (-0.1, 1.1)]))
    _h, r, _l = _lancar(proj, None, NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)))
    assert r.rampa


def test_vigas_vizinhas_nao_mexem_no_contorno():
    """D-2918: apagar a viga do topo não abre a rampa; a viga nova que a cruza não a divide."""
    from estructo.modelo.contorno_lajes import ajustar_lajes
    proj, ed, _fund, tipo = _caso()
    tipo.vigas.append(el.Viga("VX", id="VX", b=0.20, h=0.40, pontos=[(4.0, 3.0), (4.0, 6.0)]))
    _h, r, _l = _lancar(proj, None, NivelVinculado(tipo.id), rl.retangulo((0, 4), (0, 5), (4, 4.5)))
    assert cmd.lajes_presas(ed, [r.id]) == []
    dif = ajustar_lajes(ed, cmd.apagar(ed, ["VX"]))
    assert [e.id for e in dif.alterados] == [] and [e.id for e in dif.apagados] == ["VX"]
    nova = el.Viga("VN", id="VN", b=0.20, h=0.40, pontos=[(2.0, 3.0), (2.0, 6.0)])
    dif = ajustar_lajes(ed, cmd.criar(ed, nova, tipo.id))
    assert [e.id for e in dif.criados] == ["VN"] and dif.alterados == ()


def test_vai_e_volta_no_arquivo():
    proj, ed, fund, tipo = _caso()
    _h, r, _l = _lancar(proj, NivelVinculado(fund.id), NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)))
    volta = arquivo_provisorio.de_dicionario(arquivo_provisorio.para_dicionario(proj)).edificios[0].pavimentos[1].lajes[-1]
    assert volta == r and isinstance(volta.nivel_fim, NivelVinculado)
    assert [p for p in validar(proj) if "rampa" in p.mensagem.lower() or r.nome in p.mensagem] == []


def test_niveis_invertidos_sao_erro():
    proj, ed, fund, tipo = _caso()
    _h, r, _l = _lancar(proj, NivelVinculado(fund.id), NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)))
    r.nivel_inicio = NivelVinculado(None, 0.5)
    assert any("tem de ficar abaixo do topo" in p.mensagem for p in validar(proj))


def test_copiar_para_outra_planta_mantem_a_rampa():
    """O pé vinculado à Fundação não acompanha a cópia (a rampa ficaria com 6 m de altura); o desnível, sim."""
    proj, ed, fund, tipo = _caso()
    ed.pavimentos.append(Pavimento("Cobertura", 6.0, 3.0, "Cobertura"))
    _h, r, _l = _lancar(proj, NivelVinculado(fund.id), NivelVinculado(tipo.id, 0.0, 1), rl.retangulo(*PE, (4, 0.5)))
    dif = cmd.copiar_planta(ed, tipo.id, ["Lajes"])
    nova = next(e.objeto for e in dif.criados if e.objeto.rampa)
    assert nova.rampa == r.rampa and nova.nivel_inicio is None and nova.nivel_fim is None


def test_catalogo_cria_e_altera():
    proj, ed, fund, tipo = _caso()
    h = cmd.Historico(proj)
    h.executar(cat.CATALOGO["criar_rampa"].funcao(ed, tipo.id, [[0, 0], [0, 1], [4, 1], [4, 0]], 15,
                                                  nivel_inicio={"pavimento": fund.id}, nivel_fim={"auxiliar": 1}, nome="R1"))
    r = tipo.lajes[-1]
    assert (r.nome, r.espessura, r.rampa) == ("R1", 0.15, [3.0, 3.0, 1.2, 1.2])
    h.executar(cat.CATALOGO["alterar_rampa"].funcao(ed, r.id, espessura=12, desnivel_pe=2.4))
    r = tipo.lajes[-1]
    assert (r.espessura, r.rampa, r.nivel_inicio) == (0.12, [2.4, 2.4, 1.2, 1.2], None)
    assert math.isclose(rl.comprimento(r), 4.0)
