"""D-4280 (VI.11j9): a carga da viga sobre a sapata ou o bloco chega à verificação da fundação.

Oráculo à mão. Viga 20 × 50 de x = 0 a 6 entre os pilares P1 (50 × 20, com a fundação) e P2 (20 × 20), parede de 10 kN/m no eixo inteiro. A viga
deforma a partir de 0,825 − 0,3·0,50 = 0,675 m (D-4237), e no pilar toda viga deixa sem carga até 0,25 − 0,15 = 0,10 m. Faltam os 0,575 m entre
os dois: 10 · 0,575 = 5,75 kN no meio deles, x = 0,3875 m, com My = 5,75 · 0,3875 = 2,228 kN·m no P1.
Peso próprio: só a altura fora da fundação. Bloco de 0,40 m com o topo no da viga: sobram 0,10 m, 25 · 0,20 · 0,10 · 0,575 = 0,2875 kN.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import combinacoes as cm
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

BASE = [(-0.825, -0.625), (0.825, -0.625), (0.825, 0.625), (-0.825, 0.625)]
Q, BRACO = 5.75, 0.3875


def _pilar(ed, nome, x, y, b, h):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _acoes(fundacao="sapata", desnivel=0.0, pontos=((0.0, 0.0), (6.0, 0.0)), trecho=None, dois=False, y=0.0, **criterios):
    """({caso: {nome do pilar: Esforcos}}, snapshot) na base, com a parede de 10 kN/m na viga."""
    ed = Edificio("D-4280", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.50, 0.20)
    _pilar(ed, "P2", 6.0, 0.0, 0.20, 0.20)
    fund = ed.pavimentos[0]
    donos = [p1.id] + ([_pilar(ed, "P3", 0.6, 0.0, 0.20, 0.20).id] if dois else [])
    if fundacao == "sapata":
        fund.sapatas.append(el.Sapata("S1", origem=(0.0, 0.0), pilares=donos, altura=0.40, altura_borda=0.40, folga=0.05, desnivel_topo=desnivel,
                                      contorno=list(BASE)))
    elif fundacao == "bloco":
        fund.blocos.append(el.BlocoEstacas("B1", origem=(0.0, 0.0), pilares=donos, altura=0.40, contorno=list(BASE)))
    v = el.Viga("VA", b=0.20, h=0.50, pontos=[(x, yy + y) for x, yy in pontos])
    v.cargas = [el.CargaAplicada("Permanente", 10.0, trecho=trecho)] if trecho else [el.CargaAplicada("Permanente", 10.0)]
    fund.vigas.append(v)
    projeto = Projeto(edificios=[ed], criterios=[Criterio(k, c, "edifício", ed.id) for k, c in criterios.items()])
    snap = cg.carregar_portico(projeto, ed, portico.gerar(projeto, ed))
    assert not snap.erros
    nomes = {p.id: p.nome for p in ed.pilares}
    combs = [cm.CombinacaoAnalise(c, "característica", ((c, 1.0),)) for c in ("PP", "Permanente")]
    return {c: {nomes[p]: e for p, e in por.items()} for c, por in cm.acoes_na_fundacao(snap, cm.resolver_casos(snap), combs).items()}, snap


def _diferenca(caso="Permanente", **k):
    com, sem = _acoes(**k)[0][caso], _acoes(**k, cargas_viga_sobre_a_fundacao=False)[0][caso]
    return {p: (com[p].N - sem[p].N, com[p].Mx - sem[p].Mx, com[p].My - sem[p].My) for p in com}


@pytest.mark.parametrize("fundacao", ["sapata", "bloco"])
def test_a_parede_sobre_a_fundacao_chega_ao_apoio(fundacao):
    d = _diferenca(fundacao=fundacao)
    assert d["P1"] == pytest.approx((Q, 0.0, Q * BRACO), abs=1e-6)
    assert d["P2"] == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)


def test_a_carga_total_volta_a_ser_a_da_viga_apoiada_no_pilar():
    novo = _acoes()[0]["Permanente"]
    antes = _acoes(portico_trecho_rigido_no_bloco=0.0)[0]["Permanente"]
    assert sum(e.N for e in novo.values()) == pytest.approx(sum(e.N for e in antes.values()), abs=1e-6)


def test_a_viga_nao_muda_de_esforcos():
    com, sem = _acoes()[1], _acoes(cargas_viga_sobre_a_fundacao=False)[1]
    assert sorted((c.caso, c.q) for c in com.cargas) == sorted((c.caso, c.q) for c in sem.cargas)
    assert not sem.cargas_nodais and com.cargas_nodais


@pytest.mark.parametrize("fundacao, desnivel, fora", [("bloco", 0.0, 0.10), ("sapata", 0.0, 0.10), ("sapata", 0.20, 0.20)])
def test_o_peso_da_viga_so_pela_altura_fora_da_fundacao(fundacao, desnivel, fora):
    """Com a sapata 0,20 m rebaixada (de −0,20 a −0,60) a viga (de 0 a −0,50) tem 0,20 m fora. Na planta mais baixa ela segue na seção do
    pilar (D-4237), e não falta carga."""
    esperado = 25.0 * 0.20 * fora * 0.575 if not desnivel else 0.0
    assert _diferenca("PP", fundacao=fundacao, desnivel=desnivel)["P1"][0] == pytest.approx(esperado, abs=1e-6)


def test_viga_que_atravessa_a_fundacao_conta_dos_dois_lados():
    assert _diferenca(pontos=((-3.0, 0.0), (6.0, 0.0)))["P1"] == pytest.approx((2 * Q, 0.0, 0.0), abs=1e-6)


def test_viga_fora_do_centro_leva_os_dois_momentos():
    """Eixo em y = 0,30, fora da seção do pilar: os 0,675 m inteiros ficam sem carga, no meio x = 0,3375."""
    n = 10.0 * 0.675
    assert _diferenca(y=0.30)["P1"] == pytest.approx((n, -n * 0.30, n * 0.3375), abs=1e-6)


def test_viga_desenhada_ate_o_contorno_nao_ganha_carga_que_nao_existe():
    """A V23 da OBRA-8: a viga começa em x = 0,825; o trecho deformável, em 0,675. Nenhuma parede fica de fora."""
    assert _diferenca(pontos=((0.825, 0.0), (6.0, 0.0)))["P1"] == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)


def test_carga_em_trecho_ja_chegava_e_nao_dobra():
    assert _diferenca(trecho=(0.30, 5.0))["P1"] == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)


def test_sem_fundacao_lancada_nada_muda():
    assert not _acoes(fundacao="")[1].cargas_nodais


def test_dois_pilares_na_mesma_fundacao():
    """P3 (20 × 20) em x = 0,60: entre os pilares a viga deforma pela seção deles, e só falta o trecho depois do P3. A meia largura dele (0,10) é
    menor que 0,3·h, e a viga deformaria desde o centro: de 0,60 a 0,675 m, 0,75 kN."""
    d = _diferenca(fundacao="bloco", dois=True)
    assert sum(v[0] for v in d.values()) == pytest.approx(0.75, abs=1e-6)
