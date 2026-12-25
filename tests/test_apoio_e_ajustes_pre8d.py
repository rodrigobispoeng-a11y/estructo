"""PRE.8d: até onde o painel alveolar vai sobre a viga e os ajustes à mão nos encontros. Contas à mão sobre a laje de
`test_laje_alveolar_pre8`: 7 × 5 m entre eixos, vigas de 30 cm e pilares de 40 × 40 cm nos cantos."""
import copy

import pytest

from estructo.lajes import paineis_alveolares as lpa
from estructo.modelo import ajustes_alveolares as aj
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Abertura, CargaAplicada, Laje, Viga
from tests.test_laje_alveolar_pre8 import FIXA, LAJE, PILARES, VIGAS, caixa, edificio_com_laje, secao

PASSA = al.CriteriosPaineis(ate=al.PASSA)
DUPLA = [(0.0, 0.0), (7.0, 0.0), (7.0, 10.0), (0.0, 10.0)]
DO_MEIO = [(-0.15, 4.85), (7.15, 4.85), (7.15, 5.15), (-0.15, 5.15)]
EM_VOLTA = [VIGAS[0], DO_MEIO, [(-0.15, 9.85), (7.15, 9.85), (7.15, 10.15), (-0.15, 10.15)],
            [(-0.15, -0.15), (0.15, -0.15), (0.15, 10.15), (-0.15, 10.15)], [(6.85, -0.15), (7.15, -0.15), (7.15, 10.15), (6.85, 10.15)]]


def area(p):
    return al.medidas(p, 90.0).area


# --- até onde o painel vai -----------------------------------------------------------------------------------------------
def test_ate_o_eixo_da_viga():
    """Painel de 5,00 m, com 15 cm em cada viga. No canto, o pilar com 1 cm de folga toma 6 cm da largura (6,79 a 6,85) e 21 cm do
    comprimento."""
    paineis, faixas = al.distribuir(LAJE, 1.20, 90.0, vigas=VIGAS, pilares=PILARES)
    assert len(paineis) == 6 and not faixas
    assert caixa(paineis[1]) == (4.45, 0.0, 5.65, 5.0)
    assert al.medidas(paineis[1], 90.0, al._uniao(VIGAS)).apoios == pytest.approx((0.15, 0.15))
    assert area(paineis[0]) == pytest.approx(1.20 * 5.00 - 2 * 0.06 * 0.21, abs=1e-5)


def test_viga_do_meio_nos_tres_modos():
    def pontas(crit):
        paineis, _f = al.distribuir(DUPLA, 1.20, 90.0, crit, vigas=EM_VOLTA)
        return sorted({caixa(p)[1::2] for p in paineis}), len(paineis)
    assert pontas(al.CriteriosPaineis()) == ([(0.0, 5.0), (5.0, 10.0)], 12)
    assert pontas(PASSA) == ([(0.0, 10.0)], 6)
    assert pontas(FIXA) == ([(0.05, 4.95), (5.05, 9.95)], 12)


def test_viga_do_meio_mais_larga_num_trecho():
    """A viga do meio tem 30 cm até x = 5,05 e 50 cm dali em diante: os painéis vizinhos encostam sem se sobrepor."""
    larga = [(5.05, 4.75), (7.15, 4.75), (7.15, 5.25), (5.05, 5.25)]
    paineis, _f = al.distribuir(DUPLA, 1.20, 90.0, vigas=[*EM_VOLTA, larga])
    do_encontro = [caixa(p) for p in paineis if caixa(p)[0] == 4.45]
    assert sorted(c[1::2] for c in do_encontro) == [(0.0, 5.0), (5.0, 10.0)]


def test_na_aba_do_t_invertido_a_entrada_e_a_fixa():
    paineis, _f = al.distribuir(LAJE, 1.20, 90.0, vigas=VIGAS, com_aba=[VIGAS[0]])
    assert caixa(paineis[1])[1::2] == (0.05, 5.0)
    paineis, _f = al.distribuir(DUPLA, 1.20, 90.0, PASSA, vigas=EM_VOLTA, com_aba=[DO_MEIO])
    assert sorted({caixa(p)[1::2] for p in paineis}) == [(0.0, 4.95), (5.05, 10.0)]


def dois_vaos():
    """O pórtico com a V2 no meio: L1 de y = 0 a 5 e L2 de 5 a 10, com a mesma carga."""
    projeto, e, pav = edificio_com_laje()
    pav.vigas += [Viga("V5", pontos=[(0, 10), (7, 10)], b=0.30, h=0.50), Viga("V6", pontos=[(0, 5), (0, 10)], b=0.30, h=0.50),
                  Viga("V7", pontos=[(7, 5), (7, 10)], b=0.30, h=0.50)]
    pav.lajes.append(Laje("L2", contorno=[(x, y + 5.0) for x, y in LAJE], espessura=0.12))
    for laje in pav.lajes:
        laje.cargas = [CargaAplicada("Permanente", 1.0), CargaAplicada("Variável", 3.0)]
    return projeto, e, pav


def test_passar_direto_une_as_lajes_e_desfaz():
    projeto, e, pav = dois_vaos()
    furo = Abertura("S1", laje_id=pav.lajes[1].id, contorno=[(3.0, 7.0), (3.6, 7.0), (3.6, 7.6), (3.0, 7.6)])
    h = cm.Historico(projeto)
    h.executar(cm.criar(e, furo, pav.id))
    h.executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, criterios=PASSA))
    laje, = pav.lajes
    assert laje.nome == "L1" and al._uniao([laje.contorno]).area == pytest.approx(70.0)
    assert len(laje.nervura.paineis) == 6 and {caixa(p)[1::2] for p in laje.nervura.paineis} == {(0.0, 10.0)}
    assert pav.aberturas[0].laje_id == laje.id
    sem_furo = 6.70 * 10.0
    # os pilares do pórtico ficam em (0; 0) e (7; 0): 6 × 21 cm em cada um
    assert sum(area(p) for p in laje.nervura.paineis) == pytest.approx(sem_furo - 0.36 - 2 * 0.06 * 0.21, abs=1e-4)
    h.desfazer()
    assert [x.nome for x in pav.lajes] == ["L1", "L2"] and pav.aberturas[0].laje_id == pav.lajes[1].id


def test_passar_direto_recusa_cargas_diferentes():
    _p, e, pav = dois_vaos()
    pav.lajes[1].cargas[1].valor = 5.0
    with pytest.raises(cm.ComandoRecusado, match="cargas diferentes"):
        al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, criterios=PASSA)


def test_paineis_paralelos_a_divisa_nao_unem_as_lajes():
    projeto, e, pav = dois_vaos()
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, 0.0, PASSA))
    assert len(pav.lajes) == 2


def test_painel_que_passa_nao_e_verificado_pela_tabela():
    from tests.test_tabela_alveolar_pre8b import tabela
    projeto, e, pav = dois_vaos()
    h = cm.Historico(projeto)
    h.executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, tabela=tabela()))
    # vão de 5,00 − 2 × 0,15 + 0,6 × 0,25 = 4,85 m, igual com a entrada de 10 cm: a face do apoio é a mesma
    assert {round(p.vao, 6) for x in pav.lajes for p in lpa.verificar(e, pav.id, x).paineis} == {4.85}
    h.executar(al.alterar(e, [x.id for x in pav.lajes], ate=al.PASSA))
    laje, = pav.lajes
    assert {p.motivo for p in lpa.verificar(e, pav.id, laje).paineis} == {lpa.PASSA_DIRETO}


def test_grelha_sem_articulacao_onde_o_painel_passa():
    """As barras que chegam à viga do meio têm a inércia dividida por 200 com o painel biapoiado, e a inteira com o painel direto."""
    from estructo.vigas import processamento as vp

    def na_do_meio(crit):
        projeto, e, pav = dois_vaos()
        cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, criterios=crit))
        s = vp.resolver_grelha(projeto, e, pav.id).snapshot
        nos = {n.id: n for n in s.nos}
        return [b.modificadores[0][1][1] for b in s.barras if b.tipo == "grelha_laje"
                and min(abs(nos[n].y - 5.0) for n in (b.no_i, b.no_j)) < 1e-6]
    assert max(na_do_meio(al.CriteriosPaineis())) < 0.05 and min(na_do_meio(PASSA)) == pytest.approx(1.0)


# --- ajustes à mão -------------------------------------------------------------------------------------------------------
def com_paineis(crit=al.CriteriosPaineis()):
    projeto, e, pav = edificio_com_laje()
    h = cm.Historico(projeto)
    h.executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=crit))
    return projeto, e, pav, h


def no_pilar(e, x):
    return next(p for p in e.pilares if abs(p.x - x) < 1e-6)


@pytest.mark.parametrize("folga", [0.0, 0.03])
def test_recortar_no_pilar_com_a_folga_pedida(folga):
    """O pilar entra 5 cm além da face da viga (x = 6,85) e 20 cm além do eixo (y = 0): o recorte é (5 + f) × (20 + f)."""
    _p, e, pav, h = com_paineis()
    pilar = aj.elemento_no_ponto(e, pav.id, (6.95, 0.05))
    assert pilar in {p.id for p in e.pilares}
    h.executar(aj.recortar_no_elemento(e, pav.id, pilar, folga))
    n = pav.lajes[0].nervura
    assert area(n.paineis[0]) == pytest.approx(1.20 * 5.0 - (0.05 + folga) * (0.20 + folga), abs=1e-5)
    h.executar(aj.recortar_no_elemento(e, pav.id, pilar, 0.05))                  # de novo no mesmo pilar: troca a folga
    n = pav.lajes[0].nervura
    assert len(n.ajustes) == 1 and area(n.paineis[0]) == pytest.approx(1.20 * 5.0 - 0.10 * 0.25, abs=1e-5)


def test_recorte_acompanha_o_volume_que_anda():
    from estructo.modelo.volumetria import ObjetoVolumetria
    projeto, e, pav, h = com_paineis()
    caixa_da_shaft = ObjetoVolumetria(nome="Duto", tipo="Extrusão", contorno=[(4.8, 2.0), (5.2, 2.0), (5.2, 2.4), (4.8, 2.4)])
    h.executar(cm.criar(e, caixa_da_shaft, pav.id))
    ident = pav.volumetria[0].id
    h.executar(aj.recortar_no_elemento(e, pav.id, ident, 0.05))
    n = pav.lajes[0].nervura
    assert area(n.paineis[1]) == pytest.approx(6.0 - 0.50 * 0.50, abs=1e-5) and area(n.paineis[2]) == pytest.approx(6.0, abs=1e-5)
    h.executar(cm.mover(e, [ident], -1.2, 0.0))
    n = pav.lajes[0].nervura
    assert area(n.paineis[1]) == pytest.approx(6.0, abs=1e-5) and area(n.paineis[2]) == pytest.approx(5.75, abs=1e-5)
    h.executar(cm.apagar(e, [ident]))
    assert area(pav.lajes[0].nervura.paineis[2]) == pytest.approx(6.0, abs=1e-5)


def test_recorte_desenhado_fica_na_redistribuicao_e_no_arquivo(tmp_path):
    from estructo.modelo import arquivo
    projeto, e, pav, h = com_paineis()
    h.executar(aj.recortar_painel(e, pav.id, [(5.45, 0.0), (5.85, 0.0), (5.85, 0.50), (5.45, 0.50)]))      # 20 cm em cada painel
    n = pav.lajes[0].nervura
    assert area(n.paineis[1]) == pytest.approx(6.0 - 0.10, abs=1e-5)
    # o recorte é concretado no local, da face da viga (y = 0,15) até 0,50
    assert sum(al._uniao([f]).area for f in n.faixas_moldadas) == pytest.approx(0.40 * 0.35, abs=1e-4)
    furo = Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(4.6, 2.0), (4.9, 2.0), (4.9, 2.5), (4.6, 2.5)])
    h.executar(cm.criar(e, furo, pav.id))
    assert area(pav.lajes[0].nervura.paineis[1]) == pytest.approx(6.0 - 0.10 - 0.15, abs=1e-5)
    h.executar(al.alterar(e, pav.lajes[0].id, capa=0.06))
    assert len(pav.lajes[0].nervura.ajustes) == 1
    arquivo.salvar(projeto, tmp_path / "x.estructo")
    lida = arquivo.abrir(tmp_path / "x.estructo").edificios[0].pavimentos[1].lajes[0].nervura
    assert lida == pav.lajes[0].nervura and isinstance(lida.ajustes[0], aj.AjustePainel)
    h.executar(aj.retirar(e, [pav.lajes[0].id]))
    assert not pav.lajes[0].nervura.ajustes and area(pav.lajes[0].nervura.paineis[1]) == pytest.approx(6.0 - 0.15, abs=1e-5)


def test_recorte_na_viga_deixa_o_painel_na_face():
    _p, e, pav, h = com_paineis()
    v1 = next(v for v in pav.vigas if v.nome == "V1")
    h.executar(aj.recortar_no_elemento(e, pav.id, v1.id, 0.02))
    assert caixa(pav.lajes[0].nervura.paineis[1]) == (4.45, 0.17, 5.65, 5.0)


def test_ajustar_ponta_encurta_estica_e_troca():
    _p, e, pav, h = com_paineis(FIXA)
    h.executar(aj.ajustar_ponta(e, pav.id, (5.0, 4.5), (5.0, 4.0)))
    assert caixa(pav.lajes[0].nervura.paineis[1])[1::2] == (0.05, 4.0)
    h.executar(aj.ajustar_ponta(e, pav.id, (5.0, 3.8), (5.3, 5.15)))             # a mesma ponta, agora até a face de fora da viga
    n = pav.lajes[0].nervura
    assert caixa(n.paineis[1])[1::2] == (0.05, 5.15) and len(n.ajustes) == 1
    h.executar(aj.ajustar_ponta(e, pav.id, (5.0, 0.3), (5.0, 0.0)))              # a outra ponta
    n = pav.lajes[0].nervura
    assert caixa(n.paineis[1])[1::2] == (0.0, 5.15) and len(n.ajustes) == 2
    assert caixa(n.paineis[2])[1::2] == (0.05, 4.95)                             # o vizinho não muda


def test_ponta_nao_sai_da_viga_nem_entra_no_painel_vizinho():
    projeto, e, pav = dois_vaos()
    h = cm.Historico(projeto)
    h.executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05))
    with pytest.raises(cm.ComandoRecusado, match="vizinha"):
        aj.ajustar_ponta(e, pav.id, (5.0, 4.5), (5.0, 5.10))
    with pytest.raises(cm.ComandoRecusado, match="50 cm"):
        aj.ajustar_ponta(e, pav.id, (5.0, 4.5), (5.0, 0.30))
    with pytest.raises(cm.ComandoRecusado, match="clique num painel"):
        aj.ajustar_ponta(e, pav.id, (20.0, 4.5), (5.0, 4.0))
    h.executar(aj.ajustar_ponta(e, pav.id, (5.0, 0.5), (5.0, -3.0)))             # além da viga: para na face de fora
    assert caixa(pav.lajes[0].nervura.paineis[1])[1::2] == (-0.15, 5.0)


def test_espelhar_leva_os_ajustes():
    projeto, e, pav, h = com_paineis()
    h.executar(aj.ajustar_ponta(e, pav.id, (5.0, 4.5), (5.0, 4.0)))
    ids = [pav.lajes[0].id, *(v.id for v in pav.vigas)]
    h.executar(cm.espelhar(e, ids, (3.5, 0.0), (3.5, 1.0), apagar_originais=True))
    curto, = [caixa(p) for p in pav.lajes[0].nervura.paineis if caixa(p)[3] == 4.0]
    assert curto == (1.35, 0.0, 2.55, 4.0)


def test_repeticao_com_paineis_proprios_recebe_o_ajuste():
    from estructo.modelo import pavimento_tipo as pt
    _p, e, pav, h = com_paineis()
    pav.repeticoes = 2
    laje = pav.lajes[0]
    nervura = copy.deepcopy(laje.nervura)
    nervura.capa = 0.10
    h.executar(pt.alterar_ocorrencia(e, laje.id, pav.id, 2, nervura=nervura, espessura=0.30))
    h.executar(aj.ajustar_ponta(e, pav.id, (5.0, 4.5), (5.0, 4.0)))
    for k in (1, 2):
        assert caixa(pt.ler(pav.lajes[0], pav.id, k).nervura.paineis[1])[1::2] == (0.0, 4.0)


# --- tela ----------------------------------------------------------------------------------------------------------------
def test_ferramentas_na_planta(qtbot, monkeypatch):
    from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
    projeto, e, pav, _h = com_paineis()
    j = _janela_com(qtbot, projeto)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(pav.id))
    planta, cmd = j._planta_de_trabalho(), j.comandos_modelador
    for ident in ("painel_no_elemento", "recortar_painel", "ajustar_ponta", "retirar_ajustes"):
        assert j.registro.implementado(f"lajes.{ident}")
    monkeypatch.setattr(cmd, "pedir_folga_do_painel", lambda: 0.03)
    j.registro.executar("lajes.painel_no_elemento")
    assert planta.comando == "painel_no_elemento"
    planta.desenhoPedido.emit("PainelNoElemento", "", [(6.95, 0.05)])
    assert area(pav.lajes[0].nervura.paineis[0]) == pytest.approx(6.0 - 0.08 * 0.23, abs=1e-5)
    j.registro.executar("lajes.recortar_painel")
    planta.cliques_forma = [(4.45, 0.0), (4.95, 0.4)]
    antes = planta.itens_paineis[0].path()
    assert planta.concluir_e_selecionar()
    j._planta_de_trabalho()._completar_etapa2() if planta._etapa2_pendente else None
    assert planta.itens_paineis[0].path() != antes                                # a planta mostra o recorte na hora
    assert area(pav.lajes[0].nervura.paineis[1]) == pytest.approx(6.0 - 0.20, abs=1e-5)
    j.registro.executar("lajes.ajustar_ponta")
    planta.desenhoPedido.emit("AjustarPontaPainel", "", [(4.0, 4.5), (4.0, 4.2)])
    assert caixa(pav.lajes[0].nervura.paineis[2])[1::2] == (0.0, 4.2)
    j._selecionar_do_3d([pav.lajes[0].id])
    j._aplicar_propriedades({"nervura_ate": al.ENTRADA})
    assert caixa(pav.lajes[0].nervura.paineis[3])[1::2] == (0.05, 4.95) and len(pav.lajes[0].nervura.ajustes) == 3
    j._selecionar_do_3d([pav.lajes[0].id])
    j.registro.executar("lajes.retirar_ajustes")
    assert not pav.lajes[0].nervura.ajustes


def test_janela_guarda_o_apoio(qtbot):
    from estructo_ui.janelas.paineis_alveolares import JanelaFolgaDoRecorte, JanelaPaineis
    j = JanelaPaineis([secao()], [], [], 0.05)
    qtbot.addWidget(j)
    assert j.escolha()[3].ate == al.ATE_O_EIXO
    j.ate.setCurrentText(al.PASSA)
    outra = JanelaPaineis([secao()], [], [], 0.05, atual=j.escolha())
    qtbot.addWidget(outra)
    assert outra.escolha()[3].ate == al.PASSA
    folga = JanelaFolgaDoRecorte(0.02)
    qtbot.addWidget(folga)
    assert folga.folga() == pytest.approx(0.02)


# --- pontos da revisão ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("largura", [0.20, 0.30, 0.40])
def test_laje_em_l_nao_estica_o_painel_sobre_a_viga_paralela(largura):
    """Canto reentrante em (5; 5): nenhum painel de cima passa do eixo x = 5, nem os de baixo, do eixo x = 10."""
    ele = [(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (5.0, 5.0), (5.0, 10.0), (0.0, 10.0)]
    m = largura / 2
    vigas = [[(min(a[0], b[0]) - m, min(a[1], b[1]) - m), (max(a[0], b[0]) + m, min(a[1], b[1]) - m),
              (max(a[0], b[0]) + m, max(a[1], b[1]) + m), (min(a[0], b[0]) - m, max(a[1], b[1]) + m)]
             for a, b in zip(ele, ele[1:] + ele[:1])]
    for angulo in (0.0, 90.0):
        paineis, _f = al.distribuir(ele, 1.20, angulo, vigas=vigas)
        xs = {round(x if angulo == 0.0 else y, 3) for p in paineis for x, y in p.contorno}
        assert xs == {0.0, 5.0, 10.0}


def ponta_na_grelha(projeto, e, pav, y):
    from estructo.vigas import processamento as vp
    s = vp.resolver_grelha(projeto, e, pav.id).snapshot
    nos = {n.id: n for n in s.nos}
    return [b.modificadores[0][1][1] for b in s.barras if b.tipo == "grelha_laje"
            and min(abs(nos[n].y - y) for n in (b.no_i, b.no_j)) < 1e-6]


def test_ponta_que_passa_do_eixo_continua_articulada():
    """A ponta levada até a face de fora da viga da borda (y = −0,15) não faz o painel contínuo."""
    projeto, e, pav, h = com_paineis()
    h.executar(aj.ajustar_ponta(e, pav.id, (5.0, 0.5), (5.0, -0.15)))
    assert caixa(pav.lajes[0].nervura.paineis[1])[1] == -0.15
    assert max(ponta_na_grelha(projeto, e, pav, 0.0)) < 0.05


@pytest.mark.parametrize("copia", ["copiar", "espelhar", "edificio"])
def test_recorte_no_elemento_segue_a_copia_dele(copia):
    from estructo.modelo.volumetria import ObjetoVolumetria
    projeto, e, pav, h = com_paineis()
    h.executar(cm.criar(e, ObjetoVolumetria(nome="Duto", tipo="Extrusão", contorno=[(4.8, 2.0), (5.2, 2.0), (5.2, 2.4), (4.8, 2.4)]), pav.id))
    duto = pav.volumetria[0].id
    h.executar(aj.recortar_no_elemento(e, pav.id, duto, 0.05))
    recortada = pytest.approx(6.0 - 0.50 * 0.50, abs=1e-5)
    assert area(pav.lajes[0].nervura.paineis[1]) == recortada
    ids = [pav.lajes[0].id, duto, *(v.id for v in pav.vigas)]
    if copia == "edificio":
        from estructo.modelo.elementos import religar_elementos
        outro = copy.deepcopy(e)
        religar_elementos(outro, {p.id: p.id for p in outro.pavimentos})
        nova = outro.pavimentos[[p.id for p in e.pavimentos].index(pav.id)]
        assert nova.lajes[0].nervura.ajustes[0].elemento_id == nova.volumetria[0].id != duto
        return
    h.executar(cm.copiar(e, ids, 20.0, 0.0) if copia == "copiar" else cm.espelhar(e, ids, (10.0, 0.0), (10.0, 1.0)))
    laje = pav.lajes[1]
    assert laje.nervura.ajustes[0].elemento_id == pav.volumetria[-1].id != duto
    assert min(area(p) for p in laje.nervura.paineis[1:-1]) == recortada


def test_recorte_na_viga_segue_a_copia_da_planta():
    """Recorte de 2 cm na face da V1 (y = 0,15): o painel começa em 0,17 na planta e na cópia dela."""
    _p, e, pav, h = com_paineis()
    v1 = next(v for v in pav.vigas if {float(p[1]) for p in v.pontos} == {0.0})
    h.executar(aj.recortar_no_elemento(e, pav.id, v1.id, 0.02))
    assert caixa(pav.lajes[0].nervura.paineis[1])[1] == 0.17
    destino = next(p for p in e.pavimentos if p.id != pav.id)
    h.executar(cm.copiar_planta(e, pav.id, list(cm.GRUPOS_COPIAR_PLANTA), destino.id))
    assert caixa(destino.lajes[0].nervura.paineis[1])[1] == 0.17
    assert destino.lajes[0].nervura.ajustes[0].elemento_id in {v.id for v in destino.vigas}


def test_arquivo_sem_a_chave_do_apoio_fica_com_a_entrada_fixa():
    _p, e, pav, h = com_paineis(FIXA)
    del pav.lajes[0].nervura.distribuicao["ate"]
    furo = Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(1.0, 2.0), (1.2, 2.0), (1.2, 2.2), (1.0, 2.2)])
    h.executar(cm.criar(e, furo, pav.id))
    assert caixa(pav.lajes[0].nervura.paineis[1])[1::2] == (0.05, 4.95)


def test_viga_obliqua_nao_esconde_o_apoio_do_meio():
    """A viga oblíqua cruza a do meio e chega à ponta do painel: ele passa direto do mesmo jeito."""
    from shapely.geometry import LineString
    painel = al.PainelLaje([(3.25, 0.0), (4.45, 0.0), (4.45, 10.0), (3.25, 10.0)])
    do_meio = LineString([(0, 6.345), (7, 4.905)]).buffer(0.22, cap_style=2)
    obliqua = LineString([(1.755, 0), (4.175, 10)]).buffer(0.18, cap_style=2)
    borda = LineString([(0, 0), (7, 0)]).buffer(0.15, cap_style=2)
    assert lpa._passa_por_apoio(painel, 90.0, do_meio.union(obliqua).union(borda))
    assert not lpa._passa_por_apoio(painel, 90.0, borda)


def test_t_invertido_no_meio_nao_une_as_lajes():
    from estructo.geometria.secoes_pecas import T_INVERTIDO
    projeto, e, pav = dois_vaos()
    v2 = next(v for v in pav.vigas if {p[1] for p in v.pontos} == {5.0} or {p[1] for p in v.pontos} == {5})
    v2.secao_peca = T_INVERTIDO
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, criterios=PASSA))
    assert len(pav.lajes) == 2


def test_apoio_desconhecido_e_acusado():
    from estructo.modelo.elementos import problemas_da_nervura
    _p, _e, pav, _h = com_paineis()
    laje = pav.lajes[0]
    assert not problemas_da_nervura(laje, "", "")
    laje.nervura.distribuicao["ate"] = "xx"
    assert problemas_da_nervura(laje, "", "")
