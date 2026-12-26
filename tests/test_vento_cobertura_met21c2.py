"""MET.21c2 (D-3078): vento na cobertura do edifício metálico, das terças ao pórtico.

Oráculos: os coeficientes conferidos linha a linha com as Tabelas 7 e 8 da NBR 6123:2023 e as resultantes calculadas à mão, área × pressão,
para um galpão de 10 × 20 m."""
import math
import os
from dataclasses import asdict

import pytest

from estructo.analitico import cargas, combinacoes as cm, desaprumo as dp, portico, vento
from estructo.analitico import vento_cobertura as vcb
from estructo.cargas import vento_cobertura as vc
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.modelo.vento import Vento, validar_vento

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
B, L, H, SOBE = 10.0, 20.0, 5.0, 0.875              # tan θ = 0,175 → 9,926°


def galpao(cotas_z=None, ys=(0.0, 2.5, 5.0, 7.5, 10.0), v0=40.0, beiral=0.0):
    f, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", H, H, "Cobertura")
    e = Edificio("Galpão", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=[f, c])
    e.vento.v0, e.vento.excentricidade, e.vento.paredes = v0, 0.0, False          # a parede tem teste próprio (MET.21e)
    xs = (0.0, 5.0, 10.0, 15.0, 20.0)
    for k, (x, y) in enumerate([(x, y) for y in (0.0, B) for x in xs], 1):
        p = el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        p.lances = [el.LancePilar(c.id, perfil="W 310 × 52,0")]
        e.pilares.append(p)
    for k, y in enumerate((0.0, B), 1):
        c.vigas.append(el.Viga(nome=f"V{k}", pontos=[(0.0, y), (L, y)], perfil="W 310 × 38,7"))
    z = cotas_z or (lambda y: H + SOBE * min(y, B - y) / (B / 2))

    def barra(a, b, perfil, funcao):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil=perfil, funcao=funcao))
    for x in xs:
        barra((x, -beiral, z(0.0) - beiral * 0.175), (x, B / 2, z(B / 2)), "W 200 × 26,6", "Viga de cobertura")
        barra((x, B / 2, z(B / 2)), (x, B + beiral, z(B) - beiral * 0.175), "W 200 × 26,6", "Viga de cobertura")
    for y in ys:
        barra((0.0, y, z(y)), (L, y, z(y)), "Ue 150 × 60 × 20 × 2,00", "Terça")
    return Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e]), e


def carregado(p, e):
    return vento.acoes_horizontais(p, e, cargas.carregar_portico(p, e, portico.gerar(p, e)))


def resultante(s, caso, so=None):
    from estructo.analitico.cargas import _Geometria
    geo, r = _Geometria(s), [0.0, 0.0, 0.0]
    for c in s.cargas:
        if c.caso == caso and (so is None or so(geo, c)):
            comp = geo.trecho(c.barra_id)[2] if c.trecho is None else c.trecho[1] - c.trecho[0]
            r = [a + q * comp for a, q in zip(r, c.q)]
    return r


# --- tabelas --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("h_b, theta, esperado", [
    (0.5, 10, (-1.2, -0.4)), (0.5, 30, (0.0, -0.4)), (1.0, 10, (-1.1, -0.6)), (1.5, 20, (-0.7, -0.5)), (3.0, 30, (-1.0, -0.5)),
    (0.3, 7.5, (-1.05, -0.4)), (0.3, 0, (-0.8, -0.4))])
def test_duas_aguas_com_vento_perpendicular_a_cumeeira(h_b, theta, esperado):
    assert [vc.transversal(vc.DUAS_AGUAS, theta, h_b, b) for b in (True, False)] == pytest.approx(esperado)


def test_ao_longo_da_cumeeira_por_faixas():
    """a = 20, b = 10, h = 5: E/G até max(10/3; 20/4) = 5 m; F/H até a/2 = 10 m; o resto −0,2 (a/b = 2)."""
    f = vc.longitudinal(vc.DUAS_AGUAS, 10, 20.0, 10.0, 5.0)
    assert [x for x, _ce in f] == pytest.approx([5.0, 10.0, math.inf]) and [ce for _x, ce in f] == pytest.approx([-0.8, -0.6, -0.2])
    # a/b = 1,5: metade do caminho entre −0,6 e −0,2
    assert vc.longitudinal(vc.DUAS_AGUAS, 10, 15.0, 10.0, 5.0)[2][1] == pytest.approx(-0.4)


def test_uma_agua():
    """Tabela 8, θ = 10°: vento do lado alto −1,0 e −0,5; do lado baixo −1,0 na metade baixa e −0,4 na alta."""
    ce = lambda barlavento, alto: vc.transversal(vc.UMA_AGUA, 10, 0.5, barlavento, alto)  # noqa: E731
    assert (ce(True, True), ce(False, False)) == pytest.approx((-1.0, -0.5))
    assert (ce(True, False), ce(False, True)) == pytest.approx((-1.0, -0.4))
    with pytest.raises(vc.ForaDaTabela):
        vc.transversal(vc.UMA_AGUA, 35, 0.5, True)
    with pytest.raises(vc.ForaDaTabela):
        vc.transversal(vc.UMA_AGUA, 10, 2.0, True)


# --- o telhado e as resultantes -------------------------------------------------------------------------------------
def test_le_o_telhado_das_tercas():
    _p, e = galpao()
    (c,), avisos = vcb.coberturas(e)
    assert avisos == []
    assert (c.forma, c.a, c.b, c.h, c.z) == (vc.DUAS_AGUAS, pytest.approx(20), pytest.approx(10), pytest.approx(5), pytest.approx(5.875))
    assert c.theta == pytest.approx(math.degrees(math.atan(0.175)))
    # cada água tem a área real do telhado: 20 × 5/cos θ
    assert sum(p.largura * (p.t1 - p.t0) for p in c.panos) == pytest.approx(2 * 20 * 5 * math.hypot(1, 0.175))


def test_resultante_com_o_vento_perpendicular():
    """q com S2 da categoria IV e classe A em z = 5,875 m (bm = 0,86; p = 0,12; Fr = 1,00): S2 = 0,86·0,5875^0,12 = 0,8068; Vk = 32,27 m/s;
    q = 0,613·32,27²/1000 = 0,6385 kN/m². Em planta cada água tem 100 m²: V = q·100·Σ(cpi − Ce); H = q·100·0,175·(diferença dos Ce)."""
    p, e = galpao()
    s, _av = carregado(p, e)
    q = 0.613 * (40.0 * 0.86 * 0.5875 ** 0.12) ** 2 / 1000
    assert vcb.pressao_dinamica(e, vcb.coberturas(e)[0][0]) == pytest.approx(q, rel=1e-9)
    k = (math.degrees(math.atan(0.175)) - 5) / 5
    barlavento, sotavento = -0.9 + k * (-0.3), -0.4
    for cpi, nome in ((0.2, "+0,20"), (-0.3, "-0,30")):
        fx, fy, fz = resultante(s, f"Vento 90° cpi {nome}")
        assert fz == pytest.approx(q * 100 * (2 * cpi - barlavento - sotavento), rel=1e-6)
        # +Y: a sucção da água de barlavento puxa contra o vento e a de sotavento a favor
        assert fy == pytest.approx(q * 100 * 0.175 * (barlavento - sotavento), rel=1e-6)
        assert abs(fx) < 1e-9
        assert resultante(s, f"Vento 270° cpi {nome}") == pytest.approx([0.0, -fy, fz], abs=1e-6)


def test_resultante_com_o_vento_ao_longo():
    p, e = galpao()
    s, _av = carregado(p, e)
    (c,), _ = vcb.coberturas(e)
    q = vcb.pressao_dinamica(e, c)
    k = (c.theta - 5) / 5
    f2 = -0.4 + k * (-0.2)                                            # F/H entre 5° e 10°; E/G é −0,8 nas duas
    esperado = q * B * (5 * (0.8 + 0.2) + 5 * (-f2 + 0.2) + 10 * (0.2 + 0.2))
    fx, fy, fz = resultante(s, "Vento 0° cpi +0,20")
    assert (fx, fy, fz) == pytest.approx((0.0, 0.0, esperado), abs=1e-6)
    # a faixa mais sugada fica na ponta por onde o vento chega
    ponta = lambda geo, cc: max(x[0] for x in geo.trecho(cc.barra_id)[:2]) < 5.001  # noqa: E731
    assert resultante(s, "Vento 0° cpi +0,20", ponta)[2] == pytest.approx(q * B * 5 * 1.0, rel=1e-6)
    assert resultante(s, "Vento 180° cpi +0,20", ponta)[2] == pytest.approx(q * B * 5 * 0.4, rel=1e-6)


def test_beiral_da_viga_de_cobertura_entra_na_terca_de_borda():
    p, e = galpao(beiral=1.0)
    (c,), _ = vcb.coberturas(e)
    assert sum(x.largura * (x.t1 - x.t0) for x in c.panos) == pytest.approx(20 * 12 * math.hypot(1, 0.175))


def test_tercas_partidas_por_vao_dao_a_mesma_carga():
    p, e = galpao()
    p2, e2 = galpao()
    for b in [b for b in e2.barras_metalicas if b.funcao == "Terça"]:
        e2.barras_metalicas.remove(b)
        for k in range(4):
            x0, x1 = 5.0 * k, 5.0 * (k + 1)
            e2.barras_metalicas.append(bm.BarraMetalica(f"{b.nome}{'abcd'[k]}", inicio=(x0, *b.inicio[1:]), fim=(x1, *b.fim[1:]),
                                                         perfil=b.perfil, funcao="Terça"))
    for caso in ("Vento 90° cpi +0,20", "Vento 0° cpi +0,20"):
        assert resultante(carregado(p, e)[0], caso) == pytest.approx(resultante(carregado(p2, e2)[0], caso), abs=1e-6)


def test_uma_agua_no_portico():
    """Sobe com y: o vento a 90° chega pelo lado baixo (−1,0 na metade baixa e −0,4 na alta); a 270°, pelo alto (−1,0 e −0,5)."""
    p, e = galpao(cotas_z=lambda y: H + y * math.tan(math.radians(10)))
    (c,), _ = vcb.coberturas(e)
    q, s = vcb.pressao_dinamica(e, c), carregado(p, e)[0]
    assert c.forma == vc.UMA_AGUA
    assert resultante(s, "Vento 90° cpi +0,20")[2] == pytest.approx(q * 100 * (1.2 + 0.6), rel=1e-6)
    assert resultante(s, "Vento 270° cpi +0,20")[2] == pytest.approx(q * 100 * (1.2 + 0.7), rel=1e-6)


# --- o que não se calcula -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("z, texto", [
    (lambda y: H + abs(y - B / 2) * 0.2, "calha"),
    (lambda y: H + 3.0 * math.sin(math.pi * y / B), "arco acima de 1/5"),
    (lambda y: H + 6 * min(y, B - y), "acima dos 60°")])
def test_telhado_fora_das_tabelas_sai_sem_vento_e_com_aviso(z, texto):
    p, e = galpao(cotas_z=z)
    s, avisos = carregado(p, e)
    assert any(texto in a for a in avisos) and not any("cpi" in k.id for k in s.casos)


def test_sem_tercas_avisa():
    p, e = galpao(ys=())
    assert any("sem terças" in a for a in carregado(p, e)[1])


# --- o resto do pórtico ---------------------------------------------------------------------------------------------
def test_o_vento_com_cobertura_segue_horizontal_e_levanta_com_permanente_favoravel():
    p, e = galpao()
    s, _av = carregado(p, e)
    casos = [k.id for k in s.casos if k.id.startswith("Vento")]
    assert len(casos) == 8 and dp.horizontais(s, casos) == set(casos)            # senão o γz deixa de existir
    from estructo.aco import verificacao_edificio as ve
    ultimas, _raras, _avisos = ve.combinacoes(p, e, s, cm.resolver_casos(s))
    assert any(dict(c.parcelas).get("PP") == pytest.approx(1.0) and dict(c.parcelas).get("Vento 0° cpi +0,20", 0) >= 1.4 - 1e-9 for c in ultimas)
    assert not any(sum(n.startswith("Vento") for n, _f in c.parcelas) > 1 for c in ultimas)


def test_um_cpi_so_e_desligado():
    p, e = galpao()
    e.vento.cpi_max = e.vento.cpi_min = 0.0
    assert sum("cpi" in k.id for k in carregado(p, e)[0].casos) == 4
    e.vento.cobertura = False
    assert not any("cpi" in k.id for k in carregado(p, e)[0].casos)


def test_so_o_metalico_tem_os_campos_na_assinatura():
    from estructo.modelo.revisoes import calcular_hash
    p, e = galpao()
    antes = calcular_hash(p, e)
    e.vento.cpi_max = 0.5
    assert calcular_hash(p, e) != antes
    dados = asdict(e) | {"tipo_estrutura": pm.MOLDADA_NO_LOCAL}
    assert "cpi_max" not in pm.sem_dados_inativos(dados)["vento"] and "cpi_max" in dados["vento"]


def test_validacao_do_cpi():
    assert not validar_vento(Vento())
    assert [c for c, _m in validar_vento(Vento(cpi_max=-0.3, cpi_min=0.2))] == ["cpi_min"]
    assert [c for c, _m in validar_vento(Vento(cpi_max=2.0))] == ["cpi_max"]


# --- tela e relatório -----------------------------------------------------------------------------------------------
def test_janela_do_edificio_grava_o_cpi_e_mostra_os_coeficientes():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janelas.edificio import JanelaEdificio
    p, e = galpao()
    j = JanelaEdificio(e, projeto=p)
    g = j.vento_cobertura
    assert not g.isHidden() and "duas águas" in g.quadro.text() and "a barlavento" in g.quadro.text()
    assert j.vento() == e.vento                                       # abrir não muda nada
    g.aberturas.setCurrentIndex(1)
    assert (j.vento().cpi_max, j.vento().cpi_min) == (0.0, -0.3)
    g.cpi_max.setValue(0.8)
    assert g.aberturas.currentText().startswith("Abertura dominante") and j.vento().cpi_max == 0.8
    g.ligado.setChecked(False)
    assert not j.vento().cobertura and g.quadro.text() == ""
    j.tipo_estrutura.setCurrentText(pm.MOLDADA_NO_LOCAL)
    assert g.isHidden()
    app.processEvents()


def test_relatorio_e_avisos_trazem_o_vento_da_cobertura():
    from types import SimpleNamespace
    from estructo.aco import relatorio as ra
    from estructo.aco import verificacao_edificio as ve
    p, e = galpao()
    s, _av = carregado(p, e)
    r = ve.verificar(p, e, (s, cm.resolver_casos(s)))
    assert any("sucção local" in a for a in r.avisos)
    html = ra.pagina(SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=r)))
    assert "Vento na cobertura" in html and "a barlavento" in html


# --- achados da revisão ---------------------------------------------------------------------------------------------
def _area(cs):
    return sum(p.largura * (p.t1 - p.t0) for c in cs for p in c.panos)


@pytest.mark.parametrize("ys", [(0.0, 2.5, 7.5, 10.0), (0.0, 5.0, 10.0), (0.0, 1.0, 4.8, 5.2, 9.0, 10.0), (0.0, 0.5, 4.9, 5.1, 9.5, 10.0)])
def test_a_area_dos_panos_e_a_do_telhado_com_qualquer_espacamento(ys):
    _p, e = galpao(ys=ys)
    cs, _av = vcb.coberturas(e)
    assert len(cs) == 1 and cs[0].forma == vc.DUAS_AGUAS and cs[0].coberto == pytest.approx(1.0)
    assert _area(cs) == pytest.approx(200 * math.hypot(1, 0.175), rel=2e-3)


def test_terca_que_falta_num_vao_passa_a_carga_as_vizinhas():
    _p, e = galpao()
    t = next(b for b in e.barras_metalicas if b.funcao == "Terça" and abs(b.inicio[1] - 2.5) < 1e-9)
    t.fim = (5.0, *t.fim[1:])
    cs, _av = vcb.coberturas(e)
    assert len(cs) == 1 and _area(cs) == pytest.approx(200 * math.hypot(1, 0.175))


def test_quatro_aguas_e_topo_plano_avisam():
    _p, e = galpao(ys=())
    e.barras_metalicas.clear()

    def terca(a, b):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil="Ue 150 × 60 × 20 × 2,00", funcao="Terça"))
    for d in (0.0, 1.25, 2.5, 3.75, 5.0):
        z = 5 + 0.3 * d
        for y in {d, 10 - d}:
            terca((d, y, z), (20 - d, y, z))
        if d < 5:
            for x in (d, 20 - d):
                terca((x, d, z), (x, 10 - d, z))
    assert any("quatro águas" in a or "topo plano" in a for a in vcb.avisos_do_edificio(e))
    p, e = galpao(cotas_z=lambda y: H + min(y, 2.5, B - y) * 0.3)
    assert any("topo plano" in a for a in carregado(p, e)[1])


def test_uma_agua_a_45_graus_usa_a_coluna_propria():
    """Tabela 8 a 10°: vento a 45° pelo lado baixo, −1,0 na metade baixa e −0,8 na alta; pelo alto, −1,0 na alta e −0,8 na baixa."""
    p, e = galpao(cotas_z=lambda y: H + y * math.tan(math.radians(10)))
    from estructo.modelo.vento import CasoVento
    assert any("45°" in a for a in vcb.avisos_do_edificio(e))
    e.vento.casos = [CasoVento(math.radians(45), 1.0), CasoVento(math.radians(315), 1.0)]
    (c,), _ = vcb.coberturas(e)
    q, (s, avisos) = vcb.pressao_dinamica(e, c), carregado(p, e)
    for caso in ("Vento 45° cpi +0,20", "Vento 315° cpi +0,20"):
        assert resultante(s, caso)[2] == pytest.approx(q * 100 * (1.2 + 1.0), rel=1e-6)
    assert not any("oblíquo" in a or "45°" in a for a in avisos)


def test_beiral_de_barlavento_soma_a_pressao_da_parede():
    """Beiral de 1 m além dos pilares: na face de baixo, +0,7 da parede (Tabela 6) no lugar do cpi (Tabela 7, nota 1)."""
    p, e = galpao(beiral=1.0)
    (c,), _ = vcb.coberturas(e)
    q, s = vcb.pressao_dinamica(e, c), carregado(p, e)[0]
    k = (c.theta - 5) / 5
    ce1, ce2 = -0.9 + k * (-0.3), -0.4
    for cpi, nome in ((0.2, "+0,20"), (-0.3, "-0,30")):
        assert resultante(s, f"Vento 90° cpi {nome}")[2] == pytest.approx(q * 20 * (5 * (cpi - ce1) + 1 * (0.7 - ce1) + 6 * (cpi - ce2)), rel=1e-6)


def test_limite_exato_da_tabela():
    assert vc.transversal(vc.UMA_AGUA, 30.0000000001, 0.5, True, True) == pytest.approx(-0.5)


@pytest.mark.parametrize("cotas_z", [lambda y: H + 0.27 * min(y, B - y), lambda y: H + 0.18 * y])
def test_gama_z_e_p_delta_medem_o_tombamento_do_arrasto(cotas_z):
    """O γz com o telhado é o do mesmo pórtico só com o arrasto, e o P-Δ não acusa instabilidade falsa."""
    from estructo.analitico import p_delta
    p, e = galpao(cotas_z=cotas_z)
    com, _ = carregado(p, e)
    e.vento.cobertura = False
    sem, _ = carregado(p, e)
    rc, rs = cm.resolver_casos(com), cm.resolver_casos(sem)
    for ang in (90, 270):
        c = cm.CombinacaoAnalise("c", "ELU", (("PP", 1.25), (f"Vento {ang}° cpi +0,20", 1.4)))
        s = cm.CombinacaoAnalise("c", "ELU", (("PP", 1.25), (f"Vento {ang}°", 1.4)))
        a, b = dp.gama_z(com, rc, c), dp.gama_z(sem, rs, s)
        assert (a.valor, a.m1, a.delta_m) == pytest.approx((b.valor, b.m1, b.delta_m))
        assert p_delta.resolver_combinacao(com, rc, c).rm2m1 == pytest.approx(p_delta.resolver_combinacao(sem, rs, s).rm2m1)
