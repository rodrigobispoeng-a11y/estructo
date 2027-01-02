"""PRE.11f (D-3708): a prancha da capa com vãos curtos e carga alta trazia 4 ø12,5 de 3 cm.

Oráculo: conta à mão no trecho em que as barras finas do P2 não bastam sozinhas. Vãos de 3, 3 e 6 m, 45 kN/m, viga 30 × 65 com a capa, fck 30, d = 61 cm.

A conta supõe os momentos do pórtico com a rigidez da NBR 6118, 15.7.3 (pilares 0,8, vigas 0,4) e os pilares sem encurtar nos casos verticais, que
era a do pré-moldado antes da D-3610 (PRE.7): `RIGIDEZ_DA_CONTA` a fixa. Com a da D-3610, o negativo passa do P1 e do P4 para o P3 (192 → 197 kN·m) e
as barras finas do P2 não chegam ao limite que a conta examina; `test_com_a_rigidez_do_pre_moldado` confere as mesmas vigas com ela.

V.8g (D-4555): no P2 da conta, 4 ø10 (3,14 cm²) não somam a As,mín de 4,59 cm² e ficam os 4 ø12,5. A troca da D-3708 passa a ser conferida no P3 dos
vãos de 2, 2,5, 2,5 e 6 m com 35 kN/m (`SO_FINAS`), onde o trecho da grossa tinha 2,4 cm e as barras do P4 completam a mínima."""
import math
from collections import Counter

import pytest
from test_viga_capa_negativa_pre11b import _capas, _engastada

from estructo.aplicacoes import detalhar
from estructo.aplicacoes import viga_capa_armadura as vca
from estructo.vigas import armacao as am


RIGIDEZ_DA_CONTA = {"pre_moldados_inercia_pilares_ate_1": 0.8, "pre_moldados_inercia_vigas": 0.4, "pre_moldados_mulaxi": True}
VAOS_E_CARGAS = (((0.0, 3.0, 6.0, 12.0), 45.0), ((0.0, 3.0, 6.0, 12.0), 50.0), ((0.0, 2.5, 5.5, 11.5), 70.0),
                 ((0.0, 3.0, 6.0, 13.0, 18.0), 50.0), ((0.0, 2.5, 8.5, 15.5), 70.0), ((0.0, 3.0, 7.0, 10.5, 17.5), 50.0))


def _modelo(xs, q, rigidez):
    p, e = _engastada(xs=xs, q=q)
    for chave, valor in rigidez.items():
        next(c for c in p.criterios if c.chave == chave).valor = valor
    return p, e


def _capa(monkeypatch, xs, q, rigidez=RIGIDEZ_DA_CONTA):
    """(documento, `CapaArmada`)."""
    guardadas = []
    original = vca.CapaArmada.__init__

    def guarda(self, *a, **k):
        original(self, *a, **k)
        guardadas.append(self)
    monkeypatch.setattr(vca.CapaArmada, "__init__", guarda)
    docs, _avisos = detalhar.gerar(*_modelo(xs, q, rigidez), ("vigas",))
    return _capas(docs)[0], guardadas[-1]


def _lb(phi: float) -> float:
    """m; má aderência (barra de cima, h > 60 cm), CA-50: fbd = 2,25 · 0,7 · 0,21 · 30^(2/3) / 1,4."""
    return phi / 4000.0 * (500.0 / 1.15) / (2.25 * 0.7 * 0.21 * 30.0 ** (2 / 3) / 1.4)


@pytest.mark.parametrize("xs, q", VAOS_E_CARGAS)
def test_nenhuma_barra_mais_curta_que_a_ancoragem(monkeypatch, xs, q):
    _doc, capa = _capa(monkeypatch, xs, q)
    assert all(b.s1 - b.s0 > _lb(b.phi) for b in capa.armacao.barras if b.papel == am.PRINCIPAL)


@pytest.mark.parametrize("xs, q", [c for c in VAOS_E_CARGAS if c != VAOS_E_CARGAS[3]])
def test_com_a_rigidez_do_pre_moldado(monkeypatch, xs, q):
    _doc, capa = _capa(monkeypatch, xs, q, {})
    assert all(b.s1 - b.s0 > _lb(b.phi) for b in capa.armacao.barras if b.papel == am.PRINCIPAL)


def test_negativo_que_nao_cabe_na_capa_e_recusado():
    """Com a rigidez da D-3610, o negativo do P3 cresce e pede mais de 3 camadas na capa de 15 cm: sai a recusa, e não uma prancha errada."""
    docs, avisos = detalhar.gerar(*_modelo(*VAOS_E_CARGAS[3], {}), ("vigas",))
    assert not _capas(docs) and any("barras negativas do apoio P3 não cabem na capa" in a for a in avisos)


SO_FINAS = ((0.0, 2.0, 4.5, 7.0, 13.0), 35.0, {})                 # com a rigidez da D-3610


def _as_minima() -> float:
    """cm² (17.3.5.2.1, C40, topo tracionado), T de 30 × 65 com mesa de 90 × 5 cm. Ac = 1950 + 300 = 2250 cm²; topo ao CG = (1950·32,5 + 300·2,5)/2250 =
    28,5 cm; I = 30·65³/12 + 1950·4² + 60·5³/12 + 300·26² = 921 188 cm⁴; W = 32 322 cm³; fctk,sup = 1,3·0,3·40^(2/3) = 4,56 MPa;
    Md,mín = 0,8·W·fctk,sup = 117,9 kN·m; d = 61 cm e z = 59,6 cm: As = 11 790/(43,48·59,6) = 4,55 cm²."""
    w = (30 * 65 ** 3 / 12 + 1950 * 4 ** 2 + 60 * 5 ** 3 / 12 + 300 * 26 ** 2) / 28.5
    return 0.8 * w * 0.13 * 0.3 * 40 ** (2 / 3) / (50 / 1.15 * 59.6)


def _area_em(barras, x: float) -> float:
    """cm² das principais de cima em x, cada uma por dist/ℓb até a ponta mais próxima, e nada antes de 0,3·ℓb (9.4.2.5)."""
    soma = 0.0
    for b in barras:
        fracao = min(x - b.s0, b.s1 - x) / _lb(b.phi)
        if b.papel == am.PRINCIPAL and fracao >= 0.3:
            soma += b.qtd * math.pi * b.phi ** 2 / 400.0 * min(1.0, fracao)
    return soma


def test_o_p2_soma_a_minima_nas_duas_faces(monkeypatch):
    """V.8g (D-4555): os 4 ø10 no P2 davam 3,14 cm² e as do P3, que começam a 20 cm da face esquerda, 0,65: 3,79 de 4,59."""
    assert _as_minima() == pytest.approx(4.55, abs=0.01)
    assert 4 * math.pi / 4 < 0.7 * _as_minima()
    _doc, capa = _capa(monkeypatch, (0.0, 3.0, 6.0, 12.0), 45.0)
    (p2,) = [a for a in capa.dimensionamento.entrada.apoios if a.nome == "P2"]
    for face in (p2.s0, p2.s1):
        assert _area_em(capa.armacao.barras, face) >= _as_minima()


def test_o_p3_fica_so_com_as_finas(monkeypatch):
    """D-3708: 4 ø10 inteiros no P3, sem a ø12,5 de 2,4 cm; nas faces dele, com as barras do P4, passam da mínima."""
    _doc, capa = _capa(monkeypatch, *SO_FINAS)
    principais = [b for b in capa.armacao.barras if b.papel == am.PRINCIPAL]
    assert Counter((b.qtd, b.phi) for b in principais if "P3" in b.descricao) == {(4, 10.0): 1}
    (p3,) = [a for a in capa.dimensionamento.entrada.apoios if a.nome == "P3"]
    assert all(_area_em(principais, face) >= _as_minima() for face in (p3.s0, p3.s1))


def test_as_vizinhas_resistem_onde_a_grossa_teria_2_cm(monkeypatch):
    """Em s = 5,86 a 5,88 m: os 2 ø20 do P4, a 48 cm da ponta (ℓb = 95 cm), dão 3,2 cm² e os 2 ø10, 1,57: 4,7 cm² e 113 kN·m, contra 87."""
    _doc, capa = _capa(monkeypatch, *SO_FINAS)
    dec = capa.dimensionamento.decalada
    for x in (5.858, 5.882):
        area = _area_em(capa.armacao.barras, x)
        momento = -min(m for s, m in zip(dec.x, dec.m_min) if abs(s - x) < 0.05)
        assert area > 4.7 and 82.0 < momento < area * 50.0 / 1.15 * 0.9 * 0.61


def test_as_vizinhas_resistem_onde_estava_a_barra_de_3_cm(monkeypatch):
    """Em s = 4,79 a 4,82 m. Cada barra pela fração ancorada, ℓb = 76 cm no ø16 e 60 no ø12,5: passam de 7 cm² e de 160 kN·m, contra uns 82 do momento."""
    _doc, capa = _capa(monkeypatch, (0.0, 3.0, 6.0, 12.0), 45.0)
    dec = capa.dimensionamento.decalada
    for x in (4.79, 4.806, 4.822):
        area = sum(b.qtd * math.pi * b.phi ** 2 / 400.0 * min(1.0, (x - b.s0) / _lb(b.phi), (b.s1 - x) / _lb(b.phi))
                   for b in capa.armacao.barras if b.papel == am.PRINCIPAL and b.s0 < x < b.s1)
        momento = -min(m for s, m in zip(dec.x, dec.m_min) if abs(s - x) < 0.05)
        assert area > 7.0 and 70.0 < momento < area * 50.0 / 1.15 * 0.9 * 0.61
    sem = [d for d in am.descobertos(capa.armacao.barras, capa.dimensionamento) if d[0] == am.SUPERIOR and d[1] < 9.0]
    assert not sem                                           # a ponta no P4 pode acabar numa bainha, com conta própria (D-2979)


@pytest.mark.parametrize("xs, q", (((0.0, 3.0, 6.0, 12.0), 45.0), ((0.0, 3.0, 6.0), 60.0), ((0.0, 3.0, 8.0, 11.0), 25.0), ((0.0, 5.0, 8.0, 11.0, 17.0), 60.0)))
def test_tabela_de_ferros_com_todas_as_barras(monkeypatch, xs, q):
    """Posição, bitola, comprimento e quantidade: os ferros da prancha, que a tabela soma, são os da armação."""
    doc, capa = _capa(monkeypatch, xs, q)
    na_prancha, na_armacao = Counter(), Counter()
    for o in doc.objetos:
        if o.ferro is not None:
            na_prancha[o.ferro.marca, o.ferro.bitola, o.ferro.comprimento_cm] += o.ferro.quantidade
    for b in capa.armacao.barras:
        na_armacao[capa.armacao.marca(b), b.phi, round((b.s1 - b.s0) * 100.0) + b.gancho_e + b.gancho_d] += b.qtd
    assert set(na_prancha) and {k[:2]: v for k, v in na_prancha.items()} == {k[:2]: v for k, v in na_armacao.items()}
    compr = {k[0]: k[2] for k in na_armacao}
    assert all(abs(k[2] - compr[k[0]]) <= 1.01 for k in na_prancha)


def test_sem_as_vizinhas_a_grossa_sai_com_a_ancoragem_dos_dois_lados(monkeypatch):
    """Se a conferência recusar as finas sozinhas, a ø12,5 vai de 5,86 − ℓb (0,60) = 5,26 a, no mínimo, o fim da longa, que fica a menos de ℓb."""
    original = am.descobertos

    def exige_a_grossa(barras, res, *a, **k):
        saida = original(barras, res, *a, **k)
        tem = any(b.phi == 12.5 and b.descricao.startswith("negativo de P3") for b in barras)
        return saida if tem else [*saida, (am.SUPERIOR, 5.858, 5.882, 0.0, 0.0, 0.0)]
    monkeypatch.setattr(am, "descobertos", exige_a_grossa)
    _doc, capa = _capa(monkeypatch, *SO_FINAS)
    fim = max(b.s1 for b in capa.armacao.barras if b.phi == 10.0 and b.descricao.startswith("negativo de P3"))
    (grossa,) = [b for b in capa.armacao.barras if b.phi == 12.5 and b.descricao.startswith("negativo de P3")]
    assert grossa.s0 == pytest.approx(5.858 - _lb(12.5), abs=0.01) and grossa.s1 == pytest.approx(fim, abs=1e-6)


def test_chamada_do_corte_nao_entra_no_corte_seguinte(monkeypatch):
    """«4 N3 ø 10 + 2 N4 ø 10», no corte B, passava por cima da cota do corte C, à esquerda do título dele."""
    doc, _capa_armada = _capa(monkeypatch, (0.0, 3.0, 6.0, 12.0), 45.0)
    textos = [(o.anotacao.pontos[0], o.anotacao.texto) for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]
    titulos = sorted(p[0] for p, t in textos if t.startswith("Corte "))
    nomes = sorted(p[0] for p, t in textos if t.startswith("N") and p[0] > titulos[0])
    bitolas = sorted((p[0], t) for p, t in textos if t.startswith("ø ") and p[0] > titulos[0])
    assert len(titulos) == 4 and len(nomes) == len(bitolas) == 7                     # uma posição no corte A e duas em cada um dos outros
    letra = (bitolas[0][0] - nomes[0]) / 3.0                                         # «N1» e um espaço
    for (x, texto), seguinte in zip((bitolas[0], bitolas[2], bitolas[4]), titulos[1:], strict=True):
        assert x + len(texto) * letra < seguinte - 2 * letra                         # a cota do corte seguinte fica à esquerda do título


def test_cota_da_ponta_solta_nao_encosta_na_seta_do_corte(monkeypatch):
    """V.8g: com os 4 ø12,5 no P2, o valor «98» da barra de baixo caía na ponta da seta do corte B, que fica 0,47 cm acima da letra (o desenho, em 1:50, é guardado com
    0,5 por cm). Tem de sobrar 1 mm."""
    doc, _capa_armada = _capa(monkeypatch, (0.0, 3.0, 6.0, 12.0), 45.0)
    textos = [(o.anotacao.pontos[0], o.anotacao.texto) for o in doc.objetos if o.anotacao is not None]
    (valor,) = [p for p, t in textos if t == "98"]
    seta = max(p[1] for p, t in textos if t == "B") + 0.5 * (0.054 + 0.42)
    assert valor[1] >= seta + 0.5 * 0.1
