"""D-433 (Eng. Rodrigo, 21/11/2026: «Sim, igual ao B10»): blocos de 4 ou mais estacas no arranjo do B10 da prancha 006
(`fundacoes.blocos.armacao.armar_maior`), desenho (`aplicacoes.bloco_maior_desenho`) e colocação 3D
(`colisao.colocacao.barras_bloco`).

Oráculo à mão: bloco de 6 estacas na geometria do B10 (390 × 240 cm, estacas ø60 a 150 em x e em y, 90 livres entre faces em y, Eng. Rodrigo
21/11/2026), h = 180, c = 3, embutimento 5; As de distribuição 5 cm² em cada direção, faces 1,5 cm²/m; tirantes em x
45 e 30 cm², em y 15, 12 e 15 cm². Regras do cabeçalho de `armar_maior`:
- pele (N1): altura 180 − 5 − 3 = 172; As = 1,5 × 1,72 = 2,58 cm²; ø6,3 C/20: ⌊172/20⌋ + 1 = 9 camadas, 9 × 0,312 =
  2,81 ≥ 2,58; reto ⌊390 − 2·3⌋ = 384 (o N1 do B10); pernas (240 − 6 + 40·0,63)/2 = 129,6 → 130;
- tirante x (N2): as duas linhas iguais pela maior, 45 cm², na largura 1,2 × 60 = 72, contando as barras da gaiola
  que caem na faixa (Eng. Rodrigo, 21/11/2026: espaçamento pequeno pede bitola maior), m = ⌊(72 + 2·(a_h + ømáx))/25⌋ +
  1: ø20 → ⌈45/3,14⌉ = 15 barras, a_h = 2,28, m = ⌊(72 + 2·4,28)/25⌋ + 1 = 4, 19·2,0 + 18·2,28 = 79,0 > 72 (sem as da
  gaiola caberia: 15·2,0 + 14·2,28 = 61,9); ø25 → ⌈45/4,91⌉ = 10 barras, a_h = 2,5, m = ⌊82/25⌋ + 1 = 4, 14·2,5 +
  13·2,5 = 67,5 ≤ 72; reto ⌈390 − 6 − 1,26⌉ = 383 (para cima, como o N2 do B10: 382 de 381,5); por cima da malha
  (gaiolas ø10 x e y no fundo, Eng. Rodrigo 21/11/2026: «os tirantes ficam acima da malha»); pernas «como no TQS»
  (D-435): 1,4·ℓb menos o reto além da face de fora da estaca da ponta, com ℓb = (ø/4)·fyd/fbd, fyd = 500/1,15 =
  434,78, fctd = 0,21·25^(2/3)/1,4 = 1,2825, fbd = 2,25·1,2825 = 2,8856 MPa, ℓb = 37,668ø (NBR 6118:2023 9.3.2.1 e
  9.4.2.4): 1,4·37,668·2,5 = 131,84; eixo da perna a 383/2 − 1,25 = 190,25 do centro, face da estaca a 150 + 30 = 180:
  131,84 − 10,25 = 121,6 → 122 (≤ 180 − 5 − 3 − 2,0 − 2,5 − 2,5 = 165 da altura). Conferência no B10 real (reto 382
  e 232 entre eixos das pernas, ø25 e ø16): 131,84 − (191 − 180) = 120,8 → 121 e 84,38 − (116 − 105) = 73,4 → 73, as
  pernas da prancha 006; «2x10»;
- gaiola x (N3): largura 240 − 6 − 1,26 = 232,74; As = máx(5; 1,5 × 2,3274 = 3,49) = 5; ø10 C/25: ⌊232,74/25⌋ + 1 = 10,
  7,85 ≥ 5; reto ⌊382,74⌋ = 382 (para baixo, como o N3 do B10: 381 de 381,5); pernas ⌈(172 + 40·1,0)/2⌉ = 106;
- tirante y (N4): 15 cm² nas três linhas; ø10 → 20 barras, m = ⌊(72 + 2·3,28)/25⌋ + 1 = 4, 24·1,0 + 23·2,28 = 76,4 >
  72; ø12,5 → ⌈15/1,227⌉ = 13 barras, m = ⌊(72 + 2·3,53)/25⌋ + 1 = 4, 17·1,25 + 16·2,28 = 57,7 ≤ 72; reto
  ⌈240 − 6 − 1,26⌉ = 233; pernas 1,4·37,668·1,25 = 65,92 menos (233/2 − 0,625 − (75 + 30) = 10,875) = 55,04 → 55
  (≤ 164 da altura); «3x13»;
- gaiola y (N5): largura 390 − 7,26 = 382,74; As = máx(5; 1,5 × 3,8274 = 5,74) = 5,74; ø10 C/25: ⌊382,74/25⌋ + 1 = 16,
  12,57 ≥ 5,74; reto ⌊232,74⌋ = 232; pernas ⌈(172 + 40)/2⌉ = 106, iguais às da gaiola x (Eng. Rodrigo, 22/11/2026:
  «mantenha o comprimento dos tirantes iguais nas duas direções»; o B10 do escritório tinha 105, H − 2·ø_x).
"""
import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo


def _b10():
    est = tuple(Estaca(f"E{i}", x, y, 0.60) for i, (x, y) in enumerate(
        [(x, y) for y in (-0.75, 0.75) for x in (-1.5, 0.0, 1.5)], 1))
    cont = ((-1.95, -1.20), (1.95, -1.20), (1.95, 1.20), (-1.95, 1.20))
    return Bloco("B10", cont, 1.80, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.20)),),
                 embutimento=0.05, cobrimento=0.03)


NEC = ar.Necessidades(as_dist_x=5.0, as_dist_y=5.0, as_face=1.5,
                      faixas=(ar.Faixa("x", -0.75, 45.0), ar.Faixa("x", 0.75, 30.0), ar.Faixa("y", -1.5, 15.0),
                              ar.Faixa("y", 0.0, 12.0), ar.Faixa("y", 1.5, 15.0)))


def test_armacao_no_arranjo_do_b10():
    arm = ar.armar_bloco(_b10(), NEC)
    pecas = [(p.familia, p.marca, p.bitola, p.quantidade, p.espacamento_cm, p.trechos) for p in arm.pecas]
    assert pecas == [
        ("pele", 1, 6.3, 9, 20, (130, 384, 130)),
        ("faixa x", 2, 25.0, 10, None, (122, 383, 122)),
        ("faixa x", 2, 25.0, 10, None, (122, 383, 122)),
        ("gaiola x", 3, 10.0, 10, 25, (106, 382, 106)),
        ("faixa y", 4, 12.5, 13, None, (55, 233, 55)),
        ("faixa y", 4, 12.5, 13, None, (55, 233, 55)),
        ("faixa y", 4, 12.5, 13, None, (55, 233, 55)),
        ("gaiola y", 5, 10.0, 16, 25, (106, 232, 106)),
    ]


def test_tres_d_sem_interpenetracao_nem_cobrimento_grave():
    """A colocação 3D na geometria do desenho (`GeometriaB10`): nenhuma ocorrência grave (C1 interpenetração, C3
    cobrimento). A gaiola que cairia sobre um tirante paralelo encosta nele (feixe de 2, D-433 hipótese 5)."""
    from estructo.colisao import ocorrencias as oc
    from estructo.colisao.colocacao import barras_bloco
    b = _b10()
    arm = ar.armar_bloco(b, NEC)
    barras, hosp, cont = barras_bloco(b, list(arm.pecas))
    # 9 camadas × 2 U da pele, 2 × 10 + 3 × 13 tirantes, 10 + 16 posições da gaiola com ∩ e U
    assert len(barras) == 18 + 20 + 39 + 2 * (10 + 16)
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
    cotas = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"]
    assert {"90", "60"} <= set(cotas)      # B-B: vão livre entre as faces das estacas e o diâmetro, como o B10
    assert {"384", "130", "383", "122", "382", "106", "233", "55", "232"} <= textos    # medidas dos croquis
    ferros_ = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert any(f.marca == 2 and f.grupos == 2 and f.quantidade == 20 for f in ferros_)
    assert any(f.marca == 4 and f.grupos == 3 and f.quantidade == 39 for f in ferros_)
    chamadas = sorted(fdz.texto_chamada(f, formato=fdz.FORMATO_ESCRITORIO) for f in ferros_)
    assert any(c.startswith("2x10") and "N2" in c for c in chamadas)
    assert any(c.startswith("3x13") and "N4" in c for c in chamadas)
    assert isinstance(doc, dd.DocumentoDesenho)


def test_bloco_quadrado_com_a_maior_armadura_nas_duas_direcoes():
    """Manual de boas práticas (Nakajima, Martins e Martins, 2025, cap. 4): bloco quadrado em planta leva a mesma
    armadura nas duas direções, a maior. Bloco 4 estacas ø60 a 150 nos dois sentidos, 240 × 240, h = 120: com tirante
    em x de 20 cm² e em y de 10 cm², e distribuição 5 e 3 cm², as duas direções saem com a bitola e a quantidade da
    x (as gaiolas, com a largura igual, também iguais)."""
    est = tuple(Estaca(f"E{i}", x, y, 0.60) for i, (x, y) in enumerate(
        [(x, y) for y in (-0.75, 0.75) for x in (-0.75, 0.75)], 1))
    cont = ((-1.20, -1.20), (1.20, -1.20), (1.20, 1.20), (-1.20, 1.20))
    b = Bloco("BQ", cont, 1.20, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),),
              embutimento=0.05, cobrimento=0.03)
    nec = ar.Necessidades(as_dist_x=5.0, as_dist_y=3.0, as_face=1.0,
                          faixas=(ar.Faixa("x", -0.75, 20.0), ar.Faixa("x", 0.75, 20.0), ar.Faixa("y", -0.75, 10.0),
                                  ar.Faixa("y", 0.75, 10.0)))
    arm = ar.armar_bloco(b, nec)
    por = {}
    for p in arm.pecas:
        por.setdefault(p.familia, p)
    assert (por["faixa x"].bitola, por["faixa x"].quantidade) == (por["faixa y"].bitola, por["faixa y"].quantidade)
    assert (por["gaiola x"].bitola, por["gaiola x"].quantidade) == (por["gaiola y"].bitola, por["gaiola y"].quantidade)


def test_avisos_de_corte_e_dobra():
    """Limites de corte, dobra e transporte (Manual de boas práticas, cap. 2): 12 m de barra, peça dobrada que caiba
    em 2,5 m numa direção, estribo até 2 m. Casos à mão: U 300 + 1000 + 300 = 1600 cm > 1200 e min(1000, 300) = 300 >
    250 (dois avisos); U 100 + 900 + 100 = 1100, dentro dos dois limites (nenhum); estribo de 220 × 50 (um aviso)."""
    longo = ar.Peca("faixa x", 25.0, 2, None, (300, 1000, 300), marca=2)
    certo = ar.Peca("faixa y", 16.0, 2, None, (100, 900, 100), marca=4)
    estribo = ar.Peca("estribo", 8.0, 4, 15, (220, 50, 10), marca=7)
    avisos = ar.avisos_corte_dobra((longo, certo, estribo))
    assert len([a for a in avisos if a.startswith("N2")]) == 2
    assert not any(a.startswith("N4") for a in avisos)
    assert [a for a in avisos if a.startswith("N7")] and len(avisos) == 3


def test_tirante_em_duas_camadas_com_livre_de_2_5_cm():
    """Eng. Rodrigo, 21/11/2026: no mínimo 2,5 cm livres entre as faces das barras; se não cabe na faixa 1,2·φ, 2ª
    camada, um U por dentro do da 1ª. Geometria do B10 com tirante x de 60 cm² (as duas linhas iguais pela maior).
    Faixa 72 cm, a_h = máx(2,5; ø; 2,28), m = ⌊(72 + 2·(a_h + ømáx))/25⌋ + 1 barras da gaiola na faixa:
    - uma camada (bitolas até ø25): ø20 (20 barras) 24·2,0 + 23·2,5 = 105,5 > 72; ø25 (13) 17·2,5 + 16·2,5 = 82,5 >
      72;
    - duas camadas: ø16 (30, 15 por camada) 19·1,6 + 18·2,5 = 75,4 > 72; ø20 (20, 10 por camada) 14·2,0 + 13·2,5 =
      60,5 ≤ 72.
    1ª camada: reto 383, pernas (D-435) 1,4·37,668·2,0 = 105,47 − (383/2 − 1,0 − 180 = 10,5) = 94,97 → 95. 2ª: reto
    383 − 2·(2,0 + 2,5) = 374, pernas 95 − ⌈2,0 + 2,5⌉ = 90 (pontas na mesma altura). O 3D sem ocorrência grave."""
    from estructo.colisao import ocorrencias as oc
    from estructo.colisao.colocacao import barras_bloco
    nec = ar.Necessidades(as_dist_x=5.0, as_dist_y=5.0, as_face=1.5,
                          faixas=(ar.Faixa("x", -0.75, 60.0), ar.Faixa("x", 0.75, 42.0), ar.Faixa("y", -1.5, 15.0),
                                  ar.Faixa("y", 0.0, 12.0), ar.Faixa("y", 1.5, 15.0)))
    b = _b10()
    arm = ar.armar_bloco(b, nec)
    fx = [(p.bitola, p.quantidade, p.camada, p.trechos) for p in arm.pecas if p.familia == "faixa x"]
    assert fx == [(20.0, 10, 1, (95, 383, 95)), (20.0, 10, 2, (90, 374, 90))] * 2
    barras, hosp, cont = barras_bloco(b, list(arm.pecas))
    assert [o for o in oc.verificar(barras, hosp, cont) if o.severidade == "grave"] == []


def test_ancoragem_que_nao_cabe_na_altura_diminui_a_bitola():
    """Critério do TQS «Altura da dobra da armadura principal», opção 1 (Eng. Rodrigo, 21/11/2026; D-435): a bitola
    diminui até a perna da ancoragem caber na altura. Geometria do B10 com h = 100 e tirante x de 30 cm²; perna pedida
    1,4·ℓb − (reto/2 − ø/2 − 180), ℓb = 37,668ø; altura 100 − 5 − 3 − 2,0 (malha) − 2,5 − ø:
    - ø20: 105,47 − 10,5 = 95 > 85,5 → 86; ø25: 122 > 85 (sem a regra sairia ø20, 14·2,0 + 13·2,5 = 60,5 ≤ 72);
    - ø16 cabe na altura (84,38 − 10,7 = 73,7 → 74 ≤ 86) mas não na faixa: 15 barras, 19·1,6 + 18·2,5 = 75,4 > 72;
      ø12,5: 25 barras, 29·1,25 + 28·2,5 = 106,25 > 72; ø10: 39 barras, não cabe;
    - duas camadas: ø10, 20 por camada, 24·1,0 + 23·2,5 = 81,5 > 72; ø12,5, 13 + 12, 17·1,25 + 16·2,5 = 61,25 ≤ 72,
      perna 65,92 − 10,875 = 55,04 → 55 ≤ 87.
    1ª camada (55, 383, 55); 2ª: reto 383 − 2·(1,25 + 2,5) = 375,5 → 375 (recuo ao meio cm), perna 55 − ⌈3,75⌉ = 51."""
    b = _b10()
    b = Bloco(b.id, b.contorno, 1.00, b.estacas, b.pilares, embutimento=0.05, cobrimento=0.03)
    nec = ar.Necessidades(as_dist_x=5.0, as_dist_y=5.0, as_face=1.5,
                          faixas=(ar.Faixa("x", -0.75, 30.0), ar.Faixa("x", 0.75, 30.0), ar.Faixa("y", -1.5, 15.0),
                                  ar.Faixa("y", 0.0, 12.0), ar.Faixa("y", 1.5, 15.0)))
    fx = [(p.bitola, p.quantidade, p.camada, p.trechos) for p in ar.armar_bloco(b, nec).pecas
          if p.familia == "faixa x"]
    assert fx == [(12.5, 13, 1, (55, 383, 55)), (12.5, 12, 2, (51, 375, 51))] * 2
    corta = ar.armar_bloco(b, nec, ar.Parametros(altura_dobra_tirante="corta dobra"))
    assert [(p.bitola, p.quantidade, p.trechos) for p in corta.pecas if p.familia == "faixa x"][0] == \
        (20.0, 10, (86, 383, 86))


def test_quadrado_pelo_criterio_de_9_cm():
    """Critérios do TQS do escritório (Eng. Rodrigo, 21/11/2026): igualar x e y em bloco «quadrado», com diferença
    máxima de 9 cm entre os lados. 240 × 248 (8 cm) é quadrado: a faixa y de 10 cm² sai com a bitola e a quantidade da x
    de 20 cm², como no bloco 240 × 240; 240 × 250 (10 cm) não é: a y sai menor. Com o critério desligado, nem o
    240 × 240 iguala."""
    def bloco(ly):
        est = tuple(Estaca(f"E{i}", x, y, 0.60) for i, (x, y) in enumerate(
            [(x, y) for y in (-0.75, 0.75) for x in (-0.75, 0.75)], 1))
        cont = ((-1.20, -ly / 2), (1.20, -ly / 2), (1.20, ly / 2), (-1.20, ly / 2))
        return Bloco("BQ", cont, 1.20, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),),
                     embutimento=0.05, cobrimento=0.03)
    nec = ar.Necessidades(as_dist_x=5.0, as_dist_y=3.0, as_face=1.0,
                          faixas=(ar.Faixa("x", -0.75, 20.0), ar.Faixa("x", 0.75, 20.0), ar.Faixa("y", -0.75, 10.0),
                                  ar.Faixa("y", 0.75, 10.0)))

    def faixas(b, par=ar.Parametros()):
        por = {}
        for p in ar.armar_bloco(b, nec, par).pecas:
            por.setdefault(p.familia, p)
        return (por["faixa x"].bitola, por["faixa x"].quantidade), (por["faixa y"].bitola, por["faixa y"].quantidade)
    fx, fy = faixas(bloco(2.48))
    assert fx == fy
    fx, fy = faixas(bloco(2.50))
    assert fx != fy
    fx, fy = faixas(bloco(2.40), ar.Parametros(igualar_quadrado=False))
    assert fx != fy
