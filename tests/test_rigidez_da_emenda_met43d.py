"""MET.43d: a rigidez calculada da emenda de viga contra a do modelo, e a mola que ela põe no meio do vão (D-4493).

Oráculo à mão. Pórtico simétrico de um vão L e pilares engastados de altura H, com carga uniforme w na viga e a emenda, de mola K, no meio do vão. Pela área do
diagrama de momentos em meia viga (Hibbeler, *Structural Analysis*, 8.ª ed., cap. 8), com c = E·Ic/H, Me o momento no pilar e Mc = w·L²/8 − Me o do meio:
    giro no pilar θ = Me/(4c);  quebra na emenda φ = Mc/K, metade para cada lado
    φ/2 − θ = Me·L/(2·E·I) − w·L³/(24·E·I)
    Me = (w·L²/(16·K) + w·L³/(24·E·I)) / (L/(2·E·I) + 1/(4c) + 1/(2K))
"""
from __future__ import annotations

import pytest
from test_ligacoes_do_projeto_met29 import W, _com_emenda, galpao
from test_rigidez_da_base_met43c import com_piso_repetido, leitura, levar, placa_fixa
from test_rigidez_no_portico_met43 import E_ACO, EI, H, L, com, ic, no_eixo, portico_de_barras

from estructo.aco import rigidez_ligacao as rl
from estructo.analitico import portico
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import rigidez_ate_estabilizar as rep
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp


def emendada(virada: bool = False, x: float = L / 2, trocada: bool = False):
    """O pórtico de barras com a viga em duas peças, emendadas no meio do vão."""
    g, b = portico_de_barras()
    b.fim = (x, 0.0, H)
    pontas = [(x, 0.0, H), (L, 0.0, H)]
    outra = bm.BarraMetalica("B2", inicio=pontas[virada], fim=pontas[not virada], perfil=W, funcao=b.funcao, carga_permanente=10.0, sem_peso_proprio=True)
    g.e.barras_metalicas.append(outra)
    if trocada:
        g.e.barras_metalicas[2:] = [outra, b]
    return g, b, outra


def com_emenda(g, vezes: float):
    """A ligação da emenda, com a rigidez de `vezes`·E·I/L."""
    lida = leitura(g)
    lugar = next(x for x in lida.lugares if x.no == lgp.EMENDA)
    x = lj.nova(lida, [lugar])
    x.origem = lgp.DIGITADOS
    vao = lj.vao_da_ponta(lida, lugar, lugar.pontas[0]) or x.entrada["vao"]
    sj = float(f"{vezes * EI / vao:.6g}")
    x.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(x.entrada),
                   "rigidez": {"viga": {"sj": sj, "sj_ini": sj, "ei": EI, "momento": 40.0, "caso": "ELU 1", "medida": True}}}
    g.h.executar(lgp.guardar(g.e, x))
    return sj


def linha(g):
    c, = rp.comparar(leitura(g))
    return c


def molas(g) -> int:
    return sum(bool(q) for b in portico.gerar(g.projeto, g.e).barras for q in (b.articulacao_i, b.articulacao_j))


@pytest.mark.parametrize("k", [1500.0, 8000.0, 40000.0])
@pytest.mark.parametrize("virada", [False, True])
def test_portico_com_a_emenda_no_meio_a_mao(k, virada):
    g, b, outra = emendada(virada)
    outra.semirrigidas = {"fim" if virada else "inicio": {"sj": k}}
    c = E_ACO * ic(g, g.e.barras_metalicas[0]) / H
    m, v = no_eixo(g, b, 0.0, 1.0)
    w = 2 * v / L
    esperado = (w * L**2 / (16 * k) + w * L**3 / (24 * EI)) / (L / (2 * EI) + 1 / (4 * c) + 1 / (2 * k))
    assert m == pytest.approx(esperado, rel=0.01)


@pytest.mark.parametrize("vezes, classe, diverge", [(25.1, rl.RIGIDA, False), (24.0, rl.SEMIRRIGIDA, True), (0.49, rl.ROTULADA, True)])
def test_classe_da_emenda(vezes, classe, diverge):
    g, *_ = emendada()
    com_emenda(g, vezes)
    c = linha(g)
    assert (c.classe, c.diverge, c.modelo.nome, c.vao) == (classe, diverge, rp.ENGASTADA, pytest.approx(L, abs=0.05))


@pytest.mark.parametrize("virada", [False, True])
def test_levar_poe_uma_mola_so_e_desfaz(virada):
    g, *_ = emendada(virada)
    sj = com_emenda(g, 8.0)
    r = levar(g)
    postas = [m["sj"] for b in g.e.barras_metalicas for m in b.semirrigidas.values()]
    assert postas == [sj] and molas(g) == 1 and rp.pontas(r) == "1 emenda"
    assert not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []
    g.h.desfazer()
    assert molas(g) == 0 and linha(g).diverge


@pytest.mark.parametrize("vezes", [0.3, 1e-9])
@pytest.mark.parametrize("balanco", [False, True])
def test_rotulada_vai_como_mola_e_o_balanco_nao_cai(vezes, balanco):
    """Pilares em 0 e 6 m. No balanço, a viga vai a 9 m e a emenda fica em 7 m: L = 3 m, do pilar à ponta livre."""
    g, b, outra = emendada(x=7.0 if balanco else L / 2)
    if balanco:
        outra.fim = (9.0, 0.0, H)
    sj = com_emenda(g, vezes)
    assert linha(g).vao == pytest.approx(3.0 if balanco else L, abs=0.05) and linha(g).classe == rl.ROTULADA
    levar(g)
    m, = (m for q in g.e.barras_metalicas for m in q.semirrigidas.values())
    assert m["sj"] == pytest.approx(max(sj, 0.001 * EI / linha(g).vao)) and not linha(g).diverge
    assert portico_resolvido(g.projeto, g.e, "teste", extras=False)[1]


def test_o_vao_nao_para_na_viga_que_ela_recebe():
    g, b, outra = emendada()
    for k, x in enumerate((2.0, 4.0)):
        g.e.barras_metalicas.append(bm.BarraMetalica(f"S{k}", inicio=(x, 0.0, H), fim=(x, 3.0, H), perfil=W, funcao=b.funcao, sem_peso_proprio=True))
    com_emenda(g, 1.0)
    assert sum(lgp.VIGA == x.no or not x.no for x in leitura(g).lugares) >= 2 and linha(g).vao == pytest.approx(L, abs=0.05)


def test_o_vao_para_no_pilar_no_meio_da_peca():
    """Pilares em 0, 6 e 12 m, a peça A de 0 a 8 m e a B de 8 a 12 m."""
    g, b, outra = emendada(x=8.0)
    outra.fim = (12.0, 0.0, H)
    g.e.barras_metalicas.append(bm.BarraMetalica("P3", inicio=(12.0, 0.0, 0.0), fim=(12.0, 0.0, H), perfil=g.e.barras_metalicas[0].perfil, funcao=bm.PILAR,
                                                 sem_peso_proprio=True))
    com_emenda(g, 1.0)
    assert linha(g).vao == pytest.approx(6.0, abs=0.3)


@pytest.mark.parametrize("qual", [0, 1])
@pytest.mark.parametrize("vezes, diverge", [(8.0, True), (0.3, False)])
def test_ponta_articulada_de_qualquer_das_pecas_conta(qual, vezes, diverge):
    """Uma das pontas articulada já faz a rótula. A mola só entra quando a outra ponta é a engastada."""
    g, b, outra = emendada()
    com_emenda(g, vezes)
    com(g, (b, outra)[qual].id, **{("articulada_fim", "articulada_inicio")[qual]: True})
    c = linha(g)
    assert c.modelo.nome == rp.ROTULADA and c.diverge is diverge
    r = levar(g)
    dela = c.peca == (b, outra)[qual].id
    assert (r.diferenca is not None) == (diverge and dela)
    assert not diverge or dela or "engaste-a antes" in r.fora[0][1]


def test_mola_nas_duas_pontas_conta_em_serie():
    g, b, outra = emendada()
    com_emenda(g, 8.0)
    com(g, b.id, semirrigidas={"fim": {"sj": 6000.0}})
    com(g, outra.id, semirrigidas={"inicio": {"sj": 3000.0}})
    c = linha(g)
    assert c.modelo.k == pytest.approx(2000.0) and c.recusa


def test_emenda_das_vigas_do_pavimento():
    g = galpao()
    pecas = _com_emenda(g)
    sj = com_emenda(g, 8.0)
    levar(g)
    vigas = [v for v in g.e.pavimentos[1].vigas if v.articulacoes]
    assert len(vigas) == 1 and vigas[0].id in pecas and vigas[0].articulacoes[0]["sj"] == sj and molas(g) == 1
    assert not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []


@pytest.mark.parametrize("trocada", [False, True])
@pytest.mark.parametrize("vezes, classe", [(0.45, rl.ROTULADA), (0.6, rl.SEMIRRIGIDA), (24.0, rl.SEMIRRIGIDA), (25.5, rl.RIGIDA)])
def test_a_classe_nao_depende_da_ordem_nem_do_lugar_da_emenda(trocada, vezes, classe):
    """Perto do pilar, com L o vão inteiro de 6 m."""
    g, *_ = emendada(x=5.0, trocada=trocada)
    com_emenda(g, vezes)
    assert (linha(g).classe, linha(g).vao) == (classe, pytest.approx(L, abs=0.05))


def test_o_vao_passa_por_duas_emendas():
    g, b, outra = emendada(x=2.0)
    outra.fim = (4.5, 0.0, H)
    g.e.barras_metalicas.append(bm.BarraMetalica("B3", inicio=(4.5, 0.0, H), fim=(L, 0.0, H), perfil=W, funcao=b.funcao, sem_peso_proprio=True))
    lida = leitura(g)
    emendas = [x for x in lida.lugares if x.no == lgp.EMENDA]
    assert len(emendas) == 2 and all(lj.vao_da_ponta(lida, x, x.pontas[0]) == pytest.approx(L, abs=0.05) for x in emendas)


def test_mola_na_ponta_da_outra_peca_nao_avisa_que_sobrou():
    g, b, outra = emendada()
    sj = com_emenda(g, 8.0)
    dona = {linha(g).peca}
    com(g, *({b.id, outra.id} - dona), semirrigidas={"fim" if outra.id in dona else "inicio": {"sj": sj}})
    assert not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []


def test_emenda_no_pavimento_repetido():
    g = galpao()
    _com_emenda(g)
    com_piso_repetido(g)
    com_emenda(g, 8.0)
    levar(g)
    assert len([v for v in g.e.pavimentos[1].vigas if v.articulacoes]) == 1 and molas(g) == 2 and not linha(g).diverge


def test_a_repeticao_leva_a_emenda():
    g, *_ = emendada()
    sj = com_emenda(g, 8.0)
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(g.e.ligacoes_projeto[0].resultado))
    assert r.estavel and r.vezes == 2
    g.h.executar(r.diferenca)
    assert [m["sj"] for b in g.e.barras_metalicas for m in b.semirrigidas.values()] == [sj]


def test_contagem_por_tipo_de_no():
    assert rp.pontas(rp.Levadas(pontas=5, nos=["mesa", "viga", "base", "emenda", "emenda"])) == "2 pontas de viga, 1 base e 2 emendas"


def test_secante_abaixo_do_limite_de_rotulada_com_a_inicial_acima():
    """O cálculo diz semirrígida pela inicial (0,8·E·I/L); levada a secante (0,4·E·I/L), não diverge mais, e a repetição para."""
    g, *_ = emendada()
    sj = com_emenda(g, 0.4)
    x = g.e.ligacoes_projeto[0]
    x.resultado["rigidez"]["viga"]["sj_ini"] = 2 * sj
    assert linha(g).classe == rl.SEMIRRIGIDA and linha(g).diverge
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(x.resultado))
    assert r.estavel and r.vezes == 2
    levar(g)
    assert molas(g) == 1 and not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []
