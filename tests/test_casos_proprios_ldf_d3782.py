"""D-3782 e D-3783 (26/12/2026, EST-OP-OBLIQUA e EST-OP-FUNDACOES, TQS V26): casos de carga próprios do edifício.

D-3782: as cargas de um caso criado pelo usuário no TQS vêm no LDF em «CARGAS CASO n», e o CARRPOR.DAT diz qual caso é o n.
Caso sintético, valores à mão (tf → kN × 9,80665): caso 5 «Equipamento», variável, ψ 0,8/0,7/0,6 (diferente do ACID);
o caso 6 não está na lista e só dá aviso; a cópia «VT normal» não é caso do usuário.

D-3783, oráculo (lista de combinações do CARRPOR.DAT da EST-OP-OBLIQUA, ELU1, com o caso próprio EST5): existem PP+PERM e
PP+PERM+ACID («PERMACID») sem o EST5; todas as outras com variável têm ACID e EST5.
"""
import pytest

from estructo.fundacoes.blocos import cargas as cb
from estructo.tqs.carrpor import casos_proprios
from estructo.modelo import CasoCarga
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

TF = 9.80665


def _caso(nome, titulo, grupo, psi, adicional=0, vtn=0):
    linhas = [("0", "(0)Car (1)Ven (2)Tem (3)Sis (4)Ret (5)Des"), ("0", "Versão do caso"), (nome, None), (nome, None), (titulo, None),
              (grupo, "(-1)esp (0)per (1)aci (2)exc (3..)"), ("1", "(0)não (1) afetada por VT"),
              ("0", "(0)não (1) pode ter carga reduzida"), ("1", "(0)não (1) afetada por MULAXI"),
              ("1.4000", "GamaF desfavorável"), ("0", "(1) considerar GamaF favorável"), ("1.0000", "GamaF favorável"),
              *((f"{p:.4f}", f"Psi{i}") for i, p in enumerate(psi)), ("1", "(0)por (1)por+for (2)por+gre (3)gre"),
              ("1", "Número de casos"), (str(adicional), "(1) se caso adicional"), (str(vtn), "(1) se VT normal"),
              ("0", "(1) se carga acidental reduzida")]
    return "".join(f"{v}\t\t\t// {r}\n" if r else f"{v}\n" for v, r in linhas)


def _carrpor(psi=(0.8, 0.7, 0.6)):
    casos = [("PP", "Peso Próprio", 0, (1, 1, 1)), ("PERM", "Cargas permanentes", 0, (1, 1, 1)),
             ("ACID", "Cargas acidentais", 1, (0.7, 0.6, 0.4)), ("EST5", "Equipamento", 1, psi, 1),
             ("EST5_V", "Equipamento - VTN", 1, psi, 1, 1)]
    ordem = [("PP", 2), ("PERM", 3), ("ACID", 4), ("EST5", 5), ("EST5_V", 0)]
    return ("-1\t\t\t// Sinalizador de leitura de versão\n" + "".join(_caso(*c) for c in casos)
            + "5\t\t\t// Número de casos ordenados\n"
            + "".join(f"{n}\n{k}\t\t\t// Caso do CAD/Formas\n0\t\t\t// (>0) p/casos c/repetição\n" for n, k in ordem))


def test_casos_proprios_do_carrpor():
    assert casos_proprios(_carrpor().encode("latin-1")) == {5: ("Equipamento", "Variável", (0.8, 0.7, 0.6))}
    assert casos_proprios(_carrpor((0.7, 0.6, 0.4))) == {5: ("Equipamento", "Variável", None)}   # os ψ da variável padrão


def test_titulo_repetido_ou_reservado_leva_o_prefixo_do_tqs():
    """O nome do caso é único no Estructo: «Empuxo» é reservado e o segundo «Equipamento» repete."""
    texto = _carrpor().replace("Equipamento\n", "Empuxo\n")
    assert casos_proprios(texto)[5][0] == "Empuxo (EST5)"


def test_psi_incompleto_usa_os_da_variavel():
    texto = _carrpor()
    i = texto.index("0.8000\t\t\t// Psi0")
    texto = texto[:i] + texto[texto.index("\n", i) + 1:]
    assert casos_proprios(texto)[5] == ("Equipamento", "Variável", None)


LDF = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 400.0, 300.0
 4 0.0, 300.0
  V1 EIXO 1PA 2PB
  V2 EIXO 2PB 3PC
  V3 EIXO 4PD 3PC
  V4 EIXO 1PA 4PD
  L1 AREA 120000.00 1 2 3 4 ANG 0.000
  PA 1 MOR
  PB 2 MOR
  PC 3 MOR
  PD 4 MOR
FIM
DIMENSOES
  V1 S1 20.0/50.0
  V2 S1 20.0/50.0
  V3 S1 20.0/50.0
  V4 S1 20.0/50.0
  PA R 20.000/20.000 BASE 10.000000,10.000000
  PB R 20.000/20.000 BASE 10.000000,10.000000
  PC R 20.000/20.000 BASE 10.000000,10.000000
  PD R 20.000/20.000 BASE 10.000000,10.000000
  L1 12.000
FIM
CARGAS CASO 4
  L1 ADI 0.20
FIM
CARGAS CASO 5
  V1 DIS 0.30
  L1 ADI 0.40
FIM
CARGAS CASO 6
  V2 DIS 0.10
FIM
"""


def test_cargas_do_caso_proprio_vem_do_ldf():
    equip = CasoCarga("Equipamento", "Variável", psi=(0.8, 0.7, 0.6))
    e, avisos = edificio_de_ldf("D3782", [PlantaTQS("N1", "Outro", 3.0, 3.0, ler_ldf(LDF, TF, tolerante=True),
                                                   casos_proprios={5: equip})], 25.0)
    assert [c.id for c in e.casos_carga] == [equip.id]
    pav = e.pavimentos[0]
    laje, vigas = pav.lajes[0], {v.nome: v for v in pav.vigas}
    assert [(c.natureza, c.caso, pytest.approx(c.valor)) for c in laje.cargas] == [
        ("Variável", "", 0.20 * TF), ("Variável", equip.id, 0.40 * TF)]
    assert [(c.caso, pytest.approx(c.valor)) for c in vigas["V1"].cargas] == [(equip.id, 0.30 * TF)]
    assert vigas["V2"].cargas == [] and any("caso 6" in a for a in avisos)


def test_permacid_so_com_a_acidental_padrao():
    casos = [cb.CasoCarga("PP", cb.PERMANENTE), cb.CasoCarga("PERM", cb.PERMANENTE),
             cb.CasoCarga("ACID", cb.VARIAVEL, psi=(0.7, 0.6, 0.4)), cb.CasoCarga("EST5", cb.VARIAVEL, psi=(0.8, 0.7, 0.6))]

    def elu(lista):
        combs, _ = cb.gerar(lista, cb.Coeficientes(1.4, 1.4, 1.4), finalidades=(cb.ELU,), com_peso_proprio=False,
                            variaveis_sempre=True)
        return sorted(sorted((p.caso, round(p.fator, 4)) for p in c.parcelas) for c in combs)
    g = [("PERM", 1.4), ("PP", 1.4)]
    assert elu(casos) == sorted(sorted(x) for x in (g, [("ACID", 1.4), *g], [("ACID", 1.4), ("EST5", 1.12), *g],
                                                    [("ACID", 0.98), ("EST5", 1.4), *g]))
    assert elu(casos[:3]) == sorted(sorted(x) for x in (g, [("ACID", 1.4), *g]))                 # com uma só, sem repetir
