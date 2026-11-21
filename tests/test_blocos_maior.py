"""D-433 (Eng. Rodrigo, 21/11/2026: «Sim, igual ao B10»): blocos de 4 ou mais estacas no arranjo do B10 da prancha 006
(`fundacoes.blocos.armacao.armar_maior`), desenho (`aplicacoes.bloco_maior_desenho`) e colocação 3D
(`colisao.colocacao.barras_bloco`).

Oráculo à mão: bloco de 6 estacas na geometria do B10 (390 × 240 cm, estacas ø50 a 150 em x e 90 em y), h = 180,
c = 3, embutimento 5; As de distribuição 5 cm² em cada direção, faces 1,5 cm²/m; tirantes em x 40 e 30 cm², em y 10,
12 e 10 cm². Regras do cabeçalho de `armar_maior`:
- pele (N1): altura 180 − 5 − 3 = 172; As = 1,5 × 1,72 = 2,58 cm²; ø6,3 C/20: ⌊172/20⌋ + 1 = 9 camadas, 9 × 0,312 =
  2,81 ≥ 2,58; reto ⌊390 − 2·3⌋ = 384 (o N1 do B10); pernas (240 − 6 + 40·0,63)/2 = 129,6 → 130;
- tirante x (N2): as duas linhas iguais pela maior, 40 cm², na largura 1,2 × 50 = 60: ø16 → 20 barras, 20·1,6 + 19·2,28
  = 75,3 > 60; ø20 → ⌈40/3,14⌉ = 13 barras, 13·2,0 + 12·2,28 = 53,4 ≤ 60 (ah = máx(2; 2,0; 1,2·1,9) = 2,28); reto
  ⌈390 − 6 − 1,26⌉ = 383 (para cima, como o N2 do B10: 382 de 381,5); pernas 180 − 5 − 3 − 2,5 − 2,0 = 167,5 → 168;
  «2x13»;
- gaiola x (N3): largura 240 − 6 − 1,26 = 232,74; As = máx(5; 1,5 × 2,3274 = 3,49) = 5; ø10 C/25: ⌊232,74/25⌋ + 1 = 10,
  7,85 ≥ 5; reto ⌊382,74⌋ = 382 (para baixo, como o N3 do B10: 381 de 381,5); pernas ⌈(172 + 40·1,0)/2⌉ = 106;
- tirante y (N4): 12 cm² nas três linhas; ø10 → ⌈12/0,785⌉ = 16 barras, 16·1,0 + 15·2,28 = 50,2 ≤ 60; reto
  ⌈240 − 6 − 1,26⌉ = 233; pernas 180 − 5 − 3 − 2,5 − 1,0 − 2,0 (sobre o tirante x ø20) = 166,5 → 167; «3x16»;
- gaiola y (N5): largura 390 − 7,26 = 382,74; As = máx(5; 1,5 × 3,8274 = 5,74) = 5,74; ø10 C/25: ⌊382,74/25⌋ + 1 = 16,
  12,57 ≥ 5,74; reto ⌊232,74⌋ = 232; pernas ⌈(172 − 2·1,0 + 40)/2⌉ = 105.
"""
import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo


def _b10():
    est = tuple(Estaca(f"E{i}", x, y, 0.50) for i, (x, y) in enumerate(
        [(x, y) for y in (-0.45, 0.45) for x in (-1.5, 0.0, 1.5)], 1))
    cont = ((-1.95, -1.20), (1.95, -1.20), (1.95, 1.20), (-1.95, 1.20))
    return Bloco("B10", cont, 1.80, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.20)),),
                 embutimento=0.05, cobrimento=0.03)


NEC = ar.Necessidades(as_dist_x=5.0, as_dist_y=5.0, as_face=1.5,
                      faixas=(ar.Faixa("x", -0.45, 40.0), ar.Faixa("x", 0.45, 30.0), ar.Faixa("y", -1.5, 10.0),
                              ar.Faixa("y", 0.0, 12.0), ar.Faixa("y", 1.5, 10.0)))


def test_armacao_no_arranjo_do_b10():
    arm = ar.armar_bloco(_b10(), NEC)
    pecas = [(p.familia, p.marca, p.bitola, p.quantidade, p.espacamento_cm, p.trechos) for p in arm.pecas]
    assert pecas == [
        ("pele", 1, 6.3, 9, 20, (130, 384, 130)),
        ("faixa x", 2, 20.0, 13, None, (168, 383, 168)),
        ("faixa x", 2, 20.0, 13, None, (168, 383, 168)),
        ("gaiola x", 3, 10.0, 10, 25, (106, 382, 106)),
        ("faixa y", 4, 10.0, 16, None, (167, 233, 167)),
        ("faixa y", 4, 10.0, 16, None, (167, 233, 167)),
        ("faixa y", 4, 10.0, 16, None, (167, 233, 167)),
        ("gaiola y", 5, 10.0, 16, 25, (105, 232, 105)),
    ]


def test_tres_d_sem_interpenetracao_nem_cobrimento_grave():
    """A colocação 3D na geometria do desenho (`GeometriaB10`): nenhuma ocorrência grave (C1 interpenetração, C3
    cobrimento). A gaiola que cairia sobre um tirante paralelo encosta nele (feixe de 2, D-433 hipótese 5)."""
    from estructo.colisao import ocorrencias as oc
    from estructo.colisao.colocacao import barras_bloco
    b = _b10()
    arm = ar.armar_bloco(b, NEC)
    barras, hosp, cont = barras_bloco(b, list(arm.pecas))
    # 9 camadas × 2 U da pele, 2 × 13 + 3 × 16 tirantes, 10 + 16 posições da gaiola com ∩ e U
    assert len(barras) == 18 + 26 + 48 + 2 * (10 + 16)
    graves = [o for o in oc.verificar(barras, hosp, cont) if o.severidade == "grave"]
    assert graves == []


def test_desenho_do_b10():
    """O documento sai no arranjo do B10, com as faixas iguais numa chamada só «kxn» nos croquis."""
    from estructo.aplicacoes import bloco_maior_desenho as bm
    from estructo.desenho import documento as dd
    from estructo.desenho import ferro_desenho as fdz
    b = _b10()
    arm = ar.armar_bloco(b, NEC)
    doc = bm.documento(b, arm)
    assert doc.aplicacao["arranjo"] == "bloco maior B10"
    textos = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    assert {"B10", "(ESCALA 1:25)", "PLANTA", "CORTE  A - A", "CORTE  B - B"} <= textos
    assert {"384", "130", "383", "168", "382", "106", "233", "167", "232", "105"} <= textos    # medidas dos croquis
    ferros_ = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert any(f.marca == 2 and f.grupos == 2 and f.quantidade == 26 for f in ferros_)
    assert any(f.marca == 4 and f.grupos == 3 and f.quantidade == 48 for f in ferros_)
    chamadas = sorted(fdz.texto_chamada(f, formato=fdz.FORMATO_ESCRITORIO) for f in ferros_)
    assert any(c.startswith("2x13") and "N2" in c for c in chamadas)
    assert any(c.startswith("3x16") and "N4" in c for c in chamadas)
    assert isinstance(doc, dd.DocumentoDesenho)
