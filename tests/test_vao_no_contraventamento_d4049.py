"""D-4049: o vão que corta a terça que servia de escora do contraventamento, e o que foi posto à mão nas terças e nas peças do vão quando o pórtico muda de altura.

Oráculos à mão no galpão de 12 × 15 m de `test_macros_metalicas_met20e`: água de 6 m com terças em x = 0, 1,5, 3, 4,5 e 6. Com dois painéis de X por água, os nós ficam em x = 0, 3 e 6
e só a terça TR1-3 (x = 3) é escora no meio da água."""
import copy

import pytest

from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo.cargas_3d import CargaNaBarra
from tests.test_aberturas_cobertura_as9d import VAO, _cantos
from tests.test_laje_steel_deck_as9f import _deck
from tests.test_macros_metalicas_met20d import _das, _galpao, _por, _superiores, _tesoura
from tests.test_macros_metalicas_met20e import LATERAL, _de_aco_cheio

NO_X = _cantos(2.5, 3.5, 2.0, 3.0)           # no primeiro vão entre pórticos, longe das diagonais, que se cruzam em x = 1,5 e 4,5


def _agora(e, c):
    return next(x for x in e.conjuntos_metalicos if x.id == c.id)


def _com_x(vao=NO_X, depois=False, **valores):
    _p, e, base, t = _de_aco_cheio()
    valores = {"paineis": 2, **valores}
    if not depois:
        x = _por(e, cj.COBERTURA, base=base, **valores)
    a = _por(e, cj.ABRIR, vao, normal=(0.0, 0.0, 1.0)) if vao else None
    if depois:
        x = _por(e, cj.COBERTURA, base=base, **valores)
    return e, _agora(e, t), _agora(e, x), a


# --- a escora do contraventamento -------------------------------------------------------------------------------------
@pytest.mark.parametrize("arranjo, diagonais", [(cj.X_TRACAO, "CC1-D1A1.1, CC1-D1A1.2, CC1-D1A2.1 e CC1-D1A2.2"), (cj.DIAGONAL, "CC1-D1A1 e CC1-D1A2")])
def test_o_vao_que_corta_a_escora_avisa(arranjo, diagonais):
    e, *_ = _com_x(arranjo=arranjo)
    (aviso,) = ac.avisos(e)
    assert aviso.startswith("AC1 corta a terça TR1-3, que fazia de escora do contraventamento") and f"({diagonais})" in aviso


@pytest.mark.parametrize("vao, valores", [
    (_cantos(2.5, 3.5, 7.0, 8.0), {}),                       # no vão do meio não há X
    (_cantos(1.2, 1.8, 0.2, 1.2), {}),                       # corta a TR1-2, que não está num nó
    (_cantos(1.6, 2.6, 0.2, 0.9), {}),                       # entre duas terças
    (NO_X, {"paineis": 1})])                                 # os nós só no beiral e na cumeeira
def test_sem_escora_cortada_nao_avisa(vao, valores):
    e, *_ = _com_x(vao, **valores)
    assert not [a for a in ac.avisos(e) if "escora" in a]


def test_a_barra_de_lado_a_lado_no_lugar_da_terca_dispensa_o_aviso():
    from estructo.modelo import barras_metalicas as bm
    e, *_ = _com_x()
    e.barras_metalicas.append(bm.BarraMetalica("E1", inicio=(3.0, 0.0, 6.1), fim=(3.0, 5.0, 6.1), perfil="TQ 80 × 3,00", funcao="Barra"))
    assert not [a for a in ac.avisos(e) if "escora" in a]
    e.barras_metalicas[-1].fim = (3.0, 2.0, 6.1)             # só até o vão
    assert [a for a in ac.avisos(e) if "escora" in a]


@pytest.mark.parametrize("depois", [False, True])
@pytest.mark.parametrize("apoio", [cj.BIAPOIADAS, cj.CONTINUAS])
def test_a_escora_da_macro_nao_atravessa_o_vao(depois, apoio):
    """Lançado antes ou depois do vão, o contraventamento sai igual; apagado o vão, volta ao que era."""
    e, t, x, _a = _com_x(None, escoras=True)
    t = copy.deepcopy(t)
    t.parametros["apoio"] = apoio
    cm.aplicar(e, cj.lancar(e, t))
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(_agora(e, x))))
    inteiras = {k for k in _agora(e, x).barras if k[0] == "E"}
    if depois:
        cm.aplicar(e, cm.apagar(e, [*_agora(e, x).barras.values(), x.id]))
    a = _por(e, cj.ABRIR, NO_X, normal=(0.0, 0.0, 1.0))
    if depois:
        x = _por(e, cj.COBERTURA, base=x.base, **x.parametros)
    assert "E1A2" not in _agora(e, x).barras and {k for k in _agora(e, x).barras if k[0] == "E"} == inteiras - {"E1A2"}
    assert len([v for v in ac.avisos(e) if "escora" in v]) == 1
    if not depois:
        cm.aplicar(e, cm.apagar(e, [*a.barras.values(), a.id]))
        assert {k for k in _agora(e, x).barras if k[0] == "E"} == inteiras and not ac.avisos(e)


def test_o_perfil_trocado_a_mao_no_contraventamento_fica_quando_o_vao_entra():
    e, _t, x, _a = _com_x(None, escoras=True)
    d = _das(e, x)["D1B1.1"]
    d.perfil = 'L 2.1/2" × 1/4"'
    _por(e, cj.ABRIR, NO_X, normal=(0.0, 0.0, 1.0))
    assert _das(e, _agora(e, x))["D1B1.1"].perfil == 'L 2.1/2" × 1/4"' and _das(e, _agora(e, x))["D1B1.1"].id == d.id


def test_outra_terca_inteira_junto_do_no_dispensa_o_aviso():
    """Terças a cada 0,55 m: a 0,27 m do nó de x = 3 há uma de cada lado. Cortada uma, a outra continua de escora."""
    _p, e, base, t = _de_aco_cheio()
    t = copy.deepcopy(t)
    t.parametros["espacamento"] = 0.55
    cm.aplicar(e, cj.lancar(e, t))
    _por(e, cj.COBERTURA, base=base, paineis=2)
    xs = sorted({round(b.inicio[0], 3) for b in _das(e, _agora(e, t)).values() if abs(b.inicio[0] - 3.0) < 0.35})
    assert len(xs) == 2
    _por(e, cj.ABRIR, _cantos(2.95, 3.9, 2.0, 3.0), normal=(0.0, 0.0, 1.0))
    assert not [a for a in ac.avisos(e) if "escora" in a]


def test_ao_lancar_diz_antes_o_que_o_vao_corta():
    e, *_ = _com_x(None, escoras=True)
    c = cj.ConjuntoMetalico("AC1", cj.ABRIR, list(NO_X), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    (aviso,) = ac.ao_lancar(e, c)
    assert "TR1-3" in aviso
    cm.aplicar(e, cj.lancar(e, c))
    assert [a for a in ac.avisos(e) if "escora" in a] == [aviso]


def test_o_painel_da_abertura_diz_o_que_ela_corta(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e, base, _t = _de_aco_cheio()
    _por(e, cj.COBERTURA, base=base, paineis=2)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.ABRIR)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w._pontos_marcados(w.quadro.ferramenta, [(2.5, 2.0, 6.0), (3.5, 3.0, 6.0)])
    assert "AC1 corta a terça TR1-3" in w.painel.resumo.text()
    w.painel.campos["andar"].definir_valor(5.0)
    w.painel.mudou.emit()                  # no vão do meio não há X
    assert "TR1-3" not in w.painel.resumo.text()


# --- o que foi posto à mão ----------------------------------------------------------------------------------------------
def _alto(e, t, mais=0.4, **outros):
    n = copy.deepcopy(_agora(e, t))
    n.parametros.update(altura=0.5 + mais, **outros)
    cm.aplicar(e, cj.lancar(e, n))


def test_mudar_a_altura_do_portico_mantem_o_que_foi_posto_a_mao():
    _p, e = _galpao()
    t = _tesoura(e)
    tr = _por(e, cj.TERCAS, base=_superiores(t))
    a = _por(e, cj.ABRIR, VAO, normal=(0.0, 0.0, 1.0))
    tr = _agora(e, tr)
    alvo = [_das(e, tr)["2.2"], _das(e, tr)["3.2"], *_das(e, a).values()]
    antes = {b.id: (b.nome, b.carga_permanente, b.carga_variavel, b.inicio[2]) for b in e.barras_metalicas}
    for b in alvo:
        b.carga_permanente, b.carga_variavel = b.carga_permanente + 1.0, b.carga_variavel + 0.5
        b.contraflecha, b.flambagem, b.grupo_perfil = 0.01, {"kx": 1.2}, "G1"
        b.cargas_3d = [CargaNaBarra(valor=2.0)]
    for b in (alvo[0], _das(e, a)["T1"], _das(e, a)["B1"]):
        b.perfil = "Ue 200 × 75 × 20 × 2,00"
    outro = copy.deepcopy(e)
    _alto(e, t)
    for q in alvo:
        b = next(x for x in e.barras_metalicas if x.id == q.id)
        nome, permanente, variavel, z = antes[q.id]
        assert b.nome == nome and b.inicio[2] == pytest.approx(z + 0.4)
        assert (b.carga_permanente, b.carga_variavel) == pytest.approx((permanente + 1.0, variavel + 0.5))
        assert (b.contraflecha, b.flambagem, b.grupo_perfil, len(b.cargas_3d), b.perfil) == (0.01, {"kx": 1.2}, "G1", 1, q.perfil)
    postas = {b.id for b in alvo}
    assert all((b.carga_permanente, b.carga_variavel) == pytest.approx(antes[b.id][1:3]) for b in e.barras_metalicas if b.id in antes and b.id not in postas)
    # ir e voltar não soma a carga duas vezes
    _alto(e, t, 0.0)
    assert {b.id: (b.carga_permanente, b.carga_variavel, b.perfil) for b in e.barras_metalicas} == {b.id: (b.carga_permanente, b.carga_variavel, b.perfil) for b in outro.barras_metalicas}


def test_com_outro_numero_de_tercas_a_carga_fica_no_lugar_e_nao_se_repete():
    """Painel de 1,5 para 1,0 m: a terça de x = 3 passa de TR1-3 a TR1-4. A carga posta nela continua em x = 3, uma vez só."""
    _p, e = _galpao()
    t = _tesoura(e)
    tr = _por(e, cj.TERCAS, base=_superiores(t))
    _das(e, tr)["3.2"].carga_permanente += 1.0
    _alto(e, t, painel=1.0)
    dadas = cj.gerar(_agora(e, tr), e.barras_metalicas, **cj.entorno(e))
    a_mais = {k: round(b.carga_permanente - dadas[k].carga_permanente, 6) for k, b in _das(e, _agora(e, tr)).items()}
    assert {k: v for k, v in a_mais.items() if v} == {"4.2": 1.0} and _das(e, _agora(e, tr))["4.2"].inicio[0] == pytest.approx(3.0)


def test_com_outro_numero_de_tercas_o_perfil_fica_no_lugar_com_a_carga():
    _p, e = _galpao()
    t = _tesoura(e)
    tr = _por(e, cj.TERCAS, base=_superiores(t))
    b = _das(e, tr)["3.2"]
    b.perfil, b.contraflecha = "Ue 200 × 75 × 20 × 2,00", 0.01
    _alto(e, t, painel=1.0)
    assert [(k, q.id, q.contraflecha) for k, q in _das(e, _agora(e, tr)).items() if q.perfil == "Ue 200 × 75 × 20 × 2,00"] == [("4.2", b.id, 0.01)]


def test_com_os_porticos_mais_afastados_cada_terca_fica_com_a_sua():
    """De 5 para 8 m: o segundo vão, de 5 a 10, passa a 8 a 16 m, em cima do terceiro de antes."""
    _p, e = _galpao()
    t = _tesoura(e)
    tr = _por(e, cj.TERCAS, base=_superiores(t))
    b = _das(e, tr)["3.2"]
    b.perfil, b.carga_permanente, era = "Ue 200 × 75 × 20 × 2,00", b.carga_permanente + 1.0, b.carga_permanente
    n = copy.deepcopy(_agora(e, t))
    n.parametros["afastamento"] = 8.0
    cm.aplicar(e, cj.lancar(e, n))
    das = _das(e, _agora(e, tr))
    assert das["3.2"].id == b.id and sorted(q[1] for q in (das["3.2"].inicio, das["3.2"].fim)) == pytest.approx([8.0, 16.0])
    assert [k for k, q in das.items() if q.perfil == b.perfil] == ["3.2"] and das["3.2"].carga_permanente == pytest.approx(era + 1.0)
    assert das["3.1"].carga_permanente == das["3.3"].carga_permanente == pytest.approx(era)


@pytest.mark.parametrize("apoio, y0, y1", [(cj.BIAPOIADAS, 5.4, 6.6), (cj.CONTINUAS, 5.4, 6.6), (cj.CONTINUAS, 1.0, 2.0), (cj.COM_TRANSPASSE, 1.2, 2.2)])
def test_o_vao_fora_do_meio_deixa_a_carga_nos_dois_pedacos(apoio, y0, y1):
    _p, e = _galpao()
    tr = _por(e, cj.TERCAS, base=_superiores(_tesoura(e)), apoio=apoio)
    for b in _das(e, tr).values():
        b.carga_permanente += 1.0
    a = _por(e, cj.ABRIR, _cantos(2.0, 4.0, y0, y1), normal=(0.0, 0.0, 1.0))
    dadas = cj.gerar(_agora(e, tr), e.barras_metalicas, **cj.entorno(e))
    das = _das(e, _agora(e, tr))
    assert any(k.endswith("b") for k in das) and all(b.carga_permanente == pytest.approx(dadas[k].carga_permanente + 1.0) for k, b in das.items())
    cm.aplicar(e, cm.apagar(e, [*a.barras.values(), a.id]))
    assert all(b.carga_permanente == pytest.approx(dadas[k].carga_permanente + 1.0) for k, b in _das(e, _agora(e, tr)).items())


def test_trocar_o_perfil_ou_a_carga_da_macro_continua_valendo():
    """Quem muda a própria macro das terças recebe as cargas e o perfil dela, também na travessa que não foi trocada à mão."""
    _p, e = _galpao()
    tr = _por(e, cj.TERCAS, base=_superiores(_tesoura(e)))
    a = _por(e, cj.ABRIR, VAO, normal=(0.0, 0.0, 1.0))
    n = copy.deepcopy(_agora(e, tr))
    _das(e, n)["2.2"].carga_permanente += 1.0
    n.parametros.update(perfil="Ue 200 × 75 × 20 × 2,00", permanente=0.2)
    cm.aplicar(e, cj.lancar(e, n))
    dadas = cj.gerar(_agora(e, tr), e.barras_metalicas, **cj.entorno(e))
    assert all(b.carga_permanente == pytest.approx(dadas[k].carga_permanente) for k, b in _das(e, _agora(e, tr)).items())
    assert {b.perfil for c in (tr, a) for b in _das(e, _agora(e, c)).values()} == {"Ue 200 × 75 × 20 × 2,00"}


@pytest.mark.parametrize("y", [5.3, 6.5])
def test_a_porta_que_entra_anda_e_sai_nao_tira_a_carga_das_longarinas(y):
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    for b in _das(e, f).values():
        b.carga_permanente += 1.0

    def confere():
        dadas = cj.gerar(_agora(e, f), e.barras_metalicas, **cj.entorno(e))
        das = {k: b for k, b in _das(e, _agora(e, f)).items() if k[0] == "L"}
        assert das and {k: round(b.carga_permanente - dadas[k].carga_permanente, 6) for k, b in das.items()} == dict.fromkeys(das, 1.0)
    a = _por(e, cj.ABERTURA, [(0.0, y, 0.0), (0.0, y + 1.2, 0.0), (0.0, y + 1.2, 2.0), (0.0, y, 2.0)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))
    confere()
    cm.aplicar(e, cm.mover(e, [*a.barras.values(), a.id], 0.0, 0.3))
    confere()
    a = _agora(e, a)
    cm.aplicar(e, cm.apagar(e, [*a.barras.values(), a.id]))
    confere()


# --- a área do piso do tamanho do vão -----------------------------------------------------------------------------------
def test_vao_que_toma_a_area_inteira_do_piso_e_dito():
    """Com 30 cm de través não há requadro, e nada recusava o vão antes da paginação: ela parava com ValueError."""
    _p, e = _galpao()
    pontos = _cantos(2.0, 2.6, 1.5, 1.8)
    c = _deck(e, pontos=pontos, sentido=cj.HORIZONTAL_DA_VISTA)
    with pytest.raises(cm.ComandoRecusado, match="toma a área inteira"):
        _por(e, cj.VAZAR, pontos, normal=(0.0, 0.0, 1.0))
    e.conjuntos_metalicos.append(cj.ConjuntoMetalico("AP1", cj.VAZAR, pontos, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)))
    assert "toma a área inteira" in next(iter(fc.paginar(e, c).faces[0].falhas.values()))
