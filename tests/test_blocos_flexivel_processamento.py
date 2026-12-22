"""Q.7, fatia 1 (D-650): o bloco flexível no processamento do edifício.

Oráculos independentes:
- superposição: o sólido montado uma vez e resolvido por carregamentos unitários tem de dar, em cada combinação, o
  mesmo que o sólido montado e resolvido para aquela combinação (`flexivel.calcular`, caminho do #556, com os testes
  de patch, Timoshenko e Nokkentved em `test_blocos_solido.py`);
- equilíbrio à mão: ΣRz = ΣN dos pilares + γg·25·Lx·Ly·h em cada combinação;
- classificação D-211 à mão (abaixo, `test_classificacao_d211_a_mao`).
"""
from __future__ import annotations

import math
import sys
from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import flexivel as fl
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430",
                                      "fundacoes_materiais_classe_antes_d2430")   # D-2430: C30/CA-50 da classe

sys.path.insert(0, __import__("os").path.dirname(__file__))

# bloco da fatia: 6 estacas ø40 em 3 × 2 (eixos a 1,20 m em x e y), contorno 3,10 × 1,90 (eixo a 0,35 m da borda),
# sob o P1 50 × 20 do caso de `test_fatia_pilar_2`
PTS = [(x, y) for y in (-0.6, 0.6) for x in (-1.2, 0.0, 1.2)]
H_FLEX, H_RIGIDO = 0.60, 1.00


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _bloco_pequeno() -> Bloco:
    """2 × 2 estacas ø30 a 1,20 m, bloco 1,80 × 1,80 × 0,50, pilar 30 × 30 fora do centro, molas de 2·10⁵ kN/m."""
    est = tuple(Estaca(f"E{i}", x, y, 0.30, rigidez_axial=2e5)
                for i, (x, y) in enumerate([(-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)], 1))
    return Bloco("BP", _ret(-0.9, -0.9, 0.9, 0.9), 0.50, est, (PilarNoBloco("P1", 0.1, 0.0, retangulo(0.30, 0.30)),),
                 fck=30.0)


def test_varios_igual_a_um_por_um():
    """Superposição: três combinações (com peso próprio de fatores diferentes e momentos dos dois sinais) por
    `calcular_varios` iguais ao `calcular` de cada uma (reações, momentos das seções, armaduras, cortantes, punção)."""
    b = _bloco_pequeno()
    cargas = [Carregamento("A", {"P1": Esforcos(N=900.0, Mx=40.0, My=-60.0)}, True, 1.4),
              Carregamento("B", {"P1": Esforcos(N=500.0, Vx=30.0, My=80.0)}, True, 1.0),
              Carregamento("C", {"P1": Esforcos(N=700.0, Mx=-90.0)}, False, 1.0)]
    env = fl.calcular_varios(b, cargas, passo=0.15)
    assert [r.carga for r in env.resultados] == ["A", "B", "C"]
    for c, rv in zip(cargas, env.resultados):
        r1 = fl.calcular(b, c, passo=0.15)
        assert rv.d == r1.d
        for e in "xy":
            assert rv.direcoes[e].inferior.M == pytest.approx(r1.direcoes[e].inferior.M, rel=1e-6, abs=1e-6)
            assert rv.direcoes[e].as_inf == pytest.approx(r1.direcoes[e].as_inf, rel=1e-6)
            assert rv.direcoes[e].as_sup == pytest.approx(r1.direcoes[e].as_sup, rel=1e-6, abs=1e-12)
        for a, z in zip(rv.cortantes, r1.cortantes):
            assert a.V == pytest.approx(z.V, rel=1e-6, abs=1e-6)
        for a, z in zip(rv.puncao, r1.puncao):
            assert a.tau == pytest.approx(z.tau, rel=1e-6, abs=1e-6)
        sol = env.solido(c.nome)
        for e in b.estacas:
            assert sol.reacoes[e.id][2] == pytest.approx(r1.solido.reacoes[e.id][2], rel=1e-6)


def test_superposicao_em_equilibrio_a_mao():
    """ΣRz = N + γg·25·1,8·1,8·0,5 (à mão: 40,5·γg kN de peso) em cada combinação da superposição."""
    b = _bloco_pequeno()
    cargas = [Carregamento("A", {"P1": Esforcos(N=900.0, My=-60.0)}, True, 1.4),
              Carregamento("B", {"P1": Esforcos(N=500.0, Mx=30.0)}, True, 1.0)]
    env = fl.calcular_varios(b, cargas, passo=0.15)
    for c in cargas:
        sol = env.solido(c.nome)
        soma = sum(sol.reacoes[e.id][2] for e in b.estacas)
        assert soma == pytest.approx(c.esforcos["P1"].N + c.fator_peso_proprio * 25.0 * 1.8 * 1.8 * 0.5, rel=1e-6)


def test_classificacao_d211_a_mao():
    """D-211 à mão no bloco da fatia (P1 50 × 20 no centro, 50 em x):
    - por estaca: a de canto (1,2; 0,6) fica a √(0,95² + 0,5²) = 1,0735 m do canto do pilar → h ≥ 2c/3 = 0,716 m;
    - por direção: x, (3,10 − 0,50)/3 = 0,867 m; y, (1,90 − 0,20)/3 = 0,567 m;
    - a maior, 0,867, sobe de 5 em 5 cm para 0,90 m. Rígido com h ≥ 0,90: 0,60 é flexível e 1,00 é rígido."""
    from estructo.fundacoes.blocos.comparacao import rigido
    from estructo.modelo.blocos import altura_rigida
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(PTS, 1))
    pil = (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.20)),)
    b = Bloco("B1", _ret(-1.55, -0.95, 1.55, 0.95), H_FLEX, est, pil)
    assert altura_rigida(b.estacas, [p.contorno() for p in b.pilares], list(b.contorno)) == pytest.approx(0.90)
    assert not rigido(b) and rigido(replace(b, altura=H_RIGIDO))
    assert 2 * math.hypot(0.95, 0.5) / 3 < 0.90 - 1e-9          # a direção x é que manda


def _edificio(altura: float, criterios=()):
    from test_fatia_pilar_2 import caso

    from estructo.fundacoes.blocos import arranjos as an
    from estructo.modelo import blocos as bl
    proj, ed = caso(criterios)
    fund = ed.pavimentos[0]
    fund.sapatas.clear()
    b = bl.bloco_sob_pilares(ed, fund.id, [ed.pilares[0].id], an.livre(PTS), 0.40, nome="B1", altura=altura,
                             embutimento=0.05)
    fund.blocos.append(b)
    return proj, ed, b


@pytest.fixture(scope="module")
def flexivel_processado():
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed, b = _edificio(H_FLEX, (("blocos_gama_n", 1.0),))   # oráculos à mão sem o γn da D-704
    return proj, ed, b, pb.processar(proj, ed)


def test_bloco_flexivel_no_processamento(flexivel_processado):
    """O bloco de 0,60 m (flexível pela D-211) sai do processamento pelo sólido em todas as combinações ELU, com a
    armação de malha uniforme: As da malha ≥ As inferior da envoltória e As do ∩ de cima da gaiola ≥ As superior."""
    from estructo.fundacoes.blocos.cargas import ELU
    _proj, ed, b, proc = flexivel_processado
    item = proc.ordenados()[0]
    assert item.metodo == "flexível (sólido)"
    assert item.erro is None and item.armacao is not None, item.erro
    elu = [c.nome for c in item.combinacoes if c.finalidade == ELU]
    assert [r.carga for r in item.flexivel.resultados] == elu
    # equilíbrio à mão em cada combinação: ΣRz = N do pilar + γg·25·3,10·1,90·0,60
    for c, r in zip([c for c in item.combinacoes if c.finalidade == ELU], item.flexivel.resultados):
        n = sum(e.N for e in c.carregamento.esforcos.values())
        peso = c.carregamento.fator_peso_proprio * 25.0 * 3.10 * 1.90 * 0.60
        assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(n + peso, rel=1e-6)
    assert item.flexivel.sistema is None             # compactada para o processamento
    pecas = {p.familia: p for p in item.armacao.pecas}
    assert not [f for f in pecas if f.startswith("faixa")]
    for d in "xy":
        malha, gaiola = pecas[f"malha {d}"], pecas[f"gaiola {d}"]
        area = lambda p: p.quantidade * math.pi * (p.bitola / 10.0) ** 2 / 4        # noqa: E731
        assert area(malha) >= 1e4 * item.flexivel.as_inferior(d)[0] - 1e-6
        assert area(gaiola) >= 1e4 * item.flexivel.as_superior(d)[0] - 1e-6
    codigos = {a.codigo for a in item.avisos_central()}
    assert "BLO-17" in codigos
    from estructo.fundacoes.blocos.processamento import linha
    assert linha(ed, item)[-2] == "flexível (sólido)"


def test_bloco_rigido_fica_na_trelica():
    """h = 1,00 m (rígido pela D-211): sem sólido, método «bielas e tirantes»."""
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed, _b = _edificio(H_RIGIDO)
    item = pb.processar(proj, ed).ordenados()[0]
    assert item.flexivel is None and item.metodo == "bielas e tirantes"


def test_criterio_so_trelica_desliga_o_solido():
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed, _b = _edificio(H_FLEX, (("blocos_flexivel", "só bielas e tirantes"),))
    item = pb.processar(proj, ed).ordenados()[0]
    assert item.flexivel is None


def test_resultados_abrem_o_solido_na_combinacao_critica(flexivel_processado, qtbot):
    """Resultados dos blocos: o botão «Sólido 3D e tensões…» fica ativo no bloco flexível e abre o visualizador na
    combinação crítica, com as reações iguais às da envoltória (o sólido compactado é remontado só para ela)."""
    from estructo_ui.janelas.resultados_blocos import JanelaResultadosBlocos
    _proj, ed, _b, proc = flexivel_processado
    j = JanelaResultadosBlocos(proc, ed)
    qtbot.addWidget(j)
    assert j.botao_solido.isEnabled()
    j.abrir_solido()
    w = j.janela_solido
    qtbot.addWidget(w)
    env = proc.ordenados()[0].flexivel
    assert w.combinacao.currentData() == env.critica() and w.combinacao.count() == len(env.cargas)
    r = next(x for x in env.resultados if x.carga == env.critica())
    for e, v in r.reacoes.items():
        assert w.resultado.solido.reacoes[e][2] == pytest.approx(v[2], rel=1e-6)


def test_md_min_a_mao():
    """D-650 a) (Eng. Rodrigo, 27/11/2026): Md,mín = 0,8·W0·fctk,sup (NBR 6118:2023, 17.3.5.2.1). À mão, seção
    1,90 × 0,60, fck 30: fctm = 0,3·30^(2/3) = 2,8965 MPa (8.2.5); fctk,sup = 1,3·2,8965 = 3,7654 MPa;
    W0 = 1,90·0,60²/6 = 0,114 m³; Md,mín = 0,8·0,114·3765,4 = 343,4 kN·m."""
    assert fl.md_min(1.90, 0.60, 30.0) == pytest.approx(343.4, rel=1e-3)


def test_negativo_abaixo_do_md_min_sem_armadura_superior(flexivel_processado):
    """D-650 a): o negativo pequeno do balanço (|M| < Md,mín da seção) não pede As,mín em cima; antes pedia 27,9 cm²
    por −0,7 kN·m. Onde houver As superior, a seção que o pede tem |M| ≥ Md,mín."""
    item = flexivel_processado[3].ordenados()[0]
    fck = item.flexivel.bloco.fck
    vistos = 0
    for r in item.flexivel.resultados:
        for e, dr in r.direcoes.items():
            negs = [s for s in r.secoes if s.eixo == e and s.M < -1e-6]
            vistos += len(negs)
            if all(-s.M < fl.md_min(s.b, H_FLEX, fck) for s in negs):
                assert dr.superior is None and dr.as_sup == 0.0
            else:
                assert -dr.superior.M >= fl.md_min(dr.superior.b, H_FLEX, fck) - 1e-9
    assert vistos                                   # o caso tem negativos pequenos no balanço


def test_ancoragem_solido_x_trelica_a_mao(flexivel_processado):
    """D-650 b) (Eng. Rodrigo, 27/11/2026: «compare os dois»), estaca E3 (x = 1,2, y = −0,6), malha x para +x, à mão:
    - face interna da estaca em x = 1,2 − 0,2 = 1,0; seção decalada de a_l = d (17.4.2.2 c): s = 1,0 − d;
    - estática da parte x > s (pilar 50 em x só até 0,25 < s): M = (R3 + R6)·(1,2 − s) − γg·25·1,90·0,60·(1,55 − s)²/2
      + (Rx3 + Rx6)·h/2 (Rx > 0 empurra o bloco para +x no fundo, a h/2 do centro da seção: alonga a fibra de baixo
      da parte isolada à direita, momento positivo);
    - As pela flexão simples na largura 1,90: λx = d − √(d² − 2M/(0,85·fcd·b)), As = M/(fyd·(d − λx/2)); Fs = As·fyd;
    - ℓb (9.4.2.4): fbd = 2,25·1·1·0,7·0,3·fck^(2/3)/1,4; ℓb = φ/4·fyd/fbd; ℓb,nec = máx(ℓb·As/As,ef; 0,3ℓb; 10φ;
      100 mm), As,ef = malha x inteira;
    - disponível = 0,20 + (1,55 − 1,20) − cobrimento.
    Na Central, o BLO-19 (ou o BLO-06) traz as duas taxas."""
    _proj, _ed, b, proc = flexivel_processado
    item = proc.ordenados()[0]
    env = item.flexivel
    fck, c = env.bloco.fck, env.bloco.cobrimento
    fyd = 500 / 1.15 * 1000
    linha = next(x for x in item.ancoragem_flexivel if x.estaca == "E3" and x.eixo == "x")
    melhor = (-1.0, None)
    for cb, r in zip([c_ for c_ in item.combinacoes if c_.finalidade == "ELU"], env.resultados):
        d = r.d
        s = next(a.secao for a in r.ancoragens if a.estaca == "E3" and a.eixo == "x")
        assert abs(s - (1.0 - d)) <= 0.01 and s > 0.25           # a linha da malha mais perto de 1,0 − d
        R = r.reacoes
        g = cb.carregamento.fator_peso_proprio
        M = ((R["E3"][2] + R["E6"][2]) * (1.2 - s) - g * 25 * 1.90 * H_FLEX * (1.55 - s) ** 2 / 2
             + (R["E3"][0] + R["E6"][0]) * H_FLEX / 2)
        lx = d - math.sqrt(d * d - 2 * M / (0.85 * fck / 1.4 * 1000 * 1.90))
        As = M / (fyd * (d - lx / 2))
        if As * fyd > melhor[0]:
            melhor = (As * fyd, cb.nome, As)
    assert linha.Fs_solido == pytest.approx(melhor[0], rel=5e-3) and linha.combinacao_solido == melhor[1]
    malha = next(p for p in item.armacao.pecas if p.familia == "malha x")
    phi = malha.bitola
    fbd = 2.25 * 0.7 * 0.3 * fck ** (2 / 3) / 1.4
    lb = phi / 4 * 500 / 1.15 / fbd / 1000                     # m
    as_ef = malha.quantidade * math.pi * (phi / 1000) ** 2 / 4
    lbn = max(lb * min(1.0, melhor[2] / as_ef), 0.3 * lb, 10 * phi / 1000, 0.10)
    assert linha.lb_nec_solido == pytest.approx(lbn, rel=5e-3)
    assert linha.lb_disp == pytest.approx(0.20 + 0.35 - c)
    # treliça com a mesma barra: As,calc/As,ef = F/(As,ef·fyd)
    assert linha.F_trelica is not None
    lbt = max(lb * min(1.0, linha.F_trelica / (as_ef * fyd)), 0.3 * lb, 10 * phi / 1000, 0.10)
    assert linha.lb_nec_trelica == pytest.approx(lbt, rel=5e-3)
    assert linha.taxa == pytest.approx(max(lbn, lbt) / linha.lb_disp, rel=5e-3)
    av = [a for a in item.avisos_central() if a.codigo in ("BLO-19", "BLO-06") and "disp: sólido" in a.mensagem]
    assert av and "treliça" in av[0].mensagem
