"""FR.2c2: arranque do pilar em bloco ou sapata com mais de 2 m de altura (procedimento França 9300, D-1162).

Regra, com as nossas palavras (o material França não vem para o repositório): o arranque vai até o fundo da fundação;
se ela passa de 2 m de altura, parte das barras vai até o fundo e parte entra só 40φ. HIPÓTESE (D-1162): os 4 cantos
até o fundo e as intermediárias alternadas (⌊(n − 4)/2⌋ curtas; no circular ⌊n/2⌋), a entrada curta reta, sem gancho,
nunca menor que ℓb,nec da barra comprimida.

Oráculo à mão (NBR 6118:2023, 8.2.5, 9.3.2.1, 9.4.2.4, 9.4.2.5; CA-50, fyd = 500/1,15 = 434,78 MPa, boa aderência,
η1 = 2,25, η2 = η3 = 1):
- φ16 em C25: fctk,inf = 0,7·0,3·25^(2/3) = 1,7955; fctd = 1,7955/1,4 = 1,2825; fbd = 2,25·1,2825 = 2,8856;
  ℓb = (16/4)·434,78/2,8856 = 602,7 mm (≥ 25φ = 400); 40φ = 640 mm → máx = 64,0 cm → 65 cm (de 5 em 5).
- φ16 em C20: fctd = 0,21·20^(2/3)/1,4 = 1,1052; fbd = 2,4867; ℓb = 4·434,78/2,4867 = 699,4 mm > 640 → 70 cm.
- φ12,5 em C30: ℓb = 417,0 mm < 40φ = 500 mm → 50 cm.
"""
from __future__ import annotations

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from estructo.pilares import armacao as ar

FYD = 500.0 / 1.15


def _lb_mm(fck, phi):
    fctd = 0.7 * 0.3 * fck ** (2.0 / 3.0) / 1.4
    return max(phi / 4.0 * FYD / (2.25 * fctd), 25.0 * phi)


def _cinco(cm):
    return int(math.ceil(cm / 5.0 - 1e-9) * 5)


@pytest.mark.norma("NBR 6118", "9.4.2.5")
@pytest.mark.parametrize(("fck", "phi", "esperado"), [(25.0, 16.0, 65), (20.0, 16.0, 70), (30.0, 12.5, 50)])
def test_entrada_curta_40phi_nunca_menor_que_lb(fck, phi, esperado):
    assert _cinco(max(40 * phi, _lb_mm(fck, phi)) / 10.0) == esperado
    assert ar.entrada_curta_cm(fck, phi) == esperado


@pytest.mark.propriedade
@settings(max_examples=60, deadline=None)
@given(fck=st.sampled_from([20.0, 25.0, 30.0, 35.0, 40.0, 50.0]), phi=st.sampled_from([10.0, 12.5, 16.0, 20.0, 25.0]),
       nx=st.integers(2, 6), ny=st.integers(2, 6))
def test_propriedade_entrada_e_metade_no_fundo(fck, phi, nx, ny):
    e = ar.entrada_curta_cm(fck, phi)
    assert e % 5 == 0 and e >= 40 * phi / 10 - 1e-9 and e >= _lb_mm(fck, phi) / 10 - 1e-9 and e - 5 < max(
        40 * phi / 10, _lb_mm(fck, phi) / 10)
    n = 2 * nx + 2 * ny - 4
    la = ar.LanceArmacao("T", 0.0, 3.0, 0.20 + 0.05 * nx, 0.20 + 0.05 * ny, n, phi, 5.0, 0.15, arranjo=(nx, ny))
    curtas = ar.barras_curtas(la)
    assert n - curtas >= n / 2 and n - curtas >= 4                 # cantos e pelo menos metade até o fundo
    pts = [(x, y) for x, y in ((i / (nx - 1), 0.0) for i in range(nx))] + \
          [(i / (nx - 1), 1.0) for i in range(nx)] + [(0.0, j / (ny - 1)) for j in range(1, ny - 1)] + \
          [(1.0, j / (ny - 1)) for j in range(1, ny - 1)]
    cantos = [k for k, (x, y) in enumerate(pts) if x in (0.0, 1.0) and y in (0.0, 1.0)]
    grupo = ar.grupo_curto(pts, cantos)
    assert len(grupo) == curtas and not grupo & set(cantos)


def _lance(n=8, arranjo=(3, 3), forma="retangular", **kw):
    b, h = (0.40, 0.40) if forma == "circular" else (0.25, 0.50)
    return ar.LanceArmacao("Térreo", 0.0, 3.0, b, h, n, 16.0, 5.0, 0.15,
                           arranjo=None if forma == "circular" else arranjo, forma=forma, **kw)


def _armar(lances=None, **kw):
    base = {"fck": 25.0, "cobrimento": 0.03, "prolongamento_topo": 0.50, "fim_no_topo": True,
            "embutimento_arranque": 2.45, "arranque_junto": True, "estribos_traspasse": ar.TRASPASSE_CONSTANTE}
    base.update(kw)
    return ar.armar_pilar(lances or [_lance()], **base)


def _arranques(arm):
    return sorted(((p.comprimento_cm, p.quantidade, p.curto, p.medidas_cm) for p in arm.posicoes
                   if p.tipo == "arranque"), reverse=True)


def test_parte_ate_o_fundo_e_parte_40phi():
    # à mão: lance único de 3,00 m, fim no topo: 300 − 3 = 297. Bloco 2,50 m, embutimento 245 cm.
    # Até o fundo: gancho 20 + 245 + 297 = 562 (os 4 cantos e 2 intermediárias); curtas: 65 + 297 = 362 (2 barras)
    arm = _armar(arranque_curto_cm=65)
    assert _arranques(arm) == [(562, 6, False, ()), (362, 2, True, (65,))]
    assert arm.arranque_curto_cm == 65
    # sem a regra: todas até o fundo
    assert _arranques(_armar()) == [(562, 8, False, ())]


def test_quantas_curtas_pela_forma():
    assert ar.barras_curtas(_lance(4, (2, 2))) == 0           # só os cantos: todas até o fundo
    assert ar.barras_curtas(_lance(6, (2, 3))) == 1
    assert ar.barras_curtas(_lance(12, (4, 4))) == 4
    assert ar.barras_curtas(_lance(6, forma="circular")) == 3
    assert _arranques(_armar([_lance(4, (2, 2))], arranque_curto_cm=65)) == [(562, 4, False, ())]


def test_nao_aplica_com_tracao_tirante_ou_entrada_maior_que_o_bloco():
    assert len(_arranques(_armar([_lance(tracionadas=True)], arranque_curto_cm=65))) == 1
    assert len(_arranques(_armar(arranque_curto_cm=65, traspasse_2lb=True))) == 1       # FR.2c1: 2·ℓb = tração
    assert len(_arranques(_armar(arranque_curto_cm=245))) == 1                           # não é mais curta
    with pytest.raises(ValueError):
        _armar(arranque_curto_cm=-5)


def test_arranque_separado_curto_mais_traspasse():
    # separado: até o fundo 20 + 245 + ℓ0c (φ16, C25: ℓb,nec = 60,3 cm e 40φ = 64 cm → 65) = 330; curtas 65 + 65 = 130
    arm = _armar(arranque_junto=False, arranque_curto_cm=65, traspasse_escritorio=True)
    l0 = ar.traspasse_compressao_cm(25.0, 16.0)
    assert l0 == 65
    assert _arranques(arm) == [(20 + 245 + l0, 6, False, ()), (65 + l0, 2, True, (65,))]


def _dados(arm, lances):
    from estructo.aplicacoes.pilar_desenho import dados_da_aplicacao, de_dados
    d = dados_da_aplicacao("P1", lances, arm, [la.arranjo for la in lances], nivel_base="Fundação",
                           cobrimento=0.03, aco="CA-50", aco_estribo="CA-60", embutimento_arranque=2.45)
    return de_dados(d)


def test_dados_e_3d_com_o_grupo_curto():
    from estructo.colisao import colocacao as co
    lances = [_lance()]
    arm = _armar(lances, arranque_curto_cm=65)
    dados = _dados(arm, lances)
    assert dados["armacao"].arranque_curto_cm == 65
    longs = [b for b in co.barras_pilar(dados)[0] if b.papel == "longitudinal"]
    pes = sorted(round(min(p[2] for p in b.pontos), 3) for b in longs)
    # à mão: 6 do fundo do embutimento (−2,45) e 2 a −0,65; as curtas são retas (2 pontos), as do fundo com o gancho
    assert pes == [-2.45] * 6 + [-0.65] * 2
    curtas = [b for b in longs if min(p[2] for p in b.pontos) > -1.0]
    assert all(len(b.pontos) == 2 for b in curtas)
    # as curtas não são cantos: em x = 0 (meio das faces de 25 cm) ou em y = 0 (meio das faces de 50 cm)
    assert all(abs(b.pontos[0][0]) < 1e-6 or abs(b.pontos[0][1]) < 1e-6 for b in curtas)
    # todas chegam ao mesmo topo: 3,00 − 0,03 = 2,97
    assert {round(max(p[2] for p in b.pontos), 3) for b in longs} == {2.97}


@pytest.mark.parametrize("junto", [True, False])
def test_desenho_sem_sobreposicao_com_o_grupo_curto(junto):
    from estructo.aplicacoes import pilar_detalhe as pdt
    lances = [_lance()]
    arm = _armar(lances, arranque_curto_cm=65, arranque_junto=junto)
    docs = pdt.documentos("P1", lances, arm, nivel_base="Fundação", cobrimento=0.03,
                          arranjos=[la.arranjo for la in lances])
    assert docs
    for d in docs:
        assert pdt.sobreposicoes(d) == []
    # a cota «65» do grupo curto está no desenho
    textos = [o.anotacao.texto for d in docs for o in d.objetos if o.anotacao is not None]
    assert "65" in textos and "245" in textos


# ------------------------------------------------------------------------------------------ no edifício-modelo
@pytest.fixture(scope="module")
def exemplo():
    from tools.exemplo_3d import projeto_exemplo
    pr = projeto_exemplo()
    return pr, pr.edificios[0]


def test_modelo_pilar_sobre_bloco_alto(exemplo):
    from estructo.aplicacoes import pilares_do_modelo as pm
    _pr, e = exemplo
    p4 = next(p for p in e.pilares if p.nome == "P4")          # P4 sobre bloco de estacas
    bloco = pm.fundacao_do_pilar(e, p4)
    assert bloco is not None
    original = bloco.altura
    try:
        bloco.altura = 1.20
        assert pm.arranque_curto_cm(e, p4, 30.0, 16.0, None) == 0                  # bloco baixo
        bloco.altura = 2.50
        fck_bloco = bloco.fck
        # à mão: bloco C20, pilar C30, φ16 → ℓb no C20 = 69,9 cm > 40φ = 64 → 70 cm (o fck do bloco governa)
        bloco.fck = 20.0
        assert pm.arranque_curto_cm(e, p4, 30.0, 16.0, None) == 70
        # bloco C30, pilar C25 → o do pilar governa: 65 cm
        bloco.fck = 30.0
        assert pm.arranque_curto_cm(e, p4, 25.0, 16.0, None) == 65
        bloco.fck = fck_bloco
        fck = min(30.0, float(bloco.fck if bloco.fck is not None else e.fck_fundacoes))
        assert pm.arranque_curto_cm(e, p4, 30.0, 16.0, {"arranque_bloco_alto": "Todas até o fundo"}) == 0
        assert pm.arranque_curto_cm(e, p4, 30.0, 16.0, {"arranque_bloco_alto_altura": 3.0}) == 0
        lances, _arr, _nb, _cob, arm = pm.armar(e, p4)
        n_curtas = ar.barras_curtas(lances[0])
        curtas = [p for p in arm.posicoes if p.tipo == "arranque" and p.curto]
        assert sum(p.quantidade for p in curtas) == n_curtas
        if n_curtas:
            assert arm.arranque_curto_cm == ar.entrada_curta_cm(fck, lances[0].bitola_mm)
    finally:
        bloco.altura = original


def test_criterios_chegam_pelas_opcoes(exemplo):
    from estructo.aplicacoes import pilares_do_modelo as pm
    pr, e = exemplo
    op = pm.opcoes_de_arranque(pr, e)
    assert (op["arranque_bloco_alto"], op["arranque_bloco_alto_altura"]) == ("Pelo procedimento França", 2.0)


@pytest.mark.parametrize("junto", [True, False])
def test_desenho_da_prancha_modelo_com_o_grupo_curto(junto):
    # o modelo antigo (pilar_desenho): o grupo curto sem gancho, com a cota «65» da entrada curta
    from estructo.aplicacoes import pilar_desenho as pdz
    lances = [_lance()]
    arm = _armar(lances, arranque_curto_cm=65, arranque_junto=junto)
    doc = pdz.documento("P1", lances, arm, nivel_base="Fundação", cobrimento=0.03)
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    n2 = next(p.numero for p in arm.posicoes if p.curto)
    (curto,) = [f for f in ferros if f.marca == n2]
    assert len(curto.pontos) == 2 and curto.pontos[0][1] == pytest.approx(-0.65)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "65" in textos and "245" in textos
