"""T.1 (pedido de 22/11/2026, D-520 e D-521): edifício do TQS pela pasta. Listagens, LDF e TABCAR inventados no
formato dos arquivos reais (nenhum arquivo do TQS no repositório); oráculos à mão no próprio teste."""
import struct

import pytest

from estructo.modelo import Obra, Projeto, validar
from estructo.tqs.edificio_pasta import (PlantaPasta, PisoTQS, ListagemPlanta, deduzir_niveis, importar,
                                         ler_listagem_planta, ler_pasta, tipo_da_planta)
from estructo.tqs.ldf import ler_ldf, valor_expressao
from estructo.tqs.tabcar import ler_tabcar

FATOR = 9.80665


def _lst(edificio, planta, titulo, linhas, tipos=""):
    """Listagem como a do Modelador (cabeçalho do licenciado é cortado; só os campos lidos importam)."""
    return ("------------------------------------------------------------------------------\n"
            "TQS Formas 22   - Processamento de arquivo LDF 22/11/26 21:18:09\n"
            "LICENCIADO QUALQUER\n"
            "Planta lida do edifício\n=======================\n"
            f"Edifício ..... {edificio}\n               Projeto    1\n"
            f"Planta ....... {planta}\n               Projeto    3\n"
            "Título geral.. Edifício de teste\n"
            f"Título planta. {titulo}\n\n\n\n"
            "Definição de Pisos\n------------------\n\n"
            "Piso    Título           Cota        P.D.      Seção\n"
            "                          m           m       \n"
            + "".join(linhas) + "\n\n***001 AVISO: qualquer coisa\nQuantitativos\n" + tipos)


LST_TIPO = _lst("EDIF-T", "Tipo", "Térreo", [
    " 1     Térreo             3.0         3.0      1    CON        \n",
    " 2     Térreo             6.0         3.0      1               \n",
    " 3     Térreo             9.0         3.0      1    CON        \n"])


def test_listagem_da_planta():
    lst = ler_listagem_planta(LST_TIPO.encode("latin-1"))
    assert (lst.edificio, lst.planta, lst.titulo_geral, lst.titulo_planta) == (
        "EDIF-T", "Tipo", "Edifício de teste", "Térreo")
    assert lst.pisos == (PisoTQS(1, "Térreo", 3.0, 3.0), PisoTQS(2, "Térreo", 6.0, 3.0), PisoTQS(3, "Térreo", 9.0, 3.0))
    # a cota da Fundação vem como «.0» e o título pode faltar
    fund = ler_listagem_planta(_lst("E", "Fundacao", "Fundação",
                                    [" 0     Fundacao            .0          .0      1    NAS  TERREO\n"]))
    assert fund.pisos == (PisoTQS(0, "Fundacao", 0.0, 0.0),)


def test_listagem_titulo_do_piso_com_espaco_e_numero():
    """OBRA-4 (06/12/2026): título do piso com espaço e número («TIPO 1», «TIPO 10»). A coluna Seção é um inteiro
    inteiro, não o começo de «3.42»: antes o «1» do título virava a cota (1,00 m) e o 6,43 o pé-direito. Oráculo à mão:
    cada linha diz piso, título, cota e P.D. da tabela «Definição de Pisos»."""
    lst = ler_listagem_planta(_lst("E", "06-TIPO", "Tipo", [
        " 3     TIPO 1            6.43        3.42      1    CON        \n",
        " 4     TIPO 2            9.49        3.06      1               \n",
        "12     TIPO 10          33.97        3.06      1               \n",
        "21     COB              61.35         2.7      1    CON\n"]))
    assert lst.pisos == (PisoTQS(3, "TIPO 1", 6.43, 3.42), PisoTQS(4, "TIPO 2", 9.49, 3.06),
                         PisoTQS(12, "TIPO 10", 33.97, 3.06), PisoTQS(21, "COB", 61.35, 2.7))


@pytest.mark.parametrize("nome, titulo, rep, tipo", [
    ("Fundacao", "", 1, "Fundação"), ("00-TOPO-FUN", "", 1, "Fundação"), ("Tipo", "Térreo", 5, "Tipo"),
    ("Cobertura", "Primeiro", 1, "Cobertura"), ("Reserv", "Cobertura", 1, "Reservatório"),
    ("04-ATICO", "", 1, "Ático"), ("PAV-X", "Garagem", 1, "Garagem"), ("PAV-X", "", 4, "Tipo"),
    ("PAV-X", "", 1, "Outro")])
def test_tipo_da_planta(nome, titulo, rep, tipo):
    """Nome primeiro, título depois (Mod-Padrão: a planta «Tipo» tem título «Térreo»)."""
    assert tipo_da_planta(nome, titulo, rep) == tipo


def _planta(nome, pisos):
    return PlantaPasta(nome, None, ListagemPlanta(planta=nome, pisos=tuple(PisoTQS(*p) for p in pisos)))


def test_niveis_pelos_pisos_como_o_mod_padrao():
    """Pisos do Mod-Padrão (listagens de 22/11/2026): Fundacao 0 (0,0); Tipo 1–5 (3,0 a 15,0, PD 3,0); Cobertura 6
    (18,0); Reserv 7 (21,0). Estructo: cota do 1º piso; repetições = nº de pisos; altura = (cota da de cima − cota)
    / repetições: Fundacao (3 − 0)/1 = 3; Tipo (18 − 3)/5 = 3; Cobertura (21 − 18)/1 = 3; Reserv, a mais alta, fica
    com o PD dela (3,0), com aviso. Fora de ordem na entrada: a ordem é a do número do piso."""
    plantas = [_planta("Reserv", [(7, "Cobertura", 21.0, 3.0)]),
               _planta("Tipo", [(k, "Térreo", 3.0 * k, 3.0) for k in range(1, 6)]),
               _planta("Fundacao", [(0, "Fundacao", 0.0, 0.0)]),
               _planta("Cobertura", [(6, "Primeiro", 18.0, 3.0)])]
    avisos = deduzir_niveis(plantas)
    assert [(p.nome, p.tipo, p.cota, p.altura, p.repeticoes) for p in plantas] == [
        ("Fundacao", "Fundação", 0.0, 3.0, 1), ("Tipo", "Tipo", 3.0, 3.0, 5),
        ("Cobertura", "Cobertura", 18.0, 3.0, 1), ("Reserv", "Reservatório", 21.0, 3.0, 1)]
    assert avisos == ["Reserv: planta mais alta, sem piso acima; altura = pé-direito dela, 3.00 m (hipótese, D-520)"]


def test_niveis_avisos():
    """Sem listagem: cota desconhecida, com aviso. Mais baixa sem nome de fundação vira a Fundação. Pés-direitos
    diferentes na repetição: 2,8 e 3,2 → altura média (6,0 − 0,0)/2 = 3,0, com aviso."""
    plantas = [_planta("P1", [(0, "", 0.0, 0.0)]),
               _planta("P2", [(1, "", 2.8, 2.8), (2, "", 5.6, 2.8)]),
               PlantaPasta("P9", None, None),
               _planta("P3", [(3, "", 9.0, 3.4)])]
    avisos = deduzir_niveis(plantas)
    p1, p2, p3, p9 = plantas
    assert (p1.nome, p1.tipo, p1.altura) == ("P1", "Fundação", pytest.approx(2.8))
    assert (p2.cota, p2.repeticoes, p2.altura) == (2.8, 2, pytest.approx(3.1))    # (9,0 − 2,8)/2
    assert p9.nome == "P9" and p9.cota is None and p9.altura is None
    assert any("P9: sem a listagem" in a for a in avisos)
    assert any("P1: é a planta mais baixa e virou a Fundação" in a for a in avisos)
    assert any("P2: pés-direitos" in a for a in avisos)                    # 2,8 e 3,4 ≠ 3,1


# --- tabela de cargas (TABCAR.DAT, binário) -----------------------------------------------------------------------

def _registro(tipo, nome, descricao, perm, acid):
    r = struct.pack("<h", tipo) + nome.encode("latin-1").ljust(10, b"\0") + descricao.encode("latin-1").ljust(40, b"\0")
    r += struct.pack("<2f", perm, acid)
    return r.ljust(128, b"\0")


def _tabcar():
    cabecalho = struct.pack("<3h", 2, 4, 1).ljust(128, b"\0") + struct.pack("<h", 3).ljust(128, b"\0")
    return (cabecalho + _registro(0, "COBERT3", "COBERTURA C/ FIBROCIMENTO", 0.10, 0.10)
            + _registro(1, "TJVAZ15", "ALVENARIA DE TIJOLO FURADO C/15cm", 0.18, 0.0)
            + _registro(255, "#ARAPEIT", "#", 0.0, 0.0)
            + _registro(3, "MOTORELV", "MOTOR DE ELEVADOR", 3.0, 0.0)
            + _registro(1, "TJVAZ15", "repetida igual", 0.18, 0.0))


def test_tabcar():
    """Registros de 128 bytes (2 de cabeçalho); tipo int16; nome 10 bytes; descrição 40; permanente e acidental float32."""
    cargas, avisos = ler_tabcar(_tabcar())
    assert sorted(cargas) == ["COBERT3", "MOTORELV", "TJVAZ15"] and avisos == []
    assert (cargas["COBERT3"].tipo, cargas["COBERT3"].permanente, cargas["COBERT3"].acidental) == ("área", 0.1, 0.1)
    assert (cargas["TJVAZ15"].tipo, cargas["TJVAZ15"].permanente) == ("alvenaria", 0.18)
    assert cargas["MOTORELV"].tipo == "concentrada"
    with pytest.raises(ValueError, match="múltiplo"):
        ler_tabcar(b"\0" * 300)


def test_expressao_de_carga():
    """`'TJVAZ15' PERM * 3.00 * 0.30+'TJVAZ15' PERM * 3.00 * 0.04` = 0,18 × 3 × 0,30 + 0,18 × 3 × 0,04 = 0,1836;
    sem sufixo soma as parcelas (COBERT3: 0,10 + 0,10 = 0,20); ACID só a acidental (alvenaria: 0)."""
    t = {"TJVAZ15": (0.18, 0.0), "COBERT3": (0.10, 0.10)}
    assert valor_expressao("'TJVAZ15' PERM * 3.00 * 0.30+'TJVAZ15' PERM * 3.00 * 0.04", t) == pytest.approx(0.1836)
    assert valor_expressao("'COBERT3'", t) == pytest.approx(0.20)
    assert valor_expressao("'COBERT3' ACID", t) == pytest.approx(0.10)
    assert valor_expressao("'TJVAZ15' ACID * 3.00", t) == 0.0
    assert valor_expressao("0.05+0.05") == pytest.approx(0.10)
    assert valor_expressao("-(1+2)*2/4") == pytest.approx(-1.5)
    with pytest.raises(ValueError, match="fora da tabela"):
        valor_expressao("'XPTO' * 2", t)
    with pytest.raises(ValueError):
        valor_expressao("2 *", t)


# --- LDF: o que o T.1 passou a ler ---------------------------------------------------------------------------------

LDF_BASE = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
  VB1 EIXO 1PA 2PB
  PA 1 NAS
  PB 2 NAS
  PC 3 NAS
FIM
DIMENSOES
  VB1 S1 20.0/50.0
  PA R 20.000/20.000 BASE 10.000000,10.000000
  PB R 20.000/20.000 BASE 10.000000,10.000000
  PC C 40.000 BASE 10.500000,0.000000
FIM
"""

LDF_TOPO = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
 5 250.0, 0.0
 6 100.0, 3.0
 7 300.0, -2.0
 8 999.0, 999.0
  VT1 EIXO 1PA 5CVT9 2PB
  VT2 EIXO 4N 3RPPC
  VT3 EIXO ZZZ 2 7 1N 4N
  PA 1 MOR
  PB 2 MOR
  PC 3 MOR
  LT1 GRE AREA 20.0 1 2 3 4 ANG 0.000
  LT2 GRE AREA 20.0 1 2 3 4 ANG 0.000
FIM
DIMENSOES
  VT1 S1 20.0/50.0 S2 20.0/50.0
  VT2 S1 20.0/50.0
  PA R 20.000/20.000 BASE 10.000000,10.000000
  PB R 20.000/20.000 BASE 10.000000,10.000000
  PC C 40.000 BASE 10.500000,0.000000
  LT1 12.000
  LT2 NERV CAPA 4.00 HN 12.00 ENCH 0.018 LNX 9.00 DNX 40.00 LSX 0.00 -
         LNY 0.00 DNY 0.00 LSY 0.00
FIM
CARGAS CASO 1
   VT1     DIP 6 7   'TJVAZ15' * 3.00
   VT1     CON 5   'MOTORELV'
   LT1     ADI    'COBERT3'
   LT1     ARE   100.0,100.0;   200.0,100.0;   200.0,200.0; -
           100.0,200.0;   100.0,100.0;VAL   0.90
   PA      0.05+0.05
FIM
CARGAS CASO 3
   VT1     DIP 6 7   'TJVAZ15' PERM * 3.00
   VT1     CON 5   'MOTORELV' PERM
   LT1     ADI    'COBERT3' PERM
   LT1     ARE   100.0,100.0;   200.0,100.0;   200.0,200.0; -
           100.0,200.0;   100.0,100.0;VAL   0.90
   PA      0.05+0.05
FIM
CARGAS CASO 4
   VT1     DIP 6 7   'TJVAZ15' ACID * 3.00
   LT1     ADI    'COBERT3' ACID
FIM
"""


def test_ldf_circular_apoios_e_cargas_novas():
    tabela = {"TJVAZ15": (0.18, 0.0), "COBERT3": (0.10, 0.10), "MOTORELV": (3.0, 0.0)}
    with pytest.raises(ValueError, match="VT3"):                    # sem tolerância, o eixo ilegível é erro (T.1b: a FIC já é lida)
        ler_ldf(LDF_TOPO, FATOR, tabela)
    p = ler_ldf(LDF_TOPO, FATOR, tabela, tolerante=True)
    assert any("VT3" in a and "não importado" in a for a in p.avisos)
    vt1 = next(v for v in p.vigas if v.nome == "VT1")
    assert [(a.tipo, a.ref) for a in vt1.nos] == [("P", "PA"), ("CV", "VT9"), ("P", "PB")]
    vt2 = next(v for v in p.vigas if v.nome == "VT2")
    assert [(a.tipo, a.ref) for a in vt2.nos] == [("N", ""), ("RP", "PPC")]       # RP + nome do pilar (PPC → P + PC)
    pc = next(x for x in p.pilares if x.nome == "PC")
    # circular: b = h = Ø 0,40; centro = nó − BASE = (5,00 − 0,105; 4,00 − 0) = (4,895; 4,00)
    assert (pc.forma, pc.b, pc.h) == ("C", pytest.approx(0.40), pytest.approx(0.40))
    contorno = p.contorno_pilar(pc)
    cx = sum(x for x, _ in contorno) / len(contorno)
    cy = sum(y for _, y in contorno) / len(contorno)
    assert (cx, cy) == pytest.approx((4.895, 4.0))
    caso3 = {(c.elemento, c.tipo): c for c in p.cargas if c.caso == 3}
    assert caso3[("VT1", "DIP")].valor == pytest.approx(0.18 * 3.0 * FATOR) and caso3[("VT1", "DIP")].nos == (6, 7)
    assert caso3[("VT1", "CON")].valor == pytest.approx(3.0 * FATOR) and caso3[("VT1", "CON")].nos == (5,)
    assert caso3[("LT1", "ADI")].valor == pytest.approx(0.10 * FATOR)
    are = caso3[("LT1", "ARE")]
    assert are.valor == pytest.approx(0.90 * FATOR)
    assert [q for xy in are.regiao for q in xy] == pytest.approx([1.0, 1.0, 2.0, 1.0, 2.0, 2.0, 1.0, 2.0])  # sem o 1º repetido
    assert caso3[("PA", "PIL")].valor == pytest.approx(0.10 * FATOR)


@pytest.fixture()
def pasta(tmp_path):
    raiz = tmp_path / "EDIF-T"
    for nome, ldf, linhas in (
            ("Fundacao", LDF_BASE, [" 0     Fundacao            .0          .0      1    NAS  TERREO\n"]),
            ("Cobertura", LDF_TOPO, [" 1     Cobertura          3.0         3.0      1    CON        \n"])):
        (raiz / nome).mkdir(parents=True)
        (raiz / nome / f"{nome}.LDF").write_bytes(ldf.encode("latin-1"))
        (raiz / nome / f"{nome}.LST").write_bytes(_lst("EDIF-T", nome, nome, linhas).encode("latin-1"))
    (raiz / "ESPACIAL").mkdir()
    (raiz / "ESPACIAL" / "PILAR.LDF").write_text("CAD/PILAR\nFIM\n")     # não é planta: não tem ESPACIAL.LDF
    (raiz / "TABCAR.DAT").write_bytes(_tabcar())
    return raiz


def test_pasta_inteira_ate_o_modelo(pasta):
    ed = ler_pasta(pasta)
    assert ed.nome == "EDIF-T" and ed.titulo == "Edifício de teste"
    assert [(p.nome, p.tipo, p.cota, p.altura, p.repeticoes) for p in ed.plantas] == [
        ("Fundacao", "Fundação", 0.0, 3.0, 1), ("Cobertura", "Cobertura", 3.0, 3.0, 1)]
    e, avisos = importar(ed, 30.0)
    assert [p.nome for p in e.pavimentos] == ["Fundacao", "Cobertura"] and e.fck == 30.0
    erros = [x for x in validar(Projeto(obra=Obra("x"), edificios=[e])) if x.severidade == "erro"]
    assert erros == []
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    fund = next(p for p in e.pavimentos if p.nome == "Fundacao")
    pc = next(p for p in e.pilares if p.nome == "PC")
    assert pc.forma == "Circular" and (pc.x, pc.y) == pytest.approx((4.895, 4.0))
    assert [(lc.b, lc.h) for lc in pc.lances] == [pytest.approx((0.40, 0.40))]
    vt1 = next(v for v in fund.vigas + cob.vigas if v.nome == "VT1")
    # DIP com nós soltos: nó 6 (1,00; 0,03) e nó 7 (3,00; −0,02) projetam-se em 1,00 m e 3,00 m do eixo (0→5 m);
    # 0,18 × 3,00 = 0,54 tf/m × 9,80665 = 5,295591 kN/m, permanente, trecho (1,00; 3,00). Acidental 0 não entra.
    assert [(c.natureza, c.valor, c.trecho) for c in vt1.cargas] == [
        ("Permanente", pytest.approx(0.54 * FATOR), pytest.approx((1.0, 3.0)))]
    lt1 = next(lj for lj in cob.lajes if lj.nome == "LT1")
    assert [(c.natureza, c.valor, c.regiao is not None) for c in lt1.cargas] == [
        ("Permanente", pytest.approx(0.10 * FATOR), False), ("Permanente", pytest.approx(0.90 * FATOR), True),
        ("Variável", pytest.approx(0.10 * FATOR), False)]
    # concentradas: MOTORELV 3,0 tf no nó 5 (2,50; 0) e 0,10 tf no centro do PA (0; 0), FZ permanente
    pontuais = {c.descricao: c for c in cob.cargas_pontuais}
    assert pontuais["LDF CON em VT1"].ponto == pytest.approx((2.5, 0.0))
    assert pontuais["LDF CON em VT1"].permanente[2] == pytest.approx(3.0 * FATOR)
    assert pontuais["LDF PIL em PA"].ponto == pytest.approx((0.0, 0.0))
    assert pontuais["LDF PIL em PA"].permanente[2] == pytest.approx(0.10 * FATOR)
    # nervurada numa direção só (LNY = DNY = LSY = 0): unidirecional; LSX 0 = faces verticais (LS = LN = 9);
    # intereixo = 40 + 9 = 49 cm; vazio 40; medidas X do NERV → fôrma girada 90°
    lt2 = next(lj for lj in cob.lajes if lj.nome == "LT2")
    f = lt2.nervura.forma
    assert (f.tipo, f.intereixo_x, f.vazio_inferior_x, f.vazio_superior_x, f.intereixo_y) == (
        "unidirecional", pytest.approx(0.49), pytest.approx(0.40), pytest.approx(0.40), 0.0)
    assert lt2.nervura.angulo == pytest.approx(90.0)
    assert not any("caso 1" in a for a in avisos)          # caso 1 = 2 + 3 + 4 confere em tudo


TIPOS_CARGAS = """
Cargas - Caso de carregamento    1

Tipos de cargas
---------------
Nome         Perma    Aciden    Unid    Descrição

CONCRETO      2.50       .00    tf/m3   Peso específico do concreto

COBERT3       .100      .100    tf/m2   COBERTURA C/ FIBROCIMENTO
TJVAZ15       .200      .000    tf/m2   ALVENARIA DE TIJOLO FURADO C/15cm


Cargas definidas
----------------
"""


def test_tipos_de_cargas_da_listagem_valem_sobre_o_tabcar(pasta):
    """A listagem (texto) traz TJVAZ15 = 0,200; o TABCAR.DAT, 0,180: vale a listagem, com aviso. DIP da VT1:
    0,20 × 3,00 = 0,60 tf/m × 9,80665 = 5,88399 kN/m."""
    lst = pasta / "Cobertura" / "Cobertura.LST"
    lst.write_bytes(_lst("EDIF-T", "Cobertura", "Cobertura",
                         [" 1     Cobertura          3.0         3.0      1    CON        \n"], TIPOS_CARGAS)
                    .encode("latin-1"))
    assert ler_listagem_planta(lst.read_bytes()).tipos_cargas == (
        ("CONCRETO", 2.5, 0.0), ("COBERT3", 0.1, 0.1), ("TJVAZ15", 0.2, 0.0))
    e, avisos = importar(ler_pasta(pasta), 30.0)
    vt1 = next(v for p in e.pavimentos for v in p.vigas if v.nome == "VT1")
    assert [c.valor for c in vt1.cargas] == [pytest.approx(0.60 * FATOR)]
    assert any("TJVAZ15 na listagem 0.2/0 ≠ TABCAR.DAT 0.18/0" in a for a in avisos)


def test_pasta_sem_plantas(tmp_path):
    with pytest.raises(ValueError, match="nenhuma planta"):
        ler_pasta(tmp_path)


def test_trelicada_do_tqs_com_os_blocos():
    """T.1b (D-792): `TRELICADA '<catálogo>' '<bloco>'` depois do NERV (OBRA-5: 'EPS Unidirecional'
    'H12/40/100') = laje treliçada; o bloco de 100 cm dá o comprimento da peça; VNERV com ESX 100 (o comprimento, ao
    longo da vigota: VNERV a 90°, como a fôrma) é peça inteira (medida 0) e com ESX 35,94, peça cortada (0,3594 m)."""
    ldf = LDF_TOPO.replace(
        "  LT2 NERV CAPA 4.00 HN 12.00 ENCH 0.018 LNX 9.00 DNX 40.00 LSX 0.00 -\n         LNY 0.00 DNY 0.00 LSY 0.00\n",
        "  LT2 NERV CAPA 4.00 HN 12.00 ENCH 0.018 LNX 9.00 DNX 40.00 LSX 0.00 -\n         LNY 0.00 DNY 0.00 LSY 0.00 -\n"
        "         TRELICADA 'EPS Unidirecional' 'H12/40/100' 1 0.0 3.0 13.0 3.0 0 -\n         LARM 2 2\n").replace(
        "  PA 1 MOR\n", "VNERV  49.0, 100.0 ANG  90.00000 ESX100.0000 ESY 40.0000 NVD 208\n"
                        "VNERV  49.0, 167.97 ANG  90.00000 ESX 35.9400 ESY 40.0000 NVD 208\n  PA 1 MOR\n")
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    tabela = {"TJVAZ15": (0.18, 0.0), "COBERT3": (0.10, 0.10), "MOTORELV": (3.0, 0.0)}
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(LDF_BASE, FATOR, tabela, tolerante=True)),
               PlantaTQS("Cobertura", "Cobertura", 3.0, 3.0, ler_ldf(ldf, FATOR, tabela, tolerante=True))]
    e, _avisos = edificio_de_ldf("T", plantas, 25.0)
    lt2 = next(lj for p in e.pavimentos for lj in p.lajes if lj.nome == "LT2")
    f = lt2.nervura.forma
    assert lt2.tipo == "Treliçada"
    assert (f.tipo, f.fabricante, f.comprimento, f.intereixo_x) == (
        "unidirecional", "EPS Unidirecional", pytest.approx(1.0), pytest.approx(0.49))
    assert [(v.medida_x, v.medida_y) for v in lt2.nervura.vazios] == [(0.0, 0.0), (pytest.approx(0.3594), 0.0)]


def test_nervurada_unidirecional_com_as_pecas():
    """VI.11e3e2: nervurada numa direção só com os VNERV. Medidas X do NERV (LN 9, DN 40) = nervuras em y: fôrma a 90°. O
    VNERV a 0° com ESX 40 e ESY 60 tem 60 cm ao longo da nervura: comprimento da peça 0,60, inteira (medida 0); com ESY
    35, cortada. Volume da inteira: 0,12 · 0,60 · 0,40 = 0,0288 m³ (HN 12, faces verticais)."""
    ldf = LDF_TOPO.replace("  PA 1 MOR\n", "VNERV  49.0, 100.0 ANG   0.00000 ESX 40.0000 ESY 60.0000 NVD 208\n"
                                           "VNERV  49.0, 147.50 ANG   0.00000 ESX 40.0000 ESY 35.0000 NVD 208\n  PA 1 MOR\n")
    from estructo.modelo.formas_nervura import volume_do_vazio
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    tabela = {"TJVAZ15": (0.18, 0.0), "COBERT3": (0.10, 0.10), "MOTORELV": (3.0, 0.0)}
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(LDF_BASE, FATOR, tabela, tolerante=True)),
               PlantaTQS("Cobertura", "Cobertura", 3.0, 3.0, ler_ldf(ldf, FATOR, tabela, tolerante=True))]
    e, _avisos = edificio_de_ldf("T", plantas, 25.0)
    n = next(lj for p in e.pavimentos for lj in p.lajes if lj.nome == "LT2").nervura
    assert (n.forma.tipo, n.angulo, n.forma.comprimento) == ("unidirecional", pytest.approx(90.0), pytest.approx(0.60))
    assert [(v.medida_x, v.medida_y) for v in n.vazios] == [(0.0, 0.0), (pytest.approx(0.35), 0.0)]
    assert volume_do_vazio(n.forma) == pytest.approx(0.0288)


def test_cobrimento_das_vigas_pelo_relger(pasta):
    """VI.10 (06/12/2026): «Cob/S=2.0 0.0 CM» da VT1 no VIGAS/RELGER.LST da planta → Viga.cobrimento = 0,020 m; viga
    do RELGER que não está no LDF não muda nada; sem RELGER, o cobrimento fica None (o do edifício)."""
    e, _ = importar(ler_pasta(pasta), 30.0)
    assert all(v.cobrimento is None for p in e.pavimentos for v in p.vigas)
    (pasta / "Cobertura" / "VIGAS").mkdir()
    (pasta / "Cobertura" / "VIGAS" / "RELGER.LST").write_text(
        "CLIENTE   R E L G E R   -  Relatorio geral de vigas         (V26.8.42   )     Pg   1\n"
        "                         fck=250.kgF/cm2  Aco :CA 50     -  Esforcos Caracteristicos\n"
        "Viga=    1  VT1      Eng.E=Nao /Eng.D=Nao /Repet= 1 /NAnd= 1 /Red V Ext=Nao /Fat.Alt=1.00 /Cob/S=2.0 0.0 CM\n"
        "Viga=    2  VX99     Eng.E=Nao /Eng.D=Nao /Repet= 1 /NAnd= 1 /Red V Ext=Nao /Fat.Alt=1.00 /Cob/S=3.0 0.0 CM\n",
        encoding="latin-1")
    e, _ = importar(ler_pasta(pasta), 30.0)
    cob = {v.nome: v.cobrimento for p in e.pavimentos for v in p.vigas}
    assert cob["VT1"] == pytest.approx(0.020)
    assert all(c is None for n, c in cob.items() if n != "VT1")


def test_t10o_fck_da_raiz_do_tqs_na_importacao(pasta):
    """T.10o (OBRA-3): edifício do TQS com vigas e lajes C40 (CRITESC 400 kgf/cm²) e sapatas C30 (DIMSAP 300 kgf/cm²).
    A janela preenche o fck de vigas e lajes com o da raiz; pilares sem SELEC ficam com ele (D-1215); fundações C30."""
    (pasta / "CRITESC.DAT").write_bytes(b"        400.000 Resist concr \xe0 compressao kgf/cm2\r\n")
    (pasta / "FUNDAC").mkdir()
    (pasta / "FUNDAC" / "DIMSAP.LST").write_bytes(b"fck do concreto (kgf/cm2) =  300.\r\n")
    ed = ler_pasta(pasta)
    assert ed.fck.vigas_lajes == pytest.approx(40.0)
    assert any("C40 lido do CRITESC.DAT" in a for a in ed.avisos)
    e, avisos = importar(ed, ed.fck.vigas_lajes)
    assert (e.fck, e.fck_pilares, e.fck_fundacoes) == (pytest.approx(40.0), pytest.approx(40.0), pytest.approx(30.0))
    assert all(e.fck_do_pavimento(p) == pytest.approx(40.0) for p in e.pavimentos)
    api = next(a for a in avisos if "sem os critérios lidos pela API" in a)
    assert ": CAA," in api and "fck, CAA" not in api     # o fck já veio da raiz
    # fck escolhido na importação diferente do TQS: vale o escolhido, com aviso
    e2, avisos2 = importar(ler_pasta(pasta), 30.0)
    assert e2.fck == pytest.approx(30.0) and any("C40 no CRITESC.DAT" in a for a in avisos2)


def test_t10o2_fck_das_vigas_por_planta(pasta):
    """T.10o2 (10ª rodada VI.10, OBRA-3): edifício em C40 (CRITESC) e a Fundacao com as vigas dimensionadas em C30
    pelo TQS (ESTRIB.LST «FCK = 300 KGF/CM2», de antes da mudança); a Cobertura em C40 pelo RELGER («fck = 400»).
    Padrão (D-1215 decidida: comparação e tela): Fundacao C30 = 300/10, Cobertura sem fck próprio (= edifício C40).
    Com `fck_vigas_por_planta=False`: todas em C40, aviso na Fundacao."""
    (pasta / "CRITESC.DAT").write_bytes(b"        400.000 Resist concr \xe0 compressao kgf/cm2\r\n")
    (pasta / "Fundacao" / "VIGAS").mkdir()
    (pasta / "Fundacao" / "VIGAS" / "ESTRIB.LST").write_bytes(b"  FCK = 300 KGF/CM2   FYK = 5000 KGF/CM2\r\n")
    (pasta / "Cobertura" / "VIGAS").mkdir()
    (pasta / "Cobertura" / "VIGAS" / "RELGER.LST").write_bytes(b"  fck = 400 kgf/cm2\r\n")
    e, avisos = importar(ler_pasta(pasta), 40.0)
    fund = next(p for p in e.pavimentos if p.nome == "Fundacao")
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    assert (fund.fck, cob.fck) == (pytest.approx(30.0), None)
    assert e.fck_do_pavimento(fund) == pytest.approx(30.0) and e.fck_do_pavimento(cob) == pytest.approx(40.0)
    assert any(a.startswith("Fundacao: vigas e lajes em C30") and "ESTRIB.LST" in a for a in avisos)
    e2, avisos2 = importar(ler_pasta(pasta), 40.0, fck_vigas_por_planta=False)
    assert all(p.fck is None for p in e2.pavimentos)
    assert any(a.startswith("Fundacao: o TQS dimensionou as vigas em C30") for a in avisos2)


def test_t10o2_protendida_com_o_fck_da_sua_planta(pasta):
    """A protendida no 02-SUPERIOR (C40) e o resto em C30: a classe das vigas protendidas é a da planta dela (40),
    não a do edifício (30)."""
    from estructo.modelo import Edificio, Pavimento, Viga
    from estructo.modelo.elementos import PROTENSAO_VIGA
    from estructo.tqs.edificio_pasta import fck_dos_protendidos_do_tqs
    e = Edificio("Ed", pavimentos=[Pavimento("01-TERREO", 0.0, 3.0), Pavimento("02-SUPERIOR", 3.0, 3.0)])
    e.fck = 30.0
    e.pavimentos[1].fck = 40.0
    e.pavimentos[0].vigas.append(Viga("V1"))
    e.pavimentos[1].vigas.append(Viga("V2", protensao=PROTENSAO_VIGA[1]))
    av = []
    fck_dos_protendidos_do_tqs(e, av)
    assert e.fck_vigas_protendidas == pytest.approx(40.0) and av == []
    e.pavimentos[0].vigas[0].protensao = PROTENSAO_VIGA[1]       # protendidas em C30 e C40: a maior, com aviso
    fck_dos_protendidos_do_tqs(e, av)
    assert e.fck_vigas_protendidas == pytest.approx(40.0) and "C30, C40" in av[0]
