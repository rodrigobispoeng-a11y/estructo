"""Q.4a: combinações do bloco. Oráculo: as combinações escritas à mão pelas regras da NBR 8681:2003 (5.1.3.1 e 5.1.5)
e os ψ da NBR 6118:2023, tabela 11.2, com os números feitos à mão em cada teste."""
import pytest

from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos.contrato import Esforcos

G = cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1000, My=10)})
Q = cg.CasoCarga("Q", cg.VARIAVEL, {"P1": Esforcos(N=400)})
V0 = cg.CasoCarga("V0", cg.VENTO, {"P1": Esforcos(Vx=50, My=120)})
V90 = cg.CasoCarga("V90", cg.VENTO, {"P1": Esforcos(Vy=50, Mx=-120)})


def parcelas(c):
    return {p.caso: pytest.approx(p.fator) for p in c.parcelas}


def test_combinacoes_escritas_a_mao():
    combs, avisos = cg.gerar([G, Q, V0, V90])
    assert avisos == []
    elu = [c for c in combs if c.finalidade == cg.ELU]
    # Para cada principal: permanentes com 1,4 e com 1,0 (favoráveis); demais variáveis com ψ0 e fora (ação variável
    # favorável não entra). Sem vento: 1,4G + 1,4Q e 1,0G + 1,4Q. Para cada vento: Q principal com 0,84V (1,4·0,6),
    # nas duas versões de G (sem o vento repete as de cima); vento principal com 0,7Q (1,4·0,5) e sem Q, nas duas
    # versões de G. Total 2 + 2·6 = 14, mais só as permanentes (1,4G e 1,0G), em que Q e o vento, favoráveis, saem
    # (NBR 8681, 5.1.3.1; faltava até 13/11/2026, achado da frente de Análise): 16.
    esperado = [
        {"G": 1.4, "Q": 1.4, "peso próprio": 1.4},
        {"G": 1.0, "Q": 1.4, "peso próprio": 1.0},
    ]
    for v in ("V0", "V90"):
        esperado += [
            {"G": 1.4, "Q": 1.4, v: 0.84, "peso próprio": 1.4},
            {"G": 1.0, "Q": 1.4, v: 0.84, "peso próprio": 1.0},
            {"G": 1.4, "Q": 0.7, v: 1.4, "peso próprio": 1.4},
            {"G": 1.4, v: 1.4, "peso próprio": 1.4},
            {"G": 1.0, "Q": 0.7, v: 1.4, "peso próprio": 1.0},
            {"G": 1.0, v: 1.4, "peso próprio": 1.0},
        ]
    esperado += [{"G": 1.4, "peso próprio": 1.4}, {"G": 1.0, "peso próprio": 1.0}]
    assert [parcelas(c) for c in elu] == esperado
    assert [c.nome.endswith("(permanentes favoráveis)") for c in elu] == [x["G"] == 1.0 for x in esperado]
    car = [parcelas(c) for c in combs if c.finalidade == cg.CARACTERISTICA]
    esperado = [{"G": 1, "Q": 1, "peso próprio": 1}]
    for v in ("V0", "V90"):
        esperado += [{"G": 1, "Q": 1, v: 0.6, "peso próprio": 1}, {"G": 1, "Q": 0.5, v: 1, "peso próprio": 1},
                     {"G": 1, v: 1, "peso próprio": 1}]                  # G + V: a da tração geotécnica
    esperado += [{"G": 1, "peso próprio": 1}]                           # só as permanentes (5.1.3.1)
    assert car == esperado
    freq = [parcelas(c) for c in combs if c.finalidade == cg.FREQUENTE]
    # G + ψ1·Q (ψ2 do vento = 0, então a de Q principal com vento repete a primeira e sai); G + ψ2·Q + ψ1·V
    assert freq == [{"G": 1, "Q": 0.4, "peso próprio": 1}, {"G": 1, "Q": 0.3, "V0": 0.3, "peso próprio": 1},
                    {"G": 1, "Q": 0.3, "V90": 0.3, "peso próprio": 1}]
    qp = [parcelas(c) for c in combs if c.finalidade == cg.QUASE_PERMANENTE]
    assert qp == [{"G": 1, "Q": 0.3, "peso próprio": 1}]


def test_esforcos_somados_e_peso_proprio():
    combs, _ = cg.gerar([G, Q, V0], finalidades=(cg.ELU,))
    vento_principal, favoravel = combs[4], combs[7]
    # 1,4·G + 0,7·Q + 1,4·V0: N = 1400 + 280 = 1680; Vx = 70; My = 14 + 168 = 182
    e = vento_principal.carregamento.esforcos["P1"]
    assert (e.N, e.Vx, e.My) == pytest.approx((1680, 70, 182))
    assert vento_principal.carregamento.com_peso_proprio and vento_principal.carregamento.fator_peso_proprio == 1.4
    # 1,0·G + 1,4·V0: N = 1000; My = 10 + 168 = 178; peso próprio com γ = 1,0
    e = favoravel.carregamento.esforcos["P1"]
    assert (e.N, e.Vx, e.My) == pytest.approx((1000, 70, 178))
    assert favoravel.carregamento.fator_peso_proprio == 1.0
    assert favoravel.com_horizontal and not combs[0].com_horizontal
    assert cg.explicar(favoravel) == "ELU8 (permanentes favoráveis) = 1·G + 1,4·V0 + 1·peso próprio"


def test_caso_misto_do_tqs_vento_e_desaprumo():
    """Caso 1 do TQS (G + Q juntos): γg = 1,4 sem ψ e nenhuma combinação favorável, nem com o peso próprio ligado.
    Vento e desaprumo (NBR 6118:2023, 11.3.3.4.1; D-215): só vento, só desaprumo e os dois juntos, o desaprumo com
    ψ = 1. Desaprumo fora das combinações de serviço (nota do item)."""
    c1 = cg.CasoCarga("Caso 1", cg.MISTO, {"P1": Esforcos(N=1500)})
    d0 = cg.CasoCarga("DP 0", cg.DESAPRUMO, {"P1": Esforcos(Vx=10)})
    combs, avisos = cg.gerar([c1, V0, d0])
    assert any("D-215" in a for a in avisos)
    elu = [parcelas(c) for c in combs if c.finalidade == cg.ELU]
    assert elu == [{"Caso 1": 1.4, "peso próprio": 1.4}, {"Caso 1": 1.4, "V0": 1.4, "peso próprio": 1.4},
                   {"Caso 1": 1.4, "DP 0": 1.4, "peso próprio": 1.4},
                   {"Caso 1": 1.4, "V0": 1.4, "DP 0": 1.4, "peso próprio": 1.4}]
    car = [parcelas(c) for c in combs if c.finalidade == cg.CARACTERISTICA]
    assert car == [{"Caso 1": 1, "peso próprio": 1}, {"Caso 1": 1, "V0": 1, "peso próprio": 1},
                   {"Caso 1": 1, "DP 0": 1, "peso próprio": 1}, {"Caso 1": 1, "V0": 1, "DP 0": 1, "peso próprio": 1}]
    freq = [parcelas(c) for c in combs if c.finalidade == cg.FREQUENTE]
    assert freq == [{"Caso 1": 1, "peso próprio": 1}, {"Caso 1": 1, "V0": 0.3, "peso próprio": 1}]
    assert all("DP 0" not in c for c in freq)


def test_desaprumo_com_psi_1_em_todos_os_pares():
    """D-215, como o TQS combina (CT-D1-0): o desaprumo entra com ψ = 1 em todas as combinações, com o vento principal
    ou secundário, e em todos os pares de direção. Característica com 2 ventos e 2 desaprumos: (nenhum, V0, V90) ×
    (nenhum, D0, D90) = 9 combinações, entre elas V90 + D0.
    ELU com G, Q, V0 e D0, Q principal e V0 secundário: 1,4·G + 1,4·Q + 1,4·0,6·V0 + 1,4·1,0·D0, ou seja
    N = 1400 + 560 = 1960; Vx = 0,84·50 + 1,4·5 = 49; My = 14 + 0,84·120 = 114,8."""
    d0 = cg.CasoCarga("D0", cg.DESAPRUMO, {"P1": Esforcos(Vx=5)}, direcao=0)
    d90 = cg.CasoCarga("D90", cg.DESAPRUMO, {"P1": Esforcos(Vy=5)}, direcao=90)
    combs, _ = cg.gerar([G, V0, V90, d0, d90], finalidades=(cg.CARACTERISTICA,), com_peso_proprio=False)
    juntos = [{p.caso for p in c.parcelas} - {"G"} for c in combs]
    assert len(combs) == 9 and {"V90", "D0"} in juntos and {"V0", "D90"} in juntos and {"D0"} in juntos
    assert all(p.fator == pytest.approx(1.0) for c in combs for p in c.parcelas)
    combs, _ = cg.gerar([G, Q, V0, d0], finalidades=(cg.ELU,), com_peso_proprio=False)
    alvo = {"G": 1.4, "Q": 1.4, "V0": 0.84, "D0": 1.4}
    c = next(c for c in combs if parcelas(c) == alvo)
    e = c.carregamento.esforcos["P1"]
    assert (e.N, e.Vx, e.My) == pytest.approx((1960, 49, 114.8))
    assert any(parcelas(c) == {"G": 1.4, "Q": 0.7, "V0": 1.4, "D0": 1.4} for c in combs)    # vento principal
    assert any(parcelas(c) == {"G": 1.0, "V0": 1.4, "D0": 1.4} for c in combs)              # permanentes favoráveis
    # sem vento, a variável vertical pode ser favorável: sai 1,0·G + 1,4·D0 (ELU) e G + D0 (característica)
    combs, _ = cg.gerar([G, Q, d0], finalidades=(cg.ELU, cg.CARACTERISTICA), com_peso_proprio=False)
    assert any(parcelas(c) == {"G": 1.0, "D0": 1.4} and c.finalidade == cg.ELU for c in combs)
    assert any(parcelas(c) == {"G": 1.0, "D0": 1.0} and c.finalidade == cg.CARACTERISTICA for c in combs)
    assert not any(parcelas(c) == {"G": 1.4, "Q": 0.7, "D0": 1.4} for c in combs)        # sem principal, não
    assert not any(c.finalidade in (cg.FREQUENTE, cg.QUASE_PERMANENTE) and "D0" in parcelas(c)
                   for c in cg.gerar([G, V0, d0])[0])


def test_psi_informado_e_recusas():
    q = cg.CasoCarga("Q", cg.VARIAVEL, {"P1": Esforcos(N=100)}, psi=(0.7, 0.6, 0.4))     # 11.2: comercial
    combs, _ = cg.gerar([G, q, V0], finalidades=(cg.CARACTERISTICA,))
    assert parcelas(combs[2]) == {"G": 1, "Q": 0.7, "V0": 1, "peso próprio": 1}
    with pytest.raises(ValueError, match="tipo"):
        cg.CasoCarga("X", "sísmico")
    with pytest.raises(ValueError, match="mesmo nome"):
        cg.gerar([G, G])


def test_so_permanentes_sem_vento():
    """Caso da frente de Análise (13/11/2026): PP, G e Q sem vento. NBR 8681, 5.1.3.1 (variável favorável não entra):
    ELU = 1,4G + 1,4Q; 1,0G + 1,4Q; 1,4G; 1,0G (γg = 1,4 desfavorável e 1,0 favorável, γq = 1,4)."""
    G = cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=100)})
    Q = cg.CasoCarga("Q", cg.VARIAVEL, {"P1": Esforcos(N=-40)})
    combs, _ = cg.gerar([G, Q], finalidades=(cg.ELU,), com_peso_proprio=False)
    assert [parcelas(c) for c in combs] == [{"G": 1.4, "Q": 1.4}, {"G": 1.0, "Q": 1.4}, {"G": 1.4}, {"G": 1.0}]
    assert [c.carregamento.esforcos["P1"].N for c in combs] == pytest.approx([84.0, 44.0, 140.0, 100.0])
