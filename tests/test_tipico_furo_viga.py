"""DT.5: detalhe típico «Reforço de furo em viga», desenhado no Estructo no padrão dos típicos da biblioteca (cartão do
Eng. Rodrigo de 07/12/2026). Oráculos: NBR 6118:2023 13.2.5.1 com a Emenda 1:2026 (alínea b) e 9.4.2.4, contas à mão
abaixo; padrão dos típicos (DT.1/DT.2): níveis da planta de fôrmas, título 4 mm, cota 2 mm, seta 1,5 mm, nenhuma
sobreposição de texto com linha."""
from __future__ import annotations

import itertools
import math

import pytest

from estructo.desenho import chamadas_tipicos as ct
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import padrao_tipicos as pt
from estructo.desenho import tipico_furo_viga as tf


@pytest.fixture(scope="module")
def det():
    return tf.detalhe()


def _nivel(det, i_anotacao):
    return det.nivel_objetos[len(det.primitivas) + i_anotacao]


def test_furo_do_desenho_dispensa_a_verificacao_da_13_2_5_1():
    """O exemplo desenhado atende às condições de dispensa (contas à mão): h = 60, c = 3, Ø = 12 circular.
    b) Ø ≤ 12,5 (Emenda 1:2026, circular) e Ø ≤ h/3 = 20; a = (60 − 12)/2 = 24 ≥ máx(5; 2 × 3 = 6) (distância à face);
    a) a borda do furo fica a 2h = 120 da face do apoio."""
    assert tf.D <= 12.5 and tf.D <= tf.H / 3
    a = (tf.H - tf.D) / 2
    assert a == pytest.approx(24.0) and a >= max(5.0, 2 * tf.C)
    assert tf.X_FURO - tf.D / 2 == pytest.approx(2 * tf.H)


def test_barra_de_reforco_passa_o_comprimento_de_ancoragem_basico():
    """9.4.2.4, φ 8 CA-50 em C25, boa aderência (η1 = 2,25; η2 = η3 = 1), à mão:
    fctk,inf = 0,7 × 0,3 × 25^(2/3) = 0,7 × 0,3 × 8,550 = 1,795 MPa; fctd = 1,795 / 1,4 = 1,282 MPa;
    fbd = 2,25 × 1,282 = 2,885 MPa; fyd = 500 / 1,15 = 434,8 MPa;
    ℓb = (φ/4)(fyd/fbd) = (0,8/4)(434,8/2,885) = 0,2 × 150,7 = 30,14 cm ≥ 25 φ = 20 cm.
    O desenho usa 32 cm (40 φ) além de cada borda: a favor da segurança."""
    lb = 30.14
    assert max(lb, 25 * 0.8) <= tf.LB
    assert tf.LB == pytest.approx(40 * tf.PHI_BARRA)


def test_detalhe_no_padrao_dos_tipicos(det):
    assert det.nome == tf.NOME and det.categoria == "Vigas" and det.escala == 25
    assert dt.validar_detalhe(det) == []
    # todos os níveis com nome do padrão de fôrmas (e não «NÍVEL n»)
    assert all(nome == pt.nome_do_nivel(n) and not nome.startswith("NÍVEL ") for n, nome in det.niveis)
    assert {1, 3, 19, 20, 105, 170, 220, 221, 224} == {n for n, _ in det.niveis}
    textos = [(a, _nivel(det, i)) for i, a in enumerate(det.anotacoes) if a.tipo == "Texto"]
    titulos = [a for a, n in textos if n == pt.NIVEL_TITULO]
    assert [a.texto for a in titulos] == ["DET. REFORÇO DE FURO EM VIGA"]
    assert titulos[0].altura_texto == pytest.approx(4.0)              # título de detalhe com 4 mm (27/11/2026)
    cotas = [a for a, n in textos if n == pt.CAMADAS_FORMA["COTAS"]]
    assert sorted(a.texto for a in cotas) == sorted(["2h (MÍN.)", "lb", "Ø", "lb", "a", "Ø", "a", "h", "b",
                                                     "b-2c", "a-c", "b-2c", "a-c"])
    assert all(a.altura_texto == pytest.approx(2.0) for a in cotas)    # cota de 2 mm (07/12/2026)


def test_chamadas_nativas_com_seta_dos_tipicos(det):
    chamadas = [a for a in det.anotacoes if a.tipo == "Chamada"]
    assert len(chamadas) == 7
    assert all(c.tamanho_seta == pytest.approx(pt.SETA_CHAMADA_TIPICOS_MM) for c in chamadas)
    assert all(c.terminacao == "Seta aberta" for c in chamadas)
    assert {c.texto.split()[1] if c.texto[0].isdigit() else c.texto.split()[0] for c in chamadas} == {
        "N1", "N2", "N3", "N4", "FURO"}


def _segmentos_do_desenho(det):
    """Segmentos de todas as linhas do detalhe (m), com o círculo em 24 lados."""
    segs = []
    for p in det.primitivas:
        if p.tipo in ("Linha", "Polilinha"):
            pts = list(p.pontos) + ([p.pontos[0]] if p.fechada else [])
            segs += list(zip(pts, pts[1:]))
        elif p.tipo == "Círculo":
            (xc, yc), r = p.pontos[0], p.raio
            pts = [(xc + r * math.cos(2 * math.pi * k / 24), yc + r * math.sin(2 * math.pi * k / 24)) for k in range(25)]
            segs += list(zip(pts, pts[1:]))
    return segs


def test_nenhum_texto_sobre_linha_nem_sobre_outro_texto(det):
    """Regra dos textos afastados das linhas (22/11/2026) e das chamadas dos típicos (DT.2d): nenhum texto encosta em
    linha do desenho (a menos de 0,8 mm de papel) nem em outro texto, e nenhuma linha de chamada passa sobre texto."""
    mm = det.escala / 1000.0
    folga = ct.AFASTAMENTO_MM * mm
    soltos = [ct._retangulo(a.pontos[0], a.texto, a.altura_texto, a.angulo, "esquerda", mm, folga)
              for a in det.anotacoes if a.tipo == "Texto"]
    chamadas = [a for a in det.anotacoes if a.tipo == "Chamada"]
    das_chamadas = [ct._textos_da(c, det.escala, folga) for c in chamadas]
    todos = soltos + [r for rs in das_chamadas for r in rs]
    segs = _segmentos_do_desenho(det)
    # texto × linha (as cotas ficam a 1 mm da linha delas: o retângulo com folga de 0,8 mm não a toca)
    batidas = [(i, s) for i, r in enumerate(todos) for s in segs if ct._ret_x_seg(r, *s)]
    assert batidas == []
    # texto × texto
    assert [(i, j) for i in range(len(todos)) for j in range(i + 1, len(todos))
            if ct._ret_x_ret(ct._encolhido(todos[i], folga), ct._encolhido(todos[j], folga))] == []
    # linha de chamada × texto (de outra chamada ou solto)
    for k, c in enumerate(chamadas):
        outros = soltos + [r for j, rs in enumerate(das_chamadas) if j != k for r in rs]
        assert [s for s in ct._segmentos_da_chamada(c, det.escala) for r in outros if ct._ret_x_seg(r, *s)] == []


def test_notas_nao_copiam_a_norma(det):
    """Direito autoral (CLAUDE.md): as notas citam o item e dizem a condição com outras palavras."""
    texto = " ".join(a.texto for a in det.anotacoes if a.tipo == "Texto")
    assert "13.2.5.1" in texto and "21.3" in texto and "EMENDA 1:2026" in texto
    for trecho in ("deve ser no mínimo igual a 5 cm", "seção remanescente", "para dispensa da verificação"):
        assert trecho.upper() not in texto.upper()


def test_entra_na_biblioteca_e_volta_igual(tmp_path):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("tipico_furo_viga_tool",
                                                  Path(__file__).resolve().parents[1] / "tools" / "tipico_furo_viga.py")
    ferramenta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ferramenta)
    antigo = dt.DetalheTipico(nome=tf.NOME, categoria=tf.CATEGORIA, escala=25,
                              primitivas=[dt.Primitiva("Linha", [(0, 0), (1, 0)])])
    bib = dt.BibliotecaDetalhes(categorias=["Vigas"], detalhes=[antigo])
    caminho = tmp_path / ("b" + dt.EXTENSAO)
    dt.gravar(bib, caminho)
    ferramenta.main(str(caminho), str(caminho))
    lida = dt.abrir(caminho)
    novos = [d for d in lida.detalhes if d.nome == tf.NOME]
    assert len(novos) == 1 and novos[0].id == antigo.id           # o mesmo id: os inseridos continuam ligados
    assert len(novos[0].primitivas) > 50


# --- DT.5b: furo retangular (hipótese D-1380) -------------------------------------------------------------------------

@pytest.fixture(scope="module")
def det_ret():
    return tf.detalhe(tf.RETANGULAR)


def test_estribos_curtos_do_furo_retangular_a_mao():
    """n = ⌊L/15⌋ + 1 (D-416, hipótese 2), à mão: L = 30 → 2 + 1 = 3 (os 3 N9 e 3 N10 do F8 30 × 15 do V5 do
    escritório), espaçamento 30/3 = 10 ≤ 15; L = 12 → 0 + 1 = 1; L = 15 → 1 + 1 = 2; L = 44 → 2 + 1 = 3 (44/3 = 14,7)."""
    assert [tf.n_estribos_curtos(L) for L in (12.0, 15.0, 30.0, 44.0, 45.0)] == [1, 2, 3, 3, 4]
    for L in (12.0, 15.0, 30.0, 44.0, 45.0, 60.0):
        assert L / tf.n_estribos_curtos(L) <= tf.S_MAX_BANZO
    xs = tf.RETANGULAR.xs_curtos()
    assert xs == pytest.approx([125.0, 135.0, 145.0])         # borda em 2h = 120, L = 30: 120 + 5, 15, 25
    assert tf.CIRCULAR.xs_curtos() == pytest.approx([tf.X_FURO])


def test_furo_retangular_do_desenho_e_as_medidas_da_viga():
    """Viga 20 × 60, c = 3, furo 30 × 15 (F8 do V5), à mão: hf = 15 ≤ h/3 = 20; a = (60 − 15)/2 = 22,5 ≥ máx(5; 6);
    borda a 2h = 120 da face do apoio. L = 30 > 12: o furo passa do limite da 13.2.5.1 b) (Emenda 1:2026) e a nota 4
    manda verificar (21.3)."""
    v = tf.RETANGULAR
    assert v.altura <= tf.H / 3
    a = (tf.H - v.altura) / 2
    assert a == pytest.approx(22.5) and a >= max(5.0, 2 * tf.C)
    assert v.x_furo - v.comprimento / 2 == pytest.approx(2 * tf.H)
    assert v.comprimento > 12.0
    notas = " ".join(v.notas)
    assert "12 cm E ATÉ h/3" in notas and "COMO O DO DESENHO" in notas and "21.3" in notas


def test_retangular_no_padrao_dos_tipicos(det_ret):
    assert det_ret.nome == "DET-REFORCO-FURO-RETANGULAR-VIGA" and det_ret.categoria == "Vigas" and det_ret.escala == 25
    assert dt.validar_detalhe(det_ret) == []
    assert all(nome == pt.nome_do_nivel(n) for n, nome in det_ret.niveis)
    textos = [(a, _nivel(det_ret, i)) for i, a in enumerate(det_ret.anotacoes) if a.tipo == "Texto"]
    titulos = [a for a, n in textos if n == pt.NIVEL_TITULO]
    assert [a.texto for a in titulos] == ["DET. REFORÇO DE FURO RETANGULAR EM VIGA"]
    assert titulos[0].altura_texto == pytest.approx(4.0)
    cotas = [a for a, n in textos if n == pt.CAMADAS_FORMA["COTAS"]]
    assert sorted(a.texto for a in cotas) == sorted(["2h (MÍN.)", "lb", "L", "lb", "a", "hf", "a", "h", "b",
                                                     "b-2c", "a-c", "b-2c", "a-c"])
    chamadas = [a.texto for a in det_ret.anotacoes if a.tipo == "Chamada"]
    assert chamadas.count("2 N1 ø8 C=L+2lb") == 2 and "FURO L x hf" in chamadas
    soltos = [a.texto for a, _n in textos]
    assert "n N3 ø6.3" in soltos and "n N4 ø6.3" in soltos


def test_retangular_tem_n_estribos_curtos_na_elevacao(det_ret):
    """Na elevação, os N3 e N4 são segmentos verticais (nível do ferro) entre o furo e as faces: 3 + 3 para L = 30,
    nas abscissas 125, 135 e 145 (deslocadas como o detalhe todo)."""
    ferro = pt.NIVEL_FERRO
    verticais = [p for i, p in enumerate(det_ret.primitivas)
                 if det_ret.nivel_objetos[i] == ferro and p.tipo == "Linha"
                 and abs(p.pontos[0][0] - p.pontos[1][0]) < 1e-9]
    xs = sorted({round(p.pontos[0][0], 4) for p in verticais})
    # 2 N2 + 3 posições de N3/N4 na elevação
    assert len(xs) == 5
    passo = [round((b - a) * 100, 3) for a, b in itertools.pairwise(xs)]
    assert passo == pytest.approx([7.0, 10.0, 10.0, 7.0])    # N2 a 2 cm do furo; N3/N4 a 5 cm das bordas e a cada 10


def test_retangular_nenhum_texto_sobre_linha(det_ret):
    test_nenhum_texto_sobre_linha_nem_sobre_outro_texto(det_ret)


def test_circular_continua_igual_ao_aprovado(det):
    """O #1112 (DT.5) foi aprovado pelo Eng. Rodrigo em 07/12/2026: a variante retangular não mexe no circular."""
    textos = [a.texto for a in det.anotacoes if a.tipo in ("Texto", "Chamada")]
    assert "DET. REFORÇO DE FURO EM VIGA" in textos and "FURO Ø" in textos and "1 N3 ø6.3" in textos
    assert textos.count("2 N1 ø8 C=Ø+2lb") == 2 and det.descricao == tf.DESCRICAO


def test_biblioteca_recebe_as_duas_variantes(tmp_path):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("tipico_furo_viga_tool2",
                                                  Path(__file__).resolve().parents[1] / "tools" / "tipico_furo_viga.py")
    ferramenta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ferramenta)
    caminho = tmp_path / ("b" + dt.EXTENSAO)
    dt.gravar(dt.BibliotecaDetalhes(categorias=["Vigas"], detalhes=[]), caminho)
    ferramenta.main(str(caminho), str(caminho))
    ferramenta.main(str(caminho), str(caminho))                  # de novo: troca, não duplica
    nomes = [d.nome for d in dt.abrir(caminho).detalhes]
    assert nomes == [tf.NOME, tf.RETANGULAR.nome]
