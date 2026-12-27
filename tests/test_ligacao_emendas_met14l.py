"""MET.14l: emendas de pilar e de cantoneira (D-4270 a D-4272). Oráculos à mão nas docstrings: equilíbrio entre o contato das pontas e as talas, divisão da força pelos
parafusos, corte duplo, redução do calço (NBR 8800:2024, 6.5.7.2) e contato usinado (6.6.2)."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.aco import concordancia
from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as de

ACO, A36 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0), lm.Aco("ASTM A36", 250.0, 400.0)
E = em.Emenda
PEQUENO, L = "W 200 × 46,1", 'L 3" × 5/16"'


def _pilar(cima: str = PEQUENO, baixo: str = "", casos: dict | None = None, **k) -> lt.Parametros:
    p = lt.sugerir(lt.EMENDA_PILAR, lt.Barra("Pilar de cima", se.secao(cima), ACO), lt.Barra("Pilar de baixo", se.secao(baixo or cima), ACO), emenda=E(**k))
    p.casos = casos or {"C": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0)}
    return p


def _barra(como: str, n: float = 100.0, perfil: str = L) -> lt.Parametros:
    p = lt.sugerir(lt.EMENDA_L, lt.Barra("Barra", se.secao(perfil), A36), emenda=E(barra=como))
    p.casos = {"T": (n,)}
    return p


def _calcular(p: lt.Parametros) -> lm.Resultado:
    g = lt.montar(p)
    g.flambagem = 0
    return lm.calcular(g, rigidez=False)


def _dos(c: lm.ResultadoCaso, r: lm.Resultado, comeca: str) -> list[float]:
    return [c.parafusos[b.nome].corte for b in r.ligacao.parafusos if b.nome.startswith(comeca)]


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("cima,baixo", [("W 250 × 73,0", "W 250 × 73,0"), ("W 310 × 38,7", "W 310 × 52,0"), ("W 150 × 22,5", "W 150 × 37,1"), ("W 610 × 125,0", "W 610 × 125,0")])
@pytest.mark.parametrize("como", [{}, {"encostadas": False}, {"como": em.CHAPAS}])
def test_a_medida_de_partida_do_pilar_monta_e_cumpre_as_distancias(cima, baixo, como):
    g = lt.montar(_pilar(cima, baixo, **como))
    lm.malhar(g)
    assert [f"{v.elemento}: {v.conferencia.titulo}" for v in lm._disposicao(g) if not v.conferencia.ok] == []


def test_a_porca_da_alma_fica_livre_da_tala_de_dentro():
    g = lt.montar(_pilar("CVS 300 × 94", mesas=em.DENTRO))
    lm.malhar(g)
    assert any(b.nome.startswith("A") for b in g.parafusos)


@pytest.mark.parametrize("como", em.DA_CANTONEIRA)
@pytest.mark.parametrize("perfil", [L, 'L 2.1/2" × 1/4"', 'L 4" × 3/8"', 'L 6" × 1/2"'])
def test_a_medida_de_partida_da_cantoneira_monta_e_cumpre_as_distancias(como, perfil):
    g = lt.montar(_barra(como, perfil=perfil))
    lm.malhar(g)
    assert [f"{v.elemento}: {v.conferencia.titulo}" for v in lm._disposicao(g) if not v.conferencia.ok] == []


def test_o_pilar_fica_em_pe_com_o_de_cima_carregado():
    g = lt.montar(_pilar())
    cima, baixo = (next(e for e in g.extremos if e.barra == n) for n in ("Pilar de cima", "Pilar de baixo"))
    assert not cima.preso and baixo.preso and cima.origem[2] > 0 > baixo.origem[2]
    direita = np.concatenate(g.peca("Pilar de cima mesa direita").poligonos)
    assert direita[:, 0].mean() == pytest.approx((0.203 - 0.011) / 2, abs=1e-4)                    # W 200 × 46,1: h 203 mm, tf 11 mm


def test_os_calcos_ocupam_a_diferenca_das_alturas():
    """W 310 × 38,7 (h 310, tw 5,8 mm) sobre W 310 × 52,0 (317 e 7,6), pelo eixo: (317 − 310)/2 = 3,5 mm em cada mesa e (7,6 − 5,8)/2 = 0,9 mm de cada lado da alma."""
    g = lt.montar(_pilar("W 310 × 38,7", "W 310 × 52,0"))
    assert sorted(round(1000 * c.peca.t, 3) for c in g.calcos) == [0.9, 0.9, 3.5, 3.5]
    assert all(c.entre[1].startswith("Pilar de cima") for c in g.calcos)


@pytest.mark.parametrize("face,calcadas", [(em.DIREITA, ["esquerda"]), (em.ESQUERDA, ["direita"])])
def test_alinhado_por_uma_face_o_calco_vai_todo_para_a_outra(face, calcadas):
    """317 − 310 = 7 mm num lado só."""
    g = lt.montar(_pilar("W 310 × 38,7", "W 310 × 52,0", alinhado=face, encostadas=False))
    das_mesas = [c for c in g.calcos if "tala de fora" in c.peca.nome]
    assert [(c.entre[1].split()[-1], round(1000 * c.peca.t, 3)) for c in das_mesas] == [(calcadas[0], 7.0)]


@pytest.mark.parametrize("mexe,texto", [
    (lambda p: setattr(p, "furos_mesa", lt.Furacao(19.05)), "não tem parafusos nas mesas"), (lambda p: setattr(p, "altura_chapa", 190.0), "não cabe na parte reta"),
    (lambda p: setattr(p.pilar, "nome", "Pilar de cima"), "mesmo nome"), (lambda p: (setattr(p.emenda, "encostadas", False), setattr(p, "folga", 0.0)), "pelo menos 1 mm")])
def test_o_que_a_emenda_do_pilar_recusa(mexe, texto):
    p = _pilar()
    mexe(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


def test_pilares_de_familias_diferentes_pedem_as_chapas_de_topo():
    """W 250 (253 mm) sobre W 310 (308 mm): (308 − 253)/2 = 27,5 mm de calço, acima dos 19 mm de 6.5.7.2; e as mesas nem se tocam."""
    with pytest.raises(lm.LigacaoInvalida, match="calços passariam de 19 mm"):
        lt.montar(_pilar("W 250 × 73,0", "W 310 × 97,0", encostadas=False))
    with pytest.raises(lm.LigacaoInvalida, match="desencontradas"):
        lt.montar(_pilar("W 250 × 73,0", "W 310 × 97,0"))
    lt.montar(_pilar("W 250 × 73,0", "W 310 × 97,0", como=em.CHAPAS))


def test_a_aba_de_44_mm_leva_parafuso_de_meia_polegada():
    """L 1.3/4": linha a 25 mm da quina e 19 mm de borda mínima somam 44 mm, dentro dos 44,45 mm da aba."""
    g = lt.montar(_barra(em.L_FORA, perfil='L 1.3/4" × 3/16"'))
    lm.malhar(g)
    assert {b.d for b in g.parafusos} == {12.7} and all(v.conferencia.ok for v in lm._disposicao(g))


@pytest.mark.parametrize("perfil", ['L 1" × 1/8"', 'L 1.1/2" × 3/16"'])
def test_a_cantoneira_pequena_pede_solda(perfil):
    with pytest.raises(lm.LigacaoInvalida, match="emende-a com solda"):
        _barra(em.L_FORA, perfil=perfil)


# --- as contas da norma ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("ts,sobra", [(0.0, 1.0), (6.3, 1.0), (12.5, 1 - 0.0154 * 6.2), (19.0, 1 - 0.0154 * 12.7)])
def test_o_calco_reduz_o_parafuso(ts, sobra):
    """6.5.7.2 a): 1 − 0,0154·(ts − 6,3), de 6,3 a 19 mm. Em 12,5 mm sobra 0,9045; em 19 mm, 0,8044."""
    c = lig.classe("ASTM A325")
    sem, com = (lig.corte(50.0, 19.05, c, calco=t).rd for t in (0.0, ts))
    assert com / sem == pytest.approx(sobra, abs=1e-4)
    assert lig.combinados(0.0, 50.0, 19.05, c, calco=ts).aproveitamento == pytest.approx(lig.combinados(0.0, 50.0, 19.05, c).aproveitamento / sobra ** 2, rel=1e-3)


def test_o_calco_acima_de_19_mm_nao_tem_conta():
    with pytest.raises(ValueError, match="acima de 19 mm"):
        lig.reducao_do_calco(19.1)


def test_o_contato_usinado():
    """1,8·A·fy/γa2 com A = 200 × 10 = 2.000 mm², fy = 345 MPa e γa2 = 1,35: 1,8·2000·345/1,35/1000 = 920 kN."""
    assert lig.contato_usinado(460.0, 2000.0, 345.0).rd == pytest.approx(920.0)
    assert lig.contato_usinado(460.0, 2000.0, 345.0).aproveitamento == pytest.approx(0.5)


def test_a_compressao_num_canto_so_conta_a_area_centrada_nela():
    """Mesa de 200 × 10 mm em 10 trechos de 20 mm. Por igual: os 2.000 mm². Só os 3 primeiros, por igual: centro a 30 mm da ponta, 60 mm de largura, 600 mm².
    Em triângulo de 3:2:1 neles: centro em (3·10 + 2·30 + 1·50)/6 = 23,33 mm, 46,67 mm de largura, 466,7 mm²."""
    q = lm.Encosto("x", "a", "b", np.zeros(3), np.array([0.0, 0.2, 0.0]), 0.010, np.array([1.0, 0, 0]))
    canto = lambda *f: np.array([*f, *[0.0] * (10 - len(f))])  # noqa: E731
    assert lm.area_centrada(q, np.ones(10)) == pytest.approx(2000.0)
    assert lm.area_centrada(q, canto(5, 5, 5)) == pytest.approx(600.0)
    assert lm.area_centrada(q, canto(3, 2, 1)) == pytest.approx(466.7, abs=0.1)
    assert lm.area_centrada(q, canto(3, 2, 1)[::-1]) == pytest.approx(466.7, abs=0.1)


# --- o pilar com talas ----------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def encostado() -> lm.Resultado:
    return _calcular(_pilar(casos={"C": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0), "T": (120.0, 0.0, 0.0, 0.0, 0.0, 0.0), "M": (-60.0, 0.0, 0.0, 0.0, 30.0, 0.0)}))


def test_na_compressao_o_contato_leva_quase_tudo(encostado):
    """O que não passa pelas pontas passa pelas talas, e as talas, só presas pelos parafusos, são bem mais moles: contato entre 90 % e 100 % de 300 kN, igual nas duas mesas."""
    c = encostado.casos[0]
    assert c.fator == pytest.approx(1.0) and 0.90 * 300 < sum(c.encostos.values()) <= 300.5
    assert c.encostos["Contato, mesa direita"] == pytest.approx(c.encostos["Contato, mesa esquerda"], rel=0.02)
    assert max(_dos(c, encostado, "M")) < 8.0


def test_o_momento_no_eixo_fraco_aperta_so_um_canto_das_mesas():
    """Mesas de 5,7 e 8,9 mm alinhadas por fora, com o contato em parte da espessura: N = −59,6 kN e Mz = 5 kN·m empurram cada mesa num canto de uns 30 mm, e a
    tensão ali passa de 1,8·345/1,35 = 460 MPa. Pela área inteira daria 1/3 disso."""
    r = _calcular(_pilar("W 310 × 21,0", "W 310 × 28,3", {"Mz": (-59.6, 0.0, 0.0, 0.0, 0.0, 5.0)}, alinhado=em.DIREITA))
    c = r.casos[0]
    q = max(r.ligacao.encostos, key=lambda q: c.encostos[q.nome] / c.areas_de_contato[q.nome])
    assert c.areas_de_contato[q.nome] < 0.4 * q.area
    assert not r.ok and max(v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.item == "6.6.2") > 1.0


def test_na_tracao_as_pontas_se_soltam_e_as_talas_levam_tudo(encostado):
    """120 kN nos 8 parafusos das mesas e 2 ou mais da alma, estes em corte duplo: a soma dos cortes de cada lado fecha os 120 kN, e o contato é nulo."""
    c, g = encostado.casos[1], encostado.ligacao
    assert sum(c.encostos.values()) == 0.0
    soma = sum(c.parafusos[b.nome].corte * (len(b.pecas) - 1) for b in g.parafusos if b.centro[2] > 0)
    assert soma == pytest.approx(120.0, rel=0.03)


def test_o_momento_que_abre_um_lado_passa_pelas_talas_dele(encostado):
    """N = −60 kN e My = +30 kN·m, com o braço entre os meios das mesas z = 203 − 11 = 192 mm: na mesa direita, tração de 30/0,192 − 60/2 = 126 kN, menos o que a alma leva;
    na esquerda, compressão, toda no contato. My positivo traciona a direita."""
    c, g = encostado.casos[2], encostado.ligacao
    direita = sum(c.parafusos[b.nome].corte for b in g.parafusos if b.nome.startswith("M") and b.centro[2] > 0 and b.centro[0] > 0)
    assert c.encostos["Contato, mesa direita"] == 0.0 and c.encostos["Contato, mesa esquerda"] > 100.0
    assert 0.6 * 126 < direita < 1.02 * 126


def test_o_contato_entra_na_verificacao(encostado):
    v = [v for v in encostado.verificacoes if v.conferencia.titulo == "Contato entre as pontas"]
    assert v and all(x.conferencia.ok for x in v)
    # mesa: 203 × 11 mm; Rd = 1,8·2233·345/1,35/1000 = 1.027 kN
    assert max(x.conferencia.rd for x in v) == pytest.approx(1.8 * 203 * 11 * 345 / 1.35 / 1e3, rel=0.01)


def test_com_talas_dos_dois_lados_o_parafuso_corta_em_dois_planos():
    """120 kN com folga entre as pontas: cada parafuso das mesas leva a força dele em dois planos, e a soma fecha."""
    p = _pilar(casos={"T": (120.0, 0.0, 0.0, 0.0, 0.0, 0.0)}, mesas=em.DUPLAS, encostadas=False)
    r = _calcular(p)
    g, c = r.ligacao, r.casos[0]
    assert not c.encostos and {len(b.pecas) for b in g.parafusos} == {3}
    assert sum(2 * c.parafusos[b.nome].corte for b in g.parafusos if b.centro[2] > 0) == pytest.approx(120.0, rel=0.05)


def test_nas_chapas_de_topo_o_cortante_divide_se_pelos_parafusos():
    """Vz = 40 kN em 4 parafusos iguais, sem momento na junta: 10 kN em cada um."""
    p = _pilar(casos={"V": (0.0, 0.0, 40.0, 0.0, 0.0, 0.0)}, como=em.CHAPAS)
    r = _calcular(p)
    assert len(r.ligacao.parafusos) == 4
    assert [x.corte for x in r.casos[0].parafusos.values()] == pytest.approx([10.0] * 4, rel=0.03)


# --- a cantoneira ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("como,planos", [(em.L_FORA, 1), (em.L_CHAPAS, 1), (em.L_DUPLA, 2), (em.TRASPASSE, 1)])
def test_a_forca_da_cantoneira_divide_se_pelos_parafusos(como, planos):
    """100 kN no centro de gravidade de uma cantoneira de abas iguais, com 2 parafusos em cada aba: 25 kN em cada um, em média, ou 12,5 kN por plano com cobrejunta dos dois
    lados."""
    r = _calcular(_barra(como))
    c, g = r.casos[0], r.ligacao
    deste = [b for b in g.parafusos if como == em.TRASPASSE or b.centro[0] > 0]
    assert len(deste) == 4 and {len(b.pecas) - 1 for b in deste} == {planos}
    assert np.mean([c.parafusos[b.nome].corte for b in deste]) == pytest.approx(25.0 / planos, rel=0.05)


# --- desenho, ajuste, arquivo ---------------------------------------------------------------------------------------------
def _vazio(p: lt.Parametros) -> lm.Resultado:
    v = np.zeros(0)
    return lm.Resultado(lt.montar(p), v, v, v, [], [])


def test_o_detalhe_lista_os_calcos_e_fecha_a_fresta_da_malha():
    p = _pilar("W 310 × 38,7", "W 310 × 52,0")
    g = lm.com_os_calcos(lt.montar(p))
    lista = {x.descricao: x.n for x in de.lista_de_materiais(g)}
    assert any(k.startswith("Calço, tala de fora CH 3,5") and n == 2 for k, n in lista.items())
    assert min(float(c[2]) for q in g.pecas if q.barra == "Pilar de cima" for pol in q.poligonos for c in pol) == pytest.approx(0.0, abs=1e-9)
    # o parafuso aperta tala 12,5 + calço 3,5 + mesa 9,7 = 25,7 mm em cima, e 12,5 + 13,2 = 25,7 embaixo
    assert {round(de.aperto(g, b), 1) for b in g.parafusos if b.nome.startswith("M")} == {25.7}


@pytest.mark.parametrize("p", [_pilar("W 310 × 38,7", "W 310 × 52,0"), _pilar("W 250 × 73,0", "W 310 × 97,0", como=em.CHAPAS), _barra(em.L_DUPLA), _barra(em.TRASPASSE)],
                         ids=["talas", "chapas", "cantoneira", "traspasse"])
def test_o_detalhe_sai_com_elevacao_corte_e_lista(p):
    doc = de.documento(_vazio(p), "E1", de.perfis_dos(p))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert {"ELEVAÇÃO", "CORTE A-A", "LISTA DE MATERIAIS"} <= set(textos)


@pytest.mark.parametrize("p", [_pilar(), _pilar(mesas=em.DUPLAS, encostadas=False, alinhado=em.DIREITA), _pilar(como=em.CHAPAS), _barra(em.TRASPASSE)])
def test_guarda_e_le_de_volta(p):
    assert lgd.ler(lgd.guardar(p)) == p


def test_o_3d_do_projeto_diz_que_ainda_nao_tem_macro():
    with pytest.raises(il.NaoVaiAo3D, match="ainda não tem macro"):
        il.parametros(_pilar())


def test_a_cobrejunta_tem_a_curva_da_cantoneira():
    p = _barra(em.L_FORA)
    raios = concordancia.da_ligacao(p)
    assert raios["Barra"].raio == raios["Barra" + lt.OUTRO].raio > 0 and em.COBREJUNTA in raios


def test_o_ajuste_engrossa_a_cobrejunta_que_reprova():
    """150 kN numa cobrejunta de 3,2 mm: as duas abas têm 2 · 77,8 · 3,2 = 498 mm², que escoam com 250/1,1 · 498 = 113 kN. O ajuste muda a chapa, não a barra."""
    p = _barra(em.L_FORA, 150.0)
    p.t_chapa, p.aco_chapa = 3.2, A36
    a = aj.ajustar(p, 5.0, 5.0)
    assert a.ok, a.motivo
    assert "Chapa da emenda" in {m.o_que for m in a.mudancas} and a.parametros.t_chapa > 3.2
    assert a.parametros.viga == p.viga


def test_parafuso_maior_na_emenda_continua_cumprindo_as_distancias():
    """3/4 → 7/8 pol nas talas: a fila afasta-se da ponta do pilar, e a tala acompanha. Quando o passo não chega para o maior, `_cabe` recusa e o ajuste muda a classe."""
    p = _pilar("W 250 × 73,0")
    q = aj._Ajustador(p)
    novo = q._com_furos(22.2, p.furos.classe)
    g = lt.montar(novo)
    lm.malhar(g)
    assert {b.d for b in g.parafusos} == {22.2}
    assert [v.conferencia.titulo for v in lm._disposicao(g) if not v.conferencia.ok] == []
