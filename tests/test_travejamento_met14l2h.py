"""MET.14l2h: travejamento de perfis duplos lançado no modelador: geometria, soldas, parafusos, divisão da barra, conferência no pórtico e pranchas.

Oráculos à mão em cada teste (NBR 8800:2024, 5.2.8 e 5.3.6; EN 1993-1-1, 6.4.1; RCSC 2014, tabela C-2.2, para o comprimento do parafuso)."""
import math

import numpy as np
import pytest

from estructo.aco import secoes as sc
from estructo.aco import travejamento_na_barra as tj
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.aplicacoes import ligar_pecas as lp
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import pre_moldado as pm

L3 = '2L 3" × 1/4" (6,3 mm)'
U6 = '2U 6" × 12,20 (6,3 mm)'
EM_U = '2L 2.1/2" × 1/4" em U (144 mm)'
W, U8 = "W 200 × 26,6", 'U 8" × 17,10'


def _edificio(*barras):
    e = Edificio(nome="E", uso="Residencial", tipo_estrutura=pm.METALICA, pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    p = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(p, e)
    for k, (a, b, perfil) in enumerate(barras, 1):
        e.barras_metalicas.append(bm.BarraMetalica(f"B{k}", inicio=a, fim=b, perfil=perfil, funcao="Diagonal"))
    return p, e


def _uma(perfil, L=3.0):
    return ((0.0, 0.0, 1.0), (L, 0.0, 1.0), perfil),


def _duas(perfil, d=0.3, L=3.0):
    return ((0.0, 0.0, 1.0), (L, 0.0, 1.0), perfil), ((0.0, d, 1.0), (L, d, 1.0), perfil)


def _lancar(barras, **valores):
    p, e = _edificio(*barras)
    h = cm.Historico(p)
    h.executar(lm.lancar(e, lp.candidatas(e, lm.TRAVEJAMENTO, [b.id for b in e.barras_metalicas], {**lm.padroes(lm.TRAVEJAMENTO), **valores})))
    return p, e, h


def _caixas(e):
    """[(mínimo, máximo)] em mm de cada chapa, no plano dela."""
    return [(q.min(0), q.max(0)) for q in (1000 * np.array([c.ponto(*a) for a in c.contorno]) for c in e.chapas_metalicas)]


# --- a geometria --------------------------------------------------------------------------------------------------------
def test_a_chapa_entre_as_costas():
    """3 m de 2L 3" × 1/4": duas chapas, nos terços (5.3.6.1). A chapa enche a folga de 6,3 mm e passa das abas a perna de 3 mm (6.2.6.2.1, chapa de 6,35) e mais 3 de cada
    lado: 76,2 + 12 = 88,2 mm, com 60 ao longo da barra."""
    _p, e, _h = _lancar(_uma(L3))
    assert [c.espessura for c in e.chapas_metalicas] == [6.3, 6.3]
    for (a, b), x in zip(_caixas(e), (1000.0, 2000.0)):
        assert a == pytest.approx([x - 30, 0, 1000 - 44.1], abs=0.05) and b == pytest.approx([x + 30, 0, 1000 + 44.1], abs=0.05)


def test_os_cordoes_correm_ao_longo_das_abas_e_nao_dentro_da_folga():
    """Quatro cordões de 60 mm por chapa: nas duas bordas da aba, um de cada lado da chapa."""
    _p, e, _h = _lancar(_uma(L3))
    linhas = [1000 * np.array(q) for s in sd.da_ligacao(e, e.ligacoes_metalicas[0]) for q in s.linhas]
    assert len(linhas) == 8 and sum(np.linalg.norm(b - a) for a, b in linhas) == pytest.approx(8 * 60)
    for a, b in linhas:
        assert abs((b - a)[0]) == pytest.approx(60) and abs(a[1]) == pytest.approx(3.15, abs=0.05) and abs(a[2] - 1000) == pytest.approx(38.1, abs=0.05)


def test_a_cantoneira_dobrada_assenta_nas_mesas_com_a_aba_para_fora():
    """A aba que não toca o perfil tem 50 mm e sobe da face de cima das mesas, a 1000 + 38,1 mm."""
    _p, e, _h = _lancar(_uma(L3), peca=lm.CANTONEIRA_DOBRADA)
    c = e.chapas_metalicas[0]
    assert c.aba == pytest.approx(0.050)
    from estructo.geometria.solidos import solidos_do_elemento
    s, = solidos_do_elemento(e, c.id)
    z = [1000 * p[2] for p in s.vertices]
    assert min(z) == pytest.approx(1038.1, abs=0.1) and max(z) == pytest.approx(1088.1, abs=0.1)


@pytest.mark.parametrize("valores, quantas, primeiro, ultimo", (({"quantidade": 4}, 4, 600.0, 2400.0), ({"quantidade": 3, "recuo": 500.0}, 3, 500.0, 2500.0), ({"passo": 500.0}, 5, 500.0, 2500.0),
                                                              ({"quantidade": 1}, 1, 1500.0, 1500.0)))
def test_quantidade_recuo_e_passo(valores, quantas, primeiro, ultimo):
    """Barra de 3 m: n peças a L/(n + 1); com recuo, entre ele e o do outro lado; com passo de 500, seis vãos."""
    _p, e, _h = _lancar(_uma(L3), **valores)
    meios = [float((a + b)[0] / 2) for a, b in _caixas(e)]
    assert len(meios) == quantas and (min(meios), max(meios)) == pytest.approx((primeiro, ultimo))
    assert np.ptp(np.diff(sorted(meios))) == pytest.approx(0, abs=0.01) if quantas > 2 else True


def test_dois_perfis_separados_levam_chapas_em_cima_e_embaixo_ate_as_pontas():
    """Dois W 200 × 26,6 (h = 207) a 300 mm: as chapas assentam a ±103,5 mm do eixo, e a primeira e a última vão rentes às pontas."""
    _p, e, _h = _lancar(_duas(W))
    cs = _caixas(e)
    assert {round(float(a[2]) - 1000, 1) for a, _b in cs} <= {103.5 + t / 2 for t in (0.0, 6.3, 8.0)} | {-103.5 - t / 2 for t in (0.0, 6.3, 8.0)}
    assert min(a[0] for a, _b in cs) == pytest.approx(0, abs=0.1) and max(b[0] for _a, b in cs) == pytest.approx(3000, abs=0.1)
    assert len(cs) % 2 == 0


def test_a_arruela_em_cunha_entra_no_comprimento_do_parafuso():
    """U laminado: a mesa inclina 1:6 e pede a arruela em cunha da ASTM F436, 7,9 mm no meio. ø3/4": aperto 15,9 + 1" da porca + 4 da arruela + 7,9 = 53,2 mm → 2 1/4" (57,2).
    Sem a cunha seriam 45,3 mm → 2". No W, de mesa reta, não há cunha."""
    _p, e, _h = _lancar(_duas(U8), prender=lm.PARAFUSADA, diametro='3/4"')
    g = e.parafusos_metalicos[0]
    aperto = 1000 * pa.pegas(e, g)[0].espessura
    assert aperto == pytest.approx(6.3 + 9.6, abs=2.0)                            # a chapa e a mesa de tf = 9,9 no furo
    assert g.comprimento == '2 1/4"' and 57.15 >= aperto + 25.4 + 4 + 7.94 > 50.8
    assert any("cunha" in a for a in lm_avisos(e))
    _p, e, _h = _lancar(_duas(W), prender=lm.PARAFUSADA)
    assert not any("cunha" in a for a in lm_avisos(e))


def lm_avisos(e):
    from estructo.geometria import ligacoes_metalicas as gl
    return gl.gerar(e, e.ligacoes_metalicas[0]).avisos


@pytest.mark.parametrize("barras, valores, texto", (
    (_duas(U8, 4.0), {}, "longe demais"),
    ((*_duas(W)[:1], ((0.0, 0.3, 1.0), (3.0, 0.4, 1.0), W)), {}, "não são paralelos"),
    (_duas(U8), {"quantidade": 60}, "não cabem no comprimento"),
    (_duas(U8), {"largura": 100.0}, "não chega aos dois perfis"),
    (_uma(L3), {"espessura": 8.0}, "o afastamento dos dois perfis é de 6,3 mm"),
    (_uma(EM_U), {"peca": lm.ENTRE_AS_COSTAS}, "só a dupla cantoneira e os dois U pelas costas"),
    (_uma(L3), {"filas": 2, "prender": lm.PARAFUSADA}, "não cabem em 60 mm")))
def test_o_que_nao_cabe_diz_por_que(barras, valores, texto):
    p, e = _edificio(*barras)
    with pytest.raises((lm.LigacaoInvalida, cm.ComandoRecusado), match=texto):
        cm.Historico(p).executar(lm.lancar(e, lp.candidatas(e, lm.TRAVEJAMENTO, [b.id for b in e.barras_metalicas], {**lm.padroes(lm.TRAVEJAMENTO), **valores})))


def test_da_janela_saem_os_pares_vizinhos_e_a_barra_dupla():
    """Dois pares de U a 2 m um do outro e uma dupla cantoneira: três travejamentos, cada U com o vizinho dele."""
    _p, e = _edificio(*_duas(U8), *(((0.0, y, 1.0), (3.0, y, 1.0), U8) for y in (2.0, 2.3)), ((0.0, 5.0, 1.0), (3.0, 5.0, 1.0), L3))
    nome = {b.id: b.nome for b in e.barras_metalicas}
    x = lp.candidatas(e, lm.TRAVEJAMENTO, list(nome))
    assert sorted(sorted(nome[i] for i in c.pecas) for c in x) == [["B1", "B2"], ["B3", "B4"], ["B5"]]


# --- mexer na barra -----------------------------------------------------------------------------------------------------
def test_dividir_a_barra_deixa_cada_pedaco_com_o_seu():
    _p, e, h = _lancar(_uma(L3, 4.0), quantidade=5)
    h.executar(lm.ajustar_ligacoes(e, ee.dividir(e, [e.barras_metalicas[0].id], partes=2)))
    assert [x.pecas for x in e.ligacoes_metalicas] == [[b.id] for b in e.barras_metalicas]
    assert [x.parametros["quantidade"] for x in e.ligacoes_metalicas] == [3, 3] and len(e.chapas_metalicas) == 6          # metade de 5, para cima
    assert all(not x.problema for x in e.ligacoes_metalicas)
    h.desfazer()
    assert len(e.ligacoes_metalicas) == 1 and len(e.chapas_metalicas) == 5


def test_apagar_o_travejamento_leva_as_pecas():
    _p, e, h = _lancar(_uma(L3), prender=lm.PARAFUSADA)
    h.executar(cm.apagar(e, [e.ligacoes_metalicas[0].id]))
    assert not e.chapas_metalicas and not e.parafusos_metalicos and len(e.barras_metalicas) == 1


# --- a norma ------------------------------------------------------------------------------------------------------------
A36 = aco("ASTM A36")


def _na(perfil, L, **valores):
    _p, e, _h = _lancar(_uma(perfil, L), **valores)
    b = e.barras_metalicas[0]
    return tj.da_peca(tj.no_modelo(e)[b.id], np.array(b.inicio), np.array(b.fim))


def _conferir(perfil, L, n, t):
    esf = np.zeros((1, 3, 6))
    esf[0, :, 0] = -n
    q = ve._Peca(bm.BarraMetalica(), "Barra", perfil, [], [0.0, L], lx=L, ly=L, trechos=[(0.0, L)], travejamento=t)      # noqa: SLF001
    return ve._verificar_peca(q, A36, ["C1"], np.linspace(0, L, 3), esf)                                                 # noqa: SLF001


def test_o_que_a_conta_le_do_modelo():
    t = _na(L3, 3.0, quantidade=3, recuo=500.0)                                   # em 0,5, 1,5 e 2,5 m: o maior espaço é de 1 m
    assert (t.quantas, t.soldada, t.entre_as_costas, t.comprimento) == (3, True, True, pytest.approx(60.0)) and t.passo == pytest.approx(1.0)
    t = _na(U6, 3.0, prender=lm.PARAFUSADA, diametro='5/8"', peca=lm.CANTONEIRA_DOBRADA)
    assert not t.soldada and not t.entre_as_costas and t.parafuso == pytest.approx(15.875, abs=0.1) and t.quantas == 2     # as das duas faces contam uma vez


@pytest.mark.parametrize("parafusada", (False, True))
def test_a_compressao_usa_o_espacamento_lancado(parafusada):
    """Dois U pelas costas, 4 m, cinco chapas: a = 400/6 = 66,7 cm. Ne,y = π²·E·Iy/L² cai por λ0²/(λ0² + (k·a/rmín)²), com k = 1 no aperto normal e 0,75 na solda, que só
    conta se a/rmín passa de 40 (5.3.6.3); depois, 0,658^λ²·Q·A·fy/1,10 (5.3.3)."""
    s, L = sc.secao(U6), 4.0
    t = _na(U6, L, quantidade=5, **({"prender": lm.PARAFUSADA} if parafusada else {}))
    assert t.passo == pytest.approx(L / 6)
    l0, entre = L / s.ry, L / 6 / s.rmin_componente
    assert entre > 40
    k = 1.0 if parafusada else 0.75
    ne = math.pi ** 2 * 200e6 * s.iy / L ** 2 * l0 ** 2 / (l0 ** 2 + (k * entre) ** 2)
    ny = s.area * 250e3
    lam = math.sqrt(ny / ne)
    assert lam > 1.5
    pior, avisos = _conferir(U6, L, 5.0, t)
    assert pior["Compressão"].resistente == pytest.approx(0.877 / lam ** 2 * ny / 1.10, rel=2e-3)
    assert avisos[0].startswith("O travejamento TV1 entra na conta: 5 peças no trecho, a até 0,67 m")


def test_poucas_pecas_deixam_a_barra_sem_conta():
    """Uma só não faz a barra composta (5.3.6.1)."""
    with pytest.raises(Exception, match="Aumente a quantidade do travejamento TV1"):
        tj.compressao(sc.secao(L3), A36, 3.0, 3.0, None, _na(L3, 3.0, quantidade=1))


def test_a_ligacao_recebe_o_cortante_da_barra_torta():
    """Duas L 3" × 5/16" (A = 11,48 cm², ȳ = 2,197 cm, rmín = 1,50 cm) com chapa de 6,3 mm, 3 m e três chapas: o caso à mão de `test_a_chapa_espacadora_a_mao`, N = 150 kN e um
    parafuso sem protensão: 11,35 kN em cada chapa, que passam de um perfil para ela e dela para o outro."""
    perfil = '2L 3" × 5/16" (6,3 mm)'
    t = _na(perfil, 3.0, quantidade=3, prender=lm.PARAFUSADA, diametro='5/8"')
    _qual, contas = tj.na_ligacao(sc.secao(perfil), A36, 3.0, t, [150.0], [0.0])
    corte = next(c for c in contas if "isalhamento no parafuso" in c.titulo)
    # em cada plano, 0,4·Ab·fub/γa2, com a rosca no corte (6.3.3.2): ø5/8", A325
    assert corte.sd == pytest.approx(11.35, rel=5e-3) and corte.rd == pytest.approx(0.4 * math.pi * 1.5875 ** 2 / 4 * 82.5 / 1.35, rel=5e-3)
    _qual, menor = tj.na_ligacao(sc.secao(perfil), A36, 3.0, _na(perfil, 3.0, quantidade=5, prender=lm.PARAFUSADA, diametro='5/8"'), [150.0], [0.0])
    assert max(c.sd / c.rd for c in menor) < max(c.sd / c.rd for c in contas)


def test_no_portico_o_travejamento_entra_na_barra_e_o_que_falta_reprova():
    from tests.test_perfis_compostos_as4a import ROTULADA, _barra, _de, _galpao, _v, _verificar
    dupla = '2L 4" × 3/8" (8 mm)'

    def verificar(**valores):
        p, e = _galpao()
        b = _barra(e, (0.0, 0.0, 1.0), (6.0, 0.0, 4.0), perfil=dupla, **ROTULADA, carga_permanente=0.2, carga_variavel=0.3)
        if valores:
            cm.Historico(p).executar(lm.lancar(e, lp.candidatas(e, lm.TRAVEJAMENTO, [b.id], {**lm.padroes(lm.TRAVEJAMENTO), **valores})))
        return _de(_verificar(p, e), b)[0]
    sem, com, falta = verificar(), verificar(quantidade=3), verificar(quantidade=1)
    assert sem.avisos[0].startswith("Conta com 2 chapas") and com.avisos[0].startswith("O travejamento TV1 entra na conta: 3 peças no trecho, a até 1,68 m")       # 6,708/4
    assert _v(com, tj.LIGACAO).aproveitamento < 0.05 and not any(v.nome == tj.LIGACAO for v in sem.verificacoes)
    assert not falta.verificado and "Aumente a quantidade do travejamento" in falta.motivo


# --- o desenho e o envio ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("barras, valores, por_face", (
    (_uma(L3), {}, 1), (_uma(EM_U), {"peca": lm.CANTONEIRA_DOBRADA}, 1), (_uma(EM_U), {"peca": lm.CANTONEIRA_DOBRADA, "prender": lm.PARAFUSADA}, 1),
    (_uma(U6), {"peca": lm.CANTONEIRA_DOBRADA, "prender": lm.PARAFUSADA}, 2), (_uma(L3), {"prender": lm.PARAFUSADA}, 1), (_duas(W), {"prender": lm.PARAFUSADA}, 2)))
def test_as_pranchas_trazem_um_detalhe_so(barras, valores, por_face):
    """Soldado, sai no conjunto; parafusado, tem um detalhe, com a quantidade de lugares ao longo da barra."""
    from estructo.desenho import etapas_detalhamento as etd
    p, e, _h = _lancar(barras, **valores)
    cm.aplicar(e, etd.estrutura_metalica(p, e).diferenca)
    nomes = [d.nome for d in e.documentos if d.nome.startswith("Detalhe ")]
    assert nomes == (["Detalhe 01"] if "prender" in valores else [])
    if nomes:
        d = next(d for d in e.documentos if d.nome == "Detalhe 01")
        textos = " ".join(str(getattr(o.anotacao, "texto", "") or "") for o in d.objetos if o.anotacao is not None)
        assert f"({len(e.chapas_metalicas) // por_face}X)" in textos and "CONTRAVENTAMENTO" not in textos and "CORTE NOS PARAFUSOS" in textos


@pytest.mark.parametrize("fim", ((3.0, 0.0, 1.0), (3.0, 0.0, 3.0), (0.0, 0.0, 4.0)))
def test_a_barra_inclinada_ou_em_pe_tem_o_mesmo_detalhe(fim):
    """A chapa de 60 × 76,2 mm com um parafuso no meio: 30 + 30 ao longo da barra e 38,1 + 38,1 através dela, seja qual for a inclinação."""
    from estructo.desenho import etapas_detalhamento as etd
    p, e, _h = _lancar((((0.0, 0.0, 1.0), fim, L3),), prender=lm.PARAFUSADA)
    cm.aplicar(e, etd.estrutura_metalica(p, e).diferenca)
    d = next(d for d in e.documentos if d.nome == "Detalhe 01")
    cotas = [o.anotacao.texto for o in d.objetos if o.anotacao is not None and o.anotacao.texto in ("30", "38,1", "46,1", "48,3")]
    assert sorted(cotas) == ["30", "30", "38,1", "38,1"]
    ys = [q[1] for o in d.objetos if o.anotacao is not None for q in o.anotacao.pontos]
    assert max(ys) - min(ys) < 1.0                                                  # m, em 1:5: 200 mm de papel


def test_cada_lugar_e_um_no_com_as_chapas_das_duas_faces():
    _p, e, _h = _lancar(_duas(W), prender=lm.PARAFUSADA)
    lugares = lm.lugares_do_travejamento(e)
    assert len(lugares) == len(e.chapas_metalicas) and len(set(lugares.values())) == len(lugares) / 2
    assert mc.TRAVEJAMENTO in mc.DAS_BARRAS


def test_os_lados_da_solda_vao_para_o_tekla():
    """Ele só tem um lado, dois ou em volta: ao longo do perfil são os dois lados, e os três lados vão como contorno."""
    from estructo.tekla.enviar import edificio_para_tekla
    _p, e, _h = _lancar(_uma(L3))
    assert {s.lados for s in e.soldas_metalicas} == {ps.AO_LONGO}
    _p, e, _h = _lancar(_uma(L3), peca=lm.CANTONEIRA_DOBRADA)
    assert {s.lados for s in e.soldas_metalicas} == {ps.TRES_LADOS}
    _p, e, _h = _lancar(_duas(W))
    assert {s.lados for s in e.soldas_metalicas} == {ps.TRES_LADOS} and {s["lados"] for s in edificio_para_tekla(e)["soldas"]} == {ps.CONTORNO}


@pytest.mark.parametrize("perfil, tem", ((L3, False), (EM_U, False), (U6, True)))
def test_so_a_mesa_inclinada_do_u_laminado_pede_a_cunha(perfil, tem):
    _p, e, _h = _lancar(_uma(perfil), prender=lm.PARAFUSADA, peca=lm.CANTONEIRA_DOBRADA)
    assert any("cunha" in a for a in lm_avisos(e)) is tem


def test_o_conjunto_soldado_diz_em_que_lados_vai_a_solda():
    from estructo.desenho import etapas_detalhamento as etd
    p, e, _h = _lancar(_duas(W))
    cm.aplicar(e, etd.estrutura_metalica(p, e).diferenca)
    textos = " ".join(str(getattr(o.anotacao, "texto", "") or "") for d in e.documentos for o in d.objetos if o.anotacao is not None)
    assert "SOLDA EM TRÊS LADOS DE CADA PERFIL, SEM O DO VÃO ENTRE ELES: ch1" in textos


def test_a_ligacao_governa_na_combinacao_que_soma_mais():
    """A força é (|V| + π·N/500/(1 − N/Ne))·Q/I·a: cada parcela pode ser a maior numa combinação e a soma ser a maior em outra."""
    s, t = sc.secao(U6), _na(U6, 5.0, quantidade=4)
    ne = math.pi ** 2 * 200e6 * s.iy / 25 * (5 / s.ry) ** 2 / ((5 / s.ry) ** 2 + (0.75 / s.rmin_componente) ** 2)
    n, v = [0.8 * ne, 0.0, 0.76 * ne], [0.0, 5.0, 4.75]
    corta = [b + math.pi * a / 500 / (1 - a / ne) for a, b in zip(n, v)]
    qual, contas = tj.na_ligacao(s, A36, 5.0, t, n, v)
    assert qual == corta.index(max(corta)) == 2
    sozinhas = [max(c.sd / c.rd for c in tj.na_ligacao(s, A36, 5.0, t, [a], [b])[1]) for a, b in zip(n, v)]
    assert max(c.sd / c.rd for c in contas) == pytest.approx(max(sozinhas))


def test_a_barra_travada_de_lado_tem_a_ligacao_conferida():
    """KLy de 2 m e três chapas em 6 m: a compressão aceita (duas ligações, 5.3.6.1), e a ligação também tem conta."""
    perfil = '2L 4" × 3/8" (8 mm)'
    assert not isinstance(tj.na_ligacao(sc.secao(perfil), A36, 2.0, _na(perfil, 6.0, quantidade=3), [30.0], [0.0]), str)


def test_a_chapa_parafusada_curta_conta_com_a_borda_dela():
    """45 mm ao longo da barra, ø1/2": lf = 22,5 − (12,7 + 1,5)/2 = 15,4 mm; 1,2·lf·t·fu/γa2 = 1,2·15,4·6,3·400/1,35 = 34,5 kN (6.3.3.3)."""
    perfil = '2L 3" × 5/16" (6,3 mm)'
    _q, contas = tj.na_ligacao(sc.secao(perfil), A36, 3.0, _na(perfil, 3.0, quantidade=3, prender=lm.PARAFUSADA, diametro='1/2"', comprimento=45.0), [100.0], [0.0])
    assert next(c for c in contas if c.titulo == "Pressão de contato na chapa").rd == pytest.approx(34.5, rel=0.01)


def test_o_trecho_sem_peca_nao_conta_com_chapas_supostas():
    """Pilar de 6 m partido num nó a 3 m, com uma peça só, bem no nó: nenhum dos dois trechos tem peça."""
    _p, e, _h = _lancar(_uma(U6, 6.0), quantidade=1)
    lancados = tj.no_modelo(e)[e.barras_metalicas[0].id]
    for a, b in ((0.0, 3.0), (3.0, 6.0)):
        t = tj.da_peca(lancados, np.array([a, 0.0, 1.0]), np.array([b, 0.0, 1.0]))
        assert t.quantas == 0 and t.passo == pytest.approx(3.0)
        with pytest.raises(Exception, match="Aumente a quantidade do travejamento TV1"):
            tj.compressao(sc.secao(U6), A36, 3.0, 3.0, None, t)
        assert "não tem nenhuma peça" in tj.nota(sc.secao(U6), t, True)
    longe = tj.da_peca(lancados, np.array([3.05, 0.0, 1.0]), np.array([9.05, 0.0, 1.0]))
    assert "não passa de" in tj.nota(sc.secao(U6), longe, False)                   # 300·rmin < 6 m (5.2.8.2)


def test_dividir_os_dois_perfis_junta_cada_pedaco_com_o_do_lado():
    _p, e, h = _lancar(_duas(U8, L=4.0), quantidade=6)
    h.executar(lm.ajustar_ligacoes(e, ee.dividir(e, [b.id for b in e.barras_metalicas], partes=2)))
    por_id = {b.id: b for b in e.barras_metalicas}
    assert len(e.ligacoes_metalicas) == 2 and [x.parametros["quantidade"] for x in e.ligacoes_metalicas] == [3, 3]
    assert all(por_id[x.pecas[0]].inicio[0] == por_id[x.pecas[1]].inicio[0] for x in e.ligacoes_metalicas)
    h.desfazer()
    assert len(e.ligacoes_metalicas) == 1 and len(e.chapas_metalicas) == 12


def test_dividir_um_perfil_depois_do_outro():
    _p, e, h = _lancar(_duas(U8, L=4.0), quantidade=6)
    for ident in [b.id for b in e.barras_metalicas]:
        h.executar(lm.ajustar_ligacoes(e, ee.dividir(e, [ident], partes=2)))
    assert len(e.barras_metalicas) == 4 and [x.parametros["quantidade"] for x in e.ligacoes_metalicas] == [3, 3]


def test_dividir_com_o_recuo_que_nao_cabe_mais():
    _p, e, h = _lancar(_uma(L3, 4.0), quantidade=3, recuo=1500.0)
    h.executar(lm.ajustar_ligacoes(e, ee.dividir(e, [e.barras_metalicas[0].id], partes=2)))
    assert [(x.parametros["quantidade"], x.parametros["recuo"]) for x in e.ligacoes_metalicas] == [(2, None), (2, None)]


@pytest.mark.parametrize("perfil, giro, valores, texto", ((U8, math.pi / 2, {"prender": lm.PARAFUSADA, "face": lm.NAS_DUAS_FACES}, "faces planas"), ("TQ 150 × 6,30", 0.0, {"prender": lm.PARAFUSADA}, "é fechado"),
                                                          (None, 0.0, {"largura": 40.0}, "passa das abas")))
def test_o_parafuso_sem_apoio_e_a_solda_na_folga_se_recusam(perfil, giro, valores, texto):
    p, e = _edificio(*(_duas(perfil) if perfil else _uma(L3)))
    for b in e.barras_metalicas:
        b.angulo = giro
    with pytest.raises((lm.LigacaoInvalida, cm.ComandoRecusado), match=texto):
        cm.Historico(p).executar(lm.lancar(e, lp.candidatas(e, lm.TRAVEJAMENTO, [b.id for b in e.barras_metalicas], {**lm.padroes(lm.TRAVEJAMENTO), **valores})))


def test_no_u_deitado_a_peca_vai_so_na_alma_e_sem_cunha():
    p, e = _edificio(*_duas(U8))
    for b in e.barras_metalicas:
        b.angulo = math.pi / 2
    cm.Historico(p).executar(lm.lancar(e, lp.candidatas(e, lm.TRAVEJAMENTO, [b.id for b in e.barras_metalicas], {**lm.padroes(lm.TRAVEJAMENTO), "prender": lm.PARAFUSADA})))
    assert len({round(c.origem[2], 3) for c in e.chapas_metalicas}) == 1 and not any("cunha" in a for a in lm_avisos(e))
