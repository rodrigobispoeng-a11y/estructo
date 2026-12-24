"""PRE.5c (24/12/2026, D-2834): a viga pré-moldada na aba de um T ou L invertido e sobre o topo de outra viga.

Oráculo à mão. Duas vigas de apoio paralelas, V1 (y = 0) e V3 (y = 6 m), com 8 m, e a V2 de uma à outra em x = 4; folga de 2 cm e
aparelho de 1 cm. Medidas para baixo do nível da planta. T invertido de 60 × 60, alma de 20 e aba de 20 de altura: a aba sai
(60 − 20)/2 = 20 cm para cada lado e o topo dela fica em 60 − 20 = 40 cm; o fundo da V2 deve ficar em 40 − 1 = 39 cm.
"""
import pytest

from estructo import avisos as av
from estructo.geometria import solidos_pecas as sp3
from estructo.modelo import apoios_pre_moldados as ap
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.comandos import Historico
from tests.test_peca_pre_moldada_pre4 import portico

T_INV = dict(secao_peca="T invertido", b=0.60, h=0.60, peca_alma=0.20, peca_hi=0.20)


def planta(alt=0.39, desce=0.0, pontos=((4.0, 0.0), (4.0, 6.0)), **apoio):
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    pav = e.pavimentos[1]
    v1 = pav.vigas[0]
    v3 = el.Viga("V3", b=0.20, h=0.60, pontos=[(0.0, 6.0), (8.0, 6.0)])
    for v in (v1, v3):
        for campo, valor in apoio.items():
            setattr(v, campo, valor)
    v2 = el.Viga("V2", b=0.20, h=alt, dfs=desce, pontos=list(pontos))
    pav.vigas += [v2, v3]
    return p, e, v2


def da_v2(e, nome="V2"):
    return [a for a in ap.assentos(e) if a.viga == nome]


def pecas(e, nome="V2"):
    return [x for x in pc.pecas(e) if x.elemento == pc.VIGA and x.nome.split("-")[0] == nome]


def nomes(e, k=0):
    c = ap.Conferencia(e)
    a = [a for a in c.assentos if a.viga == "V2"][k]
    return {x.nome: dict(x.campos) for x in c.correcoes(a)}


def corrigir(p, e, nome, todos=True):
    c = ap.Conferencia(e)
    x = next(x for a in c.pendencias if a.viga == "V2" for x in c.correcoes(a) if x.nome == nome)
    Historico(p).executar(c.corrigir(x, em_todos=todos))


# --- na aba -------------------------------------------------------------------------------------------------
def test_na_aba_a_peca_vai_ate_a_alma():
    """Entre as almas: 6 − 2 × 0,10 = 5,80 m; menos duas folgas, 5,76 m."""
    _p, e, _v = planta(**T_INV)
    a, b = da_v2(e)
    assert (a.topo, a.fundo, a.saliencia) == pytest.approx((0.40, 0.39, 0.20)) and a.aba and b.aba
    assert a.certo and b.certo and nomes(e) == {}
    x, = pecas(e)
    assert x.comprimento == pytest.approx(5.76) and x.vao_livre == pytest.approx(5.80)


def test_fundo_abaixo_da_aba_mover_ou_dente():
    """Altura de 50: o fundo fica 50 − 39 = 11 cm baixo. A peça para na borda da aba: 6 − 2 × 0,30 − 0,04 = 5,36 m. A viga sobe 11 cm
    ou ganha dente de 20 cm (a aba) por 39 cm; com ele, 5,76 m e 25 × 0,20 × (5,76 × 0,50 − 2 × 0,20 × 0,11) = 14,18 kN."""
    p, e, _v = planta(alt=0.50, **T_INV)
    a, _b = da_v2(e)
    assert a.desvio == pytest.approx(-0.11) and a.na_face
    codigo, texto, _x = ap.mensagens([a])[0]
    assert codigo == "PRE-16" and "na aba da V1" in texto and "11,0 cm abaixo" in texto and "consolo" not in texto
    n = nomes(e)
    assert set(n) == {ap.MOVER, ap.DENTE} and n[ap.MOVER] == {"dfs": pytest.approx(-0.11)}
    assert n[ap.DENTE] == {"dente_inicio_c": pytest.approx(0.20), "dente_inicio_h": pytest.approx(0.39), "dente_so_nas_pontas": True}
    assert pecas(e)[0].comprimento == pytest.approx(5.36)
    corrigir(p, e, ap.DENTE)
    x, = pecas(e)
    assert all(a.certo for a in da_v2(e)) and x.comprimento == pytest.approx(5.76) and x.peso == pytest.approx(14.18)


def test_fundo_acima_da_aba_desce():
    p, e, _v = planta(alt=0.35, **T_INV)
    a, _b = da_v2(e)
    assert a.desvio == pytest.approx(0.04) and not a.na_face and set(nomes(e)) == {ap.MOVER}
    corrigir(p, e, ap.MOVER)
    assert e.pavimentos[1].vigas[1].dfs == pytest.approx(0.04) and all(a.certo for a in da_v2(e))


def test_dente_mais_curto_que_a_aba_para_na_borda():
    _p, e, v = planta(alt=0.50, **T_INV)
    v.dente_inicio_c = v.dente_fim_c = 0.10
    v.dente_inicio_h = v.dente_fim_h = 0.39
    a, _b = da_v2(e)
    assert a.na_cota and not a.certo and "borda da aba da V1" in ap.mensagens([a])[0][1]
    assert pecas(e)[0].comprimento == pytest.approx(5.36)


def test_dente_que_nao_cabe_nao_entra_na_aba():
    """Dente de 45 cm numa ponta de 45 de altura: não cabe, e a peça para na borda da aba, 6 − 2 × 0,30 − 0,04 = 5,36 m."""
    _p, e, v = planta(alt=0.50, pontos=((4.0, 0.0), (4.0, 0.5), (4.0, 6.0)), **T_INV)
    v.secoes_trecho = [{"trecho": 0, "b": 0.20, "h": 0.45}]
    v.dente_inicio_c, v.dente_inicio_h, v.dente_so_nas_pontas = 0.20, 0.45, True
    x, = pecas(e)
    assert x.dentes[0] is None and x.dentes_de_fora and x.comprimento == pytest.approx(5.36)


@pytest.mark.parametrize("lado,na_aba", (("Esquerda", True), ("Direita", False)))
def test_l_invertido_so_do_lado_da_aba(lado, na_aba):
    """V1 anda para +x: a V2 (y > 0) chega pela esquerda. Do outro lado, a lateral reta pede consolo."""
    _p, e, _v = planta(**{**T_INV, "secao_peca": "L invertido", "peca_lado": lado})
    a, b = da_v2(e)
    assert a.aba == na_aba and b.aba != na_aba                 # a V3 anda no mesmo sentido, com a V2 à direita
    sem = b if na_aba else a
    assert sem.topo is None
    assert len(pecas(e)) == 1                                  # a aba do outro lado não deixa um pedaço de peça


def test_viga_continua_sobre_a_aba_vira_duas_pecas():
    """V2 de y = −3 a 6 cruza a V1: entre a alma dela e a ponta livre em −3, 3 − 0,10 − 0,02 = 2,88 m."""
    _p, e, _v = planta(pontos=((4.0, -3.0), (4.0, 6.0)), **T_INV)
    assert sorted(x.comprimento for x in pecas(e)) == pytest.approx([2.88, 5.76])
    assert all(a.certo and a.aba for a in da_v2(e))


def test_viga_esconsa_mede_a_aba_ao_longo_dela():
    """A 45° a aba de 20 cm tem 20·√2 ao longo da V2: entre almas, (6 − 0,20)·√2 = 8,2024 m; peça 8,1624 m."""
    _p, e, _v = planta(pontos=((1.0, 0.0), (7.0, 6.0)), **T_INV)
    a, _b = da_v2(e)
    assert a.saliencia == pytest.approx(0.2 * 2 ** 0.5) and pecas(e)[0].comprimento == pytest.approx(8.1624, abs=1e-4)


def test_3d_a_peca_encosta_na_alma():
    """A V2 vai de y = 0,10 + 0,02 = 0,12 a 5,88 m e só ocupa, abaixo do topo da aba, nada: não entra no concreto da V1."""
    _p, e, v = planta(**T_INV)
    peca, = sp3.das_vigas(e)[v.id]
    ys, zs = [p[1] for p in peca.vertices], [p[2] for p in peca.vertices]
    assert (min(ys), max(ys)) == pytest.approx((0.12, 5.88)) and min(zs) == pytest.approx(4.0 - 0.39)


# --- sobre o topo -------------------------------------------------------------------------------------------
def test_sobre_o_topo_a_peca_vai_a_face_de_fora():
    """Vigas de apoio 20 × 60 com o topo 40 cm abaixo do nível: V2 de 39 no lugar. Peça: 6 + 2 × 0,10 = 6,20 m."""
    _p, e, _v = planta_baixa(0.40)
    a, b = da_v2(e)
    assert a.topo == pytest.approx(0.40) and a.certo and b.certo and not a.aba
    assert pecas(e)[0].comprimento == pytest.approx(6.20)


def planta_baixa(topo, **k):
    p, e, v = planta(**k)
    for x in e.pavimentos[1].vigas:
        if x is not v:
            x.dfs = topo
    return p, e, v


def test_por_cima_fora_da_cota_sobe():
    p, e, _v = planta_baixa(0.39)                              # sem lugar para o aparelho
    a, _b = da_v2(e)
    assert a.desvio == pytest.approx(-0.01) and "no topo da V1" in ap.mensagens([a])[0][1]
    corrigir(p, e, ap.MOVER)
    assert all(a.certo for a in da_v2(e))


def test_dente_sobre_o_topo_da_viga():
    """Topo da V1 em 30 e V2 de 39: dente de 30 − 1 = 29 cm por 20 + 2 = 22 cm. O meio da V2 (19,5) está acima do topo da V1."""
    p, e, _v = planta_baixa(0.30)
    n = nomes(e)
    assert n[ap.DENTE] == {"dente_inicio_c": pytest.approx(0.22), "dente_inicio_h": pytest.approx(0.29), "dente_so_nas_pontas": True}
    assert set(n) == {ap.CONSOLO, ap.MOVER, ap.DENTE}
    corrigir(p, e, ap.DENTE)
    assert all(a.certo for a in da_v2(e)) and pecas(e)[0].comprimento == pytest.approx(6.20)


def test_na_lateral_continua_pedindo_consolo():
    _p, e, _v = planta_baixa(0.10)
    a, _b = da_v2(e)
    assert a.topo is None and ap.mensagens([a])[0][0] == "PRE-16"


def test_sobre_a_alma_do_t_invertido():
    """Topo da alma em 40: a V2 passa por cima e vai à face de fora da alma, 6 + 2 × 0,10 = 6,20 m."""
    _p, e, _v = planta_baixa(0.40, **T_INV)
    a, _b = da_v2(e)
    assert a.certo and not a.aba and pecas(e)[0].comprimento == pytest.approx(6.20)


def test_capa_da_viga_de_apoio_fica_acima_da_peca():
    """V1 com capa de 5 cm e topo da capa em 35: o topo da peça, onde a V2 assenta, está em 40."""
    _p, e, _v = planta_baixa(0.35, capa_h=0.05, capa_b=0.60)
    assert all(a.certo for a in da_v2(e))


def test_duas_vigas_em_linha_dividem_o_topo_da_viga():
    """V2 (de y = 0 a 6) e V4 (de −6 a 0) sobre a V1: cada uma para a meia folga do eixo, 6 + 0,10 − 0,01 = 6,09 m na V2."""
    _p, e, _v = planta_baixa(0.40)
    e.pavimentos[1].vigas.append(el.Viga("V4", b=0.20, h=0.39, pontos=[(4.0, -6.0), (4.0, 0.0)]))
    assert pecas(e)[0].comprimento == pytest.approx(6.09) and pecas(e)[0].folgas == pytest.approx((0.01, 0.0))
    assert pecas(e, "V4")[0].folgas == pytest.approx((0.0, 0.01))


def test_duas_vigas_em_linha_dividem_o_topo_do_pilar():
    """V1 (0 a 8) e V2 (8 a 16) lançadas à parte: antes, as duas iam à face de fora do P2 e se sobrepunham 40 cm. 8,20 − 0,01 = 8,19."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)))
    e.pavimentos[1].vigas.append(el.Viga("V2", b=0.20, h=0.60, pontos=[(16.0, 0.0), (8.0, 0.0)]))
    for q in e.pilares:
        q.desnivel_topo = 0.61
    assert [pecas(e, n)[0].comprimento for n in ("V1", "V2")] == pytest.approx([8.19, 8.19])
    assert not ap.pendencias(e)


# --- correções e gravidade ----------------------------------------------------------------------------------
def test_mover_a_viga_de_apoio_nao_desfaz_a_que_assenta_nela():
    """O P1 e o P2 estão 5 cm baixos para a V1; a V2 assenta certo na aba dela: sobra acertar o pilar."""
    _p, e, _v = planta(**T_INV)
    for q in e.pilares:
        q.desnivel_topo = 0.66
    c = ap.Conferencia(e)
    da_v1 = next(a for a in c.pendencias if a.viga == "V1")
    assert {x.nome for x in c.correcoes(da_v1)} == {ap.TOPO}


def test_no_pilar_e_erro_grave_e_na_viga_e_aviso():
    p, e, _v = planta(alt=0.50, **T_INV)
    for q in e.pilares:
        q.desnivel_topo = 0.61
    central = av.montar_central(p, e, None)
    lidos = {a.codigo: a.gravidade for a in central.avisos(origem=av.PRE_MOLDADOS)}
    assert lidos["PRE-16"] == av.AVISO and lidos["PRE-17"] == av.AVISO and "PRE-14" not in lidos
    e.pilares[0].desnivel_topo = 0.40
    central = av.montar_central(p, e, None)
    assert {a.codigo: a.gravidade for a in central.avisos(origem=av.PRE_MOLDADOS)}["PRE-14"] == av.ERRO_GRAVE


def test_sorteio_na_viga_a_correcao_oferecida_corrige():
    import random
    r, aplicadas = random.Random(7), 0
    for _ in range(300):
        forma = r.choice(({}, T_INV, {**T_INV, "secao_peca": "L invertido", "peca_lado": r.choice(("Direita", "Esquerda"))}))
        p, e, v = planta(alt=r.choice((0.30, 0.39, 0.50)), desce=r.choice((0.0, 0.05, -0.20)), pontos=r.choice((
            ((4.0, 0.0), (4.0, 6.0)), ((4.0, -3.0), (4.0, 6.0)), ((1.0, 0.0), (7.0, 6.0)), ((4.0, 6.0), (4.0, 3.0), (4.0, 0.0)))), **forma)
        for x in e.pavimentos[1].vigas:
            if x is not v:
                x.dfs = r.choice((0.0, 0.10, 0.30, 0.40))
        if r.random() < 0.3:
            v.dente_inicio_c = v.dente_fim_c = r.choice((0.10, 0.20, 0.25))
            v.dente_inicio_h = v.dente_fim_h = r.choice((0.20, 0.29))
        c = ap.Conferencia(e)
        certos = [a for a in c.assentos if a.certo]
        todas = [(a, x) for a in c.pendencias for x in c.correcoes(a)]
        if not todas:
            continue
        a, x = r.choice(todas)
        Historico(p).executar(ap.Conferencia(e).corrigir(x, r.random() < 0.5))
        depois = ap.assentos(e)
        for b in (a, *certos):
            assert any(b.mesmo(d) for d in depois) and all(d.certo for d in depois if b.mesmo(d))
        aplicadas += 1
    assert aplicadas > 200


# --- achados da revisão -------------------------------------------------------------------------------------
def com_pilares(p, e, topo):
    """Pilares 40 × 40 também embaixo das duas pontas da V2, com a V1 e a V3 passando por cima deles."""
    fund, cob = e.pavimentos
    for i, y in enumerate((0.0, 6.0), 3):
        q = el.Pilar(f"P{i}", x=4.0, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id, insercao=el.INSERCOES_PILAR[0],
                     altura_fundacao=0.6)
        el.sincronizar_lances(e, q)
        for lc in q.lances:
            lc.b = lc.h = 0.40
        e.pilares.append(q)
    for q in e.pilares:
        q.desnivel_topo = topo


@pytest.mark.parametrize("aba", (True, False))
def test_em_cima_do_pilar_a_viga_assenta_na_que_passa_por_ele(aba):
    """O pilar recebe a V1, e a V1 recebe a V2, na aba (5,76 m) ou no topo (6,20 m). Antes, a V2 era lida no pilar."""
    p, e, _v = planta(**T_INV) if aba else planta_baixa(0.40)
    com_pilares(p, e, 0.61 if aba else 1.01)
    a, b = da_v2(e)
    assert (a.apoio, b.apoio, a.aba) == ("V1", "V3", aba) and a.certo and b.certo and not ap.pendencias(e)
    assert pecas(e)[0].comprimento == pytest.approx(5.76 if aba else 6.20)
    assert [x.comprimento for x in pecas(e, "V1")] == pytest.approx([8.40])


def test_no_canto_as_duas_no_topo_do_pilar():
    """Mesmo fundo: as duas assentam no pilar, como antes."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos[1].vigas.append(el.Viga("V2", b=0.20, h=0.60, pontos=[(0.0, 0.0), (0.0, 5.0)]))
    for q in e.pilares:
        q.desnivel_topo = 0.61
    assert [a.apoio for a in da_v2(e)] == ["P1"] and da_v2(e)[0].certo


@pytest.mark.parametrize("lado", ("Direita", "Esquerda"))
def test_em_linha_sobre_a_alma_do_l_dividem_a_alma(lado):
    """L de 60 com alma de 20: a alma vai de 0,10 a 0,30 do eixo, fora do nó em y = 0. As duas se encontram no meio dela, a 0,20."""
    _p, e, _v = planta_baixa(0.40, **{**T_INV, "secao_peca": "L invertido", "peca_lado": lado})
    e.pavimentos[1].vigas.append(el.Viga("V4", b=0.20, h=0.39, pontos=[(4.0, -6.0), (4.0, 0.0)]))
    meio = 0.20 if lado == "Direita" else -0.20
    # V2: do meio da alma da V1 à face de fora da alma da V3, a 6 + 0,30 (ou 6 − 0,10)
    assert pecas(e)[0].comprimento == pytest.approx((6.30 if lado == "Direita" else 5.90) - meio - 0.01)
    assert pecas(e, "V4")[0].comprimento == pytest.approx(6.0 + meio - 0.01)


def test_viga_continua_com_o_no_fora_da_alma():
    _p, e, _v = planta_baixa(0.40, pontos=((4.0, -3.0), (4.0, 0.0), (4.0, 6.0)), **{**T_INV, "secao_peca": "L invertido"})
    assert pecas(e)[0].comprimento == pytest.approx(3.0 + 0.20 - 0.01)


def test_no_em_linha_na_face_do_pilar():
    """Nó em x = 8,2, a face do P2: o corte vai para o eixo do pilar, e as duas assentam nele."""
    _p, e = portico(pontos=((0.0, 0.0), (8.2, 0.0)))
    e.pavimentos[1].vigas.append(el.Viga("V2", b=0.20, h=0.60, pontos=[(8.2, 0.0), (16.0, 0.0)]))
    for q in e.pilares:
        q.desnivel_topo = 0.61
    assert [pecas(e, n)[0].comprimento for n in ("V1", "V2")] == pytest.approx([8.19, 8.19])


@pytest.mark.parametrize("alinhamento", ("Face inferior", "Face superior"))
def test_viga_de_apoio_fora_do_eixo(alinhamento):
    """T de 60 lançado pela face: o corpo da V1 e o da V3 andam 30 cm, e a peça fica com os mesmos 5,76 m, também deslocada."""
    _p, e, v = planta(alinhamento=alinhamento, **T_INV)
    peca, = sp3.das_vigas(e)[v.id]
    da_v1, = sp3.das_vigas(e)[e.pavimentos[1].vigas[0].id]
    meio = (min(p[1] for p in da_v1.vertices) + max(p[1] for p in da_v1.vertices)) / 2
    assert abs(meio) == pytest.approx(0.30)
    ys = [p[1] for p in peca.vertices]
    assert min(ys) == pytest.approx(meio + 0.12) and max(ys) == pytest.approx(6.0 + meio - 0.12)


@pytest.mark.parametrize("altura", (0.5995, 0.55, 0.45))
def test_viga_mais_baixa_ao_lado_no_mesmo_pilar_continua_no_pilar(altura):
    """V1 retangular 20 × 60 com o topo no mesmo nível: a V2 não pode assentar nela. Fica no pilar, fora da cota (erro grave)."""
    p, e, _v = planta(alt=altura)
    com_pilares(p, e, 0.61)
    a, _b = da_v2(e)
    assert a.apoio == "P3" and a.desvio == pytest.approx(0.60 - altura) and a.certo == (altura == 0.5995)
    if not a.certo:
        assert ap.mensagens([a])[0][0] == "PRE-14" and ap.MOVER in nomes(e)


def test_pilar_alto_demais_nao_manda_cortar_o_apoio_da_viga_na_aba():
    """O topo do pilar em 59 atrapalha a V1, não a V2, que está certa na aba da V1."""
    p, e, _v = planta(**T_INV)
    com_pilares(p, e, 0.59)
    assert all(a.certo and a.em_viga for a in da_v2(e)) and {a.viga for a in ap.pendencias(e)} == {"V1", "V3"}


def test_viga_da_mesma_altura_do_t_assenta_na_aba_e_nao_no_pilar():
    p, e, _v = planta(alt=0.60, **T_INV)
    com_pilares(p, e, 0.61)
    a, _b = da_v2(e)
    assert a.apoio == "V1" and a.desvio == pytest.approx(-0.21) and {ap.MOVER, ap.DENTE} == set(nomes(e))


def test_pilar_no_nivel_desta_viga_com_a_outra_mais_baixa_em_consolo():
    """O pilar termina em 41, no nível da V2 (fundo em 40); a V1, com o topo em 30, passa mais baixa e não chega ao topo dele."""
    p, e, _v = planta_baixa(0.30, alt=0.40)
    com_pilares(p, e, 0.41)
    a, _b = da_v2(e)
    assert a.apoio == "P3" and a.certo


def test_tres_vigas_empilhadas_no_pilar_cada_uma_na_de_baixo():
    """De baixo para cima: V1 (topo em 80), V5 (topo em 40, fundo em 79) e V2 (fundo em 39)."""
    p, e, _v = planta_baixa(0.80)
    e.pavimentos[1].vigas.append(el.Viga("V5", b=0.20, h=0.39, dfs=0.40, pontos=[(1.0, -3.0), (4.0, 0.0), (7.0, 3.0)]))
    com_pilares(p, e, 1.41)
    assert da_v2(e)[0].apoio == "V5" and da_v2(e)[0].certo
    assert [a.apoio for a in da_v2(e, "V5")] == ["V1"]


@pytest.mark.parametrize("alinhamento,exc", (("Face inferior", 0.05), ("Face superior", -0.05), ("Face superior", -0.20), ("Eixo", 0.15)))
def test_viga_de_apoio_afastada_da_ponta_nao_deixa_pedaco(alinhamento, exc):
    _p, e, _v = planta(alinhamento=alinhamento, excentricidade=exc, **T_INV)
    x, = pecas(e)
    assert x.comprimento == pytest.approx(5.76) and all(a.certo and a.ponta for a in da_v2(e))


@pytest.mark.parametrize("alt, baixo, topo", ((0.39, 0.40, 0.0), (0.29, 0.30, 0.41)))
def test_viga_vizinha_que_nao_chega_ao_topo_do_pilar_nao_recebe_esta(alt, baixo, topo):
    """A V1 desce abaixo do topo do pilar: para na face dele, em consolo. Não há V1 em cima do pilar para a V2 assentar."""
    p, e, _v = planta_baixa(baixo, alt=alt)
    com_pilares(p, e, topo)
    a, b = da_v2(e)
    assert (a.apoio, b.apoio) == ("P3", "P4") and not a.certo and not a.em_viga
    assert ap.mensagens([a])[0][0] == "PRE-14" and ap.MOVER in nomes(e)
