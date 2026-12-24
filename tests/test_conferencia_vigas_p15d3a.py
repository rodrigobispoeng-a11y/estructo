"""P.15d3a: conferência da armadura adotada × calculada das vigas, pelos ferros do desenho.

Caso: a V1 20 × 50 biapoiada de 5 m (q = 20 kN/m) de `test_impor_bitola_viga`. Oráculos à mão (área π·ø²/4):
- positivo do Vão 1 (s = 2,50): 2 ø16 até os apoios + 1 ø16 = 6,032 cm²; sem a barra curta ficam 2 ø16 = 4,021;
  o pedido é a As do V.5 para o Md do vão (`test_impor_bitola_viga`), entrada deste teste;
- ℓb do ø16 embaixo em C30, CA-50: fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa, fbd = 2,25·1,448 = 3,259 MPa, ℓb = 16/4·434,78/3,259
  = 534 mm;
- estribos ø5 c/16,5: 0,19635/0,165 = 1,190 cm²/m por ramo; o mínimo pedido, 1,166 (17.4.1.1.1, 0,2·fctm/fywk·bw/2 com C30 e
  CA-50 em kgf, 29,42 e 490,3 MPa: 0,2·2,859/490,3·20/2 = 0,01166 cm²/cm); com c/20 cai a 0,982 < 1,166;
- torção: ΔAsl da face de cima ou de baixo soma ao As da flexão (17.5.1.6 b).
"""
from __future__ import annotations

import copy
import math

import pytest

from estructo.aplicacoes import conferencia_armadura as ca
from estructo.aplicacoes import conferencia_viga as cv
from estructo.aplicacoes import vigas_do_modelo as vm

from test_juntar_ferros import caso


def _area(phi, n=1):
    return n * math.pi * (phi / 10) ** 2 / 4


@pytest.fixture(scope="module")
def _base():
    proj, ed, ter, _v = caso(q=20.0)
    (doc,), _av = vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)
    return proj, ed, doc


@pytest.fixture
def doc(_base):
    return copy.deepcopy(_base[2])


def _linha(doc, inicio):
    return next(ln for ln in ca.conferir_documento(doc) if ln.descricao.startswith(inicio))


def _ferro(doc, teste):
    (o,) = [o for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and teste(o.ferro)]
    return o


def _curta(f):
    """A 3ª barra do positivo, cortada antes dos apoios."""
    return f.faixa is None and f.quantidade == 1 and f.bitola == 16.0


def test_sem_edicao_atende_e_soma_as_barras_que_passam(doc):
    linhas = ca.conferir_documento(doc)
    assert [ln.descricao for ln in linhas] == ["Vão 1, embaixo", "Apoio P1, em cima", "Apoio P2, em cima",
                                               "Vão 1, estribos (cm²/m por ramo)"]
    assert all(ln.atende for ln in linhas)
    assert linhas[0].adotada == pytest.approx(_area(16, 3)) and 4.021 < linhas[0].requerida < 6.032
    assert linhas[3].adotada == pytest.approx(100 * _area(5) / 16.5)
    assert linhas[3].requerida == pytest.approx(100 * 0.2 * 0.3 * 29.42 ** (2 / 3) / 490.33 * 20 / 2, rel=1e-3)


def test_barra_apagada_e_bitola_menor(doc):
    outro = copy.deepcopy(doc)
    doc.objetos.remove(_ferro(doc, _curta))
    ln = _linha(doc, "Vão 1, embaixo")
    assert ln.atende is False and ln.adotada == pytest.approx(_area(16, 2))
    _ferro(outro, lambda f: f.faixa is None and f.quantidade == 2 and f.pontos[1][1] < 0).ferro.bitola = 10.0      # 1,571 + 2,011
    ln = _linha(outro, "Vão 1, embaixo")
    assert ln.atende is False and ln.adotada == pytest.approx(_area(16) + _area(10, 2))


def test_barra_encurtada_conta_pela_fracao_da_ancoragem(doc):
    """ℓb = 53,4 cm: cortada a 70 cm da seção conta inteira; a 50 cm, 50/53,4; a 2 cm, 0,037·2,011 = 0,08 e falta aço."""
    f = _ferro(doc, _curta).ferro
    for corte, fracao, atende in ((0.70, 1.0, True), (0.50, 50 / 53.37, True), (0.02, 2 / 53.37, False)):
        x1 = max(p[0] for p in f.pontos)
        f.pontos = [(2.5 + corte if abs(x - x1) < 1e-9 else x, y) for x, y in f.pontos]
        ln = _linha(doc, "Vão 1, embaixo")
        assert ln.adotada == pytest.approx(_area(16, 2) + fracao * _area(16), rel=1e-3) and ln.atende is atende


def test_barra_acrescentada_conta_na_face_e_pela_ancoragem(doc):
    o = _ferro(doc, _curta)
    doc.objetos.remove(o)
    novo = copy.deepcopy(o)
    novo.id = "nova"
    doc.objetos.append(novo)
    for pontos, parcela in (([(1.8, -2.0), (3.2, -2.0)], 1.0), ([(2.1, -2.0), (3.2, -2.0)], 40 / 53.37),
                            ([(2.6, -2.0), (4.0, -2.0)], 0.0), ([(1.8, 3.5), (3.2, 3.5)], 0.0)):      # fora da seção; em cima
        novo.ferro.pontos = pontos
        ln = _linha(doc, "Vão 1, embaixo")
        assert ln.adotada == pytest.approx(_area(16, 2) + parcela * _area(16), rel=1e-3) and ln.atende is (parcela > 0)


def test_estribos_mais_espacados_e_faixa_encurtada(doc):
    outro = copy.deepcopy(doc)
    f = _ferro(doc, lambda f: f.faixa is not None).ferro
    f.faixa = [f.faixa[0], f.faixa[1], 0.20, 24]
    ln = _linha(doc, "Vão 1, estribos")
    assert ln.atende is False and ln.adotada == pytest.approx(100 * _area(5) / 20)
    f = _ferro(outro, lambda f: f.faixa is not None).ferro            # metade da faixa, com o mesmo espaçamento
    (xa, y), (xb, _y) = f.faixa[:2]
    f.faixa = [(xa, y), ((xa + xb) / 2, y), f.faixa[2], 15]
    assert _linha(outro, "Vão 1, estribos").atende is False


def test_espacamento_maximo(doc):
    """ø10 c/30: 2,62 cm²/m passa do pedido, mas o s máximo é 0,6·d ≤ 30 cm (18.3.3.2), menor que 30 nesta viga."""
    f = _ferro(doc, lambda f: f.faixa is not None).ferro
    f.bitola, f.faixa = 10.0, [f.faixa[0], f.faixa[1], 0.30, 17]
    assert _linha(doc, "Vão 1, estribos").atende is False


def test_torcao_soma_na_flexao():
    from types import SimpleNamespace as N
    ap = [N(nome="P1"), N(nome="P2"), N(nome="P3")]
    v = [N(indice=1, s0=0.0, s1=4.0, apoio_esq=ap[0], apoio_dir=ap[1]), N(indice=2, s0=4.0, s1=9.0, apoio_esq=ap[1], apoio_dir=ap[2])]

    def t(vao, asl, tsd=5.0):
        return N(vao=vao, tsd=tsd, torcao=N(asl_face=lambda _h: asl))
    res = N(entrada=N(vaos=v), cortante=[t(1, 0.8), t(2, 1.3)])
    delta = {r: cv._delta_torcao(res, N(rotulo=r, s=s)) for r, s in (("Vão 1", 2.0), ("Vão 2", 6.0), ("Apoio P1", 0.0),
                                                                     ("Apoio P2", 4.0))}
    assert delta == {"Vão 1": 0.8, "Vão 2": 1.3, "Apoio P1": 0.8, "Apoio P2": 1.3}
    res.cortante = [t(1, 0.8, tsd=0.05)]                                 # ruído numérico da grelha (D-408)
    assert cv._delta_torcao(res, N(rotulo="Vão 1", s=2.0)) == 0.0


def test_gerar_de_novo_e_o_mesmo_calculo_e_a_central_aponta_a_viga(_base, doc):
    from estructo.aplicacoes import detalhar as dtl
    proj, ed, original = _base
    ter = next(p for p in ed.pavimentos if p.vigas)
    (outro,), _ = vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)
    assert dtl.mesmo_desenho(outro, original) and dtl.mesmo_calculo(outro, original)
    doc.objetos.remove(_ferro(doc, _curta))
    antes, ed.documentos = ed.documentos, [doc]
    try:
        (a,) = ca.avisos_de_detalhes(proj, ed)
    finally:
        ed.documentos = antes
    assert (a.codigo, a.elemento_id) == ("ARM-01", ter.vigas[0].id) and "Vão 1, embaixo" in a.mensagem


def test_editor_mostra_as_secoes(qtbot, doc):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(j)
    assert not j.tabela_adotada.isHidden() and "todas atendem" in j.titulo_adotada.text()
    assert j.tabela_adotada.rowCount() == 4


# --- casos da revisão: comprimida, lados do apoio, faixas e ramos ------------------------------------------------------------
def _desenhada(res, arm):
    from estructo.aplicacoes import viga_desenho as vd
    d = vd.documento(res, arm, "V1")
    d.aplicacao["exigido"] = cv.exigencias(d, res, arm)
    return d


def _barra(doc, teste):
    return next(o.ferro for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is None
                and teste(*cv._intervalo(o.ferro), cv._face(o.ferro, doc.aplicacao["elevacao_topo"])))


def _corta(f, de, para):
    f.pontos = [(para if abs(x - de) < 1e-6 else x, y) for x, y in f.pontos]


def test_comprimida_pela_maior_conta_e_nas_duas_faces_do_apoio():
    """15 × 50, dois vãos de 5 m com q = 64: As′ = 2,98 cm² (conta em `test_comprimida_do_apoio_embaixo_d2621`), 3 ø12,5 de cada
    lado ancorados só para ela. Na face esquerda somam os 2,98 da esquerda e as da direita, que passam dela por alem − 0,20:
    ℓb = 12,5/4·434,78/2,886 = 47,1 cm; alem = 47,1·2,98/3,68 = 38,1 cm; 3,68·(38,1 − 20)/47,1 = 1,42; soma 4,40, que o traspasse
    limita às 3 ø12,5 de uma peça: 3,68. A conta do vão, 2,00, não baixa o pedido. O N da esquerda cortado em 4,00, antes da face
    (4,90), deixa só as barras da direita, que passam da face esquerda por menos que ℓb."""
    from test_comprimida_do_apoio_embaixo_d2621 import _com_as_comp_vao, _dois
    res, arm = _dois(64.0, comprimida_do_apoio=True)
    for r in (res, _com_as_comp_vao(res, 2.0)):
        ln = _linha(_desenhada(r, arm), "Apoio P2, comprimida")
        assert ln.requerida == pytest.approx(2.98, abs=0.01) and ln.adotada == pytest.approx(3.68, abs=0.01) and ln.atende
    d = _desenhada(res, arm)
    f = _barra(d, lambda x0, x1, face: face == "inferior" and x0 < 0.2 and 4.9 < x1 < 5.4)
    _corta(f, cv._intervalo(f)[1], 4.0)
    assert _linha(d, "Apoio P2, comprimida").atende is False


def test_cada_lado_do_apoio():
    """O negativo de P2 cortado no eixo do apoio segue inteiro para a esquerda, mas não há barra para a direita."""
    from test_comprimida_do_apoio_embaixo_d2621 import _dois
    d = _desenhada(*_dois(30.0))
    assert _linha(d, "Apoio P2, em cima").atende
    for o in d.objetos:
        if o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is None:
            x0, x1 = cv._intervalo(o.ferro)
            if cv._face(o.ferro, d.aplicacao["elevacao_topo"]) == "superior" and x0 < 4.5 and x1 > 5.5:
                _corta(o.ferro, x1, 5.0)
    ln = _linha(d, "Apoio P2, em cima")
    assert ln.atende is False and ln.adotada < ln.requerida / 2


def test_barra_do_calculo_levada_para_a_outra_face(doc):
    f = _ferro(doc, _curta).ferro
    f.pontos = [(x, y + 5.0) for x, y in f.pontos]
    ln = _linha(doc, "Vão 1, embaixo")
    assert ln.atende is False and ln.adotada == pytest.approx(_area(16, 2))


def test_meia_faixa_densa_e_faixa_deslocada_deixam_trecho_sem_estribos(doc):
    outro, metades = copy.deepcopy(doc), copy.deepcopy(doc)
    f = _ferro(doc, lambda f: f.faixa is not None).ferro
    (xa, y), (xb, _y), s, _n = f.faixa
    meio = (xa + xb) / 2
    f.faixa = [(xa, y), (meio, y), 0.08, 30]                             # 2,45 cm²/m, só até o meio
    ln = _linha(doc, "Vão 1, estribos")
    assert ln.atende is False and ln.arranjo == "— trecho sem estribos"
    f = _ferro(outro, lambda f: f.faixa is not None).ferro
    f.faixa = [(xa + 4, y), (xb + 4, y), s, 30]
    assert _linha(outro, "Vão 1, estribos").atende is False
    # as duas metades com o mesmo espaçamento cobrem o vão
    o = _ferro(metades, lambda f: f.faixa is not None)
    o.ferro.faixa = [(xa, y), (meio, y), s, 15]
    outra = copy.deepcopy(o)
    outra.id, outra.ferro.faixa = "metade", [(meio, y), (xb, y), s, 15]
    metades.objetos.append(outra)
    assert _linha(metades, "Vão 1, estribos").atende


@pytest.mark.parametrize("q, ramos, papeis", [(40.0, 4, ["estribos"]), (120.0, 6, ["estribos externos", "estribos internos"])])
def test_quatro_e_seis_ramos(q, ramos, papeis):
    from test_vigas_ramos_estribos import _caso
    res, arm = _caso(q)
    assert res.cortante[0].estribos.ramos == ramos
    d = _desenhada(res, arm)
    linhas = [ln for ln in ca.conferir_documento(d) if "estribos" in ln.descricao]
    assert [ln.descricao for ln in linhas] == [f"Vão 1, {p} (cm²/m por ramo)" for p in papeis] and all(ln.atende for ln in linhas)
    e = arm.estribos[0]
    assert linhas[0].adotada == pytest.approx(100 * _area(e.phi) / e.s)
    for o in d.objetos:
        if o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is not None:
            (xa, y), (xb, _y), s, n = o.ferro.faixa
            o.ferro.faixa = [(xa, y), ((xa + xb) / 2, y), s, (n + 1) // 2]
    assert not any(ln.atende for ln in ca.conferir_documento(d) if "estribos" in ln.descricao)


def test_gravar_e_reabrir(doc):
    import json

    from estructo.desenho import documento as dd
    volta = dd.de_dict(json.loads(json.dumps(dd.para_dict(doc))))
    assert ca.conferir_documento(volta) == ca.conferir_documento(doc)


def test_negativo_com_ancoragem_curta_conta_pela_fracao():
    """Barra do cálculo com menos de ℓb além do eixo do apoio (9.4.2.5: ℓb,nec = ℓb·As,calc/As,ef): 2 ø12,5 de 4,54 a 5,46 e
    2 ø8 corridos. Em cima, h = 50: ℓb = 47,1/0,7 = 67,3 cm; 46/67,3·2,454 + 1,005 = 2,68."""
    barras = [("a", 12.5, 4.54, 5.46, 2), ("b", 8.0, 0.0, 10.0, 2)]
    from types import SimpleNamespace as N
    lista = [(i, N(bitola=phi, quantidade=n, faixa=None, grupos=1), x0, x1, (43.478 / (4 * 0.2886 * 0.7)) * phi / 1000)
             for i, phi, x0, x1, n in barras]
    partes = cv._parcelas({"pontas": [0.0, 10.0]}, lista, 5.0, "dir")
    assert sum(a for _f, a in partes) == pytest.approx(2.68, abs=0.01)


def test_apoio_em_viga_com_negativo_curto_atende_sem_edicao():
    """V1 20 × 50, dois vãos de 4,5 m com 25 kN/m, apoiada no meio numa viga: o negativo curto não é falta."""
    from test_fatia_viga_continua import caso as continua
    proj, ed, ter = continua(q=25.0)[:3]
    docs, _av = vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)
    linhas = [ln for d in docs for ln in ca.conferir_documento(d)]
    assert linhas and all(ln.atende for ln in linhas)


def test_secao_que_muda_no_meio_do_vao_pede_a_taxa_do_trecho():
    """V40: no trecho de bw = 30, a taxa mínima (17.4.1.1.1) cresce com bw: 0,01166·30/20 = 0,01749 cm²/cm por ramo."""
    from test_vigas_secao_variavel import _v40
    v = _v40()
    d = _desenhada(v.dimensionamento, v.armacao)
    ln = next(ln for ln in ca.conferir_documento(d) if ln.descricao.startswith("Vão 2, estribos de 5,10 a 7,00"))
    assert ln.atende and ln.requerida == pytest.approx(1.749, abs=0.002)
    f = _barra_de_faixa(d, 5.10)
    f.faixa = [f.faixa[0], f.faixa[1], 0.25, 8]                         # ø6,3 c/25 = 1,25
    assert next(x for x in ca.conferir_documento(d) if x.chave == ln.chave).atende is False


def _barra_de_faixa(doc, s0):
    return next(o.ferro for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is not None
                and abs(o.ferro.faixa[0][0] - s0) < 1e-3)


def _pecas(*lista):
    """Barras ø12,5 (1,227 cm² cada) com ℓb = 47,1 cm, numa viga de 23 m."""
    from types import SimpleNamespace as N
    return [(k, N(bitola=12.5, quantidade=n, faixa=None, grupos=1), x0, x1, 0.471) for k, (n, x0, x1) in enumerate(lista)]


@pytest.mark.parametrize("lado", [None, "esq", "dir"])
@pytest.mark.parametrize("lista, esperado", [
    # um traspasse de 1 m e uma barra corrida: 20 + 20
    ([(20, 0.0, 12.0), (20, 11.0, 23.0), (20, 0.0, 23.0)], 40 * 1.2272),
    # dois traspasses de quantidades diferentes na mesma seção: 4 + 7, cada peça num par só
    ([(4, 0.0, 12.0), (4, 11.0, 23.0), (7, 0.0, 12.1), (7, 11.1, 23.0)], 11 * 1.2272),
    # 4 m em comum não é emenda: as duas trabalham
    ([(20, 0.0, 13.5), (20, 9.5, 23.0)], 40 * 1.2272),
    # 10 cm em comum: 10/47,1 da força da barra
    ([(4, 0.0, 11.55), (4, 11.45, 23.0)], 4 * 1.2272 * 10 / 47.1)])
def test_emenda_conta_uma_vez(lado, lista, esperado):
    partes = cv._parcelas({"pontas": [0.0, 23.0]}, _pecas(*lista), 11.5, lado)
    assert sum(a for _f, a in partes) == pytest.approx(esperado, rel=1e-3)


def test_viga_de_23_m_com_dois_grupos_emendados_atende_sem_edicao():
    """30 × 160 biapoiada de 23 m com 20 kN/m: na seção do meio passam 4 e 7 ø25 emendados, 11·4,909 = 54,0 cm²."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from test_grelha_pavimento import _pilar
    ed = Edificio("x", "Residencial", pavimentos=[Pavimento("F", 0., 3., "Fundação"), Pavimento("T", 3., 3., "Tipo")])
    fu, te = ed.pavimentos
    for i, x in enumerate((0.0, 23.0)):
        _pilar(ed, f"P{i + 1}", x, 0.0, fu, fu)
    v = el.Viga("V1", b=0.3, h=1.6, pontos=[(0.0, 0.0), (23.0, 0.0)])
    v.cargas.append(el.CargaAplicada(valor=20.0, descricao="p"))
    te.vigas.append(v)
    (d,), _av = vm.documentos(Projeto(edificios=[ed]), ed, pavimentos=[te.id], servico=False)
    ln = _linha(d, "Vão 1, embaixo")
    assert ln.atende and ln.adotada == pytest.approx(54.0, abs=0.05)


@pytest.mark.parametrize("traspasse, atende", [(0.10, False), (0.80, True)])
def test_negativo_quebrado_sobre_o_apoio(traspasse, atende):
    """15 × 50, dois vãos de 5 m: o negativo de P2 (6,14 cm² para 5,21) quebrado no eixo. Com 80 cm em comum (mais que ℓb =
    67,3 cm do ø12,5 em cima) o par vale a barra inteira; com 10 cm, 10/67,3 dela. Nunca mais que a barra inteira."""
    from estructo.desenho import comandos_documento as cd
    from estructo.desenho import ferramentas_ferro as ff
    from test_comprimida_do_apoio_embaixo_d2621 import _dois
    d = _desenhada(*_dois(30.0))
    inteira = _linha(d, "Apoio P2, em cima").adotada
    for o in list(d.objetos):
        f = o.ferro
        if f is None or f.vinculo or f.faixa is not None or cv._face(f, d.aplicacao["elevacao_topo"]) != "superior":
            continue
        x0, x1 = cv._intervalo(f)
        if x0 + 0.3 < 5.0 < x1 - 0.3:
            cd.aplicar(d, ff.quebrar_no_documento(d, o.id, (5.0, max(p[1] for p in f.pontos)), traspasse))
    ln = _linha(d, "Apoio P2, em cima")
    assert ln.atende is atende and ln.adotada <= inteira + 1e-6
    if not atende:
        assert ln.adotada < 0.2 * inteira
