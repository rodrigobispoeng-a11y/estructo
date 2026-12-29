"""MET.43c: a rigidez calculada da placa de base contra a do modelo, e a mola que ela põe no pé do pilar (D-4492).

Oráculos à mão. Pórtico de um vão, simétrico, com carga uniforme w na viga e mola de giro K no pé dos pilares (Hibbeler, *Structural Analysis*, 8.ª ed., cap. 11,
equações de inclinação e deflexão). Com c = E·Ic/h, θ o giro do nó de cima e θb o do pé:
    pé: 2c·(θ + 2·θb) = −K·θb  →  θb = −2c·θ/(K + 4c)
    topo do pilar: M = 2c·(2θ + θb) = 4c·θ·(K + 3c)/(K + 4c)
    viga: M = w·L²/12 − 2·E·Ib/L·θ
    M = (w·L²/12) / (1 + (2·E·Ib/L)·(K + 4c)/(4c·(K + 3c)));  no pé, K·|θb| = M·K/(2·(K + 3c))
O poste em balanço com força H no topo: δ = H·h³/(3·E·I) + H·h²/K, no plano da alma; de lado, sem a mola.
Classes: rotulada até 0,5·E·I/L (NBR 8800:2024, 6.1.2) e rígida a partir de 30·E·I/L (EN 1993-1-8, 5.2.2.5).
"""
from __future__ import annotations

import copy
import math

import pytest
from test_ligacoes_do_projeto_met29 import HP, W, galpao
from test_rigidez_no_portico_met43 import E_ACO, EI, H, L, com, ic, no_eixo, portico_de_barras

from estructo.aco import rigidez_ligacao as rl
from estructo.aco.secoes import secao
from estructo.analitico import articulacao as art
from estructo.analitico import portico
from estructo.analitico.molas_blocos import base_informada
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import rigidez_ate_estabilizar as rep
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.execucao_global import chave_do_portico
from estructo.modelo import Pavimento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import nos_metalicos as nm
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo import validar

FORTE = E_ACO * secao(HP).ix                                 # kN·m², do pilar


def resolvido(g):
    return portico_resolvido(g.projeto, g.e, "teste", extras=False)


# --- a mola no pórtico --------------------------------------------------------------------------------------------------
def no_pe(g, peca: str) -> float:
    e = lp.Esforcos(g.projeto, g.e, resolvido(g))
    _n, s, _r = e._na_ponta(lp._ponta(peca, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)))
    return float(abs(s[:, 4]).max())


@pytest.mark.parametrize("k", [500.0, 5000.0, 50000.0])
@pytest.mark.parametrize("virado", [False, True])
def test_portico_com_mola_no_pe_das_barras_a_mao(k, virado):
    g, b = portico_de_barras()
    for q in g.e.barras_metalicas[:2]:
        q.angulo = 0.0 if abs(bm.eixos_locais(q.inicio, q.fim, 0.0)[2][0]) > 0.99 else math.pi / 2          # a alma no plano do pórtico
        if virado:
            q.inicio, q.fim = q.fim, q.inicio
        q.semirrigidas = {"fim" if virado else "inicio": {"sj": k}}
    c = E_ACO * ic(g, g.e.barras_metalicas[0]) / H
    assert c == pytest.approx(FORTE / H)
    m, v = no_eixo(g, b, 0.0, 1.0)
    assert m / (v * L / 6) == pytest.approx(1 / (1 + 2 * EI / L * (k + 4 * c) / (4 * c * (k + 3 * c))), rel=0.01)
    assert no_pe(g, g.e.barras_metalicas[0].id) / m == pytest.approx(k / (2 * (k + 3 * c)), rel=0.01)


def poste(**campos):
    """Um pilar do pavimento, em balanço, de 7 m em dois lances, com 10 kN no topo."""
    g = galpao(girado=False)
    p = g.e.pilares[0]
    g.e.pilares, g.e.pavimentos[1].vigas, g.e.pavimentos[2].vigas = [p], [], []
    for c, v in campos.items():
        setattr(p, c, v)
    return g, p


def desloca(g, direcao: str) -> float:
    g.e.nos_metalicos = [nm.NoMetalico(ponto=(0.0, 0.0, 7.0), cargas=[nm.CargaNoNo(**{direcao: 10.0})])]
    snap, res = resolvido(g)[:2]
    topo = next(n for n in snap.nos if abs(n.z - 7.0) < 1e-6)
    caso = next(q.caso for q in snap.cargas_nodais)
    return abs(res[caso].deslocamentos[topo.id][{"fx": 0, "fy": 1}[direcao]])


@pytest.mark.parametrize("livre", [False, True])
def test_poste_do_pavimento_a_mao(livre):
    """A mola só no plano da alma: de lado, engaste ou, com o giro livre, mecanismo."""
    k = 5000.0
    g, p = poste()
    na_alma, de_lado = ("fy", "fx") if desloca(g, "fy") < desloca(g, "fx") else ("fx", "fy")
    antes = desloca(g, na_alma), desloca(g, de_lado)
    p.semirrigidas = {"base": {"sj": k, "lateral_livre": False}}
    assert desloca(g, na_alma) - antes[0] == pytest.approx(10.0 * 7.0**2 / k, rel=1e-4)
    assert desloca(g, de_lado) == pytest.approx(antes[1], rel=1e-9)
    assert antes[0] == pytest.approx(10.0 * 7.0**3 / (3 * FORTE), rel=0.02)              # e o cortante
    p.semirrigidas["base"]["lateral_livre"] = livre
    snap = portico.gerar(g.projeto, g.e)                                                 # com o giro livre dos dois lados o poste sozinho é um mecanismo
    b, = (b for b in snap.barras if b.articulacao_i or b.articulacao_j)
    assert not b.articulacao_j                                                           # só no pé do primeiro lance
    libs, molas = art.molas_e_liberacoes(b.articulacao_i, False, E_ACO, 1.0, secao(HP).ix, secao(HP).iy, secao(HP).j)
    assert libs == ({5} if livre else set()) and molas == [(4, pytest.approx(k, rel=1e-4))]


def test_em_serie_com_a_mola_da_fundacao():
    """δ = H·h²·(1/K + 1/Kf): a da placa na barra e a do solo no apoio."""
    g, p = poste(mola_base_rotacao=8000.0)
    na_alma = "fy" if desloca(g, "fy") < desloca(g, "fx") else "fx"
    antes = desloca(g, na_alma)
    p.semirrigidas = {"base": {"sj": 5000.0}}
    assert desloca(g, na_alma) - antes == pytest.approx(10.0 * 49.0 / 5000.0, rel=1e-4)


def test_pilar_de_concreto_ou_sem_mola_fica_igual():
    g, p = poste()
    assert not any(b.articulacao_i for b in resolvido(g)[0].barras)
    p.semirrigidas = {"base": {"sj": 5000.0}}
    for lance in p.lances:
        lance.perfil, lance.b, lance.h = "", 0.3, 0.3
    assert not any(b.articulacao_i for b in resolvido(g)[0].barras)
    from estructo.processamento import sem_desenho
    assert "semirrigidas" not in sem_desenho({"semirrigidas": {}})


# --- a comparação e a ida ao pórtico ------------------------------------------------------------------------------------
def leitura(g, com_esforcos=False):
    lugares = lp.lugares(g.e)
    if not com_esforcos:
        return lj.Leitura(g.projeto, g.e, lugares)
    return lj.Leitura(g.projeto, g.e, lugares, rep.esforcos_do_portico(g.projeto, g.e), chave_do_portico(g.projeto, g.e))


def com_base(g, vezes: float, ei: float = FORTE):
    """A ligação da base da primeira peça, com a rigidez de `vezes`·E·I/L."""
    lida = leitura(g)
    lugar = next(x for x in lida.lugares if x.no == lgp.BASE)
    vao = lj.vao_da_ponta(lida, lugar, lugar.pontas[0])
    x = lj.nova(lida, [lugar])
    assert x.no == lgp.BASE
    x.origem, x.entrada["vao"] = lgp.DIGITADOS, vao or x.entrada["vao"]
    sj = float(f"{vezes * ei / x.entrada['vao']:.6g}")
    x.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(x.entrada),
                   "rigidez": {"viga": {"sj": sj, "sj_ini": sj, "ei": ei, "momento": 40.0, "caso": "ELU 1", "medida": True}}}
    g.h.executar(lgp.guardar(g.e, x))
    return sj


def linha(g):
    c, = rp.comparar(leitura(g))
    return c


def levar(g):
    r = rp.levar(leitura(g))
    if r.diferenca is not None:
        g.h.executar(r.diferenca)
    return r


@pytest.mark.parametrize("vezes, classe, diverge", [(30.1, rl.RIGIDA, False), (26.0, rl.SEMIRRIGIDA, True), (0.51, rl.SEMIRRIGIDA, True), (0.49, rl.ROTULADA, True)])
def test_a_base_usa_o_limite_do_eurocodigo(vezes, classe, diverge):
    """Entre 25 e 30·E·I/L a viga seria rígida e a base não é."""
    g = galpao()
    com_base(g, vezes)
    c = linha(g)
    assert (c.classe, c.diverge, c.modelo.nome, c.peca, c.lado) == (classe, diverge, rp.ENGASTADA, g.e.pilares[0].id, "base")


def pilar(g):
    return g.e.pilares[0]


def test_levar_ao_pilar_do_pavimento_e_desfazer():
    g = galpao()
    sj = com_base(g, 8.0)
    r = levar(g)
    assert pilar(g).semirrigidas == {"base": {"sj": sj, "lateral_livre": False}} and rp.pontas(r) == "1 base"
    assert not linha(g).diverge and linha(g).modelo.nome == rp.SEMIRRIGIDA and levar(g).diferenca is None
    assert rp.avisos_da_central(g.projeto, g.e) == []
    g.h.desfazer()
    assert pilar(g).semirrigidas == {} and linha(g).diverge
    aviso, = rp.avisos_da_central(g.projeto, g.e)
    assert aviso.codigo == "ACO-08"


@pytest.mark.parametrize("vezes, articulada, mola", [(0.3, True, False), (40.0, False, True), (8.0, False, True)])
def test_base_articulada_no_modelo(vezes, articulada, mola):
    """A mola é do plano da alma: de lado, o giro que era livre continua livre, também na rígida."""
    g = galpao()
    com(g, pilar(g).id, base_articulada_portico=True)
    com_base(g, vezes)
    assert linha(g).modelo.nome == rp.ROTULADA and linha(g).diverge == mola
    levar(g)
    p = pilar(g)
    assert p.base_articulada_portico is articulada and bool(p.semirrigidas) is mola
    assert not mola or p.semirrigidas["base"]["lateral_livre"] is True
    assert not linha(g).diverge


@pytest.mark.parametrize("vezes", [0.3, 1e-9])
def test_rotulada_vai_como_mola_e_nao_tira_as_da_sondagem(vezes):
    """«Articular a base» contaria como base informada, e o pilar perderia as molas da sondagem, até a vertical."""
    g = galpao()
    sj = com_base(g, vezes)
    levar(g)
    p = pilar(g)
    assert not p.base_articulada_portico and not base_informada(p) and not linha(g).diverge
    vao = g.e.ligacoes_projeto[0].entrada["vao"]
    assert p.semirrigidas == {"base": {"sj": pytest.approx(max(sj, 0.001 * FORTE / vao)), "lateral_livre": False}}
    assert resolvido(g)[1]


def sobre_um_de_concreto(g) -> None:
    """O primeiro pilar metálico passa a nascer no topo de um pedestal de concreto."""
    e, p = g.e, pilar(g)
    e.pavimentos.insert(0, Pavimento("Subsolo", -3.0, 1.0, "Fundação"))
    e.pilares.append(el.Pilar(nome="P9", x=p.x, y=p.y, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=p.nasce_pavimento_id,
                              lances=[el.LancePilar(p.nasce_pavimento_id, b=0.5, h=0.5)]))
    p.nasce_em = el.APOIOS_PILAR[3]


def test_sobre_outro_pilar_a_mola_fica_depois_de_outra_edicao():
    """Ali «Articular a base» não vale no pórtico. Marcada, ela apagaria a mola na edição seguinte."""
    g = galpao()
    sobre_um_de_concreto(g)
    com(g, pilar(g).id, base_articulada_portico=True)
    assert not any(o.elemento_id == pilar(g).id for v in resolvido(g)[0].vinculos for o in v.origem)
    com_base(g, 8.0)
    assert linha(g).modelo.nome == rp.ENGASTADA
    levar(g)
    com(g, pilar(g).id, nome="P20")
    assert pilar(g).semirrigidas["base"]["lateral_livre"] is False and not pilar(g).base_articulada_portico and not linha(g).diverge


def com_piso_repetido(g):
    """O primeiro piso, em que chega o lance do pé, passa a valer duas vezes."""
    g.e.pavimentos[1].repeticoes = 2
    g.e.pavimentos[2].cota += g.e.pavimentos[1].pe_direito
    return pt.chave(g.e.pavimentos[1].id, 1), pt.chave(g.e.pavimentos[1].id, 2)


@pytest.mark.parametrize("no_pe", [True, False])
def test_base_articulada_so_numa_ocorrencia(no_pe):
    """Vale a exceção da ocorrência em que está o pé; a mola, com o giro de lado livre, não se soma ao apoio solto."""
    g = galpao()
    chaves = com_piso_repetido(g)
    p = pilar(g)
    p.excecoes = {chaves[0 if no_pe else 1]: {"base_articulada_portico": True}}
    com_base(g, 8.0)
    c = linha(g)
    assert c.modelo.nome == (rp.ROTULADA if no_pe else rp.ENGASTADA) and c.diverge and bool(c.recusa) is no_pe
    assert (levar(g).diferenca is None) is no_pe
    pilar(g).semirrigidas = {"base": {"sj": 5000.0, "lateral_livre": True}}
    barras_com_mola = [b for b in resolvido(g)[0].barras if b.articulacao_i]
    assert len(barras_com_mola) == (0 if no_pe else 1)


def test_a_mola_da_placa_nao_varia_por_ocorrencia():
    g = galpao()
    com_piso_repetido(g)
    with pytest.raises(cm.ComandoRecusado):
        pt.definir_na_ocorrencia(g.e, pilar(g).id, g.e.pavimentos[1].id, 1, semirrigidas={"base": {"sj": 1.0}})


def test_tirante_nao_leva_momento_ao_pe():
    g = galpao()
    com_base(g, 8.0)
    com(g, pilar(g).id, trabalho=el.TRABALHO_PILAR[3])
    c = linha(g)
    assert not c.classe and "tirante" in c.motivo and rp.levar(leitura(g)).diferenca is None


@pytest.mark.parametrize("vezes, diverge", [(40.0, False), (8.0, True)])
def test_mola_digitada_com_placa_rigida_nao_avisa(vezes, diverge):
    """A digitada pode ser a do solo: a placa rígida não a muda."""
    g = galpao()
    com_base(g, vezes)
    com(g, pilar(g).id, mola_base_rotacao=1000.0)
    assert linha(g).diverge is diverge


def test_mola_do_solo_digitada_depois_da_placa():
    """As duas em série no pórtico (`test_em_serie_com_a_mola_da_fundacao`): a placa se compara só com a dela, sem aviso, e seguir o conselho chega aqui."""
    g = galpao()
    com(g, pilar(g).id, mola_base_rotacao=20000.0)
    sj = com_base(g, 8.0)
    assert "digite-a de novo" in levar(g).fora[0][1]
    com(g, pilar(g).id, mola_base_rotacao=None)
    levar(g)
    com(g, pilar(g).id, mola_base_rotacao=20000.0)
    assert linha(g).modelo.k == sj and not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []


def placa_fixa(resultado):
    def calcular(y, avanco=None):
        y = copy.deepcopy(y)
        y.resultado = {**copy.deepcopy(resultado), "assinatura": lgp.assinatura(y.entrada)}
        return y
    return calcular


def test_excecao_igual_ao_tipo_continua_valendo():
    """Mudar o tipo não tira a exceção da ocorrência do pé: nem o botão nem a repetição dizem que resolveram."""
    g = galpao()
    chaves = com_piso_repetido(g)
    com(g, pilar(g).id, base_articulada_portico=True, excecoes={chaves[0]: {"base_articulada_portico": True}})
    com_base(g, 8.0)
    r = levar(g)
    assert r.diferenca is None and "exceção" in r.fora[0][1]
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(g.e.ligacoes_projeto[0].resultado))
    assert not r.estavel and "exceção" in r.fora[0][1]


def test_ponta_recusada_no_meio_da_repeticao_nao_estabiliza(monkeypatch):
    g = galpao()
    com_base(g, 8.0)
    original = rp._NoPeDoPilar.__init__

    def init(self, leitura, p):
        original(self, leitura, p)
        if p.semirrigidas:                                    # a mola foi posta e o pé continua solto
            self.recusa, self.articulada = "não pode mais", True
    monkeypatch.setattr(rp._NoPeDoPilar, "__init__", init)
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(g.e.ligacoes_projeto[0].resultado))
    assert not r.estavel and any("não pode mais" in t for t in r.abertas)


def test_pe_que_passa_a_nascer_em_viga_perde_a_mola():
    g = galpao()
    com(g, pilar(g).id, semirrigidas={"base": {"sj": 5000.0, "lateral_livre": False}})
    com(g, pilar(g).id, nasce_em=el.APOIOS_PILAR[3])
    assert pilar(g).semirrigidas
    com(g, pilar(g).id, nasce_em="Viga")
    assert pilar(g).semirrigidas == {}


@pytest.mark.parametrize("campos, texto", [({"mola_base_rotacao": 9000.0}, "digitada"), ({"grupo_perfil": "G1", "base_articulada_portico": True}, "G1")])
def test_o_que_fica_fora(campos, texto):
    g = galpao()
    com_base(g, 8.0)
    com(g, pilar(g).id, **campos)
    r = levar(g)
    assert r.diferenca is None and texto in r.fora[0][1]


def test_secante_abaixo_do_limite_de_rotulada_com_a_inicial_acima():
    """O cálculo diz semirrígida pela rigidez inicial (0,8·E·I/L), e a mola que vai é a secante (0,4·E·I/L): levada, não diverge, e a repetição para."""
    g = galpao()
    sj = com_base(g, 0.4)
    x = g.e.ligacoes_projeto[0]
    x.resultado["rigidez"]["viga"]["sj_ini"] = 2 * sj
    assert linha(g).classe == rl.SEMIRRIGIDA and linha(g).diverge
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(x.resultado))
    assert r.estavel and r.vezes == 2
    levar(g)
    assert pilar(g).semirrigidas["base"]["sj"] == sj and not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []


def test_o_pe_que_deixou_de_ser_base_nao_entra():
    g = galpao()
    com_base(g, 8.0)
    com(g, pilar(g).id, nasce_em="Viga")
    assert rp.comparar(leitura(g)) == [] and levar(g).diferenca is None


def barras(**campos):
    g, _b = portico_de_barras()
    for c, v in campos.items():
        setattr(g.e.barras_metalicas[0], c, v)
    return g


@pytest.mark.parametrize("vezes, articulada, mola", [(8.0, False, True), (40.0, False, False), (0.3, True, False)])
@pytest.mark.parametrize("virada", [False, True])
def test_levar_ao_pe_da_barra(vezes, articulada, mola, virada):
    g = barras()
    b = g.e.barras_metalicas[0]
    if virada:
        b.inicio, b.fim = b.fim, b.inicio
    pe, topo = ("fim", "inicio") if virada else ("inicio", "fim")
    sj = com_base(g, vezes)
    levar(g)
    b = g.e.barras_metalicas[0]
    assert getattr(b, f"articulada_{pe}") is articulada and not getattr(b, f"articulada_{topo}")
    assert b.semirrigidas == ({pe: {"sj": sj, "lateral_livre": False}} if mola else {}) and not linha(g).diverge


def test_barra_articulada_no_pe_com_base_rigida_continua_livre_de_lado():
    g = barras(articulada_inicio=True)
    sj = com_base(g, 40.0)
    levar(g)
    assert g.e.barras_metalicas[0].semirrigidas == {"inicio": {"sj": sj, "lateral_livre": True}} and not linha(g).diverge


def test_o_vinculo_do_no_manda_no_pe():
    g = barras()
    g.e.nos_metalicos = [nm.NoMetalico(ponto=(0.0, 0.0, 0.0), vinculo=nm.ARTICULADO)]
    com_base(g, 8.0)
    c = linha(g)
    assert c.modelo.nome == rp.ROTULADA and c.diverge and "N1" in levar(g).fora[0][1]
    g.e.nos_metalicos[0].vinculo = nm.ENGASTADO
    assert linha(g).modelo.nome == rp.ENGASTADA and levar(g).diferenca is not None


@pytest.mark.parametrize("vezes", [8.0, 40.0])
def test_no_que_solta_so_o_giro_de_lado_nao_e_rotula(vezes):
    """Alma em X (a flexão gira em torno de Y): soltar RX é soltar o de lado, e soltar RY é soltar o pé."""
    g = barras()
    b = g.e.barras_metalicas[0]
    b.angulo = 0.0 if abs(bm.eixos_locais(b.inicio, b.fim, 0.0)[2][0]) > 0.99 else math.pi / 2
    no = nm.NoMetalico(ponto=(0.0, 0.0, 0.0), vinculo=nm.OUTRO, restricoes=(True, True, True, False, True, True))
    g.e.nos_metalicos = [no]
    com_base(g, vezes)
    assert linha(g).modelo.nome == rp.ENGASTADA and not linha(g).recusa
    com(g, b.id, articulada_inicio=True)
    levar(g)
    b = g.e.barras_metalicas[0]
    assert not linha(g).diverge and not b.articulada_inicio and b.semirrigidas["inicio"]["lateral_livre"] is False
    no.restricoes = (True, True, True, True, False, True)
    assert linha(g).modelo.nome == rp.ROTULADA and "N1" in linha(g).recusa


def test_placa_que_passa_a_rigida_com_mola_do_solo_estabiliza():
    """A mola da placa sai, fica a do solo, e a repetição se confirma."""
    g = galpao()
    com_base(g, 40.0)
    com(g, pilar(g).id, semirrigidas={"base": {"sj": 36000.0, "lateral_livre": False}}, mola_base_rotacao=20000.0)
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(g.e.ligacoes_projeto[0].resultado))
    assert r.estavel and not r.abertas
    g.h.executar(r.diferenca)
    assert pilar(g).semirrigidas == {} and pilar(g).mola_base_rotacao == 20000.0 and not linha(g).diverge


# --- o modelo -----------------------------------------------------------------------------------------------------------
def test_articular_a_base_apaga_a_mola_e_a_copia_nao_a_leva():
    g = galpao()
    com(g, pilar(g).id, semirrigidas={"base": {"sj": 5000.0, "lateral_livre": False}})
    assert "semirrigidas" not in cm.campos_copiaveis("Pilar", pilar(g))
    com(g, pilar(g).id, base_articulada_portico=True)
    assert pilar(g).semirrigidas == {}


@pytest.mark.parametrize("ruim", [{"inicio": {"sj": 1.0}}, {"base": {"sj": 0.0}}, {"base": 3.0}, {}])
def test_mola_invalida_no_arquivo(ruim):
    g = galpao()
    pilar(g).semirrigidas = ruim
    assert any(".semirrigidas" in p.caminho for p in validar(g.projeto)) == bool(ruim)


def test_mola_sem_ligacao_avisa_na_central():
    g = galpao()
    pilar(g).semirrigidas = {"base": {"sj": 5000.0, "lateral_livre": False}}
    aviso, = rp.avisos_da_central(g.projeto, g.e)
    assert aviso.codigo == "ACO-09" and "base de P1" in aviso.mensagem


# --- repetir até estabilizar --------------------------------------------------------------------------------------------
def test_repetir_acha_a_mola_da_base_a_mao():
    """A placa do teste perde rigidez com o momento dela, K = K0·(1 − M/Mu). No ponto em que pórtico e placa batem, M = Mt·K/(2·(K + 3c)), com o Mt da viga acima."""
    g = barras()
    for q in g.e.barras_metalicas[:2]:
        q.angulo = 0.0 if abs(bm.eixos_locais(q.inicio, q.fim, 0.0)[2][0]) > 0.99 else math.pi / 2
    lida = leitura(g, True)
    x = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.BASE])
    assert len(x.lugares) == 2 and x.origem == lgp.DO_PORTICO
    g.h.executar(lgp.guardar(g.e, x))
    momento = lambda y: max(abs(v[4]) for v in y.entrada["casos"].values())  # noqa: E731
    c, engastada = FORTE / H, momento(x)

    def do_pe(k: float) -> float:
        """Sobre w·L²/12: o momento do topo vezes K/(2·(K + 3c))."""
        topo = 1 / (1 + 2 * EI / L * (k + 4 * c) / (4 * c * (k + 3 * c)))
        return topo * k / (2 * (k + 3 * c))
    carga = engastada / do_pe(1e12)                          # w·L²/12 do caso que governa
    k0, mu = 10 * c, 1.5 * engastada
    lo, hi = 1e-6 * k0, k0                                   # bisseção em K: a placa menos o pórtico cresce com K
    for _ in range(80):
        k = (lo + hi) / 2
        lo, hi = (lo, k) if k > k0 * (1 - carga * do_pe(k) / mu) else (k, hi)

    def placa(y, avanco=None):
        y = copy.deepcopy(y)
        s = float(k0 * (1 - momento(y) / mu))
        y.resultado = {"ok": True, "aproveitamento": 0.5, "governa": "Chapas", "caso": "ELU 1", "assinatura": lgp.assinatura(y.entrada),
                       "rigidez": {"viga": {"sj": s, "sj_ini": k0, "ei": FORTE, "momento": momento(y), "caso": "ELU 1", "medida": True}}}
        return y
    r = rep.repetir(g.projeto, g.e, calcular=placa)
    assert r.situacao == rep.ESTAVEL and not r.abertas
    assert r.passos[-1].momento == pytest.approx(carga * do_pe(k), rel=0.02)
    g.h.executar(r.diferenca)
    assert all(set(b.semirrigidas) == {"inicio"} for b in g.e.barras_metalicas[:2])


def test_a_viga_do_pavimento_e_a_base_vao_juntas():
    assert rp.pontas(rp.Levadas(pontas=3, nos=["mesa", "alma", "base"])) == "2 pontas de viga e 1 base"
    assert W and el.BASE_DO_PILAR == "base"
