"""K.10h (pedido do Eng. Rodrigo de 13/11/2026 ~14h): fluxo de lançamento da escada. Domínio (sem Qt):
- nível vinculado a um nível auxiliar da planta (`NivelVinculado.auxiliar`, o número do `NivelAuxiliar`);
- `escadas.apoio_no_ponto`: o elemento de apoio sob o clique (pilar, bloco, viga, muro, laje, nesta prioridade) e o
  ponto travado (na viga, a projeção no eixo, como a viga trava no apoio);
- `escadas.campos_do_lancamento`: os campos da escada a partir dos níveis escolhidos no diálogo e dos dois cliques.

Oráculo à mão com o edifício de `test_niveis_p6c7d._edificio` (Fundação −3,00; Térreo 0,00; Tipo 3,00, pé-direito
2,88, 4 ocorrências). Nível auxiliar 1 do Térreo com desnível 1,50 (patamar): cota 0,00 − 1,50 = −1,50.
Escada que nasce na Fundação (−3,00) e morre no patamar (−1,50): pertence ao Térreo (a planta onde morre);
desnível do pé = 0,00 − (−3,00) = 3,00; do topo = 1,50; subida 1,50 m; n = arredondar(1,50 / 0,175 = 8,57) = 9
espelhos de 1,50 / 9 = 0,1666… m; pé (0; 0) e topo (2,24; 0): 8 pisos de 2,24 / 8 = 0,28 m.
"""
import pytest

from estructo.modelo import ERRO, NivelAuxiliar, Obra, Projeto, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc
from estructo.modelo import niveis as nv
from estructo.modelo.muros import Muro

from test_niveis_p6c7d import _edificio, _pav

N = nv.NivelVinculado
A = el.ApoioEscada


def _ed():
    ed = _edificio()
    _pav(ed, "TER").niveis_auxiliares = [NivelAuxiliar(1, 1.50, "Patamar")]
    return ed


# --- nível auxiliar ---------------------------------------------------------------------------------------------
def test_cota_no_nivel_auxiliar():
    ed = _ed()
    assert nv.cota(N("TER", 0.0, auxiliar=1), ed, "TER") == pytest.approx(-1.50)
    assert nv.cota(N(None, 0.10, auxiliar=1), ed, "TER") == pytest.approx(-1.60)
    assert nv.cota(N("TER", 0.0), ed, "TER") == pytest.approx(0.0)
    with pytest.raises(ValueError, match="auxiliar 2"):
        nv.cota(N("TER", 0.0, auxiliar=2), ed, "TER")


def test_nivel_auxiliar_vivo_e_validado():
    ed = _ed()
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    e = el.Escada("E1", id="E1", pontos=[(0.0, 0.0), (2.24, 0.0)], espelho=1.5 / 9, piso=0.28, desnivel_inicio=3.0,
                  desnivel_fim=1.5)
    _pav(ed, "TER").escadas.append(e)
    h = cmd.Historico(proj)
    h.executar(nv.vincular_niveis(ed, "E1", nivel_inicio={"pavimento": "FUN", "desnivel": 0.0},
                                  nivel_fim={"pavimento": None, "desnivel": 0.0, "auxiliar": 1}))
    assert (e.desnivel_inicio, e.desnivel_fim) == pytest.approx((3.0, 1.5))
    assert not [p for p in validar(proj) if p.severidade == ERRO and "escadas" in p.caminho]
    _pav(ed, "TER").niveis_auxiliares[0].desnivel = 1.20                # o patamar sobe: o topo acompanha
    assert nv.sincronizar_niveis(ed) == ["E1"] and e.desnivel_fim == pytest.approx(1.20)
    _pav(ed, "TER").niveis_auxiliares = []                              # o auxiliar some: erro
    assert any("auxiliar 1" in p.mensagem for p in validar(proj) if p.severidade == ERRO)


def test_auxiliar_invalido_no_dicionario_e_na_validacao():
    assert nv.nivel_do_dicionario({"pavimento": "TER", "desnivel": 0.0, "auxiliar": 1}) == N("TER", 0.0, 1)
    ed = _ed()
    e = el.Escada("E1", pontos=[(0.0, 0.0), (1.0, 0.0)], nivel_fim=N(None, 0.0, auxiliar="1"))
    assert any(p.caminho == "e.nivel_fim" for p in nv.validar_niveis(ed, e, "TER", "e"))


# --- elemento sob o clique --------------------------------------------------------------------------------------
def _com_elementos():
    ed = _ed()
    ter, fun = _pav(ed, "TER"), _pav(ed, "FUN")
    ter.vigas.append(el.Viga("V1", id="V1", b=0.20, pontos=[(0.0, -1.0), (0.0, 3.0)]))
    ter.lajes.append(el.Laje("L1", id="L1", contorno=[(0.0, -1.0), (5.0, -1.0), (5.0, 3.0), (0.0, 3.0)]))
    ter.muros.append(Muro(nome="M1", id="M1", pontos=[(8.0, -1.0), (8.0, 3.0)]))
    p1 = el.Pilar("P1", id="P1", x=0.0, y=3.0, nasce_pavimento_id="FUN", morre_pavimento_id="TER")
    el.sincronizar_lances(ed, p1)
    ed.pilares.append(p1)
    fun.blocos.append(el.BlocoEstacas("B1", id="B1", origem=(2.0, 0.0),
                                      contorno=[(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]))
    return ed


def test_apoio_no_ponto_viga_trava_no_eixo():
    ed = _com_elementos()
    tipo, ident, ponto = esc.apoio_no_ponto(ed, "TER", (0.06, 1.0))
    assert (tipo, ident) == ("Viga", "V1") and ponto == pytest.approx((0.0, 1.0))


def test_apoio_no_ponto_prioridades():
    ed = _com_elementos()
    assert esc.apoio_no_ponto(ed, "TER", (0.02, 3.02))[:2] == ("Pilar", "P1")     # pilar antes da viga e da laje
    assert esc.apoio_no_ponto(ed, "TER", (2.5, 1.0))[:2] == ("Laje", "L1")
    assert esc.apoio_no_ponto(ed, "TER", (8.05, 1.0))[:2] == ("Muro", "M1")
    assert esc.apoio_no_ponto(ed, "FUN", (2.2, 0.1))[:2] == ("Bloco", "B1")
    assert esc.apoio_no_ponto(ed, "TER", (20.0, 20.0)) is None


# --- campos do lançamento ---------------------------------------------------------------------------------------
def test_campos_do_lancamento():
    ed = _ed()
    campos = esc.campos_do_lancamento(ed, N("FUN", 0.0), N("TER", 0.0, auxiliar=1), (0.0, 0.0), (2.24, 0.0),
                                      apoios=[A("V1", "Viga", "Início"), A("V2", "Viga", "Fim")])
    assert campos["pavimento"] == "TER"
    assert campos["nivel_inicio"] == N("FUN", 0.0) and campos["nivel_fim"] == N(None, 0.0, auxiliar=1)
    assert (campos["desnivel_inicio"], campos["desnivel_fim"]) == pytest.approx((3.0, 1.5))
    # K.10l (pedido de 13/11/2026 14h32): piso múltiplo de 5 cm; 2e + 0,30 na faixa 0,63–0,65 → e de 0,165 a 0,175 →
    # n = 1,5/e de 8,57 a 9,09 → 9 espelhos de 1,5/9 = 0,1667 (2e + p = 0,6333); 8 pisos: 7 de 0,30 (2,10) e o último
    # de ajuste com 2,24 − 2,10 = 0,14
    assert campos["espelho"] == pytest.approx(1.5 / 9) and campos["piso"] == pytest.approx(0.30)
    assert campos["pontos"] == [(0.0, 0.0), (2.24, 0.0)] and len(campos["apoios"]) == 2


def test_campos_do_lancamento_recusa_nivel_invertido():
    ed = _ed()
    with pytest.raises(ValueError, match="abaixo"):
        esc.campos_do_lancamento(ed, N("TER", 0.0), N("FUN", 0.0), (0.0, 0.0), (2.0, 0.0))


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo, 6 ocorrências de 2,88 m)


def test_fluxo_de_lancamento_com_apoios(janela_planta):
    """Janela inicial (padrão: nasce na planta de baixo, que no Tipo repetido é ele mesmo; morre no Tipo), clique sobre
    V5 (trava no eixo x = 4,50), botão direito, clique sobre V6 (x = 9,50): a escada nasce com os dois apoios e o
    desnível de 2,88 m (K.10j: 17 espelhos e 16 pisos de 5,00 / 16, pelo conforto)."""
    from PySide6.QtCore import QPointF
    janela, planta, ed, tipo = janela_planta
    v5, v6 = tipo.vigas[4], tipo.vigas[5]
    assert janela.iniciar_escada()
    janela._dialogo_escada.campo_tipo.definir_valor("Espinha de peixe")
    janela._dialogo_escada._aplicar()
    planta.ponto_escolhido((4.55, 2.2))
    assert planta.pontos_em_andamento() == [pytest.approx((4.5, 2.2))]
    planta.botao_direito(QPointF(0.0, 0.0))
    planta.ponto_escolhido((9.45, 2.2))
    (e1,) = tipo.escadas
    assert e1.tipo == "Espinha de peixe" and e1.pontos == [pytest.approx((4.5, 2.2)), pytest.approx((9.5, 2.2))]
    assert [(a.elemento_id, a.tipo, a.extremo) for a in e1.apoios] == [(v5.id, "Viga", "Início"), (v6.id, "Viga", "Fim")]
    # K.10j/K.10l: degraus pelo conforto (oráculo em test_escada_k10l: 2,88 em 5,00 → 17 espelhos de 0,169412, 15
    # pisos de 0,30 e o último de ajuste com 0,50)
    assert e1.desnivel_inicio == pytest.approx(2.88) and e1.espelho == pytest.approx(2.88 / 17)
    assert e1.piso == pytest.approx(0.30) and esc.pisos(e1)[-1] == pytest.approx(0.50)
    assert planta.comando != "escada" and planta.fluxo_escada is None
    janela.pilha_desfazer.undo()
    assert tipo.escadas == []


def test_dialogo_com_niveis_auxiliares_e_recusa(qtbot):
    from estructo_ui.janelas.lancamento_escada import ABAIXO, DialogoEscada
    ed = _ed()
    d = DialogoEscada(ed, "TER")
    qtbot.addWidget(d)
    chaves = [d.campo_fim.itemData(i) for i in range(d.campo_fim.count())]
    assert "TER#1" in chaves and chaves.index("TER") < chaves.index("TER#1") < chaves.index("FUN")
    assert d.barra.botao_aplicar.isEnabled()                # os padrões já valem
    assert d.campo_inicio.valor() == ABAIXO and d.niveis() == (None, N("TER", 0.0))
    d.campo_inicio.definir_valor("FUN")
    d.campo_fim.definir_valor("TER#1")
    assert d.niveis() == (N("FUN", 0.0), N("TER", 0.0, auxiliar=1))
    d.campo_inicio.definir_valor("TIP")                   # nasce acima de onde morre: não fecha
    d._aplicar()
    assert "abaixo" in d.erro.text() and d.result() != d.DialogCode.Accepted


def test_painel_com_nivel_auxiliar():
    from estructo_ui.janelas import elementos as jel
    ed = _ed()
    ter = _pav(ed, "TER")
    e = el.Escada("E1", id="E1", pontos=[(0.0, 0.0), (2.24, 0.0)], nivel_fim=N(None, 0.0, auxiliar=1))
    ter.escadas.append(e)
    a = jel.AtributosEscada(e, ter, ed)
    assert a.get("nivel_fim_pavimento") == "TER#1"
    assert ("Térreo › Patamar", "TER#1") in [(r.split(" (")[0] if "›" not in r else r, v)
                                              for r, v in jel._opcoes_nivel(ed)] or any(
        v == "TER#1" and "Patamar" in r for r, v in jel._opcoes_nivel(ed))
    assert a.campos_do_dominio({"nivel_fim_pavimento": "FUN#2", "nivel_fim_desnivel": 0.1}) == {
        "nivel_fim": N("FUN", 0.1, auxiliar=2)}
    assert a.campos_do_dominio({"nivel_fim_pavimento": jel.ESTE_PAVIMENTO, "nivel_fim_desnivel": 0.0}) == {
        "nivel_fim": N(None, 0.0)}


def test_recusa_subida_que_muda_nas_repeticoes():
    """Revisão do K.10h: nascer no Térreo (0,00, não repete) e morrer no Tipo (3,00 + (k − 1) × 2,88, 4 ocorrências):
    subidas 3,00; 5,88; 8,76; 11,64, e uma escada só não serve. Recusado na janela e no domínio. Valem a «Planta de
    baixo» (no Tipo repetido é a ocorrência de baixo dele mesmo: 2,88 em todas) e um nível do próprio Tipo (1,44)."""
    ed = _ed()
    with pytest.raises(ValueError, match="muda a cada repetição"):
        esc.subidas_do_lancamento(ed, N("TER", 0.0), N("TIP", 0.0))
    assert esc.subidas_do_lancamento(ed, None, N("TIP", 0.0)) == pytest.approx([2.88] * 4)
    assert esc.subidas_do_lancamento(ed, N("TIP", 1.44), N("TIP", 0.0)) == pytest.approx([1.44] * 4)
    assert esc.subidas_do_lancamento(ed, N("FUN", 0.0), N("TER", 0.0, auxiliar=1)) == pytest.approx([1.50])


def test_dialogo_recusa_subida_que_muda(qtbot):
    from estructo_ui.janelas.lancamento_escada import DialogoEscada
    d = DialogoEscada(_ed(), "TIP")
    qtbot.addWidget(d)
    d.campo_inicio.definir_valor("TER")
    d._aplicar()
    assert "muda a cada repetição" in d.erro.text() and "Planta de baixo" in d.erro.text()
    assert d.result() != d.DialogCode.Accepted


def test_fluxo_entre_pavimentos(janela_planta):
    """Fluxo atravessando pavimentos (revisão do K.10h): no exemplo, nasce na Fundação (−1,00) e morre no Térreo
    (0,00), que não se repetem; o pé é clicado na planta da Fundação e o topo no Térreo; desnível do pé = 1,00."""
    from PySide6.QtCore import QPointF
    janela, planta, ed, tipo = janela_planta
    pavs = sorted(ed.pavimentos, key=lambda p: p.cota)
    ter = next(p for p in pavs if p.nome == "Térreo")
    abaixo = pavs[pavs.index(ter) - 1]
    assert janela.comecar_escada(N(abaixo.id, 0.0), N(ter.id, 0.0), "Lisa")
    assert planta.pavimento_ativo == abaixo.id
    planta.ponto_escolhido((5.0, 2.2))
    planta.botao_direito(QPointF(0.0, 0.0))
    assert planta.pavimento_ativo == ter.id and planta.pontos_em_andamento() == [pytest.approx((5.0, 2.2))]
    planta.ponto_escolhido((8.0, 2.2))
    (e1,) = ter.escadas
    assert e1.desnivel_inicio == pytest.approx(ter.cota - abaixo.cota) and e1.desnivel_fim == pytest.approx(0.0)
    assert e1.nivel_inicio == N(abaixo.id, 0.0) and e1.nivel_fim == N(None, 0.0)
