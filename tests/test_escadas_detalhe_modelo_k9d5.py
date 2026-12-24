"""K.9d5 (D-2802): «Gerar detalhamento» arma as escadas em L, em U e helicoidal do modelo.

Edifício do teste: Térreo em 3,00 m e Superior em 5,88 m, vigas 20 × 50. Escada em L, b = 1,20, h = 0,15, 16 espelhos de 18 cm e
pisos de 28 cm, pé no eixo da V3 (x = 0) em (0; 1), partindo para +x. Cada lance tem 8 × 0,28 = 2,24 m: a chegada fica em
x = 2,24 + 0,60 = 2,84 e y = 1 + 0,60 + 2,24 = 3,84, no eixo da V7. A viga de 20 cm com a ponta no eixo entra 10 cm no lance.

A barra na mão, num lance de inclinação 3:4 (espelho 21, piso 28: tg = 0,75, 1/cos = 1,25), h = 0,15, barra ø10 a 3 cm da face:
- embaixo, na vertical do piso: −(0,15 − 0,03) × 1,25 = −0,15 na ponta, e −0,15 + 0,10 × 0,75 = −0,075 na face da viga;
- reta na viga de 20 cm: 20 − 2,5 (cobrimento) − 0,5 (meio ø) − 3 (recuo da de baixo) = 14 cm, até x = 0,10 − 0,14 = −0,04;
- a barra fica a 50 − 7,5 = 42,5 cm do fundo da viga de 50 (> 30: má aderência): a reta vale 0,7 × 14 = 9,8 cm;
- com ℓb = 37,7 cm (C25, ø10: fbd = 2,25 × 1,2825 = 2,886 MPa; 2,5 × 434,78 / 2,886), a perna leva 37,7 − 9,8 = 27,9 cm.
"""
import copy
import math
from dataclasses import astuple
from types import SimpleNamespace as NS

import numpy as np
import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_especial_modelo as em
from estructo.concreto.secao import elu
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el

INCLINADA = True                 # o critério padrão: as cargas na área inclinada dos lances (D-1676)
V20 = ea.Apoio(0.20, 0.50, 0.10)
LANCE = ea.Lance("Lance", 8, 0.28, 0.21, 0.15)


def _caso(espelhado=False, **k):
    """Só a escada em L; `espelhado`: o edifício todo refletido em y, com a escada virando à direita."""
    ed = Edificio("Exemplo", "Residencial", pavimentos=[
        Pavimento("Térreo", 3.0, 2.88, "Tipo"), Pavimento("Superior", 5.88, 2.88, "Tipo")])
    ter, sup = ed.pavimentos

    def y(pontos):
        return [(float(a), float(-b if espelhado else b)) for a, b in pontos]
    ter.vigas.append(el.Viga("V3", id="V3", b=0.20, h=0.50, pontos=y([(0, 0), (0, 5)])))
    sup.vigas.append(el.Viga("V7", id="V7", b=0.20, h=0.50, pontos=y([(0, 3.84), (5, 3.84)])))
    e = el.Escada(**{**dict(nome="E1", id="E1", tipo="Em L", pontos=y([(0, 1), (1, 1)]), giro="Direita" if espelhado else "Esquerda",
                            largura=1.20, espessura=0.15, espelho=0.18, piso=0.28, desnivel_inicio=2.88, desnivel_fim=0.0,
                            cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", 3.0, "uso")],
                            apoios=[el.ApoioEscada("V3", "Viga", "Início"), el.ApoioEscada("V7", "Viga", "Fim")]), **k})
    sup.escadas.append(e)
    return Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]), ed, sup, e


@pytest.fixture(scope="module")
def gerado():
    proj, ed, sup, e = _caso()
    r = dtl.detalhar(proj, ed, tipos=("escadas",))
    cm.aplicar(ed, r.diferenca)
    return proj, ed, sup, e, r


# ------------------------------------------------------------------------------------------------------------- apoios
def test_apoios_medidos_na_linha_do_lance():
    _p, ed, sup, e = _caso()
    for extremo, nome in (("Início", "V3"), ("Fim", "V7")):
        ap, motivo = em.apoio_da_ponta(ed, sup, e, extremo)
        assert not motivo and (ap.nome, ap.laje, ap.corta) == (nome, False, False)
        assert (ap.largura, ap.altura, ap.dentro, ap.rebaixo) == pytest.approx((0.20, 0.50, 0.10, 0.0))
    # topo da viga 20 cm abaixo do piso: o fundo do lance ali está a 0,15 × √(1 + (18/28)²) = 17,8 cm e passa por cima dela
    ed.pavimentos[0].vigas[0].dfs = 0.20
    assert em.apoio_da_ponta(ed, sup, e, "Início") == (None, "o lance passa por cima de V3 no pé")
    # a viga 5 cm para trás do eixo e 8 cm abaixo do piso: entra só 5 cm no lance
    v = ed.pavimentos[0].vigas[0]
    v.pontos, v.dfs = [(-0.05, 0.0), (-0.05, 5.0)], 0.08
    ap, _m = em.apoio_da_ponta(ed, sup, e, "Início")
    assert (ap.largura, ap.dentro, ap.rebaixo) == pytest.approx((0.20, 0.05, 0.08))


def test_apoio_em_laje_e_ponta_sem_apoio():
    _p, ed, sup, e = _caso()
    ed.pavimentos[0].lajes.append(el.Laje("L1", id="L1", contorno=[(-3.0, 0.0), (0.0, 0.0), (0.0, 5.0), (-3.0, 5.0)], espessura=0.12))
    e.apoios[0] = el.ApoioEscada("L1", "Laje", "Início")
    ap, _m = em.apoio_da_ponta(ed, sup, e, "Início")
    assert ap.laje and (ap.nome, ap.altura, ap.dentro) == ("L1", 0.12, 0.0) and ap.largura == pytest.approx(em.LAJE_MAXIMA)
    ed.pavimentos[0].lajes[0].contorno = [(-3.0, 0.0), (6.0, 0.0), (6.0, 5.0), (-3.0, 5.0)]           # a do andar todo, sob o lance
    assert em.apoio_da_ponta(ed, sup, e, "Início")[0] == ap
    # sem apoio, ou com a viga longe da ponta: a viga padrão, com aviso
    e.apoios = [el.ApoioEscada("V3", "Viga", "Início")]
    ed.pavimentos[0].vigas[0].pontos = [(-0.5, 0.0), (-0.5, 5.0)]
    pe, topo, avisos = em.apoios(ed, sup, e)
    assert pe == topo == ea.APOIO_LAJE
    assert "o pé não encosta em V3" in avisos[0] and "o topo está sem apoio lançado" in avisos[1]


def test_viga_com_a_face_de_fora_na_ponta():
    _p, ed, sup, e = _caso()
    ed.pavimentos[0].vigas[0].pontos = [(0.10, 0.0), (0.10, 5.0)]
    ap, motivo = em.apoio_da_ponta(ed, sup, e, "Início")
    assert not motivo and (ap.largura, ap.dentro) == pytest.approx((0.20, 0.20))


@pytest.mark.parametrize("pontos, motivo", [
    ([(0.0, 0.95), (0.0, 5.0)], "V3 não recebe a largura toda"),          # 65 dos 120 cm do lance (y de 0,40 a 1,60)
    ([(-1.0, 0.0), (1.0, 2.0)], "V3 não chega na perpendicular"),         # a 45°, com sobra dos dois lados
    ([(-3.0, 1.0), (3.0, 1.0)], "V3 não recebe a largura toda")])         # no eixo do lance
def test_apoio_que_nao_recebe_o_lance_inteiro(pontos, motivo):
    _p, ed, sup, e = _caso()
    v = ed.pavimentos[0].vigas[0]
    v.pontos = pontos
    if "perpendicular" in motivo:                                         # 5 graus: a face anda 1,10 × tg 5° = 9,6 cm
        t = math.tan(math.radians(5))
        v.pontos = [(-t, 0.0), (t, 2.0)]
    ap, porque = em.apoio_da_ponta(ed, sup, e, "Início")
    assert ap is None and motivo in porque


def test_viga_larga_ao_longo_do_lance_e_pilar():
    _p, ed, sup, e = _caso()
    v = ed.pavimentos[0].vigas[0]
    v.b, v.pontos = 1.40, [(-3.0, 1.0), (3.0, 1.0)]
    ap, porque = em.apoio_da_ponta(ed, sup, e, "Início")
    assert ap is None and "V3 corre ao longo do lance" in porque
    # duas vigas em seguida recebem juntas a largura do lance
    ed.pavimentos[0].vigas[:] = [el.Viga("V3", id="V3", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 1.1)]),
                                 el.Viga("V4", id="V4", b=0.20, h=0.40, pontos=[(0.0, 1.1), (0.0, 5.0)])]
    e.apoios.append(el.ApoioEscada("V4", "Viga", "Início"))
    ap, _m = em.apoio_da_ponta(ed, sup, e, "Início")
    assert (ap.nome, ap.altura, ap.largura) == ("V3, V4", 0.40, pytest.approx(0.20))
    # pilar de 20 × 40 sob o lance de 1,20: só um terço das barras teria onde ancorar
    p = el.Pilar("P1", id="P1", x=0.0, y=1.0, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=sup.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    assert {(la.b, la.h) for la in p.lances} == {(0.20, 0.40)}
    ed.pilares.append(p)
    e.apoios = [el.ApoioEscada("P1", "Pilar", "Início")]
    ap, porque = em.apoio_da_ponta(ed, sup, e, "Início")
    assert ap is None and "P1 não recebe a largura toda" in porque


# ------------------------------------------------------------------------------------------------------------- barras
def test_barra_de_baixo_na_viga_a_mao():
    pts = ea.barra_do_lance(LANCE, "inferior", 0.03, 0.03, 10.0, 0.377, (V20, V20), 0.025)
    assert np.array(pts[:3]) == pytest.approx(np.array([(-0.04, -0.354), (-0.04, -0.075), (0.10, -0.075)]))
    # em cima da viga de chegada: a face em s = 2,24 − 0,10, z = −0,15 + 2,14 × 0,75 = 1,455, a 0,225 do piso (1,68)
    assert np.array(pts[3:5]) == pytest.approx(np.array([(2.14, 1.455), (2.28, 1.455)]))


def test_viga_rebaixada_a_mao():
    # topo da viga 10 cm abaixo do piso. A de cima (−0,0375 na ponta) só entraria embaixo dele 12 cm depois de o lance acabar: ela
    # dobra para baixo a 2,5 + 0,5 = 3 cm da ponta do lance, em z = −0,0375 + 0,03 × 0,75 = −0,015, e os 37,7 cm contam do topo da viga
    baixa = ea.Apoio(0.40, 0.55, 0.10, 0.10)
    pts = ea.barra_do_lance(LANCE, "superior", 0.03, 0.03, 10.0, 0.377, (baixa, V20), 0.025)
    assert np.array(pts[:2]) == pytest.approx(np.array([(0.03, -0.10 - 0.377), (0.03, -0.015)]))
    # viga-faixa de 50 × 25 no eixo do topo: na face dela (s = 1,99) a de baixo está em −0,15 + 1,99 × 0,75 = 1,3425, abaixo do fundo
    # (1,43): segue a rampa até 1,43 + 0,03 = 1,46, em s = 1,61 / 0,75 = 2,1467, e vai até 2,24 + 0,25 − 0,06 = 2,43
    pts = ea.barra_do_lance(LANCE, "inferior", 0.03, 0.03, 10.0, 0.377, (V20, ea.Apoio(0.50, 0.25, 0.25)), 0.025)
    assert np.array(pts[3:5]) == pytest.approx(np.array([(1.61 / 0.75, 1.46), (2.43, 1.46)]))
    # viga que não entra no lance, ou baixa demais para a perna: não há onde ancorar
    for ap in (ea.Apoio(0.40, 0.55, 0.0, 0.10), ea.Apoio(0.40, 0.39, 0.10, 0.10)):
        with pytest.raises(ea.SemArranjo):
            ea.barra_do_lance(LANCE, "superior", 0.03, 0.03, 10.0, 0.377, (ap, V20), 0.025)


def _concreto(ln, pe, topo):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from estructo.aplicacoes import escada_especial_desenho as des
    partes = [ea.perfil(ln), des._apoio(0.0, -1, 0.0, pe), des._apoio(ln.L, 1, ln.H, topo)]
    dq = ea.quina_da_laje(ln, topo) if topo.laje else 0.0
    if dq > 0:                                             # o fundo do lance segue até o da laje
        z = ln.H - ln.h * ln.u
        partes.append([(ln.L, z), (ln.L + dq, z + dq * ln.tg), (ln.L, z + dq * ln.tg)])
    return unary_union([Polygon(p).buffer(1e-6) for p in partes])


@pytest.mark.parametrize("espelho", [0.18, 0.21])
def test_nenhuma_barra_sai_do_concreto(espelho):
    """Viga no eixo, pela face, para dentro e rebaixada, e laje, no pé e no topo: o eixo da barra fica a 2,5 cm ou mais da face, ou ela é
    recusada. E passa da ponta do lance, ou da quina de baixo, pelo menos ℓb quando o apoio é laje."""
    from shapely.geometry import LineString
    ln = ea.Lance("Lance", 8, 0.28, espelho, 0.15)
    casos = [ea.Apoio(b, h, dentro, reb) for b in (0.20, 0.30, 0.50) for h in (0.25, 0.30, 0.40, 0.50, 0.60)
             for dentro in (0.0, b / 2, b) for reb in (0.0, 0.05, 0.10, 0.15)]
    casos += [ea.Apoio(1.5, h, rebaixo=reb, laje=True) for h in (0.12, 0.25) for reb in (0.0, 0.02, 0.05, 0.10, 0.15)]
    outro, feitas = ea.Apoio(0.40, 0.90), 0
    for ap in casos:
        for face in ("inferior", "superior"):
            for apoios in ((ap, outro), (outro, ap)):
                try:
                    pts = ea.barra_do_lance(ln, face, 0.03, 0.03, 10.0, 0.377, apoios, 0.025)
                except ea.SemArranjo:
                    continue
                feitas += 1
                barra = LineString(pts)
                assert barra.within(_concreto(ln, *apoios).buffer(-0.0248)), (ap, face, apoios[0] is ap, pts)
                if ap.laje:
                    no_topo = apoios[1] is ap
                    ini = ln.L + (max(ea.quina_da_laje(ln, ap), 0.0) if face == "inferior" else 0.0) if no_topo else 0.0
                    p = pts[::-1] if no_topo else pts
                    fora = [(x, z) for x, z in p if (x > ini if no_topo else x < ini)]
                    depois = p[len(fora)]
                    corta = depois if fora[-1][0] == depois[0] else tuple(
                        a + (b - a) * (ini - fora[-1][0]) / (depois[0] - fora[-1][0]) for a, b in zip(fora[-1], depois))
                    assert LineString([*fora, corta]).length >= 0.377 - 1e-6, (ap, face, no_topo, pts)
    assert feitas > 250


def test_barra_na_laje_a_mao():
    laje = ea.Apoio(1.50, 0.12, laje=True)
    # em cima, no topo: z = 1,68 − 0,03 = 1,65; a rampa (−0,0375 + 0,75·s) chega lá em s = 2,25; ℓb de 37,7 cm depois da dobra
    pts = ea.barra_do_lance(LANCE, "superior", 0.03, 0.03, 10.0, 0.377, (laje, laje), 0.025)
    assert np.array(pts[-2:]) == pytest.approx(np.array([(2.25, 1.65), (2.627, 1.65)]))
    # o fundo do lance (0,15 × 1,25 = 18,75 cm abaixo do piso) encontra o da laje de 12 cm: 6,75 / 0,75 = 9 cm depois da ponta
    assert ea.quina_da_laje(LANCE, laje) == pytest.approx(0.09)


def test_ancoragem_necessaria_so_onde_a_inteira_nao_cabe():
    # viga de 20 × 30: com ℓb = 37,7 a perna de 27,9 desce a −0,354 e passa do fundo (−0,30 + 0,025); com 20 cm: 20 − 9,8 = 10,2
    baixa, alta, usadas = ea.Apoio(0.20, 0.30, 0.10, nome="V9"), ea.Apoio(0.20, 0.90, 0.10), []
    with pytest.raises(ea.SemArranjo):
        ea.barra_do_lance(LANCE, "inferior", 0.03, 0.03, 10.0, 0.45, (baixa, V20), 0.025)
    pts = ea.barra_do_lance(LANCE, "inferior", 0.03, 0.03, 10.0, 0.45, (baixa, alta), 0.025, lb_nec=(0.24, 0.24), usadas=usadas)
    # a barra está a 22,5 cm do fundo, a menos de 30: boa aderência, perna 24 − 14 = 10 cm (o mínimo, 10ø)
    assert pts[0] == pytest.approx((-0.04, -0.175)) and usadas == ["V9"]


def test_lb_necessario_a_mao():
    # filas 2, 3, 6, 3, 1 cm²/m; 10 % do lance no apoio: contam a 1ª e a 2ª fila (3,0). VSd = 11,6 kN/m: 1,5 × 11,6 / 43,478 = 0,4
    r = NS(necessarias={("Lance", "inferior"): [2.0, 3.0, 6.0, 3.0, 1.0], ("Lance", "superior"): [2.0, 3.0, 6.0, 3.0, 1.0]},
           cortantes=[NS(trecho="Lance", direcao=1, vsd=11.594)], parametros=di.Parametros(fyk=500.0))
    assert di.as_no_apoio(r, "Lance", "inferior", False, 0.10) == pytest.approx(3.4, rel=1e-3)
    assert di.as_no_apoio(r, "Lance", "superior", False, 0.10) == pytest.approx(3.0)
    assert di.as_no_apoio(r, "Lance", "inferior", True, 0.0) == pytest.approx(2.0)      # 1 + 0,4 < 6/3 (18.3.2.4 c)
    arm = NS(resultado=r, dentro=lambda ln: (0.224, 0.0))
    malha = NS(face="inferior", area=8.5)
    # 3,4 / 8,5 = 0,4 → 0,4 ℓb; no topo 2 / 8,5 = 0,235 < 0,3: vale 0,3 ℓb
    assert ea._lb_nec(arm, LANCE, malha, 10.0, 0.40) == pytest.approx((0.16, 0.12), rel=1e-3)


# ----------------------------------------------------------------------------------------------------------- cálculo
def test_envoltoria_da_secao_da_o_mesmo_que_ponto_a_ponto():
    e = an.EscadaEspecial("Em L", 1.2, 0.15, 0.28, 0.18, 8, degraus_2=8)
    par = di.Parametros()
    inf = di.Malha("Lance 1", 1, "inferior", 10.0, 0.10, 0, (0, 0), 0, (1, 1), 10.0)
    sup = di.Malha("Lance 1", 1, "superior", 8.0, 0.125, 0, (0, 0), 0, (0, 0), 8.0)
    secao = di.secao_do_lance(e, par, inf, sup, 6.3)
    rng, vistos = np.random.default_rng(7), set()
    for nivel in (0.5, 0.75, 0.9, 1.0):
        for _ in range(4):
            v = rng.normal(size=(14, 3))
            v /= np.linalg.norm(v, axis=1)[:, None]
            pontos = [tuple(p) for p in v * np.array([250.0, 45.0, 150.0]) * nivel]
            exato = all(elu.aproveitamento_n_constante(secao, -n, m, ml) <= 1.0 for n, m, ml in pontos)
            assert di._resiste(secao, list(pontos)) == exato
            vistos.add(exato)
    assert vistos == {True, False}


def test_bitola_menor_quando_a_grossa_nao_ancora(monkeypatch):
    def malha(fi):
        return NS(bitola=fi, bitola_extra=fi, extras=(0, 0))
    feitos = []

    def dimensionar(_e, par):
        feitos.append(par.bitola_max)
        return di.Resultado(None, par, [malha(par.bitola_max)])

    def armar(r, _pe, _topo):
        if r.malhas[0].bitola > 8.0:
            raise ea.SemArranjo(f"ø{r.malhas[0].bitola:g} não cabe")
        return NS(avisos=[])
    monkeypatch.setattr(em, "dimensionar", dimensionar)
    monkeypatch.setattr(ea, "armar", armar)
    r, arm, motivo = em.armar(di.Resultado(None, di.Parametros(), [malha(12.5)]), V20, V20)
    assert feitos == [10.0, 8.0] and r.parametros.bitola_max == 8.0 and motivo == "ø12.5 não cabe" and "até ø8" in arm.avisos[0]
    r, arm, motivo = em.armar(di.Resultado(None, di.Parametros(), recusas=["Lance: nenhuma armadura atende"]), V20, V20)
    assert arm is None and motivo == "Lance: nenhuma armadura atende"


# ----------------------------------------------------------------------------------------------------- detalhamento
def test_gerar_detalhamento_arma_e_repete_igual(gerado):
    proj, ed, _sup, e, r = gerado
    (doc,) = ed.documentos
    assert r.novos == ["E1"] and doc.nome == "E1" and doc.pavimento_id == _sup.id
    app = doc.aplicacao
    assert (app["tipo"], app["escada_id"]) == ("escada_especial", e.id)
    assert (app["dados"]["pe"]["nome"], app["dados"]["topo"]["nome"]) == ("V3", "V7")
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert [t.altura_texto for t in textos if t.texto == "E1"] == [4.0]                    # título de 4 mm
    assert {"V3", "V7"} <= {t.texto for t in textos}
    from estructo.desenho import colisao_textos as ct
    assert not ct.colisoes(doc)
    # toda armadura adotada cobre a necessária; os espaçamentos da bitola limitada chegam a 7,5 cm
    for v in app["verificacoes"]:
        assert v["solicitante"] <= v["resistente"] * 1.001 or v["grandeza"].startswith("flecha"), v
    antes = em._dimensionado.cache_info().misses
    r2 = dtl.detalhar(proj, ed, tipos=("escadas",))
    assert r2.diferenca.vazia and r2.iguais == ["E1"] and em._dimensionado.cache_info().misses == antes


def test_mudou_a_escada_refaz(gerado):
    _proj, ed, sup, e, _r = gerado
    outra = copy.deepcopy(e)
    outra.nome = "E9"
    doc, _av = em.documento(ed, sup, outra, INCLINADA)
    assert doc.nome == "E9"                                              # o nome não refaz o cálculo; o desenho muda


def test_giro_a_direita_espelha_a_planta(gerado):
    doc_e = gerado[1].documentos[0]
    _p, ed, sup, e = _caso(espelhado=True)
    doc_d, avisos = em.documento(ed, sup, e, INCLINADA)
    assert not [a for a in avisos if "encosta" in a]
    assert doc_d.aplicacao["pecas"] == doc_e.aplicacao["pecas"]            # as mesmas barras

    def degraus(doc):
        return [o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and len(o.primitiva.pontos) == 2]
    from estructo.desenho import colisao_textos as ct
    assert not ct.colisoes(doc_d)
    # a forma da planta: contorno do 1º lance embaixo na escada à esquerda e em cima na à direita (o 2º vai para +y ou −y)

    def seta(doc):
        """O último trecho da linha de subida na vertical: para onde ele aponta."""
        (sobe,) = [o.anotacao.pontos[0] for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "SOBE"]
        linhas = [p for p in degraus(doc) if abs(p[0][0] - p[1][0]) < 1e-6 and math.dist(*p) == pytest.approx(2.24, abs=0.03)]
        return [np.sign((p[0][1] + p[1][1]) / 2 - sobe[1]) for p in linhas]
    assert seta(doc_e) and set(seta(doc_e)) == {1.0} and set(seta(doc_d)) == {-1.0}
    for o in doc_d.objetos:                                                # nenhum texto de cabeça para baixo
        if o.anotacao is not None and o.anotacao.tipo == "Texto":
            assert math.cos(o.anotacao.angulo) > -1e-9


def test_repeticoes_e_sem_carga():
    _p, ed, sup, e = _caso(cargas=[])
    sup.repeticoes = 3
    d, _par, avisos = em.dados(ed, sup, e)
    assert (d.revestimento, d.acidental) == (1.0, 3.0) and "sem carga lançada" in avisos[0]
    doc, _av = em.documento(ed, sup, e)
    assert doc.multiplicador == 3 and any(o.anotacao.texto == "3X" for o in doc.objetos if o.anotacao is not None)


def test_nao_dimensiona_vira_tarja_e_flecha_so_avisa(monkeypatch):
    from estructo.aplicacoes import impossivel_dimensionar as imp
    _p, ed, sup, e = _caso(espessura=0.08, cargas=[el.CargaAplicada("Variável", 20.0, "uso")])
    doc, avisos = em.documento(ed, sup, e)
    assert imp.eh_impossivel(doc) and doc.nome == "E1" and doc.aplicacao["elemento_id"] == e.id
    assert any("impossível dimensionar" in a for a in avisos)
    elu_, flechas = em.recusas_e_flechas(NS(recusas=["Lance 1: flecha de 2,00 cm acima de 1,00 cm", "Lance 1: esmagamento"]))
    assert elu_ == ["Lance 1: esmagamento"] and len(flechas) == 1


def test_memorial_conferencia_e_3d(gerado):
    from estructo.aplicacoes import memorias as mm
    from estructo.conferencia import forma_armacao as fa
    _proj, ed, _sup, e, _r = gerado
    doc = ed.documentos[0]
    m = mm.memoria_do_documento(doc)
    assert m.elemento_id == e.id and [s.titulo for s in m.secoes] == ["Dados e modelo", "Verificações", "Arranjo da armação"]
    assert fa._referencias(doc) == [("escada", e.id)]
    from estructo.bim import exportar_ifc as ifc
    solidos = {e.id: [NS(tipo="Escada", pavimento_id=_sup.id, ocorrencia=0, contorno=[(0, 0), (3, 0), (3, 4)], z0=0.0, z1=2.88)]}
    barras, avisos = [], []
    assert not ifc._pela_posicao(doc, ed, solidos, barras, avisos, set()) and not barras   # as barras em 3D: K.9d6


def test_janela_aberta_do_modelo_da_o_mesmo_detalhe(qtbot, gerado, monkeypatch):
    from estructo_ui.janelas import em_segundo_plano
    from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
    _p, ed, sup, e, _r = gerado
    pe, topo, _av = em.apoios(ed, sup, e)
    esc, par, _av = em.dados(ed, sup, e, INCLINADA)
    monkeypatch.setattr(em_segundo_plano, "executar", lambda f, *a, **k: f())
    j = JanelaEscadasEspeciais()
    qtbot.addWidget(j)
    j.definir_dados(esc, e.nome, INCLINADA, (par, pe, topo, e.giro))
    assert astuple(j.parametros()) == pytest.approx(astuple(par))
    assert j.dimensionar()
    assert j.documento.nome == "E1" and j.documento.aplicacao["pecas"] == ed.documentos[0].aplicacao["pecas"]
    # mudou o apoio na tela: deixa de valer o do modelo
    j.apoio_b.setValue(0.40)
    assert j.do_modelo[0] != j._chave_dos_apoios()


def test_janela_da_escada_sem_carga_leva_as_adotadas(monkeypatch):
    from estructo_ui.principal.detalhes_tipicos import DetalhesTipicosMixin as Mixin
    proj, ed, sup, e = _caso(cargas=[])
    vistos = []
    tela = NS(projeto=proj, abrir_escadas_especiais=lambda *a: vistos.append(a))
    assert Mixin._abrir_escada_que_gira(tela, ed, sup, e)
    ((dados, nome, _inc, (_par, pe, _topo, giro)),) = vistos
    assert (dados.revestimento, dados.acidental, nome, pe.nome, giro) == (1.0, 3.0, "E1", "V3", "Esquerda")


def test_relatorio_usa_o_calculo_em_cascas(gerado):
    from estructo import resumos_piscinas_escadas as rpe
    _proj, ed, sup, e, _r = gerado
    antes = em._dimensionado.cache_info().misses
    r = rpe.resumos_das_escadas(ed, sup, INCLINADA)[e.id]
    assert em._dimensionado.cache_info().misses == antes                 # o cálculo do detalhe, não outro
    assert r.erro is None and r.tipo == "Em L" and r.h == 0.15
    pecas = {(p["bitola"], p["espacamento"]) for p in ed.documentos[0].aplicacao["pecas"] if p["face"] == "inferior" and p["direcao"] == 1}
    principais = [a for a in r.armaduras if a.posicao.startswith("Principal")]
    textos = {rpe._barra(*p) for p in pecas if p[1]}
    assert {a.texto for a in principais} <= textos and len(principais) >= 2
    assert r.verificacao("Cortante").eta < 1 and r.verificacao("Flecha").eta > 0


@pytest.mark.parametrize("direita", [False, True])
def test_helicoidal_mostra_o_ferro_medio_curvo_em_planta(direita):
    """Pedido do Eng. Rodrigo (24/12/2026): o ferro da helicoidal em planta, no formato real. R = 1,426 m, 16 pisos de 28 cm: arco de
    4,48 m (180°) no eixo, mais a reta dentro de cada viga de 20 × 50 com a ponta no eixo."""
    from estructo.aplicacoes import escada_especial_desenho as des
    from estructo.desenho import colisao_textos as ct
    e = an.EscadaEspecial("Helicoidal", 1.2, 0.18, 0.28, 0.18, 16, raio=1.426)
    malhas = [di.Malha("Lance", k, f, 8.0, 0.175 if k == 1 else 0.20, 0, (0, 0), 0) for k in (1, 2) for f in ("inferior", "superior")]
    r = di.Resultado(e, di.Parametros(), malhas, faixa=0.36)
    arm = ea.armar(r, V20, V20)
    # duas barras que param no lance, uma por ponta, para o caso da armadura de cima cortada
    sup = next(b for b in arm.barras if b.familia == "superior")
    corta = copy.deepcopy(sup)
    corta.marca, corta.familia, corta.pontos = 9, "superior pé", (*sup.pontos[:3], (1.5, sup.pontos[2][1] + 0.95))
    arm.barras.append(corta)
    arm.direita = direita
    doc = des.documento(arm)
    assert not ct.colisoes(doc)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert {"N1 (FERRO MÉDIO)", "N2 (FERRO MÉDIO)", "ARMADURA INFERIOR EM PLANTA", "ARMADURA SUPERIOR EM PLANTA"} <= set(textos)
    assert textos.count("R MÉDIO = 142.6") == 2
    arcos = [o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and o.nivel == des.ed.N_FERRO and len(o.primitiva.pontos) > 20]
    assert len(arcos) == 3
    giro = -1.0 if direita else 1.0
    for marca, pts in zip((1, 2, 9), arcos):
        b = next(x for x in arm.barras if x.marca == marca)
        s0, s1 = min(p[0] for p in b.pontos), max(p[0] for p in b.pontos)
        (x0, y0), (x1, y1) = pts[0], pts[1]
        assert y0 == pytest.approx(y1) and x0 - x1 == pytest.approx(s0)                        # reta na viga do pé
        centro = (x1, 1.426 * giro)
        raio = math.dist(pts[1], centro)
        assert raio == pytest.approx(1.426) if marca != 9 else raio in [pytest.approx(1.426 - v) for v in b.posicoes]
        assert all(math.dist(p, centro) == pytest.approx(raio) for p in pts[1:-1])
        reta = -s0 + max(s1 - 4.48, 0.0)                                                       # o arco encolhe com o raio
        assert sum(math.dist(p, q) for p, q in zip(pts, pts[1:])) == pytest.approx(reta + min(s1, 4.48) * raio / 1.426, rel=2e-3)
