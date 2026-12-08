"""Chamadas do detalhe do pilar em L e U afastadas entre si e das linhas (pendência do P.12d6b, 07/12/2026; regra do
Eng. Rodrigo de 22/11/2026: textos de chamada afastados das linhas de ferro e de cota em todos os detalhes).

Oráculo geométrico, independente do gerador (`estructo/desenho/colisao_textos.py`, que saiu daqui em 07/12/2026): cada
texto vira o seu retângulo e cada linha desenhada os seus segmentos; nenhum retângulo de texto pode cruzar outro nem um
segmento."""
import math

import pytest

from estructo.aplicacoes import pilar_desenho as pdz
from estructo.desenho import colisao_textos as ct
from estructo.desenho import ferro_desenho as fd
from estructo.pilares import armacao as arp


def colisoes(doc, folga_mm: float = 0.2, largura=None) -> list[str]:
    """`desenho.colisao_textos.colisoes` sem as linhas do nível das vistas do pilar (07/12/2026: o oráculo saiu deste
    teste para valer também em vigas, blocos e sapatas, `test_colisao_textos_detalhes`)."""
    return ct.colisoes(doc, folga_mm, largura, niveis_fora=(pdz.N_VISTAS,))


def _calculadora(forma):
    from estructo.aplicacoes import calculadoras_detalhe as cdet
    from estructo.pilares import calculadora as calc
    kw = dict(forma="L", b=0.60, h=0.60) if forma == "L" else dict(forma="U", b=0.80, h=0.60)
    d = calc.DadosPilar(esp_x=0.20, esp_y=0.20, n=1500.0, **kw)
    return cdet.documento_pilar(d, calc.calcular(d))


def _modelo(forma):
    """Os pilares L 60 × 60 e U 80 × 50 de pernas de 20 da captura U.13e3e2 (`tools/capturar.py`), dois lances."""
    d_, e_, f_, g_ = 0.03625, 0.16375, 0.46375, 0.63625
    if forma == "L":
        kw = {"forma": "L", "caixas": ((0.0, 0.0, 0.60, 0.20), (0.0, 0.0, 0.20, 0.60)),
              "barras_xy": ((d_, d_), (0.30, d_), (0.56375, d_), (0.56375, e_), (0.36375, e_), (e_, e_),
                            (e_, 0.36375), (e_, 0.56375), (d_, 0.56375), (d_, 0.30))}
        bh, n = (0.60, 0.60), 10
    else:
        kw = {"forma": "U", "caixas": ((0.0, 0.0, 0.80, 0.20), (0.0, 0.0, 0.20, 0.50), (0.60, 0.0, 0.80, 0.50)),
              "barras_xy": ((d_, d_), (0.76375, d_), (0.76375, f_), (g_, f_), (g_, e_), (e_, e_), (e_, f_),
                            (d_, f_), (0.40, d_))}
        bh, n = (0.80, 0.50), 9
    ls = [arp.LanceArmacao("TER", 0.0, 3.0, *bh, n, 12.5, 5.0, 0.15, **kw),
          arp.LanceArmacao("COB", 3.0, 6.0, *bh, n, 12.5, 5.0, 0.15, **kw)]
    arm = arp.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    return pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025, embutimento_arranque=0.35)


@pytest.mark.parametrize("origem", ["calculadora", "modelo"])
@pytest.mark.parametrize("forma", ["L", "U"])
def test_chamadas_do_pilar_l_u_sem_sobreposicao(origem, forma):
    doc = (_calculadora if origem == "calculadora" else _modelo)(forma)
    assert colisoes(doc) == []


@pytest.mark.parametrize("forma", ["L", "U"])
def test_croquis_dos_estribos_a_esquerda_da_elevacao(forma):
    """Os croquis (um estribo por retângulo) ficam todos à esquerda da cota do pé-direito: a seta dela é a linha mais
    à esquerda da elevação (X_NIVEL_MM), e a caixa de cada croqui com a chamada termina antes dela."""
    doc = _calculadora(forma)
    setas = [o.primitiva for o in doc.objetos if o.primitiva is not None and o.nivel == pdz.N_COTA
             and o.primitiva.tipo == "Linha" and abs(o.primitiva.pontos[0][0] - o.primitiva.pontos[1][0]) < 1e-9]
    x_seta = min(p.pontos[0][0] for p in setas)
    croquis = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.esquematico]
    assert len(croquis) >= 3              # 2 estribos (L) ou 3 (U) e o grampo
    assert all(max(px for px, _ in fe.pontos) < x_seta for fe in croquis)


def test_estribo_circular_com_a_chamada_embaixo_do_croqui():
    """No pilar circular a chamada do estribo saía inclinada, ao longo de um lado do polígono, por cima do croqui e do
    «ø34»: agora vai embaixo dele, em duas linhas, como no retangular, e nada se cruza."""
    from estructo.aplicacoes import calculadoras_detalhe as cdet
    from estructo.pilares import calculadora as calc
    d = calc.DadosPilar(forma="circular", b=0.40, h=0.40, n=1500.0)
    doc = cdet.documento_pilar(d, calc.calcular(d))
    assert colisoes(doc) == []
    est = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo")
    assert est.chamada is not None and est.chamada[1] < min(py for _, py in est.pontos)


def _retangular(n_lances: int, pe_direito_topo: float):
    """O P39 30 × 14 da prancha-modelo (`test_pilar_desenho`), 4 φ10, com `n_lances` lances e o último de
    `pe_direito_topo`: a barra do último lance passa do topo (prolongamento de 80 cm)."""
    pes = [3.35, 3.15, 3.15, 3.15][:n_lances - 1] + [pe_direito_topo]
    ls, z = [], 0.0
    for k, pe in enumerate(pes):
        nome = "TER" if k == 0 else f"COB{k}"
        ls.append(arp.LanceArmacao(nome, z, z + pe, 0.30, 0.14, 4, 10.0, 5.0, 0.12))
        z += pe
    arm = arp.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    return pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025, embutimento_arranque=0.35)


@pytest.mark.parametrize("n_lances, pe_topo", [(3, 1.90), (3, 2.60), (4, 1.90), (2, 1.90)])
def test_chamada_do_ultimo_lance_nao_cruza_o_nivel_do_topo(n_lances, pe_topo):
    """Pendência do P.12d6c (07/12/2026): no P39 de 3 lances a chamada em pé «4 N4 ø 10 C=270» do último lance ficava
    no meio da barra (6,50 a 9,20 m, meio em 7,85 m) e, com ~1,2 m de texto a 1:50, cruzava a linha do nível COB2
    (8,40 m). Oráculo: o mesmo retângulo de texto × segmento de `colisoes`, que pega o cruzamento com a linha do nível,
    também com a largura dos traços da Romans (os algarismos passam da letra média: «4 N4 ø 10 C=270» tem 27,5 mm a
    2 mm de altura, não 24) e 1 mm de papel de folga, para o texto não ficar só encostado na linha."""
    from estructo.desenho.fonte_romans import largura_do_texto
    doc = _retangular(n_lances, pe_topo)
    assert colisoes(doc) == []
    assert colisoes(doc, largura=largura_do_texto) == []
    mm = doc.escala / 1000.0
    niveis = {round(o.primitiva.pontos[0][1], 9) for o in doc.objetos
              if o.nivel == pdz.N_NIVEL and o.primitiva is not None and o.primitiva.tipo == "Linha"}
    em_pe = 0
    for o in doc.objetos:
        if o.ferro is None or o.ferro.faixa or o.ferro.esquematico:
            continue
        for t in fd.representacao(o.ferro, doc.escala, formato=fd.FORMATO_ESCRITORIO).textos:
            if "C=" not in t.texto or abs(t.angulo - math.pi / 2) > 1e-9:
                continue
            em_pe += 1
            meia = largura_do_texto(t.texto, t.altura_texto) * mm / 2     # em pé: a largura corre ao longo de y
            y = t.pontos[0][1]
            assert all(abs(yn - y) >= meia + 1.0 * mm - 1e-9 for yn in niveis), (t.texto, y)
    assert em_pe == n_lances           # uma barra em pé por lance, nenhuma pulada
