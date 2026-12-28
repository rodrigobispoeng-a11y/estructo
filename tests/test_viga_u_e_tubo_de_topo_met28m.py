"""MET.28m: viga em perfil U ou em tubo com chapa de topo ou soldada direto no apoio (D-4370).

Oráculos à mão, em mm: TR 150 × 100 × 6,30 (paredes de 6,3); TC 168,30 × 8,00; U 8" × 17,10, com d 203,2, bf 57,4, tw 5,59 e xg 14,5 das costas; W 250 × 73,0
com mesa de 254, alma de 8,6 e raio de 12,7 no máximo; W 530 × 66,0 com d 525 e tf 11,4.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import A572, HP, W, chapa, do_projeto, galpao, importar, leitura, macro
from test_ligacoes_do_projeto_met29d import aprovada, do_no, parafusos

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_viga_u_e_tubo as ut
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf

U8, TR, TC, PILAR, ALTA = 'U 8" × 17,10', "TR 150 × 100 × 6,30", "TC 168,30 × 8,00", "W 250 × 73,0", "W 530 × 66,0"
BF, TW, XG = 57.4, 5.59, 14.5


def _p(viga, tipo=lt.TOPO, apoio=lt.MESA, pilar=PILAR, forcas=(0.0, 0.0, -20.0, 0.0, 0.0, 0.0), desnivel=0.0, **campos) -> lt.Parametros:
    p = lt.sugerir(tipo, gd.barra("Viga", viga, A572), gd.barra("Pilar", pilar, A572), apoio=apoio, desnivel=desnivel)
    return replace(p, casos={"A": forcas}, elemento=60.0, **campos)


def _conta(p) -> lm.Resultado:
    return lm.calcular(lt.montar(p), rigidez=False)


def _na_viga(g):
    return [q for q in g.pecas if q.barra == "Viga"]


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("viga, area, inercia", [
    # caixa de cantos vivos: 2·(150 + 100 − 12,6)·6,3 = 2.991 mm² e (100·150³ − 87,4·137,4³)/12 = 9,232e6 mm⁴
    (TR, 2991.2, 9.232e6),
    # anel: π·160,3·8 = 4.029 mm² e π·(168,3⁴ − 152,3⁴)/64 = 12,97e6 mm⁴
    (TC, 4028.8, 12.973e6),
    # U sem as inclinações: 57,4·9,9 duas vezes mais a alma, com o Steiner; conferido só pela área, 2·57,4·9,91 + 183,4·5,59 = 2.163 mm²
    (U8, 2163.0, None)])
def test_as_paredes_tem_a_area_e_a_inercia_do_perfil(viga, area, inercia):
    g = lt.montar(_p(viga, lt.SOLDADA))
    x0, a, i = min(float(q.poligonos[0][:, 0].min()) for q in _na_viga(g)), 0.0, 0.0
    for q in _na_viga(g):
        c, d = (1000 * v[1:] for v in q.poligonos[0] if abs(v[0] - x0) < 1e-9)
        comp, t = math.dist(c, d), 1000 * q.t
        a += comp * t
        i += comp * t * ((c[1] ** 2 + c[1] * d[1] + d[1] ** 2) / 3) + comp * t ** 3 / 12 * ((d[0] - c[0]) / comp) ** 2
    assert a == pytest.approx(area, rel=0.03)
    assert inercia is None or i == pytest.approx(inercia, rel=0.03)                          # as 12 faces de mesma área perdem 2,4 % da inércia do anel


def test_um_cordao_por_parede_so_por_fora():
    g = lt.montar(_p(TR))
    assert {s.nome for s in g.soldas if s.na == "Chapa de topo"} == {"mesa superior, por fora", "mesa inferior, por fora", "alma, dir., por fora", "alma, esq., por fora"}
    comp = sum(np.linalg.norm(s.b - s.a) for s in g.soldas if s.na == "Chapa de topo")
    assert 1000 * comp == pytest.approx(2 * (150 - 6.3 + 100 - 6.3), abs=0.1)
    for s in g.soldas:
        if s.na == "Chapa de topo":
            assert float(s.lado @ ((s.a + s.b) / 2)) > 0.04                               # para fora do eixo do tubo
    redondo = lt.montar(_p(TC))
    assert sum(1000 * np.linalg.norm(s.b - s.a) for s in redondo.soldas if s.na == "Chapa de topo") == pytest.approx(math.pi * (168.3 - 8.0), abs=0.1)
    assert redondo.redondos == {"Viga"} and not g.redondos


def test_no_u_a_chapa_e_os_furos_se_centram_na_alma():
    p = _p(U8)
    g, alma = lt.montar(p), -(BF - TW) / 2
    ys = np.concatenate(g.peca("Chapa de topo").poligonos)[:, 1] * 1000
    assert (ys.min() + ys.max()) / 2 == pytest.approx(alma, abs=0.05)
    assert ys.max() == pytest.approx(BF / 2 + p.sobra_lat, abs=0.05)                         # a sobra conta da ponta da mesa
    furos = sorted({round(1000 * float(b.centro[1]), 2) for b in g.parafusos})
    assert sum(furos) / 2 == pytest.approx(alma, abs=0.05) and furos[0] < alma < furos[1]
    assert abs(furos[0]) <= 254 / 2 - 22 and furos[1] >= 8.6 / 2 + 12.7                      # na mesa do pilar e fora da concordância dele
    cordoes = {s.nome: 1000 * float(np.linalg.norm(s.b - s.a)) for s in g.soldas if s.na == "Chapa de topo"}
    assert len(cordoes) == 6 and cordoes["mesa superior, por fora"] == pytest.approx(BF - TW / 2, abs=0.05)
    assert cordoes["alma, nas costas"] > cordoes["alma, por dentro"]


# --- o equilíbrio ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("viga, y", [(U8, XG - BF / 2), (TR, 0.0), (TC, 0.0)])
def test_os_parafusos_levam_o_cortante_que_passa_no_centro_de_gravidade(viga, y):
    """20 kN para baixo no centro de gravidade: as forças dos furos na chapa somam 20 kN para cima, e o momento delas em torno do eixo da viga, Σ(y·Fz − z·Fy),
    é 20·y. Na U, −14,2 mm · 20 kN = −0,284 kN·m: a ligação resiste à torção sem ajuda da laje."""
    r = _conta(_p(viga))
    c = r.casos[0]
    f = {b.nome: c.parafusos[b.nome].no_furo["Chapa de topo"] for b in r.ligacao.parafusos}
    # o sinal de `no_furo` é o da força do parafuso sobre a chapa
    soma = sum(f.values())
    assert c.fator == 1.0 and abs(soma[2]) == pytest.approx(20.0, abs=0.1) and abs(soma[1]) < 0.1
    torcao = sum(float(b.centro[1] * f[b.nome][2] - b.centro[2] * f[b.nome][1]) for b in r.ligacao.parafusos)
    assert torcao * math.copysign(1, soma[2]) == pytest.approx(20 * y / 1000, abs=0.02)


def test_o_momento_traciona_a_fila_de_cima():
    """TR com 10 kN·m: a compressão da chapa fica entre a parede de baixo e a borda dela, e o braço da fila de cima, entre um e outro. A alavanca da chapa só soma."""
    p = _p(TR, forcas=(0.0, 0.0, 0.0, 0.0, 10.0, 0.0))
    r = _conta(p)
    alto = max(z for _y, z in p.furos.posicoes)
    t = {k: sum(r.casos[0].parafusos[b.nome].tracao for b in r.ligacao.parafusos if bool(b.centro[2] > 0) is k) for k in (True, False)}
    menor, maior = 10e3 / (alto + 75 + p.sobra_inf), 10e3 / (alto + 75 - 3.15)
    assert menor <= t[True] <= 1.5 * maior and t[False] < 0.35 * t[True]


@pytest.mark.parametrize("viga, w", [(TR, 9.232e6 / 75), (TC, 12.973e6 / 84.15)])
def test_a_tensao_no_meio_do_trecho_e_a_da_flexao(viga, w):
    """My = 10 kN·m sem cortante: longe da ligação e do corte, a maior tensão do tubo é M/W."""
    r = _conta(replace(_p(viga, lt.SOLDADA, forcas=(0.0, 0.0, 0.0, 0.0, 10.0, 0.0)), elemento=35.0))
    x = r.nos[r.quads][:, :, 0].mean(axis=1)
    da_viga = np.array([r.ligacao.pecas[k].barra == "Viga" for k in r.peca_do_elemento])
    x0, x1 = x[da_viga].min(), x[da_viga].max()
    meio = da_viga & (x > x0 + 0.5 * (x1 - x0)) & (x < x0 + 0.75 * (x1 - x0))
    assert r.casos[0].von_mises[meio].max() == pytest.approx(10e6 / w, rel=0.06)


# --- as medidas sugeridas -------------------------------------------------------------------------------------------------
def test_filas_acima_e_abaixo_ou_colunas_dos_lados():
    """No pilar, uma fila acima e outra abaixo do tubo; entre as mesas da viga de apoio não há altura, e as colunas vão para os lados."""
    no_pilar, na_viga = _p(TR), _p(TR, apoio=lt.VIGA, pilar="W 310 × 38,7", desnivel=60.0)
    assert {abs(z) > 75 for _y, z in no_pilar.furos.posicoes} == {True}
    assert {abs(y) > 50 for y, _z in na_viga.furos.posicoes} == {True} and not na_viga.recorte_cima and not na_viga.recorte_baixo
    for p in (no_pilar, na_viga):
        g = lt.montar(p)
        assert all(v.conferencia.ok for v in lm._disposicao(g))  # noqa: SLF001
        for b in g.parafusos:
            lm.pontas_do_parafuso(g, b)


@pytest.mark.parametrize("forma", ("U", "TR", "TC"))
def test_todo_perfil_se_monta_ou_diz_o_motivo(forma):
    """O que se sugere cumpre as distâncias da norma e deixa lugar para a chave, em cada apoio."""
    nomes, feitos = [q.nome for q in pf.catalogo().values() if q.forma == forma][::9], 0
    for nome in nomes:
        for apoio, pilar in ((lt.MESA, PILAR), (lt.MESA, "W 150 × 22,5"), (lt.ALMA, HP), (lt.VIGA, ALTA), (lt.VIGA, "W 310 × 38,7")):
            for tipo in ut.TIPOS_DA_VIGA[forma][-2:]:
                if apoio not in lt.APOIOS_DO_TIPO[tipo]:
                    continue
                try:
                    g = lt.montar(_p(nome, tipo, apoio, pilar, desnivel=100.0 if apoio == lt.VIGA else 0.0))
                except lm.LigacaoInvalida as erro:
                    assert "não cabe" in str(erro) or "não se recorta" in str(erro) or "baixa demais" in str(erro) or "mais largo" in str(erro), erro
                    continue
                for b in g.parafusos:
                    lm.pontas_do_parafuso(g, b)
                assert all(v.conferencia.ok for v in lm._disposicao(g)), (nome, apoio, pilar)  # noqa: SLF001
                feitos += tipo == lt.TOPO
    assert feitos >= 10


def test_o_tubo_no_topo_da_viga_de_apoio_diz_o_desnivel():
    """W 530: mesa de 11,4 mm e, com o raio, a chapa só começa depois dele. Um desnível menor que mesa e folga, 21,4 mm, não pode servir; o que se diz serve."""
    with pytest.raises(lm.LigacaoInvalida, match="use desnível de") as erro:
        _p(TR, apoio=lt.VIGA, pilar=ALTA)
    de, ate = (float(x) for x in str(erro.value).split("desnível de ")[1].removesuffix(" mm").split(" a "))
    assert 21.4 <= de < 60 and ate == pytest.approx(525 - 150 - de, abs=1.0)
    for d in (de, ate):
        lt.montar(_p(TR, apoio=lt.VIGA, pilar=ALTA, desnivel=d))
    with pytest.raises(lm.LigacaoInvalida, match="não passa entre as mesas"):
        _p("TR 200 × 100 × 4,75", apoio=lt.VIGA, pilar="W 200 × 15,0")


# --- o que não se aceita --------------------------------------------------------------------------------------------------
def test_o_que_nao_serve_diz_o_motivo():
    p = _p(TR)
    with pytest.raises(lm.LigacaoInvalida, match="tubo retangular só se liga com «.*» ou «"):
        lt.montar(replace(p, tipo=lt.CHAPA_SIMPLES))
    with pytest.raises(lm.LigacaoInvalida, match="dentro do tubo"):
        lt.montar(replace(p, furos=replace(p.furos, posicoes=[(y, z) for y in (-30.0, 30.0) for z in (-40.0, 40.0)])))
    na_viga = _p(TR, apoio=lt.VIGA, pilar=ALTA, desnivel=100.0)
    with pytest.raises(lm.LigacaoInvalida, match="não se recorta"):
        lt.montar(replace(na_viga, recorte_cima=20.0, recorte_comprimento=100.0))
    u = _p(U8)
    with pytest.raises(lm.LigacaoInvalida, match="alma dele"):                               # uma coluna em cima da alma do pilar
        lt.montar(replace(u, furos=replace(u.furos, posicoes=[(k * 28.0, z) for k in (-1, 1) for z in (-50.0, 50.0)])))
    dois = lt.sugerir_outra(_p(U8, apoio=lt.VIGA, pilar="W 310 × 38,7"))
    with pytest.raises(lm.LigacaoInvalida, match="use a chapa simples"):
        lt.montar(dois)


def test_vigas_dos_dois_lados():
    for viga, apoio, pilar, dn in ((TR, lt.MESA, PILAR, 0.0), (U8, lt.MESA, PILAR, 0.0), (TR, lt.VIGA, ALTA, 100.0), (TC, lt.ALMA, HP, 0.0)):
        g = lt.montar(lt.sugerir_outra(_p(viga, apoio=apoio, pilar=pilar, desnivel=dn)))
        for b in g.parafusos:
            lm.pontas_do_parafuso(g, b)
    assert g.redondos == {"Viga", "Viga" + lt.OUTRO}


def test_guardar_e_ler():
    for viga in (U8, TR, TC):
        d = gd.guardar(p := _p(viga))
        assert gd.guardar(gd.ler(d)) == d and gd.ler(d).furos.posicoes == p.furos.posicoes


# --- no projeto -----------------------------------------------------------------------------------------------------------
def _com(perfil: str, onde: str):
    """A viga `perfil` entre as duas vigas do 1º pavimento, 60 mm abaixo do topo delas, ou no lugar da primeira, entre os pilares."""
    g = galpao(onde == lgp.MESA)
    vigas = g.e.pavimentos[1].vigas
    if onde == lgp.VIGA:
        vigas.append(el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil=perfil, dfs=0.06 if perfil != U8 else 0.0))
        dela = vigas[2].id
    else:
        vigas[0].perfil, dela = perfil, vigas[0].id
    return g, [x for x in do_no(g, onde) if x.pecas[0] == dela][:2]


@pytest.mark.parametrize("tipo", (lt.TOPO, lt.SOLDADA))
@pytest.mark.parametrize("onde", (lgp.VIGA, lgp.ALMA, lgp.MESA))
@pytest.mark.parametrize("perfil", (U8, TR, TC))
def test_no_3d_a_chapa_e_os_furos_ficam_onde_a_conta_os_pos(perfil, onde, tipo):
    if onde == lgp.VIGA and tipo == lt.SOLDADA:
        return
    if onde == lgp.VIGA and perfil == TC:
        perfil = "TC 114,30 × 3,00"
    g, dois = _com(perfil, onde)
    assert len(dois) == 2 and set(lp.tipos_para(onde, perfil)) == {t for t in ut.TIPOS_DA_VIGA[pf.perfil(perfil).forma] if onde != lgp.VIGA or t != lt.SOLDADA}
    x = lj.nova(leitura(g), dois)
    assert x.entrada["tipo"] == (lt.CHAPA_SIMPLES if perfil == U8 else lt.TOPO)
    antes = gd.ler(x.entrada)
    x.entrada = gd.guardar(p := replace(lt.sugerir(tipo, antes.viga, antes.pilar, apoio=antes.apoio, desnivel=antes.desnivel), casos=antes.casos, **({"enrijecedores": 0.0} if onde == lgp.ALMA else {})))
    x = aprovada(g, x)
    fora = importar(g).fora
    assert not fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    if tipo == lt.SOLDADA:
        return
    na_conta, face, furos = lt.montar(p), lt._face(p), np.array(parafusos(g))  # noqa: SLF001
    por_pecas = {q.pecas: q for q in dois}
    for k, lugar in enumerate(x.lugares):
        q = por_pecas[tuple(lugar.pecas)].pontas[0]
        no_edificio = lambda c: np.array(q.o) + (c[0] - face) * np.array(q.X) + c[1] * np.array(q.Y) + c[2] * np.array(q.Z)  # noqa: E731, B023
        c = chapa(g, macro(g, x, k))
        cantos = sorted(tuple(np.round(no_edificio(v), 4)) for v in na_conta.peca("Chapa de topo").poligonos[0])
        assert np.array(sorted(tuple(np.round(c.ponto(*v), 4)) for v in c.contorno)) == pytest.approx(np.array(cantos), abs=3e-4)
        for b in na_conta.parafusos:
            alvo, eixo = no_edificio(b.centro), np.array(q.X)
            dist = furos - alvo
            assert np.linalg.norm(dist - np.outer(dist @ eixo, eixo), axis=1).min() < 3e-4


def test_a_ponta_rotulada_do_tubo_comeca_pela_chapa_de_topo():
    g, dois = _com(TR, lgp.VIGA)
    assert lp.tipo_de_partida(dois[0], leitura(g).demanda(dois[0])) == lt.TOPO


def test_o_tubo_no_nivel_da_viga_de_apoio_diz_quanto_descer():
    g, _ = _com(TR, lgp.VIGA)
    g.e.pavimentos[1].vigas[2].dfs = 0.0
    deles = [x for x in lp.lugares(g.e) if x.pecas[0] == g.e.pavimentos[1].vigas[2].id]
    assert deles and all("não se recorta" in x.motivo for x in deles)


# --- a calculadora --------------------------------------------------------------------------------------------------------
@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    return c


def test_cada_tipo_lista_as_vigas_que_aceita(calc):
    tipo = lambda t: calc.tipo.setCurrentIndex(calc.tipo.findData(t))  # noqa: E731
    tem = lambda: tuple(calc.viga.findText(n) >= 0 for n in (U8, TR, TC))  # noqa: E731
    assert tem() == (True, True, True)
    calc.viga.setCurrentText(TR)
    assert calc.dados().viga.secao.forma == "TR" and len(lt.montar(calc.dados()).parafusos) == 4
    tipo(lt.SOLDADA)
    assert tem() == (True, True, True) and calc.viga.currentText() == TR and lt.montar(calc.dados())
    tipo(lt.CHAPA_SIMPLES)
    assert tem() == (True, False, False) and calc.viga.currentText() == "W 310 × 38,7"
    calc.viga.setCurrentText(U8)
    calc.travada.setChecked(True)
    tipo(lt.TOPO)
    assert calc.viga.currentText() == U8 and not calc.travada.isHidden() and calc.dados().travada and lt.montar(calc.dados())        # a mesma viga, com a mesma laje (MET.28r2)
    tipo(lt.CANTONEIRAS)
    assert tem() == (False, False, False)


@pytest.mark.parametrize("viga, texto", [(U8, "centro de gravidade"), (TC, "12 faces")])
def test_abrir_a_guardada_calcular_e_detalhar(calc, viga, texto):
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    p = _p(viga)
    calc.abrir_dados(p, 5.0, 5.0)
    d = calc.dados()
    assert (d.viga.secao.nome, d.furos.posicoes, d.sobra_lat) == (viga, p.furos.posicoes, p.sobra_lat)
    calc.calcular()
    assert calc.resultado.ok and texto in calc.nota.text()
    doc = de.documento(calc.resultado, "LG1", de.perfis_dos(d))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert any(viga.split(" × ")[-1] in t for t in textos), textos


# --- o detalhe ------------------------------------------------------------------------------------------------------------
def _corte(viga, tipo=lt.TOPO, **k):
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    g = lt.montar(_p(viga, tipo, **k))
    vista, _ = de._plano_do_corte(g)
    return g, de.projetar(vista, de.solidos(g))


@pytest.mark.parametrize("viga, area, caixa", [
    (TR, 2991.2, (100.0, 150.0)),                           # as mesmas contas da geometria
    (TC, 4028.8, (168.3, 168.3)),
    (U8, 2163.0, (57.4, 203.2)),
])
@pytest.mark.parametrize("tipo", (lt.TOPO, lt.SOLDADA))
def test_a_secao_cortada_e_a_do_perfil(viga, area, caixa, tipo):
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    _, v = _corte(viga, tipo)
    q, = v.cortadas
    x0, y0, x1, y1 = q.bounds
    assert 1000 * np.array([x1 - x0, y1 - y0]) == pytest.approx(caixa, abs=0.1)
    assert 1e6 * q.area == pytest.approx(area, rel=0.03 if viga == U8 else 0.015)                # no U faltam as concordâncias; no TR, as quinas
    assert len(q.interiors) == (0 if viga == U8 else 1)
    pintada = de._sem_vazios(q)
    assert not any(p.interiors for p in pintada) and sum(p.area for p in pintada) == pytest.approx(q.area)


def test_a_chapa_de_topo_na_alma_da_viga_aparece_no_corte():
    """200 × 180 mm, inteira: o raio da alma do apoio não a esconde."""
    g, v = _corte(TR, apoio=lt.VIGA, pilar=ALTA, desnivel=60.0)
    dela = [t for t in v.tracos if t.solido.nome == "Chapa de topo"]
    assert dela and not any(t.oculta for t in dela) and sum(t.linha.length for t in dela) == pytest.approx(0.760, abs=1e-3)


@pytest.mark.parametrize("viga", (TR, TC))
def test_o_tubo_leva_um_simbolo_de_solda_em_todo_o_contorno(viga):
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    dele = [c for c in de.cordoes(lt.montar(_p(viga))) if c.de.startswith("Viga")]
    assert [(c.de, c.em_volta, c.dois_lados, c.nota) for c in dele] == [("Viga", True, False, "")]
    assert not any(c.em_volta for c in de.cordoes(lt.montar(_p(U8))) + de.cordoes(lt.montar(_p(W))))


# --- o que a revisão achou ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("viga, apoio, pilar, desnivel", [
    ("TQ 200 × 16,00", lt.MESA, PILAR, 0.0), ("TQ 180 × 8,00", lt.MESA, PILAR, 0.0),
    ("TC 219,10 × 8,00", lt.VIGA, ALTA, 60.0), ("TQ 180 × 8,00", lt.VIGA, "W 310 × 38,7", 40.0),
])
def test_a_porca_livra_a_solda_e_as_filas_respeitam_o_espaco_maximo(viga, apoio, pilar, desnivel):
    """A perna é 1,4·t arredondada para cima (16 mm: 23; 8 mm: 12) e a porca tem meia diagonal de 0,866·d; 24·t da alma de 5,8 mm é 139,2 mm."""
    p = _p(viga, apoio=apoio, pilar=pilar, desnivel=desnivel)
    s, perna = p.viga.secao, 23 if "16" in viga else 12
    for y, z in p.furos.posicoes:
        livre = math.hypot(y, z) - 500 * s.h if s.forma == "TC" else math.hypot(max(0, abs(y) - 500 * s.b), max(0, abs(z) - 500 * s.h))
        assert livre >= perna + 0.866 * p.furos.d
    zs = sorted({z for _, z in p.furos.posicoes})
    if pilar == "W 310 × 38,7":
        assert max(b - a for a, b in zip(zs, zs[1:])) <= 139.2
    assert lt.montar(p)
    perto = replace(p, furos=replace(p.furos, posicoes=[(math.copysign(500 * s.b + 0.5 * p.furos.d + perna, y), z) for y, z in p.furos.posicoes]))
    if apoio == lt.VIGA and s.forma == "TR":
        with pytest.raises(lm.LigacaoInvalida, match="porca"):
            lt.montar(perto)


def test_u_na_alma_de_viga_de_altura_variavel_fica_na_parte_reta():
    """Alma do apoio com 0,2 de inclinação: a borda da chapa, mais longe de um lado porque ela se centra na alma do U, é a que manda."""
    viga, apoio = gd.barra("Viga", "U 200 × 75 × 3,00", A572), gd.barra("Pilar", "IV 400/600 × 200 × 8 × 12,5", A572, comprimento=1.0)
    assert apoio.cone == pytest.approx(0.2)
    p = lt.sugerir(lt.TOPO, viga, apoio, apoio=lt.VIGA)
    p = replace(p, casos={"A": (0.0, 0.0, -10.0, 0.0, 0.0, 0.0)})
    assert lt.montar(p)
    centro, largura = lt.na_chapa(viga.secao)
    _, cima = lt._alma_do_apoio(p, abs(centro) + largura / 2 + p.sobra_lat / 1000)
    assert lt._altura_da_chapa(p)[1] <= cima + 1e-6


def test_tubo_mais_largo_que_a_mesa_nao_se_solda_nela_e_u_recortado_nao_leva_reforco():
    largo = _p("TQ 150 × 8,00", lt.SOLDADA)
    with pytest.raises(lm.LigacaoInvalida, match="mais largo que a mesa"):
        lt.montar(replace(largo, pilar=gd.barra("Pilar", "W 200 × 15,0", A572)))
    u = _p(U8, apoio=lt.VIGA, pilar="W 310 × 38,7")
    assert u.recorte_cima > 0 and not lt.pode_reforcar(u)


def test_u_sem_lugar_para_a_solda_da_mesa_pede_outro_desnivel():
    apoio = gd.barra("Pilar", "IV 400/600 × 200 × 8 × 12,5", A572, comprimento=1.0)
    with pytest.raises(lm.LigacaoInvalida, match="mude o desnível"):
        lt.sugerir(lt.TOPO, gd.barra("Viga", 'U 12" × 37,00', A572), apoio, apoio=lt.VIGA, desnivel=60.0)


def test_os_numeros_das_cotas_da_chapa_nao_se_sobrepoem():
    """No canto de baixo da chapa do tubo redondo, a cota da borda de um lado caía em cima da do outro."""
    from itertools import combinations

    from shapely.geometry import box

    from estructo.aplicacoes import ligacao_metalica_desenho as de
    f = de._Prancha(de.ESCALA, de.ESCALA_CHAPA, de.pd.ESTILOS[de.pd.MODELO_LANCE])
    for lado in ((0, -1), (-1, 0)):                         # bordas de 5 mm no papel, em que o número não cabe
        f.cadeia([0.0, 0.5, 3.0, 3.5], 0.0, lado, 0.45, 50.0)
    caixas = []
    for a in (o.anotacao for o in f.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"):
        (x, y), h = np.array(a.pontos[0]) / f.m, a.altura_texto / 10
        comp = de.largura(a.texto, h)
        caixas.append(box(x, y, x + comp, y + h) if abs(math.cos(a.angulo)) > 0.5 else box(x - h, y, x, y + comp))
    assert len(caixas) == 6 and not any(p.intersects(q) for p, q in combinations(caixas, 2))
