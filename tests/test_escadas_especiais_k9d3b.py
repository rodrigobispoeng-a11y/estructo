"""K.9d3b (D-2727): o detalhe das armaduras das escadas especiais. Oráculo: a forma de uma barra de cada família montada à
mão a partir da geometria (nos comentários), ℓb da NBR 6118 9.4.2.4 calculado aqui, e as barras contadas nas verificações."""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_especial_desenho as des
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di

P = dict(largura=1.2, piso=0.28, espelho=0.17)
ESCADAS = {"Helicoidal": an.EscadaEspecial("Helicoidal", espessura=0.18, degraus=18, raio=2.0, **P),
           "Em L": an.EscadaEspecial("Em L", espessura=0.15, degraus=9, degraus_2=9, **P),
           "Em U": an.EscadaEspecial("Em U", espessura=0.15, degraus=9, degraus_2=9, patamar=1.2, vao_central=0.2, **P),
           "Balanço": an.EscadaEspecial("Balanço", espessura=0.12, degraus=16, viga_b=0.2, viga_h=0.4, **P),
           "Viga central": an.EscadaEspecial("Viga central", espessura=0.12, degraus=16, viga_b=0.2, viga_h=0.4, **P)}
TG, U = 17 / 28, math.hypot(1, 17 / 28)
_feitas: dict = {}


def armacao(tipo) -> ea.Armacao:
    if tipo not in _feitas:
        _feitas[tipo] = ea.armar(di.dimensionar(ESCADAS[tipo]))
    return _feitas[tipo]


def _lb(fi):
    """cm: φ/4·fyd/fbd, com fbd = 2,25·fctd, C25, CA-50 e boa aderência; a obra mede em cm inteiros, para cima."""
    return math.ceil(fi / 40 * (500 / 1.15) / (2.25 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4))


def _barra(arm, vista, familia):
    return next(b for b in arm.barras if b.vista == vista and b.familia == familia)


def _trechos(b):
    return [100 * math.dist(p, q) for p, q in zip(b.pontos, b.pontos[1:])]


def test_barra_de_baixo_do_primeiro_lance_a_mao():
    """Em U, 1º lance: gancho e reta no apoio do pé, a rampa, e em cima a barra passa direto pela quina reentrante até a face
    de cima do patamar (18.2.3), onde anda o que falta de ℓb."""
    arm = armacao("Em U")
    b, r = _barra(arm, "Lance 1", "inferior"), arm.resultado
    fi, est, d2 = b.bitola / 10, r.malha("Lance 1", 2, "inferior").bitola / 10, r.malha("Patamar", 2, "superior").bitola / 10
    a = 2.5 + est + fi / 2                                     # eixo da barra à face de baixo da laje inclinada
    z0 = -(15 - a) * U                                         # cota do eixo na face do apoio (o piso do pé é 0)
    z1 = 153 - (2.5 + max(est, d2) + fi / 2)                   # por baixo das barras de cima da outra direção
    s1 = (z1 - z0) / TG
    quina = 252 + 15 * (U - 1) / TG                            # a quina de baixo da laje, onde ℓb começa
    assert z1 < 153 - 2.5 - d2 - fi / 2 + 1e-9
    perna, reta, rampa, no_patamar = _trechos(b)
    assert reta == pytest.approx(30 - 2.5 - fi / 2 - 3, abs=0.01)
    # o apoio tem 60 cm e a reta fica nos 30 cm de cima: má aderência (9.3.1), vale 0,7; a perna, vertical, vale inteira
    assert -z0 < 30
    assert perna == pytest.approx(max(_lb(b.bitola) - 0.7 * reta, 10 * fi), abs=0.01)
    assert rampa == pytest.approx(s1 * U, abs=0.01)
    assert no_patamar == pytest.approx(max(_lb(b.bitola) - (s1 - quina) * U, 10 * fi), abs=0.01)
    assert b.comprimento_cm == sum(math.ceil(x - 1e-6) for x in (perna, reta, rampa, no_patamar))


@pytest.mark.parametrize("tipo", ["Helicoidal", "Em L", "Em U", "Balanço", "Viga central"])
def test_ancoragem_em_todos_os_apoios(tipo):
    """Em cada ponta que entra num apoio, 0,7·reta (nos 30 cm de cima; os apoios têm 60 e 90 cm) + perna ≥ ℓb."""
    arm = armacao(tipo)
    L = {ln.nome: ln for ln in ea.lances(arm.escada)} if tipo not in an.COM_VIGA else {}
    n = 0
    for b in arm.barras:
        if b.vista not in ("Lance", "Lance 1", "Lance 2", "Viga") or b.familia == "estribo":
            continue
        ln = L.get(b.vista)
        t = _trechos(b)
        pe, topo = not b.familia.endswith(" topo"), not b.familia.endswith(" pé")                 # as curtas só têm uma das pontas
        for ponta, reta, z, piso, apoio in ((t[0], t[1], b.pontos[1][1], 0.0, pe and not (ln and ln.patamar_antes)),
                                            (t[-1], t[-2], b.pontos[-2][1], arm.escada.espelho * arm.escada.degraus if not ln else ln.H,
                                             topo and not (ln and ln.patamar_depois))):
            if apoio:
                n += 1
                assert (0.7 if piso - z < 0.30 else 1.0) * reta + ponta >= _lb(b.bitola) - 0.01, (b.vista, b.familia)
    assert n >= 4


@pytest.mark.parametrize("vao", [0.15, 0.40, 0.50])
def test_barras_do_patamar_do_u_com_cobrimento_na_borda_do_lance(vao):
    """O vão central muda onde a malha do patamar cai; quem entra no lance tem 2,5 cm até a borda dele."""
    r = armacao("Em U").resultado
    arm = ea.armar(dataclasses.replace(r, escada=dataclasses.replace(r.escada, vao_central=vao)))
    for b in arm.da_vista("Patamar"):
        folga = 0.025 + b.bitola / 2000 - 1e-9
        for v in b.posicoes:
            if b.familia.endswith("Lance 1"):
                assert 0.6 - v >= folga
            if b.familia.endswith("Lance 2"):
                assert v - (0.6 + vao) >= folga


def test_patamar_curto_e_recusado():
    """Patamar de 30 cm: 26 cm de reta e 7 de gancho não chegam a ℓb da barra de cima (38 cm com ø10)."""
    r = armacao("Em U").resultado
    malhas = [dataclasses.replace(m, bitola=10.0) if (m.trecho, m.direcao, m.face) == ("Lance 1", 1, "superior") else m for m in r.malhas]
    with pytest.raises(ea.SemArranjo, match="patamar"):
        ea.armar(dataclasses.replace(r, malhas=malhas, escada=dataclasses.replace(r.escada, patamar=0.30)))


def test_dobra_fora_do_patamar_e_recusada():
    """h = 24 cm e patamar de 30 cm: a barra de baixo só chega à face de cima ≈ 8 cm depois da borda livre."""
    r = armacao("Em U").resultado
    with pytest.raises(ea.SemArranjo, match="não dobra"):
        ea.armar(dataclasses.replace(r, escada=dataclasses.replace(r.escada, espessura=0.24, patamar=0.30)))


def test_barra_livre_do_patamar_e_estribo_a_mao():
    """Em U, patamar na direção 2: 2,60 m entre bordas livres, com um gancho da altura da laje em cada ponta."""
    arm = armacao("Em U")
    b = next(x for x in arm.da_vista("Patamar") if x.familia == "inferior" and x.direcao == 2)
    fi = b.bitola / 10
    assert _trechos(b) == pytest.approx([15 - 2 * (2.5 + fi / 2), 260 - 5 - fi, 15 - 2 * (2.5 + fi / 2)], abs=0.01)
    assert b.quantidade == 1 + math.ceil((120 - 5 - fi) / (100 * b.espacamento) - 1e-9)


@pytest.mark.parametrize("tipo", ["Em L", "Em U", "Helicoidal"])
def test_barras_cobrem_o_calculo(tipo):
    """Para cada malha: o espaçamento do cálculo, da borda à borda, e as barras a mais das bordas."""
    arm = armacao(tipo)
    r, e = arm.resultado, arm.escada
    for x in r.malhas:
        lance = x.trecho in an.SECIONAVEIS
        if lance and x.direcao == 2:
            est = _barra(arm, x.trecho, "estribo")
            assert (est.bitola, est.espacamento) == (x.bitola, x.espacamento)
            continue
        bs = [b for b in arm.da_vista(x.trecho) if b.direcao == x.direcao and b.face == x.face]
        if x.corte:                                           # em cima, junto de cada ponta do lance que pede as barras curtas
            pontas = [p for p, v in (("pé", x.corte[0]), ("topo", 1 - x.corte[1])) if v > 0]
            ponta = lambda b: b.familia.split()[-1]
            assert {ponta(b) for b in bs} & {"pé", "topo"} == set(pontas)
            bs = [b for b in bs if ponta(b) not in ("pé", "topo") or ponta(b) == pontas[0]]
        malha = [b for b in bs if b.espacamento]
        assert {(b.bitola, b.espacamento) for b in malha} == {(x.bitola, x.espacamento * x.passo)}
        larg = e.largura if lance or tipo == "Em L" or x.direcao == 2 else 2 * e.largura + e.vao_central
        pos = sorted(v for b in malha for v in b.posicoes)
        assert len(pos) == sum(b.quantidade for b in malha)
        assert max(q - p for p, q in zip(pos, pos[1:])) <= x.espacamento + 1e-9
        assert larg - (pos[-1] - pos[0]) <= 2 * (0.025 + 0.0125 + x.bitola / 2000) + 1e-9
        assert sum(b.quantidade for b in bs if not b.espacamento) == sum(x.extras)


def _dentro(p, q, e, ln, c, fi):
    """O trecho p-q fica dentro da laje de altura vertical h·u na rampa, com cobrimento, longe dos apoios e do patamar."""
    for k in range(21):
        s, z = (a + (b - a) * k / 20 for a, b in zip(p, q))
        if 0.02 < s < ln.L - 0.02:
            cima, baixo = (s * ln.tg - z) / ln.u, (z - s * ln.tg + e.espessura * ln.u) / ln.u
            if min(cima, baixo) < c + fi / 2000 - 1e-6:
                return False
    return True


@pytest.mark.parametrize("tipo", ["Em L", "Em U"])
def test_barras_dos_lances_dentro_do_concreto_com_cobrimento(tipo):
    arm = armacao(tipo)
    c = arm.resultado.parametros.cobrimento
    for ln in ea.lances(arm.escada):
        for b in arm.da_vista(ln.nome):
            if b.familia == "estribo":
                continue
            longo = max(zip(b.pontos, b.pontos[1:]), key=lambda s: math.dist(*s))
            assert _dentro(*longo, arm.escada, ln, c, b.bitola), b.familia
            for s, z in b.pontos:                             # nos apoios e no patamar, longe das faces
                piso = 0.0 if s < ln.L / 2 else ln.H
                fora = s < 0 or s > ln.L
                assert not fora or z <= piso - c - b.bitola / 2000 + 1e-6
                tam_i, tam_f = ln.patamar_antes or arm.apoio.largura, ln.patamar_depois or arm.apoio.largura
                assert -tam_i + c + b.bitola / 2000 - 1e-6 <= s <= ln.L + tam_f - c - b.bitola / 2000 + 1e-6


def test_patamar_do_l_ancora_no_lance():
    """Barra de baixo do patamar que segue pela face de baixo do 2º lance (quina que não é reentrante): anda ℓb depois da
    quina de baixo da laje."""
    arm = armacao("Em L")
    b = next(x for x in arm.da_vista("Patamar") if x.familia == "inferior Lance 2")
    assert _trechos(b)[-1] == pytest.approx(max(_lb(b.bitola), b.bitola), abs=0.01)
    ultimo, anterior = b.pontos[-1], b.pontos[-2]
    assert (ultimo[1] - anterior[1]) / (ultimo[0] - anterior[0]) == pytest.approx(TG)


def test_helicoidal_comprimento_na_borda():
    """Comprimento na borda de fora pelo da hélice daquele raio, mais as partes dos apoios."""
    arm = armacao("Helicoidal")
    b = _barra(arm, "Lance", "inferior")
    ang = 18 * 0.28 / 2.0
    helice = lambda y: 100 * math.hypot((2.0 + y) * ang, 18 * 0.17)
    nos_apoios = sum(math.ceil(v - 1e-6) for v in _trechos(b)[:2] + _trechos(b)[-2:])
    assert b.faixa_cm[1] - b.faixa_cm[0] == pytest.approx(helice(max(b.posicoes)) - helice(min(b.posicoes)), abs=1.0)
    assert b.faixa_cm[0] >= helice(min(b.posicoes)) + nos_apoios - 2
    est = _barra(arm, "Lance", "estribo")
    fora = math.hypot(2.6 * ang, 18 * 0.17)
    assert (est.quantidade - 1) * est.espacamento >= fora - 2 * ea.RECUO_ESTRIBO - 1e-6


@pytest.mark.parametrize("tipo", ["Balanço", "Viga central"])
def test_viga_e_degrau_cobrem_o_calculo(tipo):
    arm = armacao(tipo)
    v, dg = arm.resultado.viga, arm.resultado.degrau
    soma = lambda vista, face: sum(b.quantidade for b in arm.da_vista(vista) if b.face == face and b.direcao == 1)
    assert (soma("Viga", "inferior"), soma("Viga", "superior")) == (v.n_inf, v.n_sup)
    est = _barra(arm, "Viga", "estribo")
    vao = 16 * 0.28 * U
    assert est.espacamento * 100 == pytest.approx(v.estribos.s)
    assert (est.quantidade - 1) * est.espacamento >= vao - 2 * ea.RECUO_ESTRIBO - 1e-6
    sup = _barra(arm, "Degrau", "degrau superior")
    assert (sup.bitola, sup.quantidade) == (dg.bitola, 16 * dg.n)
    if tipo == "Balanço":                                     # atravessa a viga (má aderência) e desce, ℓb da face do engaste
        reta, perna = _trechos(sup)
        assert 0.7 * (reta - 120 + 2.5) + perna >= _lb(sup.bitola)
        x0 = 100 * min(p[0] for p in sup.pontos)              # a perna passa por dentro das barras da viga, sem bater
        for b in arm.da_vista("Viga"):
            if b.familia in ("viga superior", "viga inferior"):
                assert min(abs(x0 - 100 * y) for y in b.posicoes) >= (b.bitola + sup.bitola) / 20 - 1e-6


@pytest.mark.parametrize("tipo", list(ESCADAS))
def test_desenho_completo_sem_textos_sobrepostos(tipo):
    from estructo.desenho.colisao_textos import colisoes
    arm = armacao(tipo)
    doc = des.documento(arm)
    assert not colisoes(doc)
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert {f.marca: f.quantidade for f in ferros} == {b.marca: b.quantidade for b in arm.barras}
    assert len(ferros) == len(arm.barras)                     # cada barra tem um texto completo, uma vez só
    assert {f.marca: f.comprimento_cm for f in ferros} == {b.marca: b.comprimento_cm for b in arm.barras}


def test_recusa_vira_sem_arranjo():
    r = dataclasses.replace(armacao("Em U").resultado, recusas=["Lance 1: não atende"])
    with pytest.raises(ea.SemArranjo, match="não atende"):
        ea.armar(r)


# --------------------------------------------------------------------------------------------------------------- janela
def test_janela_dimensiona_e_exporta(qtbot, tmp_path):
    from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
    j = JanelaEscadasEspeciais(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    j.escolher_tipo("Balanço")
    with pytest.raises(ea.SemArranjo, match="Dimensionar"):
        j.documentos_do_detalhe()
    assert j.dimensionar()
    v = j.tabelas["Verificações"]
    assert v.rowCount() > 6 and {v.item(i, 4).text() for i in range(v.rowCount())} == {"Atende"}
    assert "atendem" in j.estado.texto.text() and j.vista_detalhe is not None and j.avisos.count() == 1
    j.exportador.exportar_dxf(str(tmp_path / "e.dxf"))
    j.exportador.exportar_pdf(str(tmp_path / "e.pdf"))
    assert (tmp_path / "e.dxf").stat().st_size > 10_000 and (tmp_path / "e.pdf").stat().st_size > 5_000
    # um dado só das armaduras tira o detalhe e mantém os esforços; um da escada tira os dois
    j.cobrimento.setValue(0.03)
    assert j.documento is None and j.casos is not None and v.rowCount() == 0 and "F6" in j.estado.texto.text()
    j.largura.setValue(1.1)
    assert j.casos is None
    # sem arranjo possível: a recusa aparece, sem detalhe
    j.largura.setValue(1.2)
    j.viga_h.setValue(0.25)
    j.dimensionar()
    assert j.documento is None and j.estado.nao_atende
    assert "Não atende" in {v.item(i, 4).text() for i in range(v.rowCount())}
