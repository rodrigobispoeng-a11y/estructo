"""MET.28n: chapas da alma recortada com a viga inclinada (D-4371), na calculadora, no detalhe, na tela e na macro do 3D.

Contas à mão com a inclinação de 7 em 24 (29,17 %): sen θ = 0,28 e cos θ = 0,96. Medidas do catálogo, em mm: W 410 × 38,8 (d 399, bf 140, tw 6,4, tf 8,8) e
W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_macros_de_ligacao_met28 import chapa, fazer, galpao

from estructo.aco import ligacao_guardada as lgu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import choques_da_ligacao as choques
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as dsn
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.solidos import solidos_do_elemento
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm

A, W31, W41 = "ASTM A572 Gr. 50", "W 310 × 38,7", "W 410 × 38,8"
TAN, SEN, COS = 7 / 24, 0.28, 0.96
ESQ, DIR = "Reforço da alma, esquerdo", "Reforço da alma, direito"


def _sugerida(sobe: float = TAN, viga: str = W41, apoio: str = W41) -> lt.Parametros:
    p = lt.sugerir(lt.TOPO, replace(lgu.barra("Viga", viga, A), sobe=sobe), lgu.barra("Viga de apoio", apoio, A), apoio=lt.VIGA)
    p.casos = {"A": (-10.0, 0.0, -30.0, 0.0, 0.0, 0.0)}
    return p


def _da_conta(sobe: float = TAN) -> lt.Parametros:
    """Medidas fixas, para a conta à mão; descendo, o recorte de 40 e a sobra de −50 vão para baixo, e tudo fica espelhado, com a viga de apoio
    rente embaixo no lugar de em cima."""
    cima, baixo = ((40.0, -50.0), (30.0, -40.0)) if sobe > 0 else ((30.0, -40.0), (40.0, -50.0))
    return replace(lt.com_reforco(_sugerida(sobe)), t_chapa=9.5, recorte_cima=cima[0], sobra_sup=cima[1], recorte_baixo=baixo[0], sobra_inf=baixo[1], recorte_comprimento=90.0,
                   recorte_raio=15.0, desnivel=0.0 if sobe > 0 else 399 - 399 / COS)


# --- a geometria na calculadora ------------------------------------------------------------------------------------------
# Os níveis no esquadro da viga: a alma livre vai de −199,5 + 30 = −169,5 a 199,5 − 40 = 159,5; menos 6 da perna e 2 de sobra, −161,5 a 151,5. A viga tem 399/0,96 =
# 415,625 a prumo e sobe 9,5·7/24 = 2,771 até a chapa: a de topo vai de −165,042 a 160,583, que no esquadro são −161,1 e 151,5. Cabem 312,6 → 310, no meio: −159,8 e 150,2.
# Fim dos recortes, com a quina mais próxima a 90 da face: em cima, s = (90 + 0,28·199,5)/0,96 = 151,94; embaixo, (90 − 0,28·169,5)/0,96 = 44,31. A borda de
# baixo sai de s = (9,5 − 0,28·159,8)/0,96 = −36,71 e vai de 5 em 5 até passar 200 do recorte de cima: 390 → s = 353,29.
CANTOS = [(9.5, -163.6875), (383.9, -54.4875), (297.1, 243.1125), (9.5, 159.2292)]


@pytest.mark.parametrize("sobe", (TAN, -TAN))
def test_onde_ficam_as_chapas(sobe):
    p = _da_conta(sobe)
    g, face = lt.montar(p), 1000 * p.pilar.secao.tw / 2
    certos = CANTOS if sobe > 0 else [(x, -z) for x, z in CANTOS]
    for nome, y in ((ESQ, -6.35), (DIR, 6.35)):
        q = 1000 * g.peca(nome).poligonos[0]
        assert q[:, 1] == pytest.approx([y] * 4, abs=0.01)
        assert sorted((x - face, z) for x, _y, z in q) == [pytest.approx(c, abs=0.01) for c in sorted(certos)]
    na_alma = [s for s in g.soldas if s.na == "Viga alma"]
    assert sorted(s.de for s in g.soldas if s.na == "Chapa de topo") == [DIR, ESQ] and len(na_alma) == 6
    deitadas = [s for s in na_alma if not s.nome.endswith("ponta")]
    for s in deitadas:                                       # paralelas à viga; a da ponta, no esquadro
        assert abs((s.b - s.a)[2] / (s.b - s.a)[0]) == pytest.approx(TAN)
    lm.malhar(g)


def test_a_viga_no_esquadro_dela_e_o_recorte_rente_a_mesa_do_apoio():
    p = _da_conta()
    g, face = lt.montar(p), 1000 * p.pilar.secao.tw / 2
    alma, cima, baixo = (1000 * g.peca(f"Viga {n}").poligonos[0] - (face, 0, 0) for n in ("alma", "mesa superior", "mesa inferior"))
    # meio da mesa de cima em v = 199,5 − 4,4 = 195,1, do fim do recorte (s = 151,94) em diante; a de baixo, em v = −195,1, de s = 44,31
    assert cima[np.argmin(cima[:, 0])][[0, 2]] == pytest.approx((151.9375 * COS - 195.1 * SEN, 151.9375 * SEN + 195.1 * COS), abs=0.01)
    assert baixo[np.argmin(baixo[:, 0])][[0, 2]] == pytest.approx((44.3125 * COS + 195.1 * SEN, 44.3125 * SEN - 195.1 * COS), abs=0.01)
    assert 151.9375 * COS - 199.5 * SEN == pytest.approx(90.0)          # a face de fora da mesa, a quina mais perto do apoio
    # na chapa de topo, a alma recortada vai de 2,771 − 169,5/0,96 a 2,771 + 159,5/0,96
    na_ponta = alma[np.abs(alma[:, 0] - 9.5) < 1e-6][:, 2]
    assert (na_ponta.min(), na_ponta.max()) == pytest.approx((-173.7917, 168.9167), abs=0.01)
    [e] = [e for e in g.extremos if not e.preso]
    assert e.eixos == pytest.approx(np.array([(COS, 0, SEN), (0, 1, 0), (-SEN, 0, COS)])) and 1000 * e.aplicacao == pytest.approx((face, 0, 0))


def test_sem_inclinacao_e_a_mesma_ligacao():
    """A viga quase nivelada tem de dar as chapas da horizontal, que têm a conta delas no MET.28k."""
    a, b = (lt.montar(lt.com_reforco(_sugerida(s))) for s in (0.0, 1e-9))
    for q in a.pecas:
        r = b.peca(q.nome)
        assert np.vstack(q.poligonos).min(axis=0) == pytest.approx(np.vstack(r.poligonos).min(axis=0), abs=1e-6)
        assert np.vstack(q.poligonos).max(axis=0) == pytest.approx(np.vstack(r.poligonos).max(axis=0), abs=1e-6)
    assert [s.nome for s in a.soldas] == [s.nome for s in b.soldas] and len(a.parafusos) == len(b.parafusos)


def test_com_a_mesa_de_baixo_o_filete_dela_abre_com_a_viga():
    """W 310 em W 410: só a mesa de cima sai. A de baixo se solda na chapa com o diedro de 90° ± 16,26°, dentro dos 60° a 120° do filete."""
    g = lt.montar(lt.com_reforco(_sugerida(viga=W31)))
    diedros = {s.nome: lm.canto(g, s).diedro for s in g.soldas if s.de == "Viga mesa inferior"}
    assert len(diedros) == 3 and sorted({round(d, 2) for d in diedros.values()}) == [73.74, 106.26]
    lm.malhar(g)


# --- o cálculo ------------------------------------------------------------------------------------------------------------
@pytest.mark.lento
def test_equilibrio_com_os_esforcos_nos_eixos_da_viga():
    """N = −10 e Vz = −30 nos eixos inclinados: na horizontal, −10·0,96 + 30·0,28 = −1,2 kN; na vertical, −10·0,28 − 30·0,96 = −31,6 kN. As reações são o contrário."""
    r = lm.calcular(lt.montar(replace(_da_conta(), elemento=60.0)), rigidez=False)
    [caso] = r.casos
    assert caso.fator == 1.0
    assert np.asarray(caso.reacoes).reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx((1.2, 0.0, 31.6), abs=1e-3)


# --- o que não se aceita, o que se guarda e o ajuste ------------------------------------------------------------------------
@pytest.mark.parametrize("mudar, motivo", (
    ({"tipo": lt.CHAPA_SIMPLES}, "só se calcula com chapa de topo na alma de outra viga"), ({"apoio": lt.MESA}, "só se calcula com chapa de topo na alma de outra viga"),
    ({"viga": replace(lgu.barra("Viga", W41, A), sobe=0.60)}, "mais de 30°"), ({"viga": replace(lgu.barra("Viga", 'U 100 × 40 × 2,00', A), sobe=TAN)}, "perfil I de altura constante"),
    ({"recorte_raio": 35.0}, "raio de 35 mm")))
def test_o_que_nao_se_aceita(mudar, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(replace(_da_conta(), **mudar))


def test_guarda_e_le_sem_mudar_as_ja_guardadas():
    p = lt.com_reforco(_sugerida())
    d = lgu.guardar(p, 5.0, 6.0)
    assert lgu.ler(d).viga == p.viga and "sobe" not in lgu.guardar(_sugerida(0.0), 5.0, 6.0)["viga"] and "sobe" not in d["pilar"]
    assert il.parametros(p)["reforcar"]                      # MET.28o: a inclinação é a do lugar (test_viga_inclinada_no_projeto_met28o)


def test_o_ajuste_alonga_as_chapas():
    a = aj._Ajustador(lt.com_reforco(_sugerida()))
    assert a._reforcar("Viga alma", "teste") and a.p.reforco_comprimento == 250.0 and a.p.viga.sobe == TAN


def test_vigas_dos_dois_lados_na_mesma_reta():
    """A que continua do outro lado desce saindo da ligação; os parafusos que atravessam a alma são os mesmos."""
    p = _sugerida(0.10)
    p = lt.sugerir_outra(p, replace(p.viga, sobe=-0.10))
    g = lt.montar(replace(lt.com_reforco(p), outra=lt.com_reforco(p.outra)))
    lm.malhar(g)
    ca, la = (next(e for e in g.extremos if e.barra == b) for b in ("Viga", "Viga" + lt.OUTRO))
    assert la.eixos[0] == pytest.approx(-ca.eixos[0]) and sum(x.nome.startswith("Reforço da alma") for x in g.pecas) == 4
    assert all(any(lt.OUTRO in n for n in b.pecas) and any(n == "Chapa de topo" for n in b.pecas) for b in g.parafusos)


# --- o detalhe --------------------------------------------------------------------------------------------------------------
def test_o_detalhe_cota_as_chapas_no_esquadro_da_viga():
    """P2 em volta: 383,9 − 9,5 = 374,4 por 243,11 + 163,69 = 406,8. No esquadro, de cima para baixo: 199,5 − 150,2 = 49,3; 310; 199,5 − 159,8 = 39,7."""
    g = lt.montar(_da_conta())
    [linha] = [x for x in dsn.lista_de_materiais(g) if x.descricao.startswith("Reforço")]
    assert (linha.n, linha.descricao) == (2, "Reforço da alma CH 6,3 x 374,4 x 406,8")
    f = dsn._Prancha(dsn.ESCALA, dsn.ESCALA_CHAPA, dsn.pd.ESTILOS[dsn.pd.MODELO_LANCE])
    q = dsn._elevacao(f, g, dsn.solidos(g))
    dsn._cotas_da_elevacao(f, g, q)
    textos = [o.anotacao.texto for o in f.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert sorted(textos) == ["310", "39,7", "49,3"]
    vista, ponto = dsn._plano_do_corte(g)                    # rente à chapa de topo, que acaba a 3,2 + 9,5 do meio da alma do apoio
    assert 1000 * ponto[0] == pytest.approx(3.2 + 9.5 + 1000 * dsn.RENTE) and vista.corte == pytest.approx(-ponto[0])


# --- a tela -----------------------------------------------------------------------------------------------------------------
def test_na_tela_a_inclinacao_so_aparece_na_viga_em_viga_com_chapa_de_topo(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    form = c.secoes[cj.VIGA].layout_conteudo.itemAt(0).layout()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    assert not form.isRowVisible(c.sobe_viga) and c.dados().viga.sobe == 0.0
    c.apoio.setCurrentIndex(c.apoio.findData(lt.VIGA))
    assert form.isRowVisible(c.sobe_viga) and c.sobe_viga.value() == 0.0
    antes = c.recorte_cima.value()
    c.sobe_viga.setValue(20.0)                               # sugere de novo: a viga sobe até a ponta da mesa do apoio
    assert c.dados().viga.sobe == pytest.approx(0.20) and c.recorte_cima.value() > antes
    c.reforco.setValue(6.3)
    assert c.atualizar_previa(), c.erro.text()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPA_SIMPLES))
    assert not form.isRowVisible(c.sobe_viga) and c.dados().viga.sobe == 0.0


def test_a_tela_abre_a_guardada_com_a_inclinacao_inteira(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    p = lt.com_reforco(_sugerida())
    p = replace(p, outra=lt.sugerir_outra(p, replace(p.viga, sobe=-TAN)).outra)
    c.abrir_dados(p, 5.0, 6.0)
    assert c.sobe_viga.value() == pytest.approx(29.2) and c.dados().viga.sobe == TAN and c.dados().outra.viga.sobe == -TAN
    c.trocar_lado(True)
    assert c.sobe_viga.value() == pytest.approx(-29.2) and c.dados().viga.sobe == TAN and c.dados().outra.viga.sobe == -TAN


def test_ao_trocar_o_tipo_a_inclinacao_sai_das_duas_vigas(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    p = lt.com_reforco(_sugerida(0.15))
    c.abrir_dados(replace(p, outra=lt.sugerir_outra(p, replace(p.viga, sobe=-0.15)).outra), 5.0, 6.0)
    for tipo in (lt.CHAPA_SIMPLES, lt.TOPO):
        c.tipo.setCurrentIndex(c.tipo.findData(tipo))
    p = c.dados()
    assert (p.viga.sobe, p.outra.viga.sobe, c.sobe_viga.value()) == (0.0, 0.0, 0.0)


# --- a macro do 3D ----------------------------------------------------------------------------------------------------------
def _no_modelo(sobe: float, acima: float, tipo: str = lgm.TOPO, de_pavimento: bool = False, **valores):
    """W 410 inclinada que sai da V1 (W 310, no topo do nível 4,00) para o lado +Y; o eixo dela cruza a linha da V1 `acima` metros do meio."""
    g = galpao()
    g.mez.vigas.remove(g.v3)                                 # a W 200 que chega à V1 no mesmo lugar
    z = 4.0 - 0.155 + acima
    if de_pavimento:                                         # a viga do pavimento se dá pelo topo, a prumo do eixo
        topo = 4.0 - z - 0.1995
        g.mez.vigas.append(b := el.Viga(nome="V9", pontos=[(3.0, 0.0), (3.0, 4.8)], perfil=W41, dfs=topo, dfs_fim=topo - 4.8 * sobe))
    else:
        g.e.barras_metalicas.append(b := bm.BarraMetalica("B9", inicio=(3.0, 0.0, z), fim=(3.0, 4.8, z + 4.8 * sobe), perfil=W41, funcao="Viga"))
    [x] = fazer(g, tipo, b, g.v1, **({"reforcar": True} if tipo == lgm.TOPO else {}), **valores)
    return g, b, x


@pytest.mark.parametrize("sobe", (TAN, -TAN))
def test_a_macro_poe_as_chapas_onde_a_calculadora_calcula(sobe):
    g, _b, x = _no_modelo(sobe, 0.020)
    assert not x.problema, x.problema
    v, f = {**x.parametros}, gl.gerar(g.e, x)
    v = {k: f.auto.get(k) if q is None else q for k, q in v.items()}
    p = replace(lt.com_reforco(_sugerida(sobe, W41, W31), v["t_reforco"]), t_chapa=v["espessura"], recorte_cima=v["recorte_cima"], recorte_baixo=v["recorte_baixo"],
                recorte_comprimento=v["recorte_comprimento"], recorte_raio=v["recorte_raio"], reforco_comprimento=v["reforco_comprimento"], sobra_sup=v["sobra_cima"],
                sobra_inf=v["sobra_baixo"], solda_alma=v["perna_reforco"] / math.sqrt(2))
    face = 0.0029                                            # tw/2 da V1
    eixo = 4.0 - 0.155 + 0.020 + face * sobe                 # onde o eixo da viga cruza a face da alma
    calculada = lt.montar(replace(p, desnivel=1000 * (4.0 - eixo) - 399 / COS / 2)).peca(ESQ).poligonos[0]
    for chave in ("RA1", "RA2"):
        c = chapa(g, x, chave)
        q = np.array([c.ponto(*a) for a in c.contorno])
        assert sorted((y, z - eixo) for _x, y, z in q.round(9)) == [pytest.approx((a[0], a[2]), abs=2e-5) for a in sorted(calculada.round(9).tolist())]
    for a, b in ((q[0], q[1]), (q[3], q[2])):                # em cima e embaixo, paralelas à viga
        assert (b - a)[2] / (b - a)[1] == pytest.approx(sobe, abs=1e-6)


@pytest.mark.parametrize("de_pavimento", (False, True))
@pytest.mark.parametrize("tipo, comeca", ((lgm.TOPO, 0.0925), (lgm.SIMPLES, 0.0925), (lgm.CANTONEIRAS, 0.0925), (lgm.ENCONTRO, 0.0929)))
@pytest.mark.parametrize("sobe, acima", ((0.20, 0.030), (0.10, 0.030), (-0.20, 0.0), (-0.10, 0.0)))
def test_a_mesa_da_viga_inclinada_para_antes_da_do_apoio(sobe, acima, tipo, comeca, de_pavimento):
    """As mesas da V1 vão a 82,5 mm do eixo, com 9,7 mm de espessura. O que a viga tem na altura delas começa 10 mm além, na quina mais próxima; no recorte
    sem chapa, 90 mm da face da alma, que fica a 2,9."""
    g, b, x = _no_modelo(sobe, acima, tipo, de_pavimento)
    assert not x.problema, x.problema
    solidos = das_vigas(g.e, {b.id})[b.id] if de_pavimento else solidos_do_elemento(g.e, b.id)
    q = np.array([p for s in solidos for p in s.vertices])
    mesa = q[(q[:, 2] > 4.0 - 0.0097) if sobe > 0 else (q[:, 2] < 4.0 - 0.310 + 0.0097)]
    assert len(mesa) and mesa[:, 1].min() == pytest.approx(comeca, abs=2e-4)
    assert not choques.da_ligacao(g.e, x, gl.gerar(g.e, x))


def test_a_macro_recusa_a_viga_ingreme():
    with pytest.raises(Exception, match="30°"):
        _no_modelo(0.65, 0.0)


def test_no_modelo_os_cordoes_das_duas_chapas_levam_a_forca_juntos():
    """60 kN para baixo na ponta, com os cordões das duas chapas na chapa de topo a prumo, de altura (z1 − z0)/cos θ: 60/(2·H) em cada um."""
    g, b, x = _no_modelo(TAN, 0.020)
    por = x.criadas
    v = sm.Verificador(g.projeto, g.e, None)
    v.esforcos = object()                                    # o que o pórtico daria entra direto em `_pontas`
    soldas = {k: next(s for s in g.e.soldas_metalicas if s.id == por[k]) for k in ("SR", "ST")}
    contorno = np.array(chapa(g, x, "RA1").contorno)
    alto = float(np.ptp(contorno[np.isclose(contorno[:, 0], contorno[:, 0].min(), atol=1e-6)][:, 1]))
    meio = np.mean([c.a + c.b for k in ("RA1", "RA2") for c in v.das_soldas[(por["ST"], por[k])][0][4][0].cordoes], axis=0) / 2
    nos = [no for no in v.de if len(no) == 3 and no[0] == b.id]
    assert nos
    for no in nos:
        v._pontas[no] = ["ELU"], np.array([[0.0, 0.0, -60.0]]), np.zeros((1, 3)), meio
    for k in ("RA1", "RA2"):
        r = v.uma(soldas["ST"], por[k])
        metal = next(c for c in r.conferencias if c.titulo == "Metal da solda")
        assert r.situacao == sm.ATENDE and r.comprimento == pytest.approx(1000 * alto, abs=0.5) and metal.sd == pytest.approx(60.0 / (2 * alto), rel=0.01)
        assert v.uma(soldas["SR"], por[k]).situacao == sm.ATENDE
