"""U.10b2n: uniformização da armadura longitudinal entre lances (D-228; `estructo/pilares/uniformizacao.py`).

Oráculos à mão. Nos testes da lógica, cada lance é um "lance falso": precisa de uma área mínima As,nec e aceita
qualquer arranjo n φ com n·π·φ²/4 ≥ As,nec, n par de 4 a 12 e φ em {10; 12,5; 16; 20}; o mais leve que passa é achado
à mão na tabela abaixo (áreas em cm², n·π·φ²/400):
    φ10: 4 → 3,14; 6 → 4,71; 8 → 6,28; 10 → 7,85; 12 → 9,42
    φ12,5: 4 → 4,91; 6 → 7,36; 8 → 9,82; 10 → 12,27; 12 → 14,73
    φ16: 4 → 8,04; 6 → 12,06; 8 → 16,08; 10 → 20,11; 12 → 24,13
    φ20: 4 → 12,57; 6 → 18,85; 8 → 25,13
No modelo, um pilar 20 × 50 cm de dois lances: o de baixo só comprimido e o de cima com momento grande.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import pytest

from estructo.pilares import uniformizacao as un


@dataclass(frozen=True)
class Arr:
    n_barras: int
    bitola_mm: float

    @property
    def bitola_max_mm(self):
        return self.bitola_mm

    @property
    def bitola_min_mm(self):
        return self.bitola_mm

    @property
    def area(self):
        return self.n_barras * math.pi * self.bitola_mm ** 2 / 4.0 * 1e-6

    def descricao(self):
        return f"{self.n_barras} φ {self.bitola_mm:g}"


@dataclass(frozen=True)
class Esc:
    arranjo: Arr


@dataclass(frozen=True)
class Res:
    escolha: Esc


CATALOGO = sorted((Arr(n, phi) for phi in (10.0, 12.5, 16.0, 20.0) for n in (4, 6, 8, 10, 12)),
                  key=lambda a: (round(a.area, 12), a.n_barras))


def _falso(as_nec_cm2: dict):
    def redim(chave, aceita=None):
        for a in CATALOGO:
            if a.area * 1e4 >= as_nec_cm2[chave] - 1e-9 and (aceita is None or aceita(a) is None):
                return Res(Esc(a))
        return ValueError("sem arranjo")
    return redim


def _rodar(as_nec, criterio):
    redim = _falso(as_nec)
    lances = [(k, redim(k)) for k in as_nec]                 # de cima para baixo
    return {k: (r.escolha.arranjo.n_barras, r.escolha.arranjo.bitola_mm) if not isinstance(r, Exception) else r
            for k, r in un.uniformizar(lances, lambda _k: criterio, redim).items()}


def test_regra_do_lance_de_cima():
    """Cima precisa de 8,0 cm² → 4 φ 16 (8,04); baixo de 4,0 → 6 φ 10 (4,71). Pela regra, o de baixo precisa de
    φ ≥ 16 e n ≥ 4: o mais leve é 4 φ 16 (8,04). Sem a regra fica 6 φ 10."""
    as_nec = {"T2": 8.0, "T1": 4.0}
    assert _rodar(as_nec, un.CriterioLances(porcentagem=0.0)) == {"T2": (4, 16.0), "T1": (4, 16.0)}
    sem = un.CriterioLances(porcentagem=0.0, superior_nao_excede=False)
    assert _rodar(as_nec, sem) == {"T2": (4, 16.0), "T1": (6, 10.0)}


def test_regra_tambem_no_numero_de_barras():
    """Cima precisa de 9,5 → 8 φ 12,5 (9,82); baixo de 12,0 → 6 φ 16 (12,06). Pela regra, φ ≥ 12,5 e n ≥ 8:
    8 φ 12,5 = 9,82 < 12,0; 10 φ 12,5 = 12,27 ≥ 12,0 → 10 φ 12,5 (8 φ 16 = 16,08 é mais pesado)."""
    as_nec = {"T2": 9.5, "T1": 12.0}
    assert _rodar(as_nec, un.CriterioLances(porcentagem=0.0)) == {"T2": (8, 12.5), "T1": (10, 12.5)}


def test_por_lance_usa_a_bitola_de_baixo_dentro_da_porcentagem():
    """Modo "Por lance" (K39 = 0), de baixo para cima. Baixo: 12,0 → 6 φ 16 (12,06). Cima: 7,0 → 6 φ 12,5 (7,36).
    Com φ16 o mais leve de cima é 4 φ 16 = 8,04 = 1,092 × 7,36: com p = 5 % fica 6 φ 12,5; com p = 10 % fica
    4 φ 16. Nos dois a regra não muda o de baixo (φ16 ≥ φ de cima e 6 ≥ n de cima).
    (Correção do oráculo na primeira redação: eu tinha lido 4 φ 20 = 12,57 como o mais leve com 12,0 e esquecido
    6 φ 16 = 12,06 da tabela; o cálculo à mão foi refeito, a regra testada é a mesma.)"""
    as_nec = {"T2": 7.0, "T1": 12.0}
    assert _rodar(as_nec, un.CriterioLances(un.POR_LANCE, 5.0)) == {"T2": (6, 12.5), "T1": (6, 16.0)}
    assert _rodar(as_nec, un.CriterioLances(un.POR_LANCE, 10.0)) == {"T2": (4, 16.0), "T1": (6, 16.0)}


def test_intervalos_de_suavizacao():
    """Modo "Intervalos" (K39 = 1), sem a regra, p = 10 %. De cima para baixo: 3,0 → 4 φ 10 (3,14); 4,5 → 6 φ 10
    (4,71); 8,0 → 4 φ 16 (8,04). Pré-seleção φ10, φ10, φ16: bitola não diminui, um intervalo só.
    - 2º: 6 φ 10 já tem n ≥ 4 e a bitola de cima: fica.
    - 3º: com φ10 e n ≥ 6, o mais leve com 8,0 é 12 φ 10 (9,42 > 1,10 × 8,04 = 8,85): não suaviza; 4 φ 16 tem
      n = 4 < 6: a pré-seleção não serve; o mais leve com n ≥ 6 e 8,0, de qualquer bitola: 6 φ 12,5 = 7,36 não
      passa, então 12 φ 10 (9,42; 8 φ 12,5 = 9,82 é mais pesado).
    (Correção do oráculo na primeira redação: eu tinha pulado 12 φ 10 na escolha forçada, que aceita qualquer
    bitola.)
    Com 3,0, 4,5 e 6,0: o 3º pré-seleciona
    8 φ 10 (6,28), já com a bitola de cima e n ≥ 6: fica."""
    as_nec = {"T3": 3.0, "T2": 4.5, "T1": 8.0}
    c = un.CriterioLances(un.INTERVALOS, 10.0, superior_nao_excede=False)
    assert _rodar(as_nec, c) == {"T3": (4, 10.0), "T2": (6, 10.0), "T1": (12, 10.0)}
    assert _rodar({"T3": 3.0, "T2": 4.5, "T1": 6.0}, c)["T1"] == (8, 10.0)


def test_intervalos_quebram_e_intervalo_unico_nao():
    """Cima 8,0 → 4 φ 16; meio 4,5 → 6 φ 10; baixo 4,0 → 6 φ 10. A bitola da pré-seleção diminui para baixo no meio:
    nos "Intervalos" o meio começa um intervalo novo e nada muda (sem a regra). No "Intervalo único" (p = 0) o meio
    precisa de n ≥ 4 e área ≥ 8,04 com a mais leve: 4 φ 16 (8,04); o de baixo idem: 4 φ 16."""
    as_nec = {"T3": 8.0, "T2": 4.5, "T1": 4.0}
    ci = un.CriterioLances(un.INTERVALOS, 0.0, superior_nao_excede=False)
    assert _rodar(as_nec, ci) == {"T3": (4, 16.0), "T2": (6, 10.0), "T1": (6, 10.0)}
    cu = un.CriterioLances(un.UNICO, 0.0, superior_nao_excede=False)
    assert _rodar(as_nec, cu) == {"T3": (4, 16.0), "T2": (4, 16.0), "T1": (4, 16.0)}


def test_lance_sem_solucao_pela_regra_e_lance_com_erro():
    """Cima 24,0 → 12 φ 16 (24,13); baixo só aceita até 12 barras de φ ≤ 12,5 (catálogo cortado): a regra não acha
    arranjo e o lance de baixo sai com UniformizacaoImpossivel. Lance com erro quebra a cadeia."""
    as_nec = {"T2": 24.0, "T1": 4.0}
    base = _falso(as_nec)

    def redim(k, aceita=None):
        if k == "T1":
            def corta(a):
                return "fora" if a.bitola_mm > 12.5 else (aceita(a) if aceita else None)
            return base(k, corta)
        return base(k, aceita)
    lances = [(k, redim(k)) for k in as_nec]
    out = un.uniformizar(lances, lambda _k: un.CriterioLances(porcentagem=0.0), redim)
    assert isinstance(out["T1"], un.UniformizacaoImpossivel) and "12 φ 16" in str(out["T1"])
    lances = [("T3", base("T2")), ("T2", ValueError("x")), ("T1", base("T1"))]
    out = un.uniformizar(lances, lambda _k: un.CriterioLances(porcentagem=0.0), lambda k, a: base("T1", a))
    assert out["T1"] is lances[2][1]                      # não compara com o de cima do lance com erro


@pytest.mark.lento
def test_modelo_de_dois_lances_com_a_regra():
    """Pilar 20 × 50 cm de 0 a 6 m (lances Fundação e Tipo, 3 m cada), fck 30, cobrimento 3 cm.
    - Tipo (cima): N = 600 kN e Mx = 120 kN·m: o mais leve que passa (calculadora) tem φ e n de referência;
    - Fundação (baixo): N = 600 kN sem momento: As,mín = máx(0,15·600/434,78 = 2,07; 0,004·0,10 = 4,0) = 4,0 cm²
      (17.3.5.3.1); sem a regra fica com o mesmo arranjo do pilar isolado com esses esforços;
    - com a regra (padrão), o de baixo passa a ter φ ≥ e n ≥ os de cima, e é o mais leve assim: comprimido sem momento
      ele passa com qualquer arranjo ≥ As,mín, então é o arranjo de cima (o mais leve com φ ≥ φs e n ≥ ns é o próprio
      arranjo de cima, pela ordem do catálogo, quando passa no detalhamento)."""
    from estructo.modelo import Pavimento
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.contrato import EsforcoPilar
    from estructo.pilares.opcoes import OpcoesPilar
    from tests.test_portico_espacial import _pilar, _projeto
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, tipo = ed.pavimentos[0], ed.pavimentos[1]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.50, fund, tipo)
    fund, tipo = ed.pavimentos[1], ed.pavimentos[2]     # D-590: os lances ficam nas plantas a que chegam
    p.cobrimento = 0.03
    es = [EsforcoPilar(p.id, fund.id, est, cota, "C1", N=600.0) for est, cota in (("base", 0.0), ("topo", 3.0))]
    es += [EsforcoPilar(p.id, tipo.id, est, cota, "C1", N=600.0, Mx=120.0) for est, cota in (("base", 3.0),
                                                                                          ("topo", 6.0))]
    # D-1080: o caso foi montado com a curvatura aproximada (com a rigidez κ o lance de cima não pede mais barras)
    from estructo.pilares.obliqua import METODO_CURVATURA
    sem = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(lance_superior_nao_excede=False, porcentagem_lances=0.0,
                                                            metodo_segunda_ordem=METODO_CURVATURA))
    com = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(porcentagem_lances=0.0, metodo_segunda_ordem=METODO_CURVATURA))
    cima, baixo_sem, baixo = (sem[(p.id, tipo.id)].escolha.arranjo, sem[(p.id, fund.id)].escolha.arranjo,
                              com[(p.id, fund.id)].escolha.arranjo)
    assert baixo_sem.area * 1e4 == pytest.approx(4.71, abs=0.01)          # 6 φ 10 (4 φ 10 = 3,14 < 4,0)
    assert cima.n_barras > baixo_sem.n_barras                              # o caso: cima com mais barras
    assert com[(p.id, tipo.id)].escolha.arranjo == cima
    # o mais leve com φ ≥ φ de cima e n ≥ n de cima: a mesma bitola e o mesmo número de barras (a distribuição nas
    # faces pode ser outra de mesmo peso, pela ordem do catálogo)
    assert (baixo.bitola_max_mm, baixo.n_barras, baixo.area) == (cima.bitola_max_mm, cima.n_barras, cima.area)
    assert com[(p.id, fund.id)].ok
    assert any("uniformização entre lances" in m for _a, m in com[(p.id, fund.id)].escolha.recusados)


@pytest.mark.lento
def test_paralelo_igual_ao_serial():
    """`dimensionar_pilares(processos=2)`: o lance a lance em dois processos dá o mesmo resultado do serial (mesmas
    chamadas; desempenho do edifício-modelo). Mesmo modelo de dois lances do teste acima, com a uniformização."""
    from estructo.modelo import Pavimento
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.contrato import EsforcoPilar
    from estructo.pilares.opcoes import OpcoesPilar
    from tests.test_portico_espacial import _pilar, _projeto
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, tipo = ed.pavimentos[0], ed.pavimentos[1]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.50, fund, tipo)
    fund, tipo = ed.pavimentos[1], ed.pavimentos[2]     # D-590: os lances ficam nas plantas a que chegam
    p.cobrimento = 0.03
    es = [EsforcoPilar(p.id, fund.id, est, cota, "C1", N=600.0) for est, cota in (("base", 0.0), ("topo", 3.0))]
    es += [EsforcoPilar(p.id, tipo.id, est, cota, "C1", N=600.0, Mx=120.0) for est, cota in (("base", 3.0),
                                                                                          ("topo", 6.0))]
    op = OpcoesPilar(porcentagem_lances=0.0)
    serial = dm.dimensionar_pilares(ed, es, opcoes=op)
    paralelo = dm.dimensionar_pilares(ed, es, opcoes=op, processos=2)
    assert set(serial) == set(paralelo)
    for k in serial:
        a, b = serial[k], paralelo[k]
        assert type(a) is type(b)
        assert a.escolha.arranjo == b.escolha.arranjo and a.ok == b.ok
        assert a.escolha.recusados == b.escolha.recusados
        assert repr(a) == repr(b)
    # opções por elemento que falham num pilar de um só lance (sem bitola disponível): o erro é o resultado do lance,
    # como no serial (em pilar de vários lances o erro das opções sobe pela uniformização, nos dois modos)
    p2 = _pilar(ed, "P2", 5.0, 0.0, 0.20, 0.50, ed.pavimentos[0], ed.pavimentos[0])   # um lance, que chega ao Tipo
    es += [EsforcoPilar(p2.id, fund.id, est, cota, "C1", N=600.0) for est, cota in (("base", 0.0), ("topo", 3.0))]

    def opcoes(pilar, planta):
        if pilar.id == p2.id:
            raise ValueError("nenhuma bitola longitudinal disponível")
        return op
    serial = dm.dimensionar_pilares(ed, es, opcoes=opcoes)
    paralelo = dm.dimensionar_pilares(ed, es, opcoes=opcoes, processos=2)
    assert isinstance(paralelo[(p2.id, fund.id)], ValueError) and repr(serial) == repr(paralelo)


@dataclass(frozen=True)
class ArrRet:
    nx: int
    ny: int
    bitola_mm: float
    bitola_canto_mm: float | None = None

    @property
    def n_barras(self):
        return 2 * self.nx + 2 * (self.ny - 2)

    bitola_max_mm = property(lambda self: self.bitola_mm)
    bitola_min_mm = property(lambda self: self.bitola_mm)
    area = property(lambda self: self.n_barras * math.pi * self.bitola_mm ** 2 / 4.0 * 1e-6)

    def descricao(self):
        return f"{self.n_barras} φ {self.bitola_mm:g} ({self.nx} × {self.ny})"


def _ret(aceitos: dict):
    """Lance falso com distribuição: `aceitos[chave]` = arranjos que o lance aceita, do preferido ao último."""
    def redim(chave, aceita=None):
        for a in aceitos[chave]:
            if aceita is None or aceita(a) is None:
                return Res(Esc(a))
        return ValueError("nenhum arranjo")
    return redim


@pytest.mark.parametrize("aceitos_baixo, aceitos_cima, esperado", [
    # o de baixo aceita a distribuição do de cima: fica com ela (5 × 2 → 4 × 3)
    ([ArrRet(5, 2, 10.0), ArrRet(4, 3, 10.0)], [ArrRet(4, 3, 10.0)], ((4, 3), (4, 3))),
    # o de baixo não aceita: o de cima passa à do de baixo
    ([ArrRet(5, 2, 10.0)], [ArrRet(4, 3, 10.0), ArrRet(5, 2, 10.0)], ((5, 2), (5, 2))),
    # nenhum aceita: ficam como estão
    ([ArrRet(5, 2, 10.0)], [ArrRet(4, 3, 10.0)], ((5, 2), (4, 3))),
])
def test_mesma_distribuicao_entre_lances_d419(aceitos_baixo, aceitos_cima, esperado):
    """D-419: 10 φ10 nos dois lances, mas 5 × 2 embaixo e 4 × 3 em cima (n = 2·nx + 2·(ny − 2) = 10 nos dois)."""
    aceitos = {"cima": aceitos_cima, "baixo": aceitos_baixo}
    redim = _ret(aceitos)
    lances = [("cima", redim("cima")), ("baixo", redim("baixo"))]
    final = un.uniformizar(lances, lambda _c: un.CriterioLances(), redim)
    baixo, cima = (final[k].escolha.arranjo for k in ("baixo", "cima"))
    assert ((baixo.nx, baixo.ny), (cima.nx, cima.ny)) == esperado
    # desligado: nada muda
    final = un.uniformizar(lances, lambda _c: un.CriterioLances(mesma_distribuicao=False), redim)
    assert (final["baixo"].escolha.arranjo.nx, final["cima"].escolha.arranjo.nx) == (5, 4)


def test_lances_de_secao_nao_retangular_vao_primeiro_aos_processos():
    """PG.5 (28/11/2026): só a ordem de envio muda (os não retangulares primeiro, estável entre os iguais)."""
    from estructo.modelo.elementos import Pilar
    from estructo.pilares import dimensionamento as dm
    ps = [Pilar("P1"), Pilar("P2", forma="Circular"), Pilar("P3"), Pilar("P4", forma="Em L")]
    fila = sorted(enumerate(ps), key=lambda ip: dm._pesado(ip[1]), reverse=True)
    assert [p.nome for _i, p in fila] == ["P2", "P4", "P1", "P3"]


def _dois_lances():
    """O modelo de dois lances de `test_modelo_de_dois_lances_com_a_regra` (a uniformização muda o lance de baixo)."""
    from estructo.modelo import Pavimento
    from estructo.pilares.contrato import EsforcoPilar
    from tests.test_portico_espacial import _pilar, _projeto
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    p = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.50, ed.pavimentos[0], ed.pavimentos[1])
    fund, tipo = ed.pavimentos[1], ed.pavimentos[2]
    p.cobrimento = 0.03
    es = [EsforcoPilar(p.id, fund.id, est, cota, "C1", N=600.0) for est, cota in (("base", 0.0), ("topo", 3.0))]
    es += [EsforcoPilar(p.id, tipo.id, est, cota, "C1", N=600.0, Mx=120.0) for est, cota in (("base", 3.0),
                                                                                          ("topo", 6.0))]
    return ed, es, (p.id, fund.id)


@pytest.mark.lento
def test_uniformizacao_vai_aos_processos(monkeypatch):
    """PG.13 (29/11/2026): com processos, a uniformização de cada pilar roda num processo de trabalho (antes, serial
    no processo principal depois do lance a lance); o resultado é o do serial (repr exato)."""
    import os

    from estructo.pilares import dimensionamento as dm
    from estructo.pilares import uniformizacao as un
    from estructo.pilares.opcoes import OpcoesPilar
    ed, es, _baixo = _dois_lances()
    op = OpcoesPilar(porcentagem_lances=0.0)
    serial = dm.dimensionar_pilares(ed, es, opcoes=op)
    principal, original = os.getpid(), un.uniformizar

    def so_fora_do_principal(*a, **k):
        assert os.getpid() != principal, "uniformização no processo principal"
        return original(*a, **k)
    monkeypatch.setattr(un, "uniformizar", so_fora_do_principal)
    paralelo = dm.dimensionar_pilares(ed, es, opcoes=op, processos=2)
    assert repr(paralelo) == repr(serial)


@pytest.mark.lento
@pytest.mark.parametrize("processos", [1, 2])
def test_sem_uniformizacao_cada_lance_fica_com_o_seu_arranjo(processos):
    """PG.13: `pilares_uniformizar_lances` desligado (estudo rápido): o lance de baixo fica com o arranjo do lance a
    lance (6 φ 10, As = 4,71 cm² ≥ As,mín = 4,0 cm², 17.3.5.3.1; ver `test_modelo_de_dois_lances_com_a_regra`), igual
    ao de um pilar de um lance só com esses esforços."""
    from estructo import criterios as cr
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    ed, es, baixo = _dois_lances()
    # D-1080/D-1081: caso montado com a curvatura aproximada e o M1d,mín na seção intermediária
    from estructo.pilares.obliqua import METODO_CURVATURA
    antigo = dict(metodo_segunda_ordem=METODO_CURVATURA, minimo_so_envoltoria=False)
    com = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(porcentagem_lances=0.0, **antigo), processos=processos)
    sem = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(porcentagem_lances=0.0, uniformizar_lances=False, **antigo),
                                 processos=processos)
    isolado = dm.dimensionar_pilares(ed, [e for e in es if (e.pilar, e.lance) == baixo],
                                     opcoes=OpcoesPilar(porcentagem_lances=0.0, **antigo))
    assert sem[baixo].escolha.arranjo.area * 1e4 == pytest.approx(4.71, abs=0.01)
    assert com[baixo].escolha.arranjo.area > sem[baixo].escolha.arranjo.area
    assert repr(sem[baixo]) == repr(isolado[baixo])
    # o critério chega às opções; o padrão é uniformizar (o resultado de hoje)
    assert opcoes_dos_criterios().uniformizar_lances is True
    from estructo.modelo import Criterio
    assert opcoes_dos_criterios([Criterio("pilares_uniformizar_lances", False, "escritório")]).uniformizar_lances is False
    assert cr.valor_efetivo("pilares_uniformizar_lances", [], opcoes_dos_criterios.__defaults__[1]).valor is True


def test_regra_pula_o_lance_recusado_d2063():
    """D-2063: T3 8,0 → 4 φ 16 (8,04); T2 recusado (erro); T1 4,0 → 6 φ 10 (4,71). Pulando o recusado, T1 se compara
    com T3: φ ≥ 16 e n ≥ 4, o mais leve com 4,0 é 4 φ 16 (8,04). Sem o critério, T1 fica 6 φ 10 (cadeia quebrada)."""
    base = _falso({"T3": 8.0, "T1": 4.0})
    lances = [("T3", base("T3")), ("T2", ValueError("traspasse acima de 8 %")), ("T1", base("T1"))]
    com = un.uniformizar(lances, lambda _k: un.CriterioLances(porcentagem=0.0, atravessa_recusado=True),
                         lambda k, a: base(k, a))
    assert com["T1"].escolha.arranjo == Arr(4, 16.0) and com["T2"] is lances[1][1]
    sem = un.uniformizar(lances, lambda _k: un.CriterioLances(porcentagem=0.0), lambda k, a: base(k, a))
    assert sem["T1"] is lances[2][1]


def test_regra_pula_o_lance_impossivel_pela_propria_regra_d2063():
    """T3 24,0 → 12 φ 16 (24,13); T2 só aceita φ ≤ 12,5 → UniformizacaoImpossivel pela regra; T1 4,0 → 6 φ 10.
    Pulando T2, T1 se compara com T3: φ ≥ 16 e n ≥ 12 com 4,0 → 12 φ 16 (24,13)."""
    base = _falso({"T3": 24.0, "T2": 4.0, "T1": 4.0})

    def redim(k, aceita=None):
        if k == "T2":
            return base(k, lambda a: "fora" if a.bitola_mm > 12.5 else (aceita(a) if aceita else None))
        return base(k, aceita)
    lances = [(k, redim(k)) for k in ("T3", "T2", "T1")]
    out = un.uniformizar(lances, lambda _k: un.CriterioLances(porcentagem=0.0, atravessa_recusado=True), redim)
    assert isinstance(out["T2"], un.UniformizacaoImpossivel)
    assert out["T1"].escolha.arranjo == Arr(12, 16.0)


def test_criterio_d2063_padrao_ligado():
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    assert OpcoesPilar().criterio_lances().atravessa_recusado is False
    o = opcoes_dos_criterios()
    assert o.regra_atravessa_recusado is True and o.criterio_lances().atravessa_recusado is True


def test_aco_crescente_na_prumada_d2064():
    """D-2064 (ligado mesmo sem a regra D-228): T2 8,0 → 4 φ 16 (8,04); T1 4,0 → 6 φ 10 (4,71). Crescente: o de baixo
    precisa de φ ≥ 16, n ≥ 4 e área ≥ 8,04 → 4 φ 16. Desligado (e sem a regra) fica 6 φ 10."""
    as_nec = {"T2": 8.0, "T1": 4.0}
    com = un.CriterioLances(porcentagem=0.0, superior_nao_excede=False, crescente=True)
    assert _rodar(as_nec, com) == {"T2": (4, 16.0), "T1": (4, 16.0)}
    sem = un.CriterioLances(porcentagem=0.0, superior_nao_excede=False)
    assert _rodar(as_nec, sem) == {"T2": (4, 16.0), "T1": (6, 10.0)}


def test_aco_crescente_area_com_bitolas_mistas_d2064():
    """Cima: 4 φ 16 nos cantos + 2 φ 10 (8,04 + 1,57 = 9,61 cm²). Baixo: arranjo fictício com as mesmas bitolas e
    barras e 9,00 cm². A regra D-228 (φmín, φmáx e n) aceita o de 9,00; com o crescente a área precisa ser ≥ 9,61 e
    fica o de 9,61."""
    @dataclass(frozen=True)
    class Mista:
        n_barras: int
        bitola_min_mm: float
        bitola_max_mm: float
        area: float

        def descricao(self):
            return "mista"
    cima = Res(Esc(Mista(6, 10.0, 16.0, 9.61e-4)))
    leve = Mista(6, 10.0, 16.0, 9.0e-4)               # mesmas bitolas e barras, área menor
    pesado = Mista(6, 10.0, 16.0, 9.61e-4)

    def redim(k, aceita=None):
        for a in (leve, pesado):
            if aceita is None or aceita(a) is None:
                return Res(Esc(a))
        return ValueError("sem arranjo")
    lances = [("T2", cima), ("T1", Res(Esc(leve)))]
    c = un.CriterioLances(porcentagem=0.0, mesma_distribuicao=False)
    assert un.uniformizar(lances, lambda _k: c, redim)["T1"].escolha.arranjo == leve
    cc = un.CriterioLances(porcentagem=0.0, mesma_distribuicao=False, crescente=True)
    assert un.uniformizar(lances, lambda _k: cc, redim)["T1"].escolha.arranjo == pesado


def test_criterio_d2064_padrao_desligado():
    from estructo.pilares.opcoes import opcoes_dos_criterios
    assert opcoes_dos_criterios().criterio_lances().crescente is False


# --- D-2603: a bitola trocada entre lances não deixa um lance de baixo sem arranjo -------------------------------------
def _com_limites(as_nec, maximo):
    """`_falso` com o número máximo de barras de cada bitola que cabe em cada lance."""
    livre = _falso(as_nec)

    def redim(chave, aceita=None):
        return livre(chave, lambda a: "não cabe" if a.n_barras > maximo[chave].get(a.bitola_mm, 12)
                     else (aceita(a) if aceita else None))
    return redim


def test_troca_de_bitola_nao_trava_o_lance_de_baixo_d2603():
    """T3 12,0 → 6 φ16 (12,06); T2 4,8 → 4 φ12,5 (4,91); T1 22,0, onde cabem até 8 barras → 8 φ20 (25,13), p = 10 %.
    «Por lance»: T2 com φ20 seria 4 φ20 = 12,57 > 1,1 × 4,91, fica; T3 com φ12,5 é 10 φ12,5 = 12,27 ≤ 1,1 × 12,06, troca.
    Pela regra o T2 vai a 10 φ12,5 e o T1 precisaria de 10 barras: sem arranjo. Da pré-seleção: T3 6 φ16; T2 com φ ≥ 16
    e n ≥ 6 → 6 φ16 (12,06); T1 8 φ20 já atende."""
    oito = {10.0: 8, 12.5: 8, 16.0: 8, 20.0: 8}
    redim = _com_limites({"T3": 12.0, "T2": 4.8, "T1": 22.0}, {"T3": {}, "T2": {}, "T1": oito})
    pre = [(k, redim(k)) for k in ("T3", "T2", "T1")]
    assert [r.escolha.arranjo for _k, r in pre] == [Arr(6, 16.0), Arr(4, 12.5), Arr(8, 20.0)]
    s = un.uniformizar(pre, lambda _k: un.CriterioLances(porcentagem=10.0), redim)
    assert [s[k].escolha.arranjo for k in ("T3", "T2", "T1")] == [Arr(6, 16.0), Arr(6, 16.0), Arr(8, 20.0)]


def test_sem_saida_pela_pre_selecao_continua_impossivel_d2603():
    """O mesmo pilar com até 4 barras no T1 (4 φ20 = 12,57 para 12,5): nem os 6 φ16 da pré-seleção do T3 cabem embaixo.
    O T1 sai recusado e os de cima ficam com a escolha de antes (10 φ12,5)."""
    quatro = {10.0: 4, 12.5: 4, 16.0: 4, 20.0: 4}
    redim = _com_limites({"T3": 12.0, "T2": 4.8, "T1": 12.5}, {"T3": {}, "T2": {}, "T1": quatro})
    s = un.uniformizar([(k, redim(k)) for k in ("T3", "T2", "T1")], lambda _k: un.CriterioLances(porcentagem=10.0), redim)
    assert isinstance(s["T1"], un.UniformizacaoImpossivel)
    assert [s[k].escolha.arranjo for k in ("T3", "T2")] == [Arr(10, 12.5), Arr(10, 12.5)]
