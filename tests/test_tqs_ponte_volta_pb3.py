"""PB.3: critérios lidos pela API do TQS (`tools/tqs_ponte/ler_do_tqs.py`) e aplicados ao edifício importado
(`estructo.tqs.volta`).

Prova pedida pela ponte sem perda (pedido do Eng. Rodrigo de 05/12/2026): a ida grava os critérios num TQS simulado
(o mesmo `Montador` que roda na máquina do TQS, sobre um objeto que guarda o que foi gravado como o TQSBuild guarda),
a volta lê desse TQS simulado e aplica num edifício sem os critérios: o resultado tem de ser o edifício de partida.

Oráculos à mão (edifício do `test_tqs_ponte_sem_perda_pb1._edificio`):
- fck efetivo dos pilares por planta: Fundação C40, Tipo (2 repetições) C40, Cobertura C30 (o TQS guarda base C30 e uma
  variação C40 até o piso 2; pisos 0, 1–2 e 3);
- CAA III; cobrimento da laje do usuário 30 mm; os outros, os nominais da tabela 7.2 (viga/pilar 40, solo 40, pilar
  junto à fundação 45 mm), não viram cobrimento do usuário;
- caso «Paredes» permanente sem ψ próprio; «Jardim» variável com ψ (0,7; 0,6; 0,4);
- vento V0 30 m/s, S1 1,0, categoria IV, classe B, S3 1,0, casos a 0° (Ca 1,0) e 90° (Ca 1,3) com excentricidade 7,5 %:
  no TQS são 4 casos (+e e −e por ângulo, D-367), que voltam como 2.
"""
from __future__ import annotations

import copy
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from estructo.modelo.vento import CasoVento, Vento
from estructo.tqs import ida, volta
from tests.test_tqs_ponte_sem_perda_pb1 import _edificio

RAIZ = Path(__file__).resolve().parents[1]


def _modulo(nome):
    spec = importlib.util.spec_from_file_location(nome, RAIZ / "tools" / "tqs_ponte" / f"{nome}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


mt = _modulo("montar_no_tqs")
lt = _modulo("ler_do_tqs")
B = SimpleNamespace(PREFIXOPERM="PERM", PREFIXOACID="ACID", PORTICO_HORVER=3)


class _Materiais:
    def __init__(self):
        self.beamConcreteStrength = self.columnConcreteStrength = self.foundationConcreteStrength = "C25"
        self.environmentalClass = 1
        self._var, self._plantas = [], {}

    @property
    def columnConcreteVariantions(self):
        return len(self._var)

    @columnConcreteVariantions.setter
    def columnConcreteVariantions(self, n):
        self._var = (self._var + [("C25", 0)] * n)[:n]

    def SetColumnConcreteVariantion(self, i, s, ate):
        self._var[i] = (s, ate)

    def GetColumnConcreteVariantion(self, i):
        return self._var[i]

    def SetFloorPlanConcreteStrength(self, i, s):
        self._plantas[i] = s

    def GetFloorPlanConcreteStrength(self, i):
        return self._plantas.get(i, "")


class _Cargas:
    def __init__(self):
        self.casos = {"PERM": ("Permanentes", 0, 1, 0, 1, 1.0, 1, 1.4, 0.0, 0.0, 0.0, 1, 1, 0),
                      "ACID": ("Acidentais", 1, 1, 1, 0, 0.0, 1, 1.4, 0.5, 0.4, 0.3, 1, 1, 0)}
        self.adicionais: list[str] = []
        self.outOfPlumbCases = 2
        self.windloads = _Vento()

    def GetLoad(self, p):
        return self.casos[p]

    def CreateLoad(self, p):
        self.adicionais.append(p)
        return 0

    def SetLoad(self, p, *a):
        # TQSBuild.Loads: SetLoad recebe 14 valores (o último, icasadi); GetLoad devolve 13 e o istat (0 = ok)
        self.casos[p] = (*a[:13], 0)
        return 0

    def GetLoadInexistente(self):
        return ("lixo", 0, 0, 0, 0, 0.0, 0, 0.0, 0.0, 0.0, 0.0, 0, 0, 1)

    def GetAdditionalCasesNumber(self):
        return len(self.adicionais)

    def GetAadditionalCasePrefix(self, i):
        return self.adicionais[i]


class _Vento:
    def __init__(self):
        self.par = (0.0, 1.0, 4, 1.0, 1, 0)
        self.casos: dict[int, list] = {}
        self.exc: dict[int, list] = {}

    def GetWindLoadParametersNBR(self):
        return self.par

    def SetWindLoadParametersNBR(self, *a):
        self.par = a

    def SetWindLoadCase(self, i, ca, ang, icti, cti):
        self.casos[i] = (ca, ang, icti, cti)

    def GetWindLoadCase(self, i):
        return self.casos[i]

    def InitWindEccentricity(self, i):
        self.exc[i] = []

    def AddWindEccentricity(self, i, *a):
        self.exc[i].append(a)

    def GetWindEccentricityNumber(self, i):
        return len(self.exc.get(i, ()))

    def GetWindEccentricity(self, i, j):
        return self.exc[i][j]


class _Plantas:
    def __init__(self, plantas):
        self.p = plantas

    @property
    def floorsPlanNumber(self):
        return len(self.p)

    def GetName(self, i):
        return self.p[i][1]

    def GetFloorHeight(self, i):
        return self.p[i][2]

    def GetClass(self, i):
        return self.p[i][3]

    def GetRepetition(self, i):
        return self.p[i][4]


def _tqs_simulado(e, vento: dict | None):
    """O TQS depois da ida (só os critérios): o Montador grava, o objeto guarda."""
    d = ida.pacote(e)
    ops, _ = mt.plano(d)
    plantas = [op for op in ops if op[0] == "planta"]
    ed = SimpleNamespace(materials=_Materiais(), covers=SimpleNamespace(), loads=_Cargas(),
                         floorsplan=_Plantas(plantas), model=SimpleNamespace(structuralModel=3, secondOrderEfect=0))
    for c in mt.Montador.COBRIMENTOS_TQS.values():
        for campo in c:
            setattr(ed.covers, campo, 2.5)
    m = mt.Montador(B, None, log=lambda s: None)
    for i, op in enumerate(plantas):
        if op[5]:
            ed.materials.SetFloorPlanConcreteStrength(i, f"C{op[5]:g}")
    m._analise(ed, {"vento": vento, "acoes_horizontais": True, "p_delta": "nunca"})
    m._materiais(ed, next(op for op in ops if op[0] == "materiais"))
    for op in ops:
        if op[0] == "caso":
            m._caso(ed, op)
    return ed


VENTO = {"v0": 30.0, "s1": 1.0, "categoria": "IV", "classe": "B", "s3": 1.0, "excentricidade": 7.5,
         "casos": [{"angulo": 0.0, "ca": 1.0, "cota_inicial": None}, {"angulo": 90.0, "ca": 1.3, "cota_inicial": None}]}


def _sem_criterios(e):
    n = copy.deepcopy(e)
    n.fck, n.fck_pilares, n.fck_fundacoes, n.caa, n.cobrimentos_usuario = 25.0, 25.0, 25.0, "II", {}
    for p in n.pavimentos:
        p.fck = p.fck_pilares = None
    n.casos_carga = []
    n.vento = Vento()
    return n


def test_leitura_pela_api_em_numeros():
    e = _edificio()
    lido = lt.ler(_tqs_simulado(e, VENTO), B)
    assert lido["formato"] == "estructo-volta-tqs"
    m = lido["materiais"]
    assert (m["fck_vigas_lajes"], m["fck_pilares"], m["variacoes_pilares"], m["caa"]) == (30.0, 30.0, [[40.0, 2]], "III")
    assert lido["cobrimentos"]["slabLowerCover"] == 3.0 and lido["cobrimentos"]["columnSoilCover"] == 4.5
    assert [c["angulo"] for c in lido["vento"]["casos"]] == [0.0, 0.0, 90.0, 90.0]
    assert lido["vento"]["casos"][1]["excentricidades"][0][3] == -7.5
    jardim = next(c for c in lido["casos"] if c["titulo"] == "Jardim")
    assert jardim["grupo"] == "acidental" and jardim["psi"] == [0.7, 0.6, 0.4] and jardim["adicional"]
    assert [p["nome"] for p in lido["plantas"]] == ["Fundação", "Tipo", "Cobertura"]
    assert lido["modelo"] == {"estrutural": "IV", "segunda_ordem": "gama_z"} and lido["desaprumo"] == {"casos": 2}


def test_ida_e_volta_dos_criterios_sem_perda():
    e = _edificio()
    e.vento = Vento(v0=30.0, s1=1.0, categoria="IV", classe="B", s3=1.0, excentricidade=7.5,
                    casos=[CasoVento(0.0, ca=1.0), CasoVento(math.pi / 2, ca=1.3)])
    lido = lt.ler(_tqs_simulado(e, VENTO), B)
    n = _sem_criterios(e)
    avisos = volta.aplicar(n, lido)
    assert n.fck == e.fck and n.fck_fundacoes == e.fck_fundacoes
    assert [n.fck_do_pavimento(p, pilares=True) for p in n.pavimentos] == [40.0, 40.0, 30.0]
    assert [e.fck_do_pavimento(p, pilares=True) for p in e.pavimentos] == [40.0, 40.0, 30.0]
    assert n.caa_projeto == "III"
    assert n.cobrimentos_usuario == {"laje": 30.0}
    assert ida.cobrimentos(n) == ida.cobrimentos(e)
    assert [(c.nome, c.natureza, c.psi) for c in n.casos_carga] == [
        ("Paredes", "Permanente", None), ("Jardim", "Variável", (0.7, 0.6, 0.4))]
    v = n.vento
    assert (v.v0, v.s1, v.categoria, v.classe, v.s3, v.excentricidade) == (30.0, 1.0, "IV", "B", 1.0, 7.5)
    assert [(round(math.degrees(c.angulo), 6), c.ca) for c in v.casos] == [(0.0, 1.0), (90.0, 1.3)]
    assert any("desaprumo: 2" in a for a in avisos)
    assert any("caso «Jardim» do TQS criado" in a for a in avisos)


def test_volta_avisa_o_que_o_estructo_nao_guarda():
    e = _edificio()
    lido = lt.ler(_tqs_simulado(e, None), B)
    lido["cobrimentos"]["beamCover"], lido["cobrimentos"]["columnCover"] = 3.0, 3.5
    lido["modelo"]["estrutural"] = lt.MODELO[4]                   # o leitor traduz o inteiro do TQS: 4 = «V»
    n = _sem_criterios(e)
    avisos = volta.aplicar(n, lido)
    assert any("cobrimento «viga/pilar» diferente no TQS" in a and "fica o maior, 3.5" in a for a in avisos)
    assert n.cobrimentos_usuario["viga/pilar"] == 35.0
    assert any("modelo estrutural V" in a for a in avisos) and n.modelo_estrutural == "IV"
    assert any("TQS sem vento" in a for a in avisos)
    with pytest.raises(ValueError):
        volta.aplicar(n, {"formato": "outro"})


def test_importacao_procura_o_volta_pelo_nome_da_pasta(tmp_path):
    import json
    arq = volta.arquivo_de("EST-X", tmp_path)
    arq.write_text(json.dumps({"formato": volta.FORMATO, "materiais": {"caa": "IV"}}), encoding="utf-8")
    assert volta.ler("EST-X", tmp_path)["materiais"]["caa"] == "IV"
    assert volta.ler("EST-Y", tmp_path) is None


def test_fck_por_piso_com_repeticoes_diferentes_avisa():
    """Tipo com 2 repetições (pisos 1 e 2): variação C40 só até o piso 1 → as repetições divergem; fica a primeira."""
    e = _edificio()
    n = _sem_criterios(e)
    av = volta.aplicar(n, {"formato": volta.FORMATO, "materiais": {"fck_pilares": 30.0,
                                                                     "variacoes_pilares": [[40.0, 1]]}})
    assert [n.fck_do_pavimento(p, pilares=True) for p in n.pavimentos] == [40.0, 40.0, 30.0]
    assert any("Tipo: pilares com fck C40, C30" in a for a in av)


def test_prefixo_inexistente_no_tqs_nao_vira_caso():
    """GetLoad do TQS devolve istat ≠ 0 (e lixo) para prefixo que não existe: não vira caso."""
    c = _Cargas()
    c.casos["ADI9"] = c.GetLoadInexistente()
    assert lt._caso(c, "ADI9") is None and lt._caso(c, "PERM")["titulo"] == "Permanentes"


def test_plantas_do_tqs_casadas_pelo_nome_e_nao_pela_ordem_do_estructo():
    """Importação sem a planta Fundação (sem LDF): o piso 0 do TQS (Fundação) não tem par; a variação C40 até o
    piso 2 vale para o Tipo (pisos 1–2) e a Cobertura (piso 3) fica C30 — e não C40, como sairia contando os pisos
    pelos pavimentos do Estructo. Nome com caixa diferente («TIPO») casa."""
    e = _edificio()
    n = _sem_criterios(e)
    n.pavimentos = n.pavimentos[1:]
    n.pavimentos[0].nome = "TIPO"
    plantas = [{"nome": "Fundação", "repeticoes": 1}, {"nome": "Tipo", "repeticoes": 2, "fck": 35.0},
               {"nome": "Cobertura", "repeticoes": 1}]
    av = volta.aplicar(n, {"formato": volta.FORMATO, "plantas": plantas,
                           "materiais": {"fck_vigas_lajes": 30.0, "fck_pilares": 30.0,
                                         "variacoes_pilares": [[40.0, 2]]}})
    assert [n.fck_do_pavimento(p, pilares=True) for p in n.pavimentos] == [40.0, 30.0]
    assert n.pavimentos[0].fck == 35.0
    assert any("plantas do TQS sem pavimento de mesmo nome no Estructo: Fundação" in a for a in av)


def test_volta_mais_antigo_que_o_processamento_e_ignorado(tmp_path):
    import json
    import os
    arq = volta.arquivo_de("EST-Z", tmp_path)
    arq.write_text(json.dumps({"formato": volta.FORMATO}), encoding="utf-8")
    os.utime(arq, (1000.0, 1000.0))
    avisos: list[str] = []
    assert volta.ler("EST-Z", tmp_path, mais_novo_que=5000.0, avisos=avisos) is None
    assert any("anteriores ao último processamento" in a for a in avisos)
    assert volta.ler("EST-Z", tmp_path, mais_novo_que=900.0) is not None


def test_caso_variavel_sem_psi_proprio_volta_sem_psi():
    e = _edificio()
    e.casos_carga[1].psi = None                   # «Jardim» sem ψ próprio: a ida grava o ψ do ACID do TQS
    n = _sem_criterios(e)
    volta.aplicar(n, lt.ler(_tqs_simulado(e, None), B))
    assert [(c.nome, c.psi) for c in n.casos_carga] == [("Paredes", None), ("Jardim", None)]
