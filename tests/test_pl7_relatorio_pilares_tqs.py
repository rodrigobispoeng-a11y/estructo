"""PL.7 (22/12/2026): o que faltava nas três listagens de pilares contra as da obra-padrão no TQS V26 (referências
privadas): cargas nas vigas de transição (CARPIL), efeitos localizados do pilar-parede (LISPIL e SELEC), nome da seção
qualquer e a marca da armadura transversal do pilar-parede (SELEC)."""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest

from estructo import execucao_global as eg
from estructo import relatorios_pilares_tqs as rpt
from estructo import relatorios_resultados as rr

G = 9.80665


# --------------------------------------------------------------------------------- CARPIL: vigas de transição
def test_linha_da_carga_na_transicao_igual_a_da_referencia():
    c = rpt.CargaTransicao("V5", "P16", 1, 34.26, 34.50)
    assert rpt.linha_transicao(c) == "   5      16      1     1          34.26       34.50"
    # nome que não é letra + número sai inteiro; sem grelha resolvida, «-» na coluna da estimada
    c = rpt.CargaTransicao("VA", "P3", 1, 7.44, None)
    assert rpt.linha_transicao(c) == "  VA       3      1     1           7.44           -"


@pytest.fixture(scope="module")
def transicao():
    from test_pilar_nascendo_normal_s13c import _caso
    proj, ed, _piso, _p3 = _caso()
    r = eg.executar(proj, ed, ("formas", "grelhas", "portico", "pilares"))
    assert r.pilares is not None and r.vigas, r.erros
    return rr.Contexto(ed, r, projeto=proj)


def test_carga_na_viga_de_transicao_pelo_corpo_livre(transicao):
    """Caso isostático de `test_pilar_nascendo_normal_s13c`: só o P3 apoia a VB (4,00 m; 20 × 50), logo a carga na VA
    no caso 1 é tudo o que está em cima, à mão (γc = 25 kN/m³):
    Permanente 10·4 = 40; Variável 5·4 = 20; VB 25·0,20·0,50·4 = 10; lance 25·0,20·0,20·3 = 3 → 73 kN = 7,44 tf.
    A grelha do Piso 1 recebe a mesma força (S.13c)."""
    (c,) = rpt.cargas_de_transicao(transicao)
    assert (c.viga, c.pilar, c.piso) == ("VA", "P3", 1)
    assert c.carga == pytest.approx(73.0 / G, abs=0.01)
    assert c.estimada == pytest.approx(73.0 / G, abs=0.01)
    linhas = rpt.listagem_carpil(transicao).split("\r\n")
    k = linhas.index("Cargas nas vigas de transição")
    assert k > linhas.index("Reações nos apoios - sistema GLOBAL")
    assert linhas[k + 1] == "=" * 68
    assert linhas[k + 5] == "  VA       3      1     1           7.44        7.44"


def test_sem_transicao_nao_ha_tabela():
    from estructo.pilares import processamento as pp
    from test_fatia_pilar import caso
    proj, ed = caso()
    r = eg.ResultadoGlobal((eg.PORTICO, eg.PILARES))
    r.pilares = pp.processar(proj, ed)
    assert "transição" not in rpt.listagem_carpil(rr.Contexto(ed, r, projeto=proj))


# --------------------------------------------------------------------------------- pilar-parede: efeitos localizados
@pytest.fixture(scope="module")
def parede():
    """O pilar-parede 100 × 19 de `test_pilar_parede_dispensa` (15.9.3 sem dispensa, duas faixas), Nd = 1500 kN e
    My = 300 kN·m."""
    from estructo.modelo import Projeto
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares import processamento as pp
    from test_pilar_dimensionamento_modelo import _esforcos, _modelo
    ed, p, fund = _modelo(b=1.00, h=0.19)
    p.cobrimento = 0.03
    es = _esforcos(p.id, fund.id, n=1500.0, my=300.0)
    res = dm.dimensionar_pilares(ed, es)
    r = eg.ResultadoGlobal((eg.PORTICO, eg.PILARES))
    r.pilares = pp.montar(ed, res, es, [], None)
    return rr.Contexto(ed, r, projeto=Projeto(edificios=[ed])), p


def test_lispil_do_pilar_parede_verifica_as_faixas(parede):
    """Cada linha da LISPIL tem de resistir às faixas da 15.9.3: as barras de cada arranjo voltam para a seção e
    passam na verificação das faixas do processamento."""
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.arranjos import catalogo_retangular
    ctx, p = parede
    ((la,), _op) = rpt.dados_lispil(ctx, p.id)
    proc = ctx.lance_processado(p.id, 1)
    secao = proc.resultado.escolha.secao
    filtro = dm.filtro_das_faixas(p, p.lances[-1], proc.resultado.faixas, secao.concreto, 0.0)
    assert la.localizados and la.opcoes
    for o in la.opcoes:
        arr = next(a for a in catalogo_retangular(1.00, 0.19, bitolas=(o.bitola,), cobrimento=0.03, estribo_mm=o.estribo)
                   if (a.n_barras, a.ny, a.nx - 2) == (o.nb, o.nb_h, o.nb_b))
        assert filtro(replace(secao, barras=arr.barras(1.00, 0.19, cobrimento=0.03, estribo_mm=o.estribo))) is None, o


def test_arranjo_equivalente_pula_o_recusado_pela_restricao(parede):
    """A restrição recusa os arranjos com menos de 14 barras: o equivalente passa a ser o primeiro com 14 ou mais."""
    ctx, p = parede
    secao = ctx.lance_processado(p.id, 1).resultado.escolha.secao
    op = rpt._opcoes_do_lance(ctx, p, ctx.lance_processado(p.id, 1).lance_id)
    livre = rpt.arranjo_equivalente(secao, 1.00, 0.19, 7.6e-4, 10.0, op, 0.03, 1500.0)
    com = rpt.arranjo_equivalente(secao, 1.00, 0.19, 7.6e-4, 10.0, op, 0.03, 1500.0,
                                  restricao=lambda s: "poucas" if len(s.barras) < 14 else None)
    assert livre.nb < 14 <= com.nb


def test_lispil_linhas_do_efeito_localizado_como_a_referencia():
    O = rpt.OpcaoBitola
    la = rpt.LanceLispil(8, "Cobertura", 20, 200, (O(10, 5, 20, 10, 0, 15.71, 0.4), O(12.5, 6.3, 20, 10, 0, 24.54, 0.6)),
                         0, 9.9, 87.9, 52.0, 5.3, 16.5, 0.0, 1, localizados=True)
    linhas = rpt.linhas_lance_lispil(la)
    assert linhas[0] == ("|L.  8  20.0 200.0 0.4  20 10.0  5.0  20  10   0  15.71 0.4       |   87.9    52.0  |"
                         "EFEITOS LOCALIZADOS: ESF PÓRTICO ESPACIAL |")
    assert linhas[1] == (f"|{'':25} 12.5  6.3  20  10   0  24.54 0.6       |{'':17}|{'':42}|")
    assert len(linhas) == 2


def test_lispil_sem_as_nec_quando_as_faixas_tambem_armam_o_lance():
    """D-4530: dispensado dos efeitos localizados, mas com faixas pelas lâminas do pórtico: As,nec em branco, não o da seção só."""
    la = rpt.LanceLispil(8, "Cobertura", 20, 200, (rpt.OpcaoBitola(10, 5, 20, 10, 0, 15.71, 0.4),), 0, 9.9, 87.9, 52.0, 5.3,
                         16.5, 0.0, 1)
    com, sem = rpt.linhas_lance_lispil(la)[0], rpt.linhas_lance_lispil(replace(la, as_nec=None))[0]
    assert "   9.90" in com and "9.90" not in sem and len(com) == len(sem)


# --------------------------------------------------------------------------------- SELEC
def test_selec_do_pilar_parede(parede):
    ctx, _p = parede
    texto = rpt.listagem_selec(ctx)
    linha = next(ln for ln in texto.split("\r\n") if ln.startswith("   1 "))
    assert linha.split()[-2:] == ["ELZD", "KAPA"]
    for trecho in ("Nome da seção (seção qualquer)", "S* :Pilar-Parede (Sim), mas Ast não atende o item 18.5",
                   "ELZD     : Efeito Localizado (15.9.3)"):
        assert trecho in texto


def _lance_selec(**k):
    base = dict(numero=8, nivel="Cobertura", secao="20X200", area=0.40, n_barras=20, bitola=10.0,
                as_=20 * math.pi * 0.01 ** 2 / 4, phi_t=5.0, estribo="ø5 c/12", contornos=())
    return NS(**{**base, **k})


def test_marca_da_armadura_transversal_do_pilar_parede():
    """18.5: a transversal, por metro de face, ≥ 25 % da longitudinal por metro da maior face. À mão, 20 × 200 com
    20 φ10 (15,71 cm²; 7,85 por face; 3,93 cm²/m → 25 % = 0,98): φ5 c/12 dá 0,196/0,12 = 1,64 → «S» (a referência);
    φ5 c/20 dá 0,98 e φ5 c/21 dá 0,935 < 0,98 → «S*». 20 × 80 (h ≤ 5b) não é pilar-parede."""
    assert rpt.marca_parede(_lance_selec()) == "S"
    assert rpt.marca_parede(_lance_selec(estribo="ø5 c/21")) == "S*"
    assert rpt.marca_parede(_lance_selec(secao="20X80")) == "N"


def test_secao_qualquer_com_o_nome_na_largura_da_referencia():
    """A coluna da seção: «25.x  40.» no retângulo e o nome entre apóstrofos na seção qualquer (larguras da
    referência, com o nome da forma do pilar no Estructo)."""
    assert rpt.coluna_secao(_lance_selec(secao="25X40"), "Retangular") == "       25.x  40."
    assert rpt.coluna_secao(_lance_selec(secao="40X40"), "Em L") == "        'L   '  "
    assert rpt.coluna_secao(_lance_selec(secao="40X40"), "Poligonal") == "        'POL '  "
