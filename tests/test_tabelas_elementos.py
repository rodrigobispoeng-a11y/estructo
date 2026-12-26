"""J.10: tabelas de elementos da planta de trabalho (domínio, sem Qt). Oráculos calculados à mão em cada teste."""
import pytest

from estructo import tabelas_elementos as te
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt


def _edificio():
    ed = Edificio("T", "Residencial", pavimentos=[Pavimento("Fundação", -1.5, 1.5, "Fundação"),
                                                  Pavimento("Tipo", 0.0, 3.0, "Tipo", repeticoes=4),
                                                  Pavimento("Cobertura", 12.0, 3.0, "Cobertura")])
    fund, tipo, cob = ed.pavimentos
    p1 = el.Pilar("P1", x=2.0, y=3.5, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
    el.sincronizar_lances(ed, p1)
    p1.lance(tipo.id).b, p1.lance(tipo.id).h = 0.25, 0.60
    p2 = el.Pilar("P2", x=7.0, y=3.5, nasce_pavimento_id=cob.id, morre_pavimento_id=cob.id)   # não passa no tipo
    el.sincronizar_lances(ed, p2)
    ed.pilares += [p1, p2]
    # viga em L: 3 m + 4 m = 7 m
    tipo.vigas.append(el.Viga("V1", b=0.15, h=0.50, dfs=0.10, pontos=[(0.0, 0.0), (3.0, 0.0), (3.0, 4.0)]))
    # laje 5 × 4 m = 20 m² com furo 1 × 0,5 m = 0,5 m² → 19,5 m²
    tipo.lajes.append(el.Laje("L1", contorno=[(0, 0), (5, 0), (5, 4), (0, 4)], espessura=0.12, rebaixo=0.05,
                              furos=[[(1, 1), (2, 1), (2, 1.5), (1, 1.5)]]))
    return ed


def test_pilares_da_planta_com_o_lance_dela():
    ed = _edificio()
    fund, tipo, _cob = ed.pavimentos
    linhas = te.linhas(ed, tipo.id, "pilares")
    assert [ln.valores[0] for ln in linhas] == ["P1"]          # P2 só na cobertura
    assert linhas[0].elemento_id == ed.pilares[0].id
    assert linhas[0].valores == ("P1", 2.0, 3.5, 0.25, 0.60, "Retangular", "Fundação", "Tipo", 0)
    assert len(te.COLUNAS["pilares"]) == len(linhas[0].valores)


def test_viga_com_comprimento_somado_dos_tramos():
    ed = _edificio()
    (linha,) = te.linhas(ed, ed.pavimentos[1].id, "vigas")
    nome, b, h, dfs, comp, exc = linha.valores
    assert (nome, b, h, dfs, exc) == ("V1", 0.15, 0.50, 0.10, 0)
    assert comp == pytest.approx(3.0 + 4.0)
    assert len(te.COLUNAS["vigas"]) == len(linha.valores)


def test_laje_com_area_menos_o_furo():
    ed = _edificio()
    (linha,) = te.linhas(ed, ed.pavimentos[1].id, "lajes")
    nome, tipo, h, rebaixo, area, furos, exc = linha.valores
    assert (nome, tipo, h, rebaixo, furos, exc) == ("L1", "Maciça", 0.12, 0.05, 1, 0)
    assert area == pytest.approx(5 * 4 - 1 * 0.5)
    assert len(te.COLUNAS["lajes"]) == len(linha.valores)


def test_excecao_numa_ocorrencia_conta_e_a_tabela_fica_com_o_tipo():
    ed = _edificio()
    tipo = ed.pavimentos[1]
    p1 = ed.pilares[0]
    proj = Projeto(edificios=[ed])
    cmd.Historico(proj).executar(pt.alterar_ocorrencia(ed, p1.id, tipo.id, 3, b=0.40))
    (linha,) = te.linhas(ed, tipo.id, "pilares")
    assert linha.valores[3] == 0.25          # b do tipo
    assert linha.valores[-1] == 1            # uma ocorrência com valor próprio
    assert te.linhas(ed, ed.pavimentos[0].id, "pilares")[0].valores[-1] == 0   # a exceção é do tipo, não da fundação


def test_planta_de_outro_edificio_ou_tabela_desconhecida():
    ed = _edificio()
    assert te.linhas(ed, "nao-existe", "pilares") == []
    assert te.linhas(None, ed.pavimentos[1].id, "vigas") == []
    with pytest.raises(KeyError):
        te.linhas(ed, ed.pavimentos[1].id, "escadas")
