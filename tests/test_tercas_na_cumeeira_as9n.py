"""AS.9n (D-3588): uma terça de cada lado da cumeeira. Oráculos: contas à mão no próprio teste, no telhado de 12 m com 10 % (água de 6,0299 m)."""
import math
import re

import pytest

from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import H, PASSO, _das, _galpao, _por, _superiores, _tesoura

L = 6.0 * math.sqrt(1.01)                                    # a água, na inclinação


def _telhado(tesoura=(), **tercas):
    p, e = _galpao()
    t = _tesoura(e, **dict(tesoura))
    return p, e, t, _por(e, cj.TERCAS, base=_superiores(t), **{"cumeeira": cj.DUAS, **tercas})


def _linhas(e, tercas) -> list:
    """As terças do primeiro vão, em ordem de x."""
    return sorted((b for b in _das(e, tercas).values() if min(b.inicio[1], b.fim[1]) < 0.01), key=lambda b: b.inicio[0])


def test_posicao_e_carga_de_cada_terca():
    _p, e, _t, tr = _telhado()
    b = _linhas(e, tr)
    assert len(b) == 10 and len(tr.barras) == 30
    # nós a cada 1,50 m em planta; as duas de cima a 15 cm da cumeeira na inclinação
    recuo = 0.15 / math.sqrt(1.01)
    assert [x.inicio[0] for x in b] == pytest.approx([0, 1.5, 3, 4.5, 6 - recuo, 6 + recuo, 7.5, 9, 10.5, 12], abs=1e-6)
    alto = max(q[2] for x in _das(e, _t).values() if x.funcao == "Banzo" for q in (x.inicio, x.fim))
    assert b[4].inicio[2] == pytest.approx(alto - recuo * 0.1) == b[5].inicio[2]
    # faixas: meio painel de cada lado; na de cima, o que falta até a cumeeira. Telha e forro 0,10 na inclinação, sobrecarga 0,25 em planta
    painel = L / 4
    faixas = [painel / 2, painel, painel, (2 * painel - 0.15) / 2, (painel - 0.15) / 2 + 0.15]
    assert sum(faixas) == pytest.approx(L)
    assert [x.carga_permanente for x in b[:5]] == pytest.approx([0.10 * f for f in faixas], abs=1e-6)
    assert [x.carga_variavel for x in b[:5]] == pytest.approx([0.25 * f / math.sqrt(1.01) for f in faixas], abs=1e-6)
    assert [x.carga_permanente for x in b[5:]] == pytest.approx([0.10 * f for f in faixas[::-1]], abs=1e-6)


def test_a_reacao_do_portico_e_a_mesma_com_uma_e_com_duas():
    """A sobrecarga do telhado inteiro, 0,25 × 12 × 15, desce para os apoios nos dois casos."""
    from estructo.analitico.solver import snapshot as ss
    for quantas in (cj.UMA, cj.DUAS):
        p, e, _t, _tr = _telhado(cumeeira=quantas)
        snap = pdm.portico_resolvido(p, e)[0]
        assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]
        r = ss.resolver_snapshot(snap, "Variável")
        assert abs(sum(x[2] for x in r.reacoes.values())) == pytest.approx(0.25 * 12 * 3 * PASSO, rel=1e-3)


def test_no_arco_e_na_agua_so_nada_muda():
    for tesoura in ({"contorno": cj.ARCO}, {"contorno": cj.UMA_AGUA}):
        _p, e, _t, tr = _telhado(tesoura)
        _p, uma, _t, tr1 = _telhado(tesoura, cumeeira=cj.UMA)
        assert [x.inicio for x in _linhas(e, tr)] == [x.inicio for x in _linhas(uma, tr1)]


def test_por_espacamento_e_sem_lugar():
    _p, e, _t, tr = _telhado(posicao=cj.ESPACAMENTO, espacamento=1.5, da_cumeeira=0.20)
    assert _linhas(e, tr)[5].inicio[0] == pytest.approx(6 - 0.20 / math.sqrt(1.01))          # 6,03 m pedem cinco painéis: seis terças por água
    with pytest.raises(cm.ComandoRecusado, match="não cabem"):
        _telhado(posicao=cj.ESPACAMENTO, espacamento=0.5, da_cumeeira=0.45)


def test_correntes_retas_entre_as_duas():
    """Quatro painéis por água em três vãos, com uma linha: três retas, uma escora e duas inclinadas em cada água, e mais uma reta de uma terça à outra."""
    _p, e, _t, tr = _telhado()
    b = _das(e, _por(e, cj.CORRENTES, base=[next(iter(tr.barras.values()))]))
    assert len(b) == 3 * (2 * (3 + 1 + 2) + 1)
    entre = [x for x in b.values() if x.inicio[0] < 6 < x.fim[0] or x.fim[0] < 6 < x.inicio[0]]
    assert len(entre) == 3 and all(x.comprimento == pytest.approx(0.30 / math.sqrt(1.01), abs=1e-5) and x.perfil == 'L 1.3/4" × 1/8"' for x in entre)


def test_a_cota_curta_nao_encosta_na_da_outra_agua():
    from tests.test_prancha_telhamento_as9b import _docs
    p, e, _t, tr = _telhado()
    _por(e, cj.COBRIR, base=list(tr.barras.values()))
    x = sorted(o.anotacao.pontos[0][0] for o in _docs(p, e)["Detalhes do telhamento - TL1"].objetos
               if o.anotacao is not None and (o.anotacao.tipo, o.anotacao.texto) == ("Texto", "150"))
    # os meios dos dois números ficam a mais do que a largura de um (três algarismos de 2 mm, uns 4,5 mm); os trechos ficam a 3,75 mm (150 mm em 1:40)
    assert len(x) == 2 and x[1] - x[0] > 5.5 * 0.005 * 2


@pytest.mark.parametrize("antes, depois", [(cj.UMA, cj.DUAS), (cj.DUAS, cj.UMA)])
def test_o_x_da_cobertura_vai_ate_a_terca_de_cima(antes, depois):
    """A terça de cima de cada água faz de escora: o X acaba nela, também quando as terças mudam depois dele, e as barras são as mesmas."""
    from dataclasses import replace
    recuo = {cj.UMA: 0.0, cj.DUAS: 0.15 / math.sqrt(1.01)}

    def altos():
        cc = _das(e, next(c for c in e.conjuntos_metalicos if c.tipo == cj.COBERTURA))
        return {b.id for b in cc.values()}, sorted({round(min((p[0] for p in (b.inicio, b.fim)), key=lambda x: abs(x - 6)), 4) for b in cc.values()
                                                    if min(abs(p[0] - 6) for p in (b.inicio, b.fim)) < 0.5})
    _p, e, t, tr = _telhado(cumeeira=antes)
    _por(e, cj.COBERTURA, base=_superiores(t))
    ids, x = altos()
    assert x == pytest.approx(sorted({6 - recuo[antes], 6 + recuo[antes]}), abs=1e-4)
    cm.aplicar(e, cj.lancar(e, replace(tr, parametros={**tr.parametros, "cumeeira": depois})))
    assert altos() == (ids, pytest.approx(sorted({6 - recuo[depois], 6 + recuo[depois]}), abs=1e-4))


def _de_alma_cheia(e, perfil: str = "W 310 × 38,7") -> list[str]:
    for k in range(4):
        for x in (0.0, 12.0):
            e.barras_metalicas.append(bm.BarraMetalica(f"B{len(e.barras_metalicas) + 1}", inicio=(x, k * PASSO, H), fim=(6.0, k * PASSO, H + 0.6), perfil=perfil,
                                                       funcao="Viga de cobertura"))
    return [b.id for b in e.barras_metalicas[:2]]


@pytest.mark.parametrize("trelica", [True, False])
def test_a_verificacao_nao_piora_com_duas(trelica):
    """O X e a mão-francesa prendem na terça de cima, e o trecho de 15 cm até a cumeeira não é painel de travamento (a rigidez pedida cresce com 1/Lb: sairia
    dez vezes maior). O aproveitamento de cada tipo de peça não passa de 10 % acima do de uma terça só (15 % na corrente), e os avisos são os mesmos."""
    from estructo.aco import verificacao_edificio as ve
    r, avisos = {}, {}
    for quantas in (cj.UMA, cj.DUAS):
        p, e = _galpao()
        base = _superiores(_tesoura(e, banzo_superior="U 200 × 75 × 4,75", banzo_inferior="U 200 × 75 × 4,75")) if trelica else _de_alma_cheia(e)
        tr = _por(e, cj.TERCAS, base=base, cumeeira=quantas, **({} if trelica else {"posicao": cj.ESPACAMENTO, "espacamento": 1.6}))
        e.vento.v0, e.vento.cobertura, e.vento.paredes = 35.0, True, True
        _por(e, cj.COBERTURA, base=base, perfil="TQ 60 × 2,00")
        _por(e, cj.CORRENTES, base=list(tr.barras.values()))
        _por(e, cj.MAOS, base=base)
        lido = ve.verificar(p, e, pdm.portico_resolvido(p, e))
        r[quantas] = {}
        for x in lido.perfis:
            r[quantas][x.tipo] = max(r[quantas].get(x.tipo, 0.0), x.aproveitamento)
        avisos[quantas] = [re.sub(r"(no nó da emenda: ).*?…", r"\1", a) for a in lido.avisos]        # o nome da corrente muda com a terça de que ela sai
    assert avisos[cj.UMA] == avisos[cj.DUAS] and set(r[cj.UMA]) == set(r[cj.DUAS])
    for tipo, antes in r[cj.UMA].items():
        # o último painel encurta de 1,51 para 1,36 m e a corrente inclinada, com 2,50 m de base, deita: a força dela sobe com 1/sen, 8 %, e a flexão do peso junto
        assert r[cj.DUAS][tipo] <= (1.15 if tipo == bm.CORRENTE else 1.10) * antes, tipo


def test_na_viga_de_altura_variavel_o_trecho_da_cumeeira_conta_inteiro(monkeypatch):
    """A viga que afina até a cumeeira não tem seção depois da ponta: os trechos param nela, e o que passa entra só no Lb. A
    mão-francesa fica na terça de cima de uma das vigas, a 15 cm da cumeeira, e é o único ponto seguro das duas: os 15 cm somam-se aos 6,03 m da outra."""
    from estructo.aco import altura_variavel as av
    from estructo.aco import verificacao_edificio as ve
    p, e = _galpao()
    base = _de_alma_cheia(e, "IV 500/300 × 150 × 6,3 × 9,5")
    tr = _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS, posicao=cj.ESPACAMENTO, espacamento=1.6)
    _por(e, cj.COBERTURA, base=base, perfil="TQ 60 × 2,00")
    _por(e, cj.CORRENTES, base=list(tr.barras.values()))
    _por(e, cj.MAOS, base=base)
    vistos, conta = [], av.verificar

    def espia(*a, **k):
        vistos.append((k["trechos"], k["destravados"]))
        return conta(*a, **k)
    monkeypatch.setattr(av, "verificar", espia)
    vigas = [x for x in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis if x.tipo == "Viga de cobertura"]
    assert len(vigas) == len(vistos) == 8 and all(x.verificado for x in vigas)
    inteira, ponta = 6 * math.sqrt(1.01), 0.15
    achados = sorted((len(trechos), tuple(round(v, 3) for par in trechos for v in par), {q: round(v, 3) for q, v in lb.items()}) for trechos, lb in vistos)
    com, sem = round(inteira - ponta, 3), round(inteira, 3)
    lb = round(inteira + ponta, 3)
    assert achados == [(1, (0.0, sem), {0: lb})] * 4 + [(2, (0.0, com, com, sem), {1: lb})] * 4


def test_uma_mao_francesa_na_cumeeira():
    _p, e, _t, _tr = _telhado()
    base = [_t.barras[k] for k in _t.barras if k.startswith("1|BS")]
    b = _das(e, _por(e, cj.MAOS, base=base, cada=2))
    # por pórtico: a 1ª e a 3ª terça de cada água e uma só das duas de cima
    xs = sorted({round(x.fim[0], 2) for x in b.values() if x.funcao == bm.MAO})
    assert [x for x in xs if 5 < x < 7] == [pytest.approx(5.85, abs=0.01)]


def test_a_telha_ganha_lugar_para_o_parafuso():
    from tests.test_prancha_telhamento_as9b import _docs, _textos
    avisos = {}
    for quantas in (cj.UMA, cj.DUAS):
        p, e, _t, tr = _telhado(cumeeira=quantas)
        _por(e, cj.COBRIR, base=list(tr.barras.values()))
        textos = " ".join(_textos(_docs(p, e)["Detalhes do telhamento - TL1"]))
        avisos[quantas] = "na cumeeira a telha acaba" in textos
    assert avisos == {cj.UMA: True, cj.DUAS: False}


def test_macro_gravada_antes_fica_com_uma():
    p, _e, _t, tr = _telhado()

    def lida():
        macro = next(c for c in de_dicionario(para_dicionario(p)).edificios[0].conjuntos_metalicos if c.tipo == cj.TERCAS)
        return macro.parametros["cumeeira"], macro.parametros["aberta"]
    assert lida() == (cj.DUAS, cj.PARA_A_CUMEEIRA)
    del tr.parametros["cumeeira"], tr.parametros["aberta"]   # como a macro gravada antes da AS.9n
    assert lida() == (cj.UMA, cj.MESMO_LADO)


def _vigas(*pontos, porticos: int = 4):
    """Pórticos de alma cheia pelos (x, z) dados."""
    p, e = _galpao()
    for k in range(porticos):
        for (a, za), (b, zb) in zip(pontos, pontos[1:]):
            e.barras_metalicas.append(bm.BarraMetalica(f"B{len(e.barras_metalicas) + 1}", inicio=(a, k * PASSO, za), fim=(b, k * PASSO, zb), perfil="W 310 × 38,7",
                                                       funcao="Viga de cobertura"))
    return p, e, [b.id for b in e.barras_metalicas[:len(pontos) - 1]]


@pytest.mark.parametrize("de_la", [0.2, 0.5])
def test_aguas_diferentes(de_la):
    """Água de 8 m a 10 % e outra mais inclinada: as duas terças de cima ficam em cotas diferentes, e cada coisa continua na sua água."""
    vao = 8 + 0.8 / de_la
    _p, e, base = _vigas((0.0, H), (8.0, H + 0.8), (vao, H))
    tr = _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS, posicao=cj.ESPACAMENTO, espacamento=0.8)
    por_x = _linhas(e, tr)
    la, ca = 0.15 / math.sqrt(1 + de_la ** 2), 0.15 / math.sqrt(1.01)
    assert abs(por_x[-1].inicio[0] - vao) < 1e-6 and any(abs(b.inicio[0] - 8 - la) < 1e-5 for b in por_x)
    lc = _das(e, _por(e, cj.CORRENTES, base=list(tr.barras.values())))
    # nenhuma inclinada nem escora passa de uma água para a outra; entre as duas terças, uma reta por vão
    entre = [b for b in lc.values() if min(b.inicio[0], b.fim[0]) < 8 - 1e-6 and max(b.inicio[0], b.fim[0]) > 8 + 1e-6]
    assert len(entre) == 3 and all(b.perfil == 'L 1.3/4" × 1/8"' and sorted((b.inicio[0], b.fim[0])) == pytest.approx([8 - ca, 8 + la], abs=1e-5) for b in entre)
    assert sum(b.perfil == "TQ 50 × 2,00" for b in lc.values()) == 3 * 2 * 3               # em cada vão e água, uma escora e duas inclinadas
    maos = _das(e, _por(e, cj.MAOS, base=base, cada=50))
    assert len([x for x in {round(max(b.inicio, b.fim, key=lambda q: q[2])[0], 2) for b in maos.values()} if abs(x - 8) < 1]) == 1
    telha = _por(e, cj.COBRIR, base=list(tr.barras.values()), inferior=0.0, lateral=0.0)
    from estructo.modelo import fechamentos as fc
    areas = sorted(f.regiao.area for f in fc.paginar(e, telha).faces)
    assert areas == pytest.approx(sorted([3 * PASSO * 8 * math.sqrt(1.01), 3 * PASSO * 0.8 / de_la * math.sqrt(1 + de_la ** 2)]), rel=1e-4)


@pytest.mark.parametrize("paineis", [2, 4])
def test_na_alma_cheia_o_x_acaba_nas_tercas(paineis):
    """Terças a 1,5 m em planta: com dois ou quatro painéis, o X e as escoras caem nelas, e a escora em cima de uma terça não entra."""
    _p, e, base = _vigas((0.0, H), (6.0, H + 0.6), (12.0, H))
    tr = _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS, posicao=cj.ESPACAMENTO, espacamento=1.6)
    de = {round(b.inicio[0], 4) for b in _das(e, tr).values()}
    cc = _das(e, _por(e, cj.COBERTURA, base=base, paineis=paineis, escoras=True))
    assert {round(q[0], 4) for b in cc.values() for q in (b.inicio, b.fim)} <= de and not [b for b in cc.values() if b.funcao == "Barra"]


@pytest.mark.parametrize("recuo", [0.15, 0.45])
def test_comprimento_destravado_vai_de_uma_agua_a_outra(recuo):
    """Uma mão-francesa só na cumeeira, na primeira água. O banzo inferior da segunda vai do último ponto seguro dela, a um painel da ponta (1,5075 m), até essa
    mão: 1,5075 + o recuo. Na viga de alma cheia com X de um painel, a mesa de baixo vai do beiral até lá: 6,0299 + o recuo."""
    from estructo.aco import verificacao_edificio as ve
    p, e = _galpao()
    base = _superiores(_tesoura(e, inferior=cj.PARALELO, banzo_superior="U 200 × 75 × 4,75", banzo_inferior="U 200 × 75 × 4,75"))
    _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS, da_cumeeira=recuo)
    _por(e, cj.COBERTURA, base=base, perfil="TQ 60 × 2,00", paineis=4)
    _por(e, cj.MAOS, base=base, cada=1)
    lido = {x.nome: x for x in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert lido["TS1.2-BI2"].flambagem[1] == pytest.approx(L / 4 + recuo, abs=2e-3)
    assert not any("BI2" in a for a in ve.verificar(p, e, pdm.portico_resolvido(p, e)).avisos)
    p, e = _galpao()
    base = _de_alma_cheia(e)
    _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS, da_cumeeira=recuo, posicao=cj.ESPACAMENTO, espacamento=1.6)
    _por(e, cj.COBERTURA, base=base, perfil="TQ 60 × 2,00", paineis=1)
    _por(e, cj.MAOS, base=base, cada=1)
    lido = {x.nome: x for x in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert lido["B4"].destravado == pytest.approx(L + recuo, abs=2e-3)


@pytest.mark.parametrize("paineis,x", [(2, [0, 3, 5.8507]), (4, [0, 1.5, 3, 4.4254, 5.8507])])
def test_mais_paineis_do_que_tercas(paineis, x):
    """Terças a 3 m: os painéis a mais dividem os espaços entre elas, e nenhum corte cai a poucos centímetros de uma terça."""
    _p, e, base = _vigas((0.0, H), (6.0, H + 0.6), (12.0, H))
    _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS, posicao=cj.ESPACAMENTO, espacamento=3.2)
    cc = _das(e, _por(e, cj.COBERTURA, base=base, paineis=paineis, escoras=True))
    assert sorted({round(q[0], 4) for b in cc.values() for q in (b.inicio, b.fim) if q[0] < 6}) == pytest.approx(x, abs=1e-3)
    assert sorted({round(b.inicio[0], 4) for b in cc.values() if b.funcao == "Barra" and b.inicio[0] < 6}) == pytest.approx(x[1::2] if paineis == 4 else [], abs=1e-3)


def test_trecho_comum_e_verificado_nas_duas_aguas():
    """Águas de 6,5 e 5,5 m sem mão-francesa: a mesa de baixo só está segura nos beirais, 12,07 m nas duas vigas, e a menor, de perfil mais fraco, não passa.
    O Cb sai do diagrama das duas, e desenhar a segunda água do beiral para o alto não muda nada."""
    from estructo.aco import verificacao_edificio as ve

    def lido(ao_contrario, perfis, giro=0.0):
        p, e, base = _vigas((0.0, H), (6.5, H + 0.65), (12.0, H))
        for k, b in enumerate(e.barras_metalicas):
            b.perfil, b.angulo = perfis[k % 2], giro * (k % 2)
            if ao_contrario and k % 2:
                b.inicio, b.fim = b.fim, b.inicio
        _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS, posicao=cj.ESPACAMENTO, espacamento=1.6, permanente=0.5, variavel=1.0)
        e.vento.v0, e.vento.cobertura, e.vento.paredes = 35.0, True, True
        _por(e, cj.COBERTURA, base=base, paineis=1)
        return {x.nome: x for x in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}

    um, outro, girada = (lido(x, ("W 360 × 91,0", "HP 250 × 62,0"), giro) for x, giro in ((False, 0.0), (True, 0.0), (False, math.pi)))
    comum = math.hypot(6.5, 0.65) + math.hypot(5.5, 0.65)
    for nome in ("B3", "B4"):
        assert um[nome].destravado == pytest.approx(comum, abs=1e-3) and um[nome].flambagem[1] == pytest.approx(comum, abs=1e-3)
        assert outro[nome].aproveitamento == pytest.approx(um[nome].aproveitamento, rel=1e-3)
        assert girada[nome].aproveitamento == pytest.approx(um[nome].aproveitamento, rel=1e-3)
    assert um["B4"].aproveitamento > 1.0 > um["B3"].aproveitamento
    # os momentos das duas águas nos quartos do trecho dão Cb 1,20 (o da ponta repetido daria 1,05 e 107,7 kN·m); na FLT o resistente cresce com ele
    flexao = next(v for v in um["B4"].verificacoes if "Mx" in v.nome)
    assert flexao.solicitante == pytest.approx(138.7, abs=0.2) and flexao.resistente == pytest.approx(107.7 * 1.20 / 1.05, abs=0.2)


def _aberto_para(e, b) -> float:
    """+1 se as pontas dos enrijecedores, as únicas quinas do Ue 200 × 75 × 25 a menos de 80 mm do meio da altura, estão do lado de x maior."""
    from estructo.geometria import solidos_metalicos as sm
    (x0, _y, z0), subida = b.inicio, math.copysign(0.1, -1 if b.inicio[0] > L else 1) / math.sqrt(1.01)
    cima = (-subida, abs(subida) * 10)
    das_pontas = {round((x - x0) * cima[1] - (z - z0) * cima[0], 4) for q in sm.da_barra(e, b) for x, _y, z in q.vertices
                  if abs((x - x0) * cima[0] + (z - z0) * cima[1]) < 0.08}
    assert das_pontas and len({v > 0 for v in das_pontas}) == 1
    return math.copysign(1.0, das_pontas.pop())


@pytest.mark.parametrize("ao_contrario", [False, True])
def test_tercas_simetricas_abertas_para_a_cumeeira(ao_contrario):
    """Pedido do Rodrigo em 26/12/2026: as duas águas são o espelho uma da outra. Vale também com os pórticos numerados do fundo para a frente."""
    _p, e = _galpao()
    base = _superiores(_tesoura(e))
    if ao_contrario:
        for b in e.barras_metalicas:
            b.inicio, b.fim = ((x, 15.0 - y, z) for x, y, z in (b.inicio, b.fim))
    tr = _por(e, cj.TERCAS, base=base, cumeeira=cj.DUAS)
    for b in _das(e, tr).values():
        assert _aberto_para(e, b) == (1.0 if b.inicio[0] < L else -1.0)


def test_todas_para_o_mesmo_lado():
    _p, e = _galpao()
    tr = _por(e, cj.TERCAS, base=_superiores(_tesoura(e)), cumeeira=cj.DUAS, aberta=cj.MESMO_LADO)
    assert len({_aberto_para(e, b) for b in _das(e, tr).values()}) == 1


def test_transpasse_da_terca_virada_fica_no_mesmo_portico():
    """Transpasses de 0,60 m, 0,80 m no segundo pórtico e no penúltimo, e balanço de 0,50 m: a abscissa se conta da ponta em que o perfil começa."""
    _p, e = _galpao()
    tr = _por(e, cj.TERCAS, base=_superiores(_tesoura(e)), cumeeira=cj.DUAS, apoio=cj.COM_TRANSPASSE, transpasse=0.6, transpasse_extremo=0.8, balanco=0.5)
    for b in _das(e, tr).values():
        sentido = 1 if b.fim[1] > b.inicio[1] else -1
        assert sorted(round(b.inicio[1] + sentido * s, 6) for s, _a, _d in b.transpasses) == [5.0, 10.0]
    assert {b.fim[1] > b.inicio[1] for b in _das(e, tr).values()} == {True, False}


def test_na_planta_as_duas_cotas_curtas_da_cumeeira_nao_se_encostam():
    from estructo.aplicacoes import metalica_desenho as md
    p, e, _t, tr = _telhado()
    _por(e, cj.COBRIR, base=list(tr.barras.values()))
    folha = next(d for d in md.documentos(e, p.criterios)[0] if d.nome.startswith("Planta de telhamento"))
    xs = sorted(o.anotacao.pontos[0][0] for o in folha.objetos if o.anotacao is not None and o.anotacao.texto == "150")
    assert len(xs) == 2 and xs[1] - xs[0] > 0.3              # m na folha em 1:50: o número tem 5,4 mm de papel
