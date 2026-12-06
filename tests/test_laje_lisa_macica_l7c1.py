"""L.7c1 (29/11/2026, D-1031): laje lisa maciça, negativo sobre os pilares internos. Oráculos à mão, sem o código do
Estructo:

1. Faixas de arranjo constante (`lisa.bandas`), h = 20 cm, ρmín = 0,15 % (fck 30): dez alinhamentos de 0,35 m de 0 a
   3,5 m; m = 5 kN·m/m em todos menos o 4º (40), o 5º (100) e o 6º (40). Os de m = 5 ficam na mínima, 3,00 cm²/m, ø6,3
   c/10; os outros pedem mais. Faixas iniciais [0; 1,05] (5), [1,05; 1,40] (40), [1,40; 1,75] (100), [1,75; 2,10] (40)
   e [2,10; 3,5] (5). Largura mínima 1,00 m: a de 100 (a mais armada das estreitas) precisa de 0,65 m, 0,325 m de
   cada vizinha; as de 40 ficariam com 0,025 m e são absorvidas: [1,05; 2,10], Md = o maior pico, 100 kN·m/m (o TQS
   arma por linha da grelha, D-1031 item 4). Com m = 100 só no 5º alinhamento, as vizinhas de 5 cedem: [1,075; 2,075].
2. Comprimento (`lisa.comprimento`): m− médio da faixa em triângulo, 20 kN·m/m em u = 5 e nulo em u = 3,5 e 6,5;
   ø10 c/15 (As,ef = 0,7854/0,15 = 5,236 cm²/m) para As,nec = 5,00, d = 0,17 m, fck 30, CA-50, boa aderência:
   fctm = 0,3·30^(2/3) = 2,8965; fctd = 0,7·2,8965/1,4 = 1,4482; fbd = 2,25·fctd = 3,2586 MPa (9.3.2.1);
   ℓb = (10/4)·(434,78/3,2586) = 333,6 mm ≥ 25φ (9.4.2.4); ℓb,nec = 333,6·5,00/5,236 = 318,5 mm (9.4.2.5).
   Pontas: 3,5 − 0,17 − 0,3185 = 3,0115 e 6,5 + 0,17 + 0,3185 = 6,9885 m (397,7 cm → 398 cm); comprimento padrão
   400 cm (D-441), 1 cm a mais de cada lado: 3,0015 a 7,0015 m.
3. Edifício de teste do TQS (Piso 1, laje lisa de 20 cm, `tools/edificio_teste_tqs`): P7, P8 e P9 são os internos (P6,
   pilar-parede na borda, tem a V3); cada pilar arma as duas direções, as faixas cobrem a linha sem vão e o Md de cada
   uma é o momento médio dos seus alinhamentos.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx
from estructo.lajes import lisa as ls

PAR = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, bitolas=(6.3, 8.0, 10.0, 12.5, 16.0, 20.0),
                        espacamentos=dm.SERIE_ESCRITORIO, bitola_minima_negativo=6.3)
PAINEL = SimpleNamespace(h=0.20)


def test_faixas_de_arranjo_constante_alargam_a_estreita_ate_a_largura_minima():
    # caso 1 do cabeçalho: com largura mínima de 1,00 m a de 100 precisa de 0,65 m, 0,325 de cada lado; as de 40 (mais
    # fracas que ela) ficariam com 0,025 m, então são absorvidas com o arranjo da maior: [1,05; 2,10], Md = 100
    ms = [5, 5, 5, 40, 100, 40, 5, 5, 5, 5]
    picos = [fx.Faixa("y", 0.175 + 0.35 * k, 0.35, float(m)) for k, m in enumerate(ms)]
    b = ls.bandas(picos, 0.0, 3.5, PAINEL, "y", PAR, 1.00)
    assert [(round(t0, 3), round(t1, 3)) for t0, t1, _m, _f in b] == [(0.0, 1.05), (1.05, 2.1), (2.1, 3.5)]
    assert [m for _a, _b, m, _f in b] == pytest.approx([5.0, 100.0, 5.0])
    # com a largura mínima do critério (0,30 m, como as faixas de 35 cm do TQS) ninguém junta: cinco faixas
    b = ls.bandas(picos, 0.0, 3.5, PAINEL, "y", PAR, 0.30)
    assert [m for _a, _b, m, _f in b] == pytest.approx([5.0, 40.0, 100.0, 40.0, 5.0])
    # vizinhas largas cedem 0,325 m cada: [0; 1,40] → [0; 1,075], [1,75; 3,5] → [2,075; 3,5]; a de 100 fica com 1,00 m
    ms = [5, 5, 5, 5, 100, 5, 5, 5, 5, 5]
    picos = [fx.Faixa("y", 0.175 + 0.35 * k, 0.35, float(m)) for k, m in enumerate(ms)]
    b = ls.bandas(picos, 0.0, 3.5, PAINEL, "y", PAR, 1.00)
    assert [(round(t0, 3), round(t1, 3)) for t0, t1, _m, _f in b] == [(0.0, 1.075), (1.075, 2.075), (2.075, 3.5)]
    assert [m for _a, _b, m, _f in b] == pytest.approx([5.0, 100.0, 5.0])
    # a mínima das laterais (Tabela 19.1: 0,15 % × 20 × 100 = 3,00 cm²/m) dá ø6,3 c/10
    lat = ls._camada(5.0, PAINEL, "y", PAR)
    assert lat.as_min == pytest.approx(3.00) and (lat.bitola, lat.espacamento) == (6.3, 0.10)


def test_comprimento_do_momento_nulo_mais_al_e_lb():
    perfil = [(u / 10, max(0.0, 20.0 - 20.0 * abs(u / 10 - 5.0) / 1.5), 0.0) for u in range(30, 71)]
    cam = dm.Camada(ls.NEGATIVA_PILAR, "x", dm.SUPERIOR, md=20.0, d=0.17, as_calc=5.00, as_min=3.00,
                    bitola=10.0, espacamento=0.15)
    painel = SimpleNamespace(eixos=lambda d: (0.0, 10.0), lados_da_direcao=lambda d: ("x0", "x1"),
                             apoios={"x0": SimpleNamespace(b=0.15, cobrimento=0.03),
                                     "x1": SimpleNamespace(b=0.15, cobrimento=0.03)})
    (a, b), (ua, ub), lb = ls.comprimento(perfil, 4.9, 5.1, cam, PAR, painel)
    assert (ua, ub) == pytest.approx((3.5, 6.5))
    assert lb == pytest.approx(0.3185, abs=0.0005)
    assert (a, b) == pytest.approx((3.0015, 7.0015), abs=0.002)
    assert round((b - a) * 100) == 400
    # sem o comprimento padrão: 398 cm (arredondado para cima, `armacao._cm`)
    (a, b), _z, _l = ls.comprimento(perfil, 4.9, 5.1, cam, PAR, painel, submultiplo=False)
    assert math.ceil((b - a) * 100 - 1e-6) == 398


@pytest.fixture(scope="module")
def piso1():
    from estructo.lajes import processamento as lpr
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(horizontais=False)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res = lpr.processar_pavimento(proj, ed, pav.id)
    (lp,) = res.lajes.values()
    return lp


def test_piso1_negativo_sobre_os_pilares_internos(piso1):
    lp = piso1
    assert lp.ok
    internas = [f for f in lp.faixas_pilar if f.zona != "borda"]
    assert sorted({f.pilar for f in internas}) == ["P7", "P8", "P9"]
    for pil in ("P7", "P8", "P9"):
        for d in ("x", "y"):
            fs = sorted((f for f in internas if f.pilar == pil and f.direcao == d), key=lambda f: f.t0)
            assert fs, (pil, d)
            # sem vão entre as faixas da linha
            assert all(abs(p.t1 - q.t0) < 1e-6 for p, q in zip(fs, fs[1:]))
            # o Md de cada faixa é o maior pico dos seus alinhamentos (o TQS arma por linha da grelha)
            for f in fs:
                assert f.camada.md == pytest.approx(max(max(a.m, 0.0) for a in f.alinhamentos))
                assert f.camada.ok
                # a barra passa do momento nulo de al = d mais ℓb,nec de cada lado
                assert f.de[0] <= f.zona_negativa[0] - f.camada.d - f.lb_nec + 0.02
                assert f.de[1] >= f.zona_negativa[1] + f.camada.d + f.lb_nec - 0.02
            # K.3d5b2 (D-1071, ok do Eng. Rodrigo em 30/11/2026): na grelha como o TQS a faixa mais armada não é
            # sempre a do pilar; no .GRE do Piso 1 o maior negativo fica nas linhas vizinhas (P7: 15,25 kN·m na
            # x = 5,25 contra 9,31 na x = 4,90, que atravessa o pilar; P8: 10,37 na x = 9,45, duas linhas ao lado).
            # Fica: uma faixa sobre o pilar e a mais armada da linha a até duas linhas da malha (0,70 m) dela
            sobre = [f for f in fs if f.zona == "pilar"]
            assert len(sobre) == 1
            maior = max(fs, key=lambda f: f.camada.md)
            assert maior.t1 >= sobre[0].t0 - 0.70 - 1e-6 and maior.t0 <= sobre[0].t1 + 0.70 + 1e-6, (pil, d)
    # bordas sem viga de continuidade: faixas sem vão ao longo da borda, Md = o maior pico de cada faixa
    for lado in ("y0", "y1", "x0", "x1"):
        fs = sorted((f for f in lp.faixas_pilar if f.zona == "borda" and f.pilar == f"borda {lado}"),
                    key=lambda f: f.t0)
        assert fs, lado
        assert all(abs(p.t1 - q.t0) < 1e-6 for p, q in zip(fs, fs[1:]))
        assert all(f.camada.md == pytest.approx(max(max(a.m, 0.0) for a in f.alinhamentos)) for f in fs)
    pos = [p for p in lp.armacao.posicoes if p.papel == dm.NEGATIVA_PILAR]
    assert pos and all(p.trechos[0] == p.trechos[2] == 0 for p in pos)            # retas (D-960 item 3)
    assert all(1200 % p.comprimento_cm == 0 for p in pos)                         # comprimento padrão (D-441)


def test_memoria_da_faixa_sobre_o_pilar(piso1):
    from estructo.lajes import memoria as mem
    itens = [it for it in mem.memoria_laje(piso1) if it.papel == dm.NEGATIVA_PILAR]
    assert itens and all("Negativo sobre pilar P" in it.titulo for it in itens)
    assert any("o maior pico dos seus alinhamentos" in linha for it in itens for linha in it.linhas)


def test_laje_com_vigas_nao_tem_pilar_interno():
    from estructo.lajes import processamento as lpr
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(horizontais=False)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    res = lpr.processar_pavimento(proj, ed, pav.id)
    assert all(not lp.faixas_pilar for lp in res.lajes.values())


def test_continuidade_com_ancoragem_d1032():
    """D-1032 (como o TQS, docs id 3769): o negativo de continuidade vai ¼ do maior dos menores vãos além da face da
    viga MAIS ℓb,nec em cada ponta. Caso de test_fatia_laje_continuidade (duas lajes de 3,00 m, viga comum de 20 cm,
    h = 10 cm): sem ℓb a reta é 2 × 0,75 + 0,20 = 1,70 m. ℓb,nec à mão (9.3.2.1, 9.4.2.4, 9.4.2.5; CA-50, boa
    aderência): fbd = 2,25 × 0,7 × 0,3 × fck^(2/3) / 1,4; ℓb = φ/4 × 434,78 / fbd ≥ 25φ; ℓb,nec = ℓb × As,nec/As,ef
    ≥ máx(0,3ℓb; 10φ; 100 mm). O total (dobras + reta) sobe ao comprimento padrão (D-441)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from test_fatia_laje_continuidade import caso_duas
    from estructo.lajes import armacao as am
    from estructo.lajes import processamento as lpr
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    proj.criterios = [c for c in proj.criterios                       # tira a regra antiga (`borda_015`) do padrão TQS
                      if c.chave not in ("lajes_negativo_borda_fracao", "lajes_negativo_continuidade_ancoragem")]
    res = lpr.processar_pavimento(proj, ed, ter.id)
    l1 = res.lajes[ter.lajes[0].id]
    cam = l1.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1")
    (pos,) = [p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE]
    fck = l1.dimensionamento.parametros.fck
    fbd = 2.25 * 0.7 * 0.3 * fck ** (2 / 3) / 1.4
    lb = max(cam.bitola / 4 * (500 / 1.15) / fbd, 25 * cam.bitola)
    lb_nec = max(lb * min(cam.as_necessaria / cam.as_efetiva, 1.0), 0.3 * lb, 10 * cam.bitola, 100.0) / 1000.0
    total = pos.trechos[0] + math.ceil((1.70 + 2 * lb_nec) * 100 - 1e-6) + pos.trechos[2]
    assert pos.comprimento_cm == am.submultiplo_usina(total, 100)
    assert pos.comprimento_cm > 200                                   # 200 cm sem a ancoragem


def test_textos_das_faixas_estreitas_nao_se_sobrepoem(piso1):
    """Regra de desenho técnico (textos afastados das linhas de ferro e de cota e de outros textos, 20/11 e 22/11/2026):
    as faixas de 35 cm sobre os pilares ficam a 7 mm umas das outras em 1:50. Nenhum texto delas (chamada e largura
    «(L)» da distribuição) toca outro texto; a grande maioria não cruza linha nenhuma e nenhum cruza mais de três (a
    grade das barras representativas cobre a linha dos pilares: não há lugar livre perto para todas). Até três por
    decisão do Eng. Rodrigo em 30/11/2026 (K.3d5b2, malha da D-1071): fica assim, mesmo com sobreposição, até o refino
    final, que homogeneíza as faixas junto dos pilares (ROADMAP K.3d5d)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(horizontais=False)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    mm = 50 / 1000
    doc = ld.documento(ed, pav, [piso1], dm.SUPERIOR, 50)
    fs = [o.ferro for o in doc.objetos if o.ferro is not None]
    alvo = [f for f in fs if getattr(f, "faixa_estreita", False)]
    # uma por faixa: posições iguais em direções diferentes dividem a marca (armacao.Faixa.direcao), então a conta é
    # pelas faixas, não pelas posições (D-1083: com a ponta no pilar de borda, a armação pelas faixas junta as iguais)
    assert len(alvo) == sum(len(p.faixas) for p in piso1.armacao.posicoes if p.papel == dm.NEGATIVA_PILAR)
    geo = {id(f): ld._geometria_desenhada(fd.representacao(f, 50, fd.FORMATO_LAJE), mm) for f in fs}
    forma = [s for o in doc.objetos if o.primitiva is not None and getattr(o.primitiva, "tipo", "") in
             ("Linha", "Polilinha") for s in zip(map(tuple, o.primitiva.pontos), map(tuple, o.primitiva.pontos[1:]))]
    linhas = forma + [s for g in fs for s in geo[id(g)][0]]
    textos = [b for g in fs for b in geo[id(g)][1]]
    cruz = []
    for f in alvo:
        for c in geo[id(f)][1]:
            assert not any(b is not c and ld._caixas_se_tocam(b, c) for b in textos), (f.marca, c)
            cruz.append(sum(1 for p, q in linhas if ld._segmento_corta_caixa(p, q, c)))
    assert max(cruz) <= 3 and sum(1 for c in cruz if c == 0) >= 0.75 * len(cruz)


@pytest.mark.parametrize("opcao, as_min", [(None, 1.50), ("0,67·ρmín (Tabela 19.1)", 1.005)])
def test_minima_do_negativo_de_borda_d1032(opcao, as_min):
    """D-1032 item 4 (cartão de 29/11/2026, Eng. Rodrigo: «ρmín, como o TQS»). Laje da fatia 1 (h = 10 cm, fck ≤ 30):
    ρmín = 0,150 % (Tabela 17.3) → As,mín = 0,0015 × 100 × 10 = 1,50 cm²/m; com a opção da Tabela 19.1,
    0,67 × 1,50 = 1,005 cm²/m."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from test_fatia_laje import caso
    from estructo.lajes import processamento as lpr
    from estructo.modelo import Criterio
    proj, ed, ter, laje = caso(carga=2.0, tqs=False)
    if opcao:
        proj.criterios.append(Criterio("lajes_negativo_borda_minima", opcao, "edifício", ed.id))
    lp = lpr.processar_pavimento(proj, ed, ter.id).lajes[laje.id]
    bordas = [c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA]
    assert bordas and all(c.as_min == pytest.approx(as_min) for c in bordas)
