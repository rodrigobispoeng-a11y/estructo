"""P.4e3c: ferros do muro de arrimo em 3D (`colisao.colocacao.barras_muro`), pelo detalhe da aplicação (P.6c3).

Oráculo: o exemplo `lint` do MuroCalc do `test_muro_p6c3` (H = 4,45; t = 0,25; h = 0,25; B = 2,80; a = 0,70; dente
0,25 × 0,40 em x = 2,55; cobrimentos 3 cm; trecho de 10 m, aterro à esquerda da linha). As posições na seção são as do
próprio teste do P.6c3 (contas à mão lá); aqui só a passagem para o trecho, à mão: x ao longo da linha (o t da
estação), y na normal à esquerda (x da seção − 0,70, a face livre do fuste na linha, L-INT), z = y da seção.
"""
import pytest

from estructo.aplicacoes import muro as am
from estructo.aplicacoes import muro_desenho as md
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from tests.test_muro_p6c3 import _dados


def _col(d=None):
    return co.do_documento(md.documento(d or _dados(), 0))


def _b(col):
    return {b.id: b for b in col.barras}


def _ok(pts, esperado) -> bool:
    return len(pts) == len(esperado) and all(abs(a - b) < 1e-6 for p, q in zip(pts, esperado) for a, b in zip(p, q))


def _acusados(col):
    return {(o.classe, tuple(sorted({i.split("#")[0] for i in o.ids}))) for o in
            oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"}


def test_documento_do_muro_vira_colocacao_da_aplicacao():
    doc = md.documento(_dados(), 0)
    col = co.do_documento(doc)
    assert col.origem == "muro" and not col.editavel
    assert [h.id for h in col.hospedeiros] == ["M1", "M1-fuste", "M1-dente"]
    assert all(h.comprimento == pytest.approx(10.0) and h.cobrimento == pytest.approx(0.03) for h in col.hospedeiros)
    # 80 + 80 + 50 + 50 + 67 + 100 + 66 estações e 28 + 28 + 18 + 18 + 6 linhas da distribuição (P.6c3)
    assert len(col.barras) == 493 + 98
    assert {b.marca for b in col.barras} == set(range(1, 9))
    marca8 = {o.id for o in doc.objetos if o.ferro is not None and int(o.ferro.marca) == 8}
    assert marca8 and set(col.grupos["N8#1"]) == marca8


def test_posicoes_a_mao_no_trecho():
    b = _b(_col())
    # N1 (longa do aterro), 1ª estação t = c + ø/2 = 0,038: (0,738; 4,412) → (0,912; 4,412) → (0,912; 0,25)
    assert _ok(b["N1#1"].pontos, [(0.038, 0.038, 4.412), (0.038, 0.212, 4.412), (0.038, 0.212, 0.25)])
    # N2 (espera do aterro) ao lado da N1, um ø adiante (para o meio do trecho): t = 0,054; pé até 0,912 + 0,048 +
    # 0,5594 = 1,5194; a última (t = 0,038 + 79·0,125 = 9,913) um ø para trás
    assert [v for p in b["N2#1"].pontos[1:] for v in p] == pytest.approx([0.054, 0.212, 0.062, 0.054, 0.8194, 0.062],
                                                                         abs=1e-4)
    assert b["N2#80"].pontos[0][0] == pytest.approx(9.913 - 0.016)
    # N5 (U de baixo), t = 0,038: x de 0,038 a 2,762 → y de −0,662 a 2,062; z de 0,038 aos ramos em 0,212
    assert _ok(b["N5#1"].pontos, [(0.038, -0.662, 0.212), (0.038, -0.662, 0.038), (0.038, 2.062, 0.038),
                                  (0.038, 2.062, 0.212)])
    # distribuição da face livre (depois das 28 linhas do aterro): x = 0,70 + 0,03 + 0,008 + 0,004 = 0,742,
    # z = 4,45 − 0,03 − 0,016 − 0,008 − 0,004 = 4,392, de c a L − c
    assert _ok(b["N8#29"].pontos, [(0.03, 0.042, 4.392), (9.97, 0.042, 4.392)])


def test_aterro_a_direita_espelha_a_secao():
    b = _b(_col(_dados(lado_aterro="Direito")))
    assert _ok(b["N1#1"].pontos, [(0.038, -0.038, 4.412), (0.038, -0.212, 4.412), (0.038, -0.212, 0.25)])
    col = _col(_dados(lado_aterro="Direito"))
    base = col.hospedeiros[0]
    assert base.contem((5.0, -2.0, 0.2)) and not base.contem((5.0, 2.0, 0.2))


def test_concreto_em_base_fuste_e_dente():
    base, fuste, dente = _col().hospedeiros
    assert base.contem((5.0, 2.0, 0.2)) and not base.contem((5.0, 2.0, 0.3))       # x = 2,70 na base
    assert fuste.contem((5.0, 0.1, 3.0)) and not fuste.contem((5.0, 0.3, 3.0))     # fuste de x = 0,70 a 0,95
    assert dente.contem((5.0, 1.95, -0.2)) and not dente.contem((5.0, 1.75, -0.2))  # dente de x = 2,55 a 2,80


def test_contatos_de_projeto():
    col = _col()
    # traspasse da espera com a barra emendada (lado a lado)
    assert frozenset(("N1#1", "N2#1")) in col.contatos
    # distribuição do aterro por dentro da vertical: x 0,912 × 0,900 → eixos a 12 mm = (16 + 8)/2
    assert frozenset(("N1#1", "N8#2")) in col.contatos
    # a 1ª linha (z = 4,392) cai dentro da dobra do topo da N1 (centro (0,864; 4,364), r = 0,048): o centro a
    # √(0,036² + 0,028²) = 0,0456 dela, eixos a 2,4 mm; não é encosto, é conflito
    assert frozenset(("N1#1", "N8#1")) not in col.contatos


def test_trecho_longo_emenda_a_distribuicao_lado_a_lado():
    """Linha de 19,94 m em duas peças de 10,4696 m com ℓ0t = 0,9992 (P.6c3): a 2ª começa em 0,03 + 10,4696 − 0,9992 =
    9,5004, um ø abaixo (as linhas do fuste descem), encostada na 1ª."""
    col = _col(_dados(pontos=[(0.0, 0.0), (20.0, 0.0)]))
    b = _b(col)
    p1, p2 = b["N8#57"].pontos, b["N8#58"].pontos            # 1ª linha da face livre, peças 1 e 2
    assert p1[0][0] == pytest.approx(0.03) and p2[0][0] == pytest.approx(9.5004, abs=1e-4)
    assert p2[0][2] == pytest.approx(p1[0][2] - 0.008)
    assert frozenset(("N8#57", "N8#58")) in col.contatos


def test_o_detector_acusa_os_conflitos_do_detalhe():
    """O detalhe como ele é (D-386). À mão:
    - N1 × N8: a linha do topo da distribuição dentro da dobra do topo da N1 (2,4 mm, acima);
    - N5 × N8, N6 × N8, N7 × N8: a 1ª e a última linha da distribuição da base e do dente dentro das dobras dos U e do
      estribo (N5: centro (0,086; 0,086), linha em (0,0625; 0,050): 43 mm do centro, r = 48);
    - N1 × N3 e C2: a ponta da dobra do topo da face livre vai até x = 0,916, 4 mm além do eixo da N1 (0,912), no mesmo
      plano quando as estações coincidem (0,125·k = 0,20·j, 10 vezes em 10 m) ou quase (C2);
    - N3 × N8: a mesma ponta passa por dentro da dobra da N1 sobre a 1ª linha do aterro;
    - N2 × N6, N4 × N6, N2 × N5, N4 × N5 (C2): verticais e U da base com espaçamentos múltiplos caem no mesmo plano (N4 a
      0,034 + 0,008 + 0,20·j, N6 a 0,03625 + 0,10·k: 5,75 mm, menos que (8 + 12,5)/2), e o pé das esperas fica a um
      ø da distribuição acima do U de baixo."""
    assert _acusados(_col()) == {
        ("C1", ("N1", "N3")), ("C1", ("N1", "N8")), ("C1", ("N2", "N6")), ("C1", ("N3", "N8")),
        ("C1", ("N4", "N6")), ("C1", ("N5", "N8")), ("C1", ("N6", "N8")), ("C1", ("N7", "N8")),
        ("C2", ("N1", "N3")), ("C2", ("N2", "N5")), ("C2", ("N4", "N5"))}


def test_detalhe_do_trecho_e_o_da_aplicacao():
    d = _dados(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 6.0)])
    doc = md.documento(d, 1)
    col = co.do_documento(doc)
    det = am.detalhar_muro(d)[1]
    assert col.hospedeiros[0].comprimento == pytest.approx(6.0) == pytest.approx(det.comprimento)
