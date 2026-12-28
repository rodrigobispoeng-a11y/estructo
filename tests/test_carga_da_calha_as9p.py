"""AS.9p: a calha cheia na conta da terça do beiral (D-3900).

Oráculos: AISC Design Guide 9 (Seaburg e Carter, 1997), Exemplo 5.1, para a tensão do empenamento; a solução fechada de Vlasov para um torque entre garfos; e a estática à
mão no galpão de 12 × 15 m de `test_fechamentos_as9a`, com pórticos a cada 5 m e calha de 25 × 15 cm em chapa de 0,65 mm."""
import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_da_calha as tdc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import somatorios as som
from estructo.memoria_global import conteudo_do_modelo
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import perfis_metalicos as pf
from estructo.processamento import assinaturas
from tests.test_macros_metalicas_met20d import _por
from tests.test_macros_metalicas_met20e import _de_aco_cheio

UE, TUBO, W = "Ue 200 × 75 × 25 × 2,65", "TR 200 × 100 × 4,75", "W 200 × 15,0"
AGUA = 10 * 0.25 * 0.15                                     # kN/m


def _galpao(calha=cj.RETANGULAR, perfil=UE, **tercas):
    p, e, _b, t = _de_aco_cheio()
    if tercas:
        t = copy.deepcopy(t)
        t.parametros.update(tercas)
        cm.aplicar(e, cj.lancar(e, t))
        t = next(c for c in e.conjuntos_metalicos if c.id == t.id)
    for b in e.barras_metalicas:
        if b.id in t.barras.values() and min(b.inicio[0], 12 - b.inicio[0]) < 0.01:
            b.perfil = perfil
    telha = _por(e, cj.COBRIR, base=list(t.barras.values())[:1], calha=calha)
    return p, e, telha


def _verificador(p, e):
    return ve.Verificador(p, e, pdm.portico_resolvido(p, e))


def _do_beiral(v, e, meio=True):
    """A peça da terça do beiral no vão do meio (ou a primeira)."""
    ids = {c.barra.id for c in cc.do_edificio(e)[0]}
    return next(k for k, p in enumerate(v.pecas) if p.elemento.id in ids and (not meio or 4.9 < min(p.elemento.inicio[1], p.elemento.fim[1]) < 5.1))


# --- carga ----------------------------------------------------------------------------------------------------------
def test_cada_suporte_leva_a_faixa_dele():
    _p, e, telha = _galpao()
    cargas, falhas = cc.do_edificio(e)
    calha = fc.paginar(e, telha).faces[0].calha
    assert not falhas and len(cargas) == 2 * len(calha.posicoes_dos_suportes(*calha.beiral.faixas[0]))
    # duas calhas de 15,20 m; aço: chapa de 0,65 mm no desenvolvimento e um suporte de 2" × 1/2" por força, no comprimento desenhado
    assert sum(c.variavel for c in cargas) == pytest.approx(2 * 15.2 * AGUA, rel=1e-6)
    caminho = calha.caminho_do_suporte()
    barra = 77 * calha.barra[1] * calha.barra[2] * sum(math.dist(a, b) for a, b in zip(caminho, caminho[1:]))
    chapa = 7850 * 9.81e-3 * 0.00065 * calha.desenvolvimento
    assert sum(c.permanente for c in cargas) == pytest.approx(2 * 15.2 * chapa + len(cargas) * barra, rel=1e-6)
    # cada uma na terça do vão em que está, e no meio da calha
    for c in cargas:
        ys = sorted((c.barra.inicio[1], c.barra.fim[1]))
        assert ys[0] - 0.11 <= c.ponto[1] <= ys[1] + 0.11 and (c.barra.inicio[0] < 1) == (c.ponto[0] < 0)
        assert c.braco == pytest.approx(calha.beiral.dentro + 0.125, abs=1e-6)


def test_calha_inclinada_pesa_mais():
    _p, e, _t = _galpao(cj.INCLINADA)
    assert sum(c.variavel for c in cc.do_edificio(e)[0]) == pytest.approx(2 * 15.2 * 10 * (0.25 + 0.325) / 2 * 0.15, rel=1e-6)


def test_sem_calha_nada_muda_e_a_calha_muda_a_assinatura():
    p, e, telha = _galpao(cj.SEM_CALHA)
    assert cc.do_edificio(e) == ([], []) and cc.assinatura(e) == []
    antes, conteudo = assinaturas(e), conteudo_do_modelo(p, e)
    outro = copy.deepcopy(telha)
    outro.parametros["calha"] = cj.RETANGULAR
    cm.aplicar(e, cj.lancar(e, outro))
    com, com_conteudo = assinaturas(e), conteudo_do_modelo(p, e)
    assert com != antes and com_conteudo != conteudo
    outro = copy.deepcopy(outro)
    outro.parametros["calha_b"] = 0.30
    cm.aplicar(e, cj.lancar(e, outro))
    assert assinaturas(e) != com and conteudo_do_modelo(p, e) != com_conteudo


def test_no_portico_e_no_somatorio_o_peso_e_o_momento_sao_os_mesmos():
    p, e, _t = _galpao()
    cargas = cc.do_edificio(e)[0]
    snap = pdm.portico_resolvido(p, e)[0]
    dela = [c for c in snap.cargas_concentradas if c.origem[0].motivo == "carga_da_calha"]
    for caso, campo in (("Permanente", "permanente"), ("Variável", "variavel")):
        assert -sum(c.forca[2] for c in dela if c.caso == caso) == pytest.approx(sum(getattr(c, campo) for c in cargas), rel=1e-4)
        parcelas = [x for i in e.instancias() for x in som.somar(p, e, i.pavimento_id, i.indice).parcelas if x.parte.startswith("calha:") and x.caso == caso]
        assert sum(x.total for x in parcelas) == pytest.approx(sum(getattr(c, campo) for c in cargas), rel=1e-6)
    # o momento em torno do eixo da terça: a força vezes o que ela passa dele; as duas águas em sentidos contrários
    esperado = sum(c.braco * (c.permanente + c.variavel) for c in cargas if c.ponto[0] < 0)
    m = [c.momento[1] for c in dela]
    assert sum(x for x in m if x > 0) == pytest.approx(esperado, rel=1e-3) and sum(x for x in m if x < 0) == pytest.approx(-esperado, rel=1e-3)


def test_a_terca_do_beiral_entrega_a_calha_aos_porticos():
    """Vão do meio: a força da terça nos apoios cresce do que cai nela."""
    def cortantes(calha):
        p, e, _t = _galpao(calha)
        v = _verificador(p, e)
        k = next(k for k, q in enumerate(v.pecas) if q.tipo == "Terça" and q.elemento.inicio[0] < 0.01 and {round(q.elemento.inicio[1]), round(q.elemento.fim[1])} == {5, 10})
        _ests, _x, blocos = v._estacoes[k]
        vertical = {c: abs(blocos[i][0, 2]) + abs(blocos[i][-1, 2]) for i, c in enumerate(v.resultados)}
        return vertical, [c for c in cc.do_edificio(e)[0] if c.barra.id == v.pecas[k].elemento.id]
    sem, _ = cortantes(cj.SEM_CALHA)
    com, cargas = cortantes(cj.RETANGULAR)
    cos = 1 / math.hypot(1.0, 0.1)                           # a alma acompanha a telha de 10 %; o resto vai no plano das mesas
    assert com["Variável"] - sem["Variável"] == pytest.approx(cos * sum(c.variavel for c in cargas), rel=2e-3)


# --- torção ---------------------------------------------------------------------------------------------------------
def test_empenamento_no_exemplo_publicado():
    """AISC Design Guide 9, Exemplo 5.1: W10 × 49, 15 ft entre garfos livres para empenar, 15 kip no meio a 6 in do centro de torção. A tensão normal total é de 40,4 ksi, com
    12,4 ksi da flexão: 28,0 ksi do empenamento, lidos nos gráficos do guia. Perfil do AISC: J = 1,39 in⁴, Cw = 2070 in⁶, d = 9,98, bf = 10,0, tf = 0,560 e tw = 0,340 in."""
    pol, kip, ksi = 0.0254, 4.4482, 6.8948
    s = replace(secao("W 250 × 73,0"), h=9.98 * pol, b=10.0 * pol, tf=0.560 * pol, tw=0.340 * pol, j=1.39 * pol ** 4, cw=2070 * pol ** 6)
    vao = 15 * 12 * pol
    bim = tb.empenamento(s, vao, [(vao / 2, 15 * kip * 6 * pol)], [(0.0, tb.PRESO), (vao, tb.PRESO)], [vao / 2])[0]
    assert float(bim[0]) * tb.na_aberta(s).por_bimomento / ksi == pytest.approx(40.4 - 12.4, rel=0.02)


def _entre_garfos(z, x, L, a):
    """O bimomento em `x` de um torque unitário em `z`, com as pontas livres para empenar (Vlasov)."""
    x, z = min(x, z), max(x, z)
    return a * math.sinh((L - z) / a) * math.sinh(x / a) / math.sinh(L / a)


@pytest.mark.parametrize("perfil", [UE, W])
def test_terca_aberta_do_vao_do_meio_a_mao(perfil):
    """Uma terça de 5 m entre duas tesouras, sem corrente: no meio do vão governa a ponta livre para empenar. ELU 1,4·permanente + 1,5·variável, ou os fatores do projeto."""
    p, e, _t = _galpao(perfil=perfil)
    v = _verificador(p, e)
    k = _do_beiral(v, e)
    s, peca = secao(perfil), v.pecas[k]
    cargas = [c for c in cc.do_edificio(e)[0] if c.barra.id == peca.elemento.id]
    # o centro de torção do Ue fica fora do perfil, do lado das costas; a terça abre para a cumeeira, e as costas olham para a calha
    # à mão no Ue, com a linha média (b = 72,35, h = 197,35 e d = 23,675 mm): a 34,7 mm das costas, ou 37,5 + 33,4 = 70,9 mm do meio da caixa
    lado = (0.0709 if perfil == UE else 0.0) / math.hypot(1.0, 0.1)
    a, meio = math.sqrt(E * s.cw / (G * s.j)), 2.5
    x = v._estacoes[k][1]
    for q, campo in enumerate(("permanente", "variavel")):
        esperado = sum(getattr(c, campo) * (c.braco - lado) * _entre_garfos(abs(c.ponto[1] - 5.0), meio, 5.0, a) for c in cargas)
        assert v._calha.direta(k, peca, x)[q, 0, int(np.abs(x - meio).argmin())] == pytest.approx(esperado, rel=0.01)
    r = v.peca(k)
    linha = next(z for z in r.verificacoes if z.nome == tdc.NOME)
    sem = _verificador(*_galpao(cj.SEM_CALHA, perfil)[:2]).peca(k)
    assert not any(z.nome == tdc.NOME for z in sem.verificacoes)
    assert max(z.aproveitamento for z in r.verificacoes if "Mx" in z.nome) > max(z.aproveitamento for z in sem.verificacoes if "Mx" in z.nome)
    assert (tdc.RESOLVE in r.avisos) == (not linha.ok) == (perfil == UE)


def test_a_conta_da_linha_a_mao():
    """W 200 × 15,0 em um ponto: 0,10 de axial, Mx/MRd = 0,30 e B = 0,10 kN·m². A flexão conta no regime elástico; o bimomento cresce por 1/(1 − soma das outras). O Cw da tabela
    difere 0,4 % do de mesas retas."""
    from estructo.aco.materiais import aco
    s, a = secao(W), aco("ASTM A572 Gr. 50")
    um = np.ones((1, 1))
    mx = 0.40 * s.wx * a.fy / 1.10 * 1e3
    soma, passos = tdc.verificar(s, a, 5.0, np.stack([0.10 * um, 0 * um, 0 * um]), (0.10 * um, 0.30 * um, 0 * um), (mx * um, 0 * um), (s.wy * a.fy / 1.10 * 1e3, 0.05 * um))
    na_mesa = 0.10 / (s.h - s.tf) / (s.tf * s.b ** 2 / 6) / 1e3 / (a.fy / 1.10)                 # a mesa flete com B/h0
    assert soma[0, 0] == pytest.approx(0.50 + na_mesa / 0.50, rel=5e-3) and any(q.simbolo == "bimomento da calha" for q in passos(0, 0))


def test_torcao_no_tubo_pela_estatica():
    """Apoios em 1 e 5; torques de 1 em 0,5 (balanço), 2 e 4: 3/4 + 1/4 = 1 em cada lado do vão, 0 no meio e 1 no balanço, só do torque ao apoio."""
    t = tdc.no_tubo([(0.5, 1.0), (2.0, 1.0), (4.0, 1.0)], [1.0, 5.0], [0.2, 0.7, 1.5, 3.0, 4.5])
    assert t == pytest.approx([0.0, 1.0, 1.0, 0.0, 1.0])
    # no lugar do torque vale o maior dos dois lados
    assert tdc.no_tubo([(1.0, 1.0)], [0.0, 4.0], [1.0]) == pytest.approx([0.75])


def test_no_tubo_a_corrente_segura_ou_nao():
    """Vão de 4 com torques de 1 em 1 e em 3 e a corrente no meio: solta, T = 0 no meio; segurando, 1/2 dos dois lados dela. Na ponta, 1 solta e 1/2 presa."""
    nos = [(0.0, tb.PRESO), (2.0, tb.TALVEZ), (4.0, tb.PRESO)]
    assert tdc.envoltoria_no_tubo([(1.0, 1.0), (3.0, 1.0)], nos, [0.0, 1.5, 2.0, 4.0]) == pytest.approx([1.0, 0.5, 0.5, 1.0])


@pytest.mark.parametrize("funcao", ["Barra", "Corrente"])
def test_uma_barra_no_meio_da_terca_nao_e_apoio_certo(funcao):
    """Uma cantoneira da terça do beiral ao piso não muda o vínculo ao giro conforme o nome da função."""
    p, e, _t = _galpao()
    e.barras_metalicas.append(bm.BarraMetalica("C1", inicio=(0.0, 7.5, 6.0), fim=(1.5, 7.5, 6.15), perfil=next(n for n in pf.catalogo() if n.startswith("L ")), funcao=funcao,
                                               articulada_inicio=True, articulada_fim=True))
    v = _verificador(p, e)
    k = next(k for k, q in enumerate(v.pecas) if q.tipo == "Terça" and q.elemento.inicio[0] < 0.01 and {round(q.elemento.inicio[1]), round(q.elemento.fim[1])} == {5, 10})
    j, b = v._juncoes, v.pecas[k].barras[0]
    nos = v._calha._vinculos(v.pecas[k].elemento.id, np.array(j.xyz[b.no_i]), np.array(j.direcao(b)))
    assert [q for _x, q in nos] == [tb.PRESO, tb.TALVEZ, tb.PRESO]


def test_barra_na_ponta_do_balanco_nao_e_apoio_certo():
    """Balanço de 3 m com uma cantoneira ligada à ponta dele: segura ou não, como a corrente."""
    maior = {}
    for funcao in ("Barra", "Corrente"):
        p, e, _t = _galpao(perfil=W, apoio=cj.CONTINUAS, balanco=3.0)
        for y in (-3.0, 18.0):
            e.barras_metalicas.append(bm.BarraMetalica(f"C{y}", inicio=(0.0, y, 6.0), fim=(1.5, y, 6.15), perfil=next(n for n in pf.catalogo() if n.startswith("L ")), funcao=funcao,
                                                       articulada_inicio=True, articulada_fim=True))
        v = _verificador(p, e)
        ks = [k for k, q in enumerate(v.pecas) if q.tipo == "Terça" and q.elemento.inicio[0] < 0.01 and q.elemento.fim[0] < 0.01 and q.elemento.inicio[2] < 6.01]
        maior[funcao] = max(z.aproveitamento for k in ks for z in v.peca(k).verificacoes if z.nome == tdc.NOME)
    assert maior["Barra"] == pytest.approx(maior["Corrente"], rel=1e-3) and maior["Barra"] > 1.0


def test_vaos_alternados_na_terca_com_transpasse():
    """A sobrecarga em vãos alternados aumenta a linha da torção; sem carga variável na terça, não há o que alternar."""
    p, e, _t = _galpao(apoio=cj.COM_TRANSPASSE)
    v = _verificador(p, e)
    k = _do_beiral(v, e, meio=False)
    linha = lambda: next(z for z in v.peca(k).verificacoes if z.nome == tdc.NOME).aproveitamento  # noqa: E731
    com = linha()
    v.pecas[k].continua = replace(v.pecas[k].continua, variavel=0.0)
    assert com > linha() > 0


def test_terca_aberta_para_fora_tem_mais_braco():
    """Aberta para a calha, as costas e o centro de torção ficam do lado de dentro: o braço ganha 70,9·cos em vez de perder."""
    def braco(**v):
        p, e, _t = _galpao(**v)
        ver = _verificador(p, e)
        saida = {}
        for k, q in enumerate(ver.pecas):
            if q.elemento.id in ver._calha._cargas:
                j, b, c = ver._juncoes, q.barras[0], ver._calha._cargas[q.elemento.id][0]
                t = ver._calha._torques(q.elemento.id, secao(UE), np.array(j.xyz[b.no_i]), np.array(j.direcao(b)))[0][1][1] / c.variavel
                saida[q.elemento.inicio[0] < 0.01] = (t, c.braco)
        return saida
    lado = 0.0709 / math.hypot(1.0, 0.1)
    assert all(t == pytest.approx(b - lado, abs=5e-4) for t, b in braco().values())
    # todas para o mesmo lado: numa das águas a terça do beiral abre para fora
    mesmo = braco(aberta=cj.MESMO_LADO)
    assert sorted(round((t - b) / lado) for t, b in mesmo.values()) == [-1, 1] and all(abs(t - b) == pytest.approx(lado, abs=5e-4) for t, b in mesmo.values())


def test_suporte_sem_terca_avisa(monkeypatch):
    _p, e, telha = _galpao()
    monkeypatch.setattr(cc, "_barra_do_suporte", lambda barras, p: None)
    assert cc.do_edificio(e) == ([], [(telha.id, f"{telha.nome}: 16 suportes da calha sem terça; o peso deles não entra na análise")] * 2)


def test_o_tubo_aguenta_a_calha():
    p, e, _t = _galpao(perfil=TUBO)
    v = _verificador(p, e)
    k = _do_beiral(v, e)
    cargas = [c for c in cc.do_edificio(e)[0] if c.barra.id == v.pecas[k].elemento.id]
    t = v._calha.direta(k, v.pecas[k], v._estacoes[k][1])
    na_ponta = max(sum(c.variavel * c.braco * (f(c.ponto[1]) / 5.0) for c in cargas) for f in (lambda y: y - 5.0, lambda y: 10.0 - y))
    assert t[1, 1].max() == pytest.approx(na_ponta, rel=1e-3) and not t[:, 0].any()
    r = v.peca(k)
    assert r.ok and tdc.RESOLVE not in r.avisos


def test_a_corrente_entra_segurando_ou_nao():
    """Com a corrente no meio do vão, o bimomento não fica abaixo do que a terça tem sem ela, porque ela pode não segurar o giro."""
    def maior(correntes):
        p, e, _t = _galpao()
        if correntes:
            t = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS)
            _por(e, cj.CORRENTES, base=list(t.barras.values())[:1])
        v = _verificador(p, e)
        k = _do_beiral(v, e)
        return v._calha.direta(k, v.pecas[k], v._estacoes[k][1]), v._calha._vinculos(v.pecas[k].elemento.id, np.array(v.pecas[k].elemento.inicio),
                                                                                         np.array(v._juncoes.direcao(v.pecas[k].barras[0])))
    (sem, nos_sem), (com, nos_com) = maior(False), maior(True)
    assert [q for _x, q in nos_sem] == [tb.PRESO] * 2 and tb.TALVEZ in [q for _x, q in nos_com]
    assert com[1, 0].max() >= sem[1, 0].max() * (1 - 1e-3)


def test_terca_continua_com_transpasse():
    p, e, _t = _galpao(apoio=cj.COM_TRANSPASSE)
    v = _verificador(p, e)
    k = _do_beiral(v, e, meio=False)
    assert v.pecas[k].continua is not None
    r = v.peca(k)
    linha = next(z for z in r.verificacoes if z.nome == tdc.NOME)
    flexao = max(z.aproveitamento for z in r.verificacoes if "Mx" in z.nome)
    assert linha.aproveitamento > flexao and tdc.RESOLVE in r.avisos
    assert next(z for z in linha.passos if z.simbolo == "bimomento da calha").valor > 0


def test_terca_continua_sem_transpasse_conta_a_linha_toda():
    """Três vãos de 5 m: no apoio de dentro o empenamento passa de um vão ao outro. O bimomento é
    o mesmo dos dois lados dele."""
    p, e, _t = _galpao(apoio=cj.CONTINUAS)
    v = _verificador(p, e)
    ident = v.pecas[_do_beiral(v, e, meio=False)].elemento.id
    ks = [k for k, q in enumerate(v.pecas) if q.elemento.id == ident]
    assert len(ks) == 3
    b = [v._calha.direta(k, v.pecas[k], v._estacoes[k][1])[1, 0] for k in ks]
    assert b[0][-1] == pytest.approx(b[1][0], rel=1e-6) and b[1][-1] == pytest.approx(b[2][0], rel=1e-6)
    assert b[0][-1] > b[0].min() and all(v.peca(k).verificacoes for k in ks)
