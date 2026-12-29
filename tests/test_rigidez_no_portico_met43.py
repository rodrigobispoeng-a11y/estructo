"""MET.43: a rigidez calculada da ligação de aço contra a do modelo, e a mola que ela põe no pórtico (D-4490).

Oráculos à mão. Pórtico de um vão, simétrico, engastado na base, com carga uniforme w na viga e mola de giro K entre a viga e o pilar (Hibbeler,
*Structural Analysis*, 8.ª ed., cap. 11, equações de inclinação e deflexão, com o giro da mola somado ao do nó):
    pilar: M = 4·E·Ic/h·θ;  viga: M = w·L²/12 − 2·E·Ib/L·φ;  mola: φ = θ + M/K
    M = (w·L²/12) / (1 + 2·E·Ib/L·(h/(4·E·Ic) + 1/K))
Classes: NBR 8800:2024, 6.1.2: rotulada até 0,5·E·I/L e rígida a partir de 25·E·I/L.
"""
from __future__ import annotations

import math

import pytest
from test_ligacoes_do_projeto_met29 import (
    HP,
    W,
    dimensionada,
    do_projeto,
    entrada,
    galpao,
    na_mesa,
)

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import materiais as aco
from estructo.aco import rigidez_ligacao as rl
from estructo.aco.secoes import secao
from estructo.analitico import articulacao as art
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import validar
from estructo.modelo.articulacao_trecho import articulacao_na_ponta, articular_trecho

L, H = 6.0, 4.0
E_ACO, G_ACO = 1000 * aco.E, 1000 * aco.G                    # kN/m²
LIVRE = L - 0.246                                            # m, entre as faces dos pilares HP 250 × 62,0
EI = E_ACO * secao(W).ix                                    # kN·m², da viga


def com(g, ident: str, **campos) -> None:
    g.h.executar(cm.alterar(g.e, ident, **campos))


def portico_de_barras(**viga):
    """Dois pilares de 4 m e uma viga de 6 m, lançados como barras."""
    g = galpao()
    g.e.pilares, g.e.pavimentos[1].vigas, g.e.pavimentos[2].vigas = [], [], []
    g.e.barras_metalicas += [bm.BarraMetalica(f"P{k + 1}", inicio=(x, 0.0, 0.0), fim=(x, 0.0, H), perfil=HP, funcao=bm.PILAR, sem_peso_proprio=True)
                             for k, x in enumerate((0.0, L))]
    b = bm.BarraMetalica("B1", inicio=(0.0, 0.0, H), fim=(L, 0.0, H), perfil=W, funcao="Viga de cobertura", carga_permanente=10.0, sem_peso_proprio=True, **viga)
    g.e.barras_metalicas.append(b)
    return g, b


def no_eixo(g, peca, x: float, X: float) -> tuple[float, float]:
    """(|M|, |V|) da peça no eixo do pilar, na combinação de maior cortante."""
    e = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    _n, s, _r = e._na_ponta(lp._ponta(peca.id, (x, 0.0, H), (X, 0.0, 0.0), (0.0, 0.0, 1.0)))
    k = int(abs(s[:, 2]).argmax())
    return abs(s[k, 4]), abs(s[k, 2])


def ic(g, pilar) -> float:
    """m⁴, do pilar no plano do pórtico: o eixo forte quando a alma está nele."""
    alma = bm.eixos_locais(pilar.inicio, pilar.fim, pilar.angulo)[2]
    return secao(HP).ix if abs(alma[0]) > 0.99 else secao(HP).iy


# --- a mola no pórtico --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("k", [2000.0, 8000.0, 40000.0])
def test_viga_com_mola_nas_duas_pontas_e_a_do_portico_a_mao(k):
    g, b = portico_de_barras(semirrigidas={p: {"sj": k} for p in ("inicio", "fim")})
    esperado = 1 / (1 + 2 * EI / L * (H / (4 * E_ACO * ic(g, g.e.barras_metalicas[0])) + 1 / k))
    for x, X in ((0.0, 1.0), (L, -1.0)):
        m, v = no_eixo(g, b, x, X)
        assert m / (v * L / 6) == pytest.approx(esperado, rel=0.01)


def test_sem_mola_o_portico_e_o_mesmo():
    g, _b = portico_de_barras()
    antes = portico_resolvido(g.projeto, g.e, "teste", extras=False)[0]
    assert not any(b.articulacao_i or b.articulacao_j for b in antes.barras)
    from estructo.processamento import sem_desenho
    assert "semirrigidas" not in sem_desenho({"semirrigidas": {}}) and "semirrigidas" in sem_desenho({"semirrigidas": {"fim": {"sj": 1.0}}})


@pytest.mark.parametrize("livre", [True, False])
def test_a_rotula_lateral_da_ponta_continua(livre):
    g, _b = portico_de_barras(semirrigidas={"inicio": {"sj": 5000.0, "lateral_livre": livre}})
    b = next(b for b in portico_resolvido(g.projeto, g.e, "teste", extras=False)[0].barras if b.articulacao_i)
    libs, molas = art.molas_e_liberacoes(b.articulacao_i, False, E_ACO, G_ACO, secao(W).ix, secao(W).iy, secao(W).j)
    assert libs == ({5} if livre else set())
    assert len(molas) == 1 and molas[0][0] == 4 and molas[0][1] == pytest.approx(5000.0, rel=1e-6)


def test_a_mola_da_viga_do_pavimento_nao_muda_com_o_perfil():
    """A viga guarda Sj, e o fator sai dele com a seção e o vão de agora."""
    g = galpao()
    v = g.e.pavimentos[1].vigas[0]
    v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.123, "sj": 7000.0}]
    for perfil in (W, "W 410 × 60,0"):
        com(g, v.id, perfil=perfil)
        b = next(b for b in portico_resolvido(g.projeto, g.e, "teste", extras=False)[0].barras if b.articulacao_i)
        _libs, molas = art.molas_e_liberacoes(b.articulacao_i, False, E_ACO, G_ACO, secao(perfil).ix, secao(perfil).iy, secao(perfil).j)
        assert molas == [(4, pytest.approx(7000.0, rel=1e-6))]


# --- o que o cálculo guarda ---------------------------------------------------------------------------------------------
def com_rigidez(g, lugares, sj: float, sj_ini: float | None = None, ei: float = EI, tipo: str = lt.TOPO, medida: bool = True, ok: bool = True, **mudar):
    x = dimensionada(g, entrada(tipo, **mudar), lugares, ok)
    x.origem = lgp.DIGITADOS
    x.resultado["rigidez"] = {"viga": {"sj": sj, "sj_ini": sj_ini or sj, "ei": ei, "momento": 40.0, "caso": "ELU 1", "medida": medida}}
    return x


def test_resumo_guarda_a_menor_rigidez_dos_casos_no_eixo_forte():
    def r(sj, sj_ini, plano=rl.XZ, barra="Viga", medida=True):
        return rl.Rigidez(barra, plano, 5.0, 40.0, 0.01, sj, sj_ini, 25 * 1000.0, 0.5 * 1000.0, [], medida)        # E·I = 5000 kN·m²
    casos = {"ELU 1": [r(9000.0, 12000.0), r(10.0, 10.0, rl.XY)], "ELU 2": [r(7000.0, 13000.0), r(math.inf, math.inf, barra="Viga" + lt.OUTRO)], "ELU 3": []}
    d = lj.rigidezes(casos)
    assert d["viga"] == {"sj": 7000.0, "sj_ini": 12000.0, "ei": pytest.approx(5000.0), "momento": 40.0, "caso": "ELU 2", "medida": True}
    assert d["outra"]["sj"] == lj.SEM_GIRO                            # número que o arquivo guarda, e não infinito
    assert lj.rigidezes({"ELU 1": []}) == {}
    assert lj.rigidezes({"ELU 1": [r(9000.0, 9000.0, medida=False)]})["viga"]["medida"] is False
    assert lj.rigidezes({"ELU 1": [r(1.0, 1.0, medida=False)], "ELU 2": [r(9000.0, 9000.0)]})["viga"]["sj"] == 9000.0


def test_calcular_de_verdade_guarda_a_rigidez():
    p = entrada(lt.TOPO)
    r = lm.calcular(gd.montar(gd.guardar(p)))
    d = lj.resumo(gd.guardar(p), r)["rigidez"]["viga"]
    calculada = next(q for q in r.casos[0].rigidez if q.plano == rl.XZ)
    assert (d["sj"], d["caso"]) == (pytest.approx(calculada.sj, rel=1e-5), "ELU 1")
    assert d["ei"] == pytest.approx(EI, rel=0.03)                                 # as paredes, sem o raio da alma com a mesa


# --- a comparação -------------------------------------------------------------------------------------------------------
def na_viga(g, k: int = 0):
    """(viga, lugar no primeiro pilar dela)."""
    v = g.e.pavimentos[1].vigas[k]
    return v, next(q for q in na_mesa(g) if q[0] == v.id and q[1] == g.e.pilares[3 * k].id)


def linhas(g):
    return rp.comparar(lj.Leitura(g.projeto, g.e, lp.lugares(g.e)))


@pytest.mark.parametrize("vezes, classe, diverge", [(30.0, rl.RIGIDA, False), (25.1, rl.RIGIDA, False), (24.9, rl.SEMIRRIGIDA, True), (0.4, rl.ROTULADA, True)])
def test_classe_contra_a_viga_engastada(vezes, classe, diverge):
    g = galpao()
    v, lugar = na_viga(g)
    com_rigidez(g, [lugar], vezes * EI / LIVRE)
    c, = linhas(g)
    assert (c.classe, c.diverge, c.modelo.nome) == (classe, diverge, rp.ENGASTADA)
    assert c.vao == pytest.approx(LIVRE, abs=0.001) and c.peca == v.id


def test_viga_rotulada_no_modelo():
    g = galpao()
    v, lugar = na_viga(g)
    com(g, v.id, articulacoes=[{"s": 0.0, "lado": "inicio", "flexao": 0.0}])
    com_rigidez(g, [lugar], 0.3 * EI / L)
    assert not linhas(g)[0].diverge
    g.e.ligacoes_projeto[0].resultado["rigidez"]["viga"].update(sj=30 * EI / L, sj_ini=30 * EI / L)
    assert linhas(g)[0].diverge and linhas(g)[0].modelo.nome == rp.ROTULADA


def test_sem_momento_ou_sem_medida_nao_e_divergencia():
    g = galpao()
    _v, lugar = na_viga(g)
    x = com_rigidez(g, [lugar], 10.0)
    x.resultado["rigidez"] = {}
    c, = linhas(g)
    assert not c.diverge and "sem momento" in c.motivo and not c.classe
    del x.resultado["rigidez"]
    assert "calcule de novo" in linhas(g)[0].motivo
    x.resultado["rigidez"] = {"viga": {"sj": 9.0, "sj_ini": 9.0, "ei": EI, "momento": 1.0, "caso": "a", "medida": False}}
    assert not linhas(g)[0].diverge and linhas(g)[0].motivo


def test_so_compara_o_calculo_em_dia_que_atende():
    g = galpao()
    _v, lugar = na_viga(g)
    x = com_rigidez(g, [lugar], 10.0)
    x.origem = lgp.DE_EXEMPLO
    assert not linhas(g)[0].diverge and linhas(g)[0].motivo
    x.origem = lgp.DIGITADOS
    x.resultado["ok"] = False
    assert not linhas(g)[0].diverge and linhas(g)[0].motivo
    x.resultado["ok"] = True
    assert linhas(g)[0].diverge
    x.entrada["parafuso"] = "outro"
    assert not linhas(g)[0].diverge and linhas(g)[0].motivo


def test_viga_que_passa_pelo_pilar_tem_as_duas_pontas():
    g = galpao()
    v, _l = na_viga(g)
    meio = next(q for q in na_mesa(g) if q == (v.id, g.e.pilares[1].id))
    com_rigidez(g, [meio], 10 * EI / L)
    assert sorted((c.lado, round(c.s, 3)) for c in linhas(g)) == [("fim", 6.0), ("inicio", 6.0)]


# --- levar ao pórtico ---------------------------------------------------------------------------------------------------
def levar(g, ids=None):
    r = rp.levar(lj.Leitura(g.projeto, g.e, lp.lugares(g.e)), ids)
    if r.diferenca is not None:
        g.h.executar(r.diferenca)
    return r


def test_levar_poe_a_mola_na_viga_e_um_desfazer_tira():
    g = galpao()
    v, lugar = na_viga(g)
    com_rigidez(g, [lugar], 7000.0)
    r = levar(g)
    v = g.e.pavimentos[1].vigas[0]
    a = articulacao_na_ponta(v, 0.0, "inicio")
    assert a["sj"] == 7000.0 and a["flexao"] == pytest.approx(7000 / (7000 + 3 * EI / L), abs=0.02) and r.pontas == 1
    assert not linhas(g)[0].diverge and linhas(g)[0].modelo.nome == rp.SEMIRRIGIDA
    b = next(b for b in portico_resolvido(g.projeto, g.e, "teste", extras=False)[0].barras if b.articulacao_i)
    assert art.molas_e_liberacoes(b.articulacao_i, False, E_ACO, G_ACO, secao(W).ix, secao(W).iy, secao(W).j)[1] == [(4, pytest.approx(7000.0, rel=1e-6))]
    assert levar(g).diferenca is None                                  # já está
    g.h.desfazer()
    assert not g.e.pavimentos[1].vigas[0].articulacoes
    assert linhas(g)[0].diverge


def test_levar_guarda_as_outras_restricoes_e_troca_o_engaste_parcial():
    g = galpao()
    v, lugar = na_viga(g)
    com(g, v.id, articulacoes=[{"s": 0.0, "lado": "inicio", "flexao": 0.0, "torcao": 0.5}, {"s": 12.0, "lado": "fim", "flexao": 0.3}], fixidez_inicio=0.4)
    com_rigidez(g, [lugar], 7000.0)
    levar(g)
    v = g.e.pavimentos[1].vigas[0]
    assert v.fixidez_inicio == 0.0 and articulacao_na_ponta(v, 0.0, "inicio")["torcao"] == 0.5
    assert articulacao_na_ponta(v, 12.0, "fim") == {"s": 12.0, "lado": "fim", "flexao": 0.3}


def test_levar_a_rigida_engasta_e_a_rotulada_solta():
    g = galpao()
    _v, lugar = na_viga(g)
    x = com_rigidez(g, [lugar], 0.2 * EI / L)
    levar(g)
    assert articulacao_na_ponta(g.e.pavimentos[1].vigas[0], 0.0, "inicio")["flexao"] == 0.0
    do_projeto(g, x.id).resultado["rigidez"]["viga"].update(sj=40 * EI / L, sj_ini=40 * EI / L)
    levar(g)
    assert not g.e.pavimentos[1].vigas[0].articulacoes and not linhas(g)[0].diverge


def test_o_fator_dado_a_mao_apaga_a_mola():
    g = galpao()
    v, lugar = na_viga(g)
    com_rigidez(g, [lugar], 7000.0)
    levar(g)
    g.h.executar(articular_trecho(g.e, v.id, 0.0, "inicio", flexao=0.5))
    assert "sj" not in articulacao_na_ponta(g.e.pavimentos[1].vigas[0], 0.0, "inicio")


def galpao_com_barra(**campos):
    g = galpao()
    g.e.pavimentos[1].vigas = []
    b = bm.BarraMetalica("B1", inicio=(0.0, 0.0, 3.5), fim=(6.0, 0.0, 3.5), perfil=W, funcao="Viga de cobertura", carga_permanente=10.0, **campos)
    g.e.barras_metalicas.append(b)
    return g, b.id


def barra(g):
    return g.e.barras_metalicas[0]


@pytest.mark.parametrize("vezes, molas, articulada", [(40.0, set(), False), (8.0, {"fim"}, False), (0.3, set(), True)])
def test_levar_na_barra_metalica(vezes, molas, articulada):
    g, i = galpao_com_barra(articulada_fim=vezes > 1)
    com_rigidez(g, [(i, g.e.pilares[1].id)], vezes * EI / L)
    levar(g)
    assert set(barra(g).semirrigidas) == molas and barra(g).articulada_fim is articulada
    assert not linhas(g)[0].diverge and not barra(g).articulada_inicio
    if molas:                                                           # a rótula tinha as mesas livres, e a mola é só da alma
        assert barra(g).semirrigidas["fim"] == {"sj": pytest.approx(8 * EI / L), "lateral_livre": True}


def test_no_grupo_so_leva_o_que_nao_muda_as_outras():
    g, i = galpao_com_barra(articulada_fim=True)
    com(g, i, grupo_perfil="G1")
    com_rigidez(g, [(i, g.e.pilares[1].id)], 8 * EI / L)
    r = levar(g)
    assert r.diferenca is None and "G1" in r.fora[0][1]


def test_vigas_opostas_com_um_detalhe_levam_a_menor_rigidez():
    g = galpao()
    v, _l = na_viga(g)
    meio = (v.id, g.e.pilares[1].id)
    x = com_rigidez(g, [meio], 9000.0)
    x.resultado["rigidez"]["outra"] = {**x.resultado["rigidez"]["viga"], "sj": 6000.0}
    levar(g)
    assert {a["sj"] for a in g.e.pavimentos[1].vigas[0].articulacoes} == {6000.0}


# --- viga apoiada em viga -----------------------------------------------------------------------------------------------
def com_secundaria():
    g = galpao()
    s = el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil="W 200 × 15,0")
    g.e.pavimentos[1].vigas.append(s)
    x = next(x for x in lp.lugares(g.e) if x.pecas == (s.id, g.e.pavimentos[1].vigas[0].id))
    assert x.no == lgp.VIGA, x.motivo
    p = lt.sugerir(lt.CHAPA_SIMPLES, x.barra(0, "ASTM A572 Gr. 50"), x.barra(1, "ASTM A572 Gr. 50"), apoio=lt.VIGA, desnivel=x.desnivel)
    y = dimensionada(g, p, [x.pecas])
    y.no = lgp.VIGA
    return g, s, y


def test_viga_em_viga_com_rotula_no_criterio_engasta_para_ter_a_mola():
    g, s, y = com_secundaria()
    next(c for c in g.projeto.criterios if c.chave == "portico_viga_apoiada_continua").valor = 0.0
    ei = E_ACO * secao("W 200 × 15,0").ix
    y.resultado["rigidez"] = {"viga": {"sj": 6 * ei / 5, "sj_ini": 6 * ei / 5, "ei": ei, "momento": 4.0, "caso": "ELU 1", "medida": True}}
    c, = linhas(g)
    assert c.modelo.nome == rp.ROTULADA and c.diverge
    levar(g)
    v = g.e.pavimentos[1].vigas[-1]
    assert v.engaste_inicio and not v.engaste_fim and not linhas(g)[0].diverge
    b = [b for b in portico_resolvido(g.projeto, g.e, "teste", extras=False)[0].barras if b.origem[0].elemento_id == s.id and b.articulacao_i]
    assert len(b) == 1 and not any(b[0].liberacoes_i)
    y = do_projeto(g, y.id)
    y.resultado["rigidez"]["viga"].update(sj=1.0, sj_ini=1.0)
    levar(g)
    v = g.e.pavimentos[1].vigas[-1]
    assert not v.engaste_inicio and not v.articulacoes and not linhas(g)[0].diverge


def test_viga_em_viga_continua_no_criterio_recebe_a_rotula():
    g, _s, y = com_secundaria()
    y.resultado["rigidez"] = {"viga": {"sj": 1.0, "sj_ini": 1.0, "ei": 1000.0, "momento": 4.0, "caso": "ELU 1", "medida": True}}
    assert linhas(g)[0].modelo.nome == rp.ENGASTADA and linhas(g)[0].diverge            # o padrão do programa é a ponta contínua
    levar(g)
    assert articulacao_na_ponta(g.e.pavimentos[1].vigas[-1], 0.0, "inicio")["flexao"] == 0.0 and not linhas(g)[0].diverge


# --- a mola nos outros comandos -----------------------------------------------------------------------------------------
MOLA = {"sj": 5000.0, "lateral_livre": False}


def com_mola(**k):
    g, i = galpao_com_barra(semirrigidas={"inicio": dict(MOLA)}, **k)
    return g, i


def test_articular_a_ponta_apaga_a_mola():
    g, i = com_mola()
    com(g, i, articulada_fim=True)
    assert barra(g).semirrigidas == {"inicio": MOLA}
    com(g, i, articulada_inicio=True)
    assert barra(g).semirrigidas == {}


def test_a_mola_segue_a_ponta():
    b = bm.BarraMetalica(fim=(6.0, 0.0, 0.0), perfil=W, semirrigidas={"inicio": dict(MOLA)})
    assert bm.da_outra_ponta(b).semirrigidas == {"fim": MOLA}
    bm.inverter(b)
    assert b.semirrigidas == {"fim": MOLA}


def test_refazer_a_macro_mantem_a_mola_na_ponta_dela():
    velha = bm.BarraMetalica(fim=(6.0, 0.0, 0.0), perfil=W, semirrigidas={"inicio": dict(MOLA)})
    igual, virada = (bm.BarraMetalica(inicio=a, fim=b, perfil=W, articulada_inicio=True, articulada_fim=True) for a, b in (((0.1, 0, 0), (6.0, 0, 0)), ((6.0, 0, 0), (0.1, 0, 0))))
    for b in (igual, virada):
        bm.herdar_as_molas(b, velha)
    assert igual.semirrigidas == {"inicio": MOLA} and not igual.articulada_inicio and igual.articulada_fim
    assert virada.semirrigidas == {"fim": MOLA} and not virada.articulada_fim and virada.articulada_inicio


def test_dividir_e_unir_levam_a_mola():
    g, i = com_mola()
    g.h.executar(ee.dividir(g.e, [i], partes=2))
    a, b = g.e.barras_metalicas
    assert a.semirrigidas == {"inicio": MOLA} and b.semirrigidas == {}
    g.h.executar(ee.unir(g.e, [a.id, b.id]))
    assert barra(g).semirrigidas == {"inicio": MOLA}


@pytest.mark.parametrize("ruim", [{"meio": MOLA}, {"inicio": {"sj": -1.0}}, {"inicio": {"sj": math.nan}}, {"inicio": 3.0}, {"fim": {}}])
def test_mola_invalida_no_arquivo(ruim):
    g, _i = galpao_com_barra()
    barra(g).semirrigidas = ruim
    assert any(".semirrigidas" in p.caminho for p in validar(g.projeto))


def test_copiar_propriedades_nao_leva_a_mola():
    assert "semirrigidas" not in cm.campos_copiaveis("BarraMetalica", bm.BarraMetalica())


# --- a Central ----------------------------------------------------------------------------------------------------------
def test_central_avisa_a_divergencia_e_a_mola_sem_calculo():
    g = galpao()
    _v, lugar = na_viga(g)
    assert rp.avisos_da_central(g.projeto, g.e) == []
    x = com_rigidez(g, [lugar], 7000.0)
    a, = rp.avisos_da_central(g.projeto, g.e)
    assert "V1 com P1" in a.mensagem and "semirrígida" in a.mensagem and "engastada" in a.mensagem
    levar(g)
    assert rp.avisos_da_central(g.projeto, g.e) == []
    g.h.executar(lgp.guardar(g.e, [], apagar=[x.id]))
    a, = rp.avisos_da_central(g.projeto, g.e)
    assert "V1" in a.mensagem and "sem ligação" in a.mensagem


def test_as_diferencas_iguais_saem_uma_vez():
    from estructo.aco import rigidez_ligacao as rl

    def c(onde, modelo=rp.ENGASTADA, classe=rl.SEMIRRIGIDA):
        return rp.Comparada("i", "LG1", onde, "v", "inicio", 0.0, 6.0, rp.NoModelo(modelo, 5.0), classe, 5.0, 1.0)
    # os dois lados do mesmo apoio são um nó só
    assert rp.agrupadas([c("V1 com P1"), c("V1 com P2"), c("V1 com P2")]) == "semirrígida no cálculo, engastada no modelo (V1 com P1; V1 com P2)"
    assert rp.agrupadas([c("V1 com P1"), c("V1 com P2", rp.SEMIRRIGIDA)], nos=False) == \
        "semirrígida no cálculo, engastada no modelo, em 1 nó; semirrígida no cálculo, com outra mola no modelo, em 1 nó"


@pytest.mark.parametrize("funcao, leva", [("Viga de cobertura", True), ("Terça", False)])
def test_a_terca_fica_de_fora_sem_aviso(funcao, leva):
    g, _i = galpao_com_barra()
    barra(g).funcao = funcao
    x = next(x for x in lp.lugares(g.e) if x.pecas[0] == barra(g).id)
    com_rigidez(g, [x.pecas], 7000.0)
    assert [c.diverge for c in linhas(g)] == [leva]
    r = levar(g, [g.e.ligacoes_projeto[0].id])
    assert bool(barra(g).semirrigidas) == leva and [m for _n, m in r.fora] == ([] if leva else ["a função Terça não leva momento à ponta"])
