"""Editor estilo CAD da elevação (protensao_editor.py): cena tirada do próprio DXF e ações dos
botões. Oráculo: o DXF da V503 (prancha 006) e as regras das ferramentas pedidas pelo Rodrigo em
02/11/2026, contadas à mão em cada teste."""


import pytest

from estructo.protensao.vigacalc import protensao_dxf as px
from estructo.protensao.vigacalc import protensao_editor as pe


def _aplica(det, a, **acao):
    return pe.aplicar(a, acao, det, pe.para_ajustes(a))


# ---------------------------------------------------------------- nós do cabo nos eixos


def test_no_do_cabo_muda_so_entre_os_eixos_vizinhos():
    """Rodrigo, 05/11/2026: nó no encontro do cabo com o eixo; mover o nó leva o cabo à
    ordenada nova ali, com correção suave nula nos eixos vizinhos (o resto não muda) e presa
    entre os cobrimentos do cabo (4 cm do fundo e do topo)."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    medio = [(0.0, 30.0), (1000.0, 30.0)]
    refs = [200.0, 400.0, 600.0, 800.0]
    novo = pdet.editar_nos(medio, {400.0: 10.0}, refs, 60.0)
    y = lambda x: pdet._ordenada(novo, x)
    assert y(400.0) == pytest.approx(10.0)
    assert y(200.0) == pytest.approx(30.0) and y(600.0) == pytest.approx(30.0)
    assert y(100.0) == pytest.approx(30.0) and y(900.0) == pytest.approx(30.0)
    assert 10.0 < y(300.0) < 30.0
    # inclinação no nó: a correção tem tangente nula ali (o cabo era reto)
    assert pdet._inclinacao(novo, 400.0, 1.0) == pytest.approx(0.0, abs=1e-6)
    # presa ao cobrimento do cabo
    baixo = pdet.editar_nos(medio, {400.0: 1.0}, refs, 60.0)
    assert pdet._ordenada(baixo, 400.0) == pytest.approx(pdet.COB_CABO)
    alto = pdet.editar_nos(medio, {400.0: 99.0}, refs, 60.0)
    assert pdet._ordenada(alto, 400.0) == pytest.approx(60.0 - pdet.COB_CABO)


def test_mover_no_pelo_editor():
    """A ação mover de um nó (dy, como no Mover com ponto base ou distância digitada) grava a
    ordenada nova do cabo no eixo, presa aos limites; apagar o nó volta à elevação original."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    det = pdet.detalhar([(0.0, 30.0), (500.0, 10.0), (1000.0, 30.0)], 20.0, 60.0, 4, "A", "P")
    a = pe.ajustes_padrao()
    aj = pe.para_ajustes(a)
    x, o = pdet.eixos_finais(det, aj)[3]
    ob = pe.objetos(det, aj)
    assert any(n["id"] == f"no:{x:g}" and n["y"] == o for n in ob["nos"])
    a2 = pe.aplicar(a, {"tipo": "mover", "id": f"no:{x:g}", "dy": 5.0}, det, aj)
    assert a2["nos"] == {f"{x:g}": round(o + 5.0, 1)}
    a3 = pe.aplicar(a, {"tipo": "mover", "id": f"no:{x:g}", "dy": -500.0}, det, aj)
    assert a3["nos"][f"{x:g}"] == pdet.COB_CABO
    a4 = pe.aplicar(a2, {"tipo": "apagar", "id": f"no:{x:g}"}, det, pe.para_ajustes(a2))
    assert a4["nos"] == {}


def test_varios_nos_com_a_ordenada_digitada():
    """Vários nós selecionados + Mover + ordenada digitada: o editor manda um lote com y em cada
    nó; cada um vai à ordenada pedida, presa à faixa entre os cobrimentos."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    det = pdet.detalhar([(0.0, 30.0), (500.0, 10.0), (1000.0, 30.0)], 20.0, 60.0, 4, "A", "P")
    a = pe.ajustes_padrao()
    aj = pe.para_ajustes(a)
    xs = [x for x, _ in pdet.eixos_finais(det, aj)][2:5]
    lote = {"tipo": "lote", "acoes": [{"tipo": "mover", "id": f"no:{x:g}", "y": 15.0}
                                      for x in xs]}
    a2 = pe.aplicar(a, lote, det, aj)
    assert a2["nos"] == {f"{x:g}": 15.0 for x in xs}
    a3 = pe.aplicar(a, {"tipo": "mover", "id": f"no:{xs[0]:g}", "y": 0.5}, det, aj)
    assert a3["nos"][f"{xs[0]:g}"] == pdet.COB_CABO


# ---------------------------------------------------------------- colunas de ancoragens


def test_colunas_de_placas_movidas_com_os_limites():
    """Rodrigo, 05/11/2026: mover uma coluna de placas na largura, respeitando a folga de 2 cm
    até a face lateral (eixo a ≥ 2 + 5,6/2 = 4,8 cm, placa em pé) e o espaçamento mínimo de
    8 cm entre eixos na mesma camada (D51)."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    arr = pdet.arranjo_placas(30.0, 60.0, 4, 30.0, deitada=False)
    col = arr.colunas
    assert len(col) >= 2
    lo, hi = pdet.limites_coluna(arr, 30.0, 0)
    assert lo == pytest.approx(pdet.FOLGA + pdet.PLACA_LARGURA / 2)
    assert hi == pytest.approx(col[1] - pdet.ESPACO_EM_PE[0])
    novo = pdet.mover_colunas(arr, 30.0, [lo] + [None] * (len(col) - 1))
    assert min(z for z, _ in novo.placas) == pytest.approx(lo)
    with pytest.raises(ValueError):
        pdet.mover_colunas(arr, 30.0, [lo - 1.0] + [None] * (len(col) - 1))
    with pytest.raises(ValueError):
        pdet.mover_colunas(arr, 30.0, [col[1] - 4.0] + [None] * (len(col) - 1))


def test_mover_coluna_pelo_editor_anda_o_que_cabe():
    """A ação colunas (vista frontal) grava a posição nova; pedindo além do limite, a coluna
    para no máximo que cabe (de 0,5 em 0,5 cm)."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    det = pdet.detalhar([(0.0, 30.0), (500.0, 10.0), (1000.0, 30.0)], 30.0, 60.0, 4, "A", "P")
    a = pe.ajustes_padrao()
    arr = det.arranjo_inicio
    lo, _ = pdet.limites_coluna(arr, 30.0, 0)
    a2 = pe.aplicar(a, {"tipo": "colunas", "dx": -50.0,
                        "grupos": [{"ponta": "ini", "colunas": [0]}]}, det, pe.para_ajustes(a))
    assert a2["col_ini"][0] == pytest.approx(lo, abs=0.5) and a2["col_ini"][0] >= lo - 1e-9
    det2 = pdet.detalhar([(0.0, 30.0), (500.0, 10.0), (1000.0, 30.0)], 30.0, 60.0, 4, "A", "P",
                         colunas_inicio=a2["col_ini"])
    assert det2.arranjo_inicio.colunas[0] == pytest.approx(a2["col_ini"][0])
    ob = pe.objetos(det2, pe.para_ajustes(a2))
    assert all("coluna" in q for q in ob["placas"])


# ---------------------------------------------------------------- balões dos eixos


def test_balao_arrastado_na_horizontal_fica_alinhado():
    """Rodrigo, 05/11/2026: o balão do eixo anda livre na horizontal e continua na mesma altura
    dos outros; a chamada dobra do eixo até ele; Apagar volta à posição automática."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    det = pdet.detalhar([(0.0, 30.0), (500.0, 10.0), (1000.0, 30.0)], 20.0, 60.0, 4, "A", "P")
    a = pe.ajustes_padrao()
    aj = pe.para_ajustes(a)
    x = pdet.eixos_finais(det, aj)[-1][0]
    antes = px.centros_baloes(det, aj)
    a2 = pe.aplicar(a, {"tipo": "mover", "id": f"balao:{x:g}", "dx": 30.0}, det, aj)
    aj2 = pe.para_ajustes(a2)
    depois = px.centros_baloes(det, aj2)
    assert depois[-1] == pytest.approx(antes[-1] + 30.0)
    assert depois[:-1] == antes[:-1]
    ys = {b["y"] for b in pe.objetos(det, aj2)["baloes"]}
    assert len(ys) == 1                                   # todos alinhados
    a3 = pe.aplicar(a2, {"tipo": "apagar", "id": f"balao:{x:g}"}, det, aj2)
    assert a3["baloes"] == {}
    assert px.desenhar(det, [], titulo="V", ajustes=aj2)[:10]       # o DXF sai
