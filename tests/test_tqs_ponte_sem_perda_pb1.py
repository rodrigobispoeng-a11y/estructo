"""PB.1: critérios e cargas sem perda na ida ao TQS (pedido do Eng. Rodrigo de 05/12/2026: «ponte completa nos dois
sentidos, sem perda de dados e informações»).

Oráculos à mão (unidades do Modelador do TQS: cm e tf; 1 tf = 9,80665 kN, D-17):
- Cobrimentos, NBR 6118:2023 tabela 7.2 (concreto armado, CAA III): laje 35 mm, viga/pilar 40 mm, elementos em contato
  com o solo 40 mm; nota d: pilar junto à fundação no mínimo 45 mm. O usuário fixou a laje em 30 mm → 3,0 cm.
- fck dos pilares por piso: Fundação (1 piso, nº 0) C40, Tipo (2 repetições, pisos 1 e 2) C40, Cobertura (piso 3) C30:
  grupos C40 até o piso 2 e C30 até o piso 3 → base C30 (o de cima) e uma variação (C40 até o piso 2).
- Casos do usuário na ordem do edifício: «Paredes» (permanente) → caso de grelha 5; «Jardim» (variável, ψ 0,7/0,6/0,4)
  → caso 6. Medido no TQS V26.8.42 na rodada PB.1 (05/12/2026, EST-TESTE-SEM-PERDA): o TQS numera 1 = total, 2 = peso
  próprio, 3 = permanentes, 4 = acidentais e os adicionais depois (D-1111). A hipótese anterior (casos 2 e 3) pôs as
  cargas no peso próprio e nos permanentes do TQS e quebrou o processamento: o requisito mudou pela medição.
- Carga pontual C1: FZ 10 tf e MX 2 tf·m permanentes → caso 1 (FZ) e componente MX no caso 1.
- Reservatório de 1000 L: peso = 10 kN/m³ × 1 m³ = 10 kN (NBR 6120:2019, tabela 1) = 1,019716 tf; a resultante da carga
  por área no polígono (pressão × área do polígono) tem de dar esse peso.
- Cobertura: retângulo 2 × 3 m com 0,5 tf/m² permanente (4,903325 kN/m²) → carga por área de 0,5 tf/m² em 4 vértices.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from estructo.modelo.casos_carga import CasoCarga
from estructo.modelo.elementos import CargaAplicada, CargaCobertura, CargaPontual, CargaReservatorio
from estructo.tqs import ida
from tests.test_tqs_ida import edificio_exemplo

G = 9.80665
RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("montar_no_tqs", RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py")
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)


def _edificio():
    e = edificio_exemplo()
    e.caa = "III"
    e.cobrimentos_usuario = {"laje": 30.0}
    fund, tipo, cob = e.pavimentos
    fund.fck_pilares = tipo.fck_pilares = 40.0
    cob.fck_pilares = 30.0
    jardim = CasoCarga("Jardim", "Variável", psi=(0.7, 0.6, 0.4))
    e.casos_carga.append(jardim)
    laje = tipo.lajes[0]
    laje.cargas.append(CargaAplicada("Variável", 0.3 * G, caso=jardim.id, regiao=[(0, 0), (2, 0), (2, 1), (0, 1)]))
    tipo.cargas_pontuais[0].permanente = [0, 0, 10 * G, 2 * G, 0]
    cob.cargas_cobertura.append(CargaCobertura("CB1", pontos=[(0, 0), (2, 0), (2, 3), (0, 3)], permanente=0.5 * G))
    cob.cargas_reservatorio.append(CargaReservatorio("RS1", pontos=[(1.0, 1.0)], capacidade=1000.0, diametro=1.16))
    return e


def test_ida_leva_caa_de_projeto_cobrimentos_e_psi_dos_casos():
    d = ida.pacote(_edificio())
    ed = d["edificio"]
    assert ed["caa_projeto"] == "III"
    assert ed["cobrimentos"] == {"laje": 3.0, "viga/pilar": 4.0, "em contato com o solo": 4.0,
                                 "pilar junto à fundação": 4.5}
    assert d["casos"][3] == {"nome": "Jardim", "natureza": "Variável", "psi": [0.7, 0.6, 0.4]}
    assert d["casos"][2]["psi"] is None


def test_materiais_com_variacao_dos_pilares_por_piso():
    d = ida.pacote(_edificio())
    assert mt.variacoes_fck_pilares(d) == (30.0, ((40.0, 2),))
    ops, _ = mt.plano(d)
    mat = next(op for op in ops if op[0] == "materiais")
    assert mat[1:6] == (30.0, 30.0, ((40.0, 2),), 30.0, "III")
    assert dict(mat[6])["laje"] == 3.0
    # sem variação: só a base
    e = edificio_exemplo()
    assert mt.variacoes_fck_pilares(ida.pacote(e)) == (35.0, ())


def test_casos_do_usuario_em_casos_de_grelha_proprios():
    d = ida.pacote(_edificio())
    assert mt.casos_de_grelha(d) == {"G": 1, "Q": 1, "Paredes": 5, "Jardim": 6}
    ops, _ = mt.plano(d)
    assert [op for op in ops if op[0] == "caso"] == [("caso", 5, "Paredes", False, None),
                                                   ("caso", 6, "Jardim", True, (0.7, 0.6, 0.4))]
    laje = next(op for op in ops if op[0] == "laje")
    assert laje[8:10] == (pytest.approx(2.0), pytest.approx(1.5))           # só G e Q no caso 1
    assert laje[11] == (("", 5, pytest.approx(0.5), 0.0),)                  # Paredes no caso 5, permanente


def test_momentos_da_pontual_e_cargas_por_area_em_regiao_cobertura_e_reservatorio():
    ops, avisos = mt.plano(ida.pacote(_edificio()))
    assert not any("só a FZ" in a or "região não lançada" in a for a in avisos)
    conc = next(op for op in ops if op[0] == "carga_concentrada")
    assert conc[3:5] == (pytest.approx(10.0), 0.0)
    assert conc[5] == (("MX", 1, pytest.approx(2.0), 0.0),)
    areas = {op[6]: op for op in ops if op[0] == "carga_area"}
    regiao = next(op for op in ops if op[0] == "carga_area" and op[1] == "Tipo")
    assert regiao[3:5] == (0.0, 0.0) and regiao[5] == (("", 6, 0.0, pytest.approx(0.3)),)     # Jardim, variável
    assert regiao[2] == ((0.0, 0.0), (200.0, 0.0), (200.0, 100.0), (0.0, 100.0))
    cb = areas["CB1"]
    assert cb[1] == "Cobertura" and cb[3] == pytest.approx(0.5) and len(cb[2]) == 4
    rs = areas["RS1"]
    pol = [(x / 100.0, y / 100.0) for x, y in rs[2]]
    area = abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pol, pol[1:] + pol[:1]))) / 2.0
    assert rs[3] * area == pytest.approx(10.0 / G, rel=1e-6)                 # resultante = peso da água, 1,0197 tf
    assert all(abs(((x - 1.0) ** 2 + (y - 1.0) ** 2) ** 0.5 - 0.58) < 1e-6 for x, y in pol)


def test_nada_de_cobertura_ou_reservatorio_no_aviso_de_fora_da_fatia():
    d = ida.pacote(_edificio())
    assert not any("cargas cobertura" in a or "cargas reservatorio" in a for a in d["avisos"])


def test_carga_por_area_fora_de_laje_fica_no_aviso():
    """D-1115: no TQS a carga por área só vai à laje. A Cobertura do exemplo não tem laje: CB1 e RS1 ficam 100 % fora
    e são avisadas; a região da L1 do Tipo (0..2 × 0..1 m, dentro do U) não é. Com uma laje de 4 × 4 m sob as duas, o
    aviso some."""
    from estructo.modelo.elementos import Laje
    e = _edificio()
    texto = " | ".join(ida.pacote(e)["avisos"])
    assert "Cobertura, CB1: 100% da carga por área fora de laje" in texto
    assert "Cobertura, RS1: 100% da carga por área fora de laje" in texto
    assert "Tipo, carga por área" not in texto
    e.pavimentos[2].lajes.append(Laje("L1", contorno=[(0, 0), (4, 0), (4, 4), (0, 4)], espessura=0.10))
    assert not any("fora de laje" in a for a in ida.pacote(e)["avisos"])


def test_caso_do_usuario_com_nome_repetido_e_avisado():
    e = edificio_exemplo()
    e.casos_carga.append(CasoCarga("G", "Permanente"))
    assert any("«G» repetido" in a for a in ida.pacote(e)["avisos"])


def test_carga_por_area_com_mais_de_duas_casas_e_avisada():
    """D-1110: a pressão do reservatório de 1000 L (≈ 0,97 tf/m²) não é redonda em centésimos."""
    _, avisos = mt.plano(ida.pacote(_edificio()))
    assert any("RS1: carga G" in a and "D-1110" in a for a in avisos)


class _Cargas:
    """`TQSBuild.Loads` falso: guarda os casos criados; o PERM e o ACID do modelo padrão têm γf e ψ conhecidos."""

    def __init__(self):
        self.criados, self.definidos = [], {}
        self.base = {"PERM": ("Permanentes", 0, 1, 0, 1, 1.0, 1, 1.4, 0.0, 0.0, 0.0, 1, 1, 0),
                     "ACID": ("Acidentais", 1, 1, 1, 0, 0.0, 1, 1.4, 0.5, 0.4, 0.3, 1, 1, 0)}

    def GetLoad(self, prefixo):
        return self.definidos.get(prefixo) or self.base[prefixo]

    def CreateLoad(self, prefixo):
        self.criados.append(prefixo)
        return 0

    def SetLoad(self, prefixo, *args):
        self.definidos[prefixo] = args
        return 0


def test_montador_cria_casos_adicionais_com_gamaf_do_tqs_e_psi_do_estructo():
    cargas = _Cargas()
    ed = SimpleNamespace(loads=cargas)
    B = SimpleNamespace(PREFIXOPERM="PERM", PREFIXOACID="ACID")
    m = mt.Montador(B, None, log=lambda s: None)
    m._caso(ed, ("caso", 5, "Paredes", False, None))
    m._caso(ed, ("caso", 6, "Jardim", True, (0.7, 0.6, 0.4)))
    assert cargas.criados == ["EST5", "EST6"]
    # título, grupo (0 perm., 1 acid.), viga de transição, reduzida, MULAXI, γf, γf desf., ψ0..ψ2, pavimento, casos,
    # caso adicional
    assert cargas.definidos["EST5"] == ("Paredes", 0, 1, 0, 1, 1.0, 1, 1.4, 0.0, 0.0, 0.0, 1, 1, 1)
    assert cargas.definidos["EST6"] == ("Jardim", 1, 1, 1, 0, 0.0, 1, 1.4, 0.7, 0.6, 0.4, 1, 1, 1)


class _Registro:
    def __init__(self, log, nome):
        object.__setattr__(self, "_log", log)
        object.__setattr__(self, "_nome", nome)

    def __getattr__(self, k):
        return _Registro(self._log, f"{self._nome}.{k}")

    def __setattr__(self, k, v):
        self._log.append((f"{self._nome}.{k}", "=", v))

    def __call__(self, *a):
        self._log.append((self._nome, a))
        return self


def test_montador_materiais_e_cobrimentos():
    log: list = []
    ed = _Registro(log, "ed")
    m = mt.Montador(SimpleNamespace(), None, log=lambda s: None)
    ops, _ = mt.plano(ida.pacote(_edificio()))
    m._materiais(ed, next(op for op in ops if op[0] == "materiais"))
    assert ("ed.materials.beamConcreteStrength", "=", "C30") in log
    assert ("ed.materials.columnConcreteStrength", "=", "C30") in log
    assert ("ed.materials.columnConcreteVariantions", "=", 1) in log
    assert ("ed.materials.SetColumnConcreteVariantion", (0, "C40", 2)) in log
    assert ("ed.materials.environmentalClass", "=", 2) in log                # CAA III = 2 (manual 9.7: 0..3)
    assert ("ed.covers.slabLowerCover", "=", 3.0) in log and ("ed.covers.slabUpperCover", "=", 3.0) in log
    assert ("ed.covers.beamCover", "=", 4.0) in log and ("ed.covers.columnCover", "=", 4.0) in log
    assert ("ed.covers.foundationCover", "=", 4.0) in log
    assert ("ed.covers.columnSoilCover", "=", 4.5) in log                   # pilar junto à fundação (rodada PB.1)


def test_montador_zera_os_casos_de_grelha_entre_elementos():
    """Os dados atuais do TQS ficam de um lançamento para o outro: o caso 5 da laje não pode vazar para a viga; os
    casos 2 a 4 do TQS (peso próprio, permanentes, acidentais) não são tocados."""
    log: list = []
    M = SimpleNamespace(TPLOAD_CARVIG=0, TPLOAD_CARLAJ=1, TPLOAD_FORCFX=2, TPLOAD_FORCFY=3, TPLOAD_FORCFZ=4,
                        TPLOAD_FORCMX=5, TPLOAD_FORCMY=6, TPLOAD_CARLIN=12, TPLOAD_CARARE=13)
    m = mt.Montador(None, M, log=lambda s: None)
    m.casos_grelha = (1, 5)
    f = _Registro(log, "f")
    m._carga(f, M.TPLOAD_CARLAJ, 2.0, 1.5, (("", 5, 0.5, 0.0),))
    m._carga(f, M.TPLOAD_CARVIG, 1.0, 0.0, ())
    cham = [c for c in log if len(c) == 2]
    assert ("f.current.floorLoadData.GetLoad.SetMainLoad", (5, 0.5)) in cham
    assert not [c for c in cham if c[0].endswith("SetMainLoad") and c[1][0] in (2, 3, 4)]
    depois = cham[cham.index(("f.current.floorLoadData.GetLoad", (0,))):]
    assert ("f.current.floorLoadData.GetLoad.SetMainLoad", (5, 0.0)) in depois
    # concentrada: as cinco componentes zeradas ou definidas, MX no caso 1
    log.clear()
    m._carga(f, M.TPLOAD_FORCFZ, 10.0, 0.0, (("MX", 1, 2.0, 0.0),), componentes=tuple(m.COMPONENTES))
    tipos = [c[1][0] for c in log if c[0] == "f.current.floorLoadData.GetLoad"]
    assert sorted(tipos) == [2, 3, 4, 5, 6]
    assert ("f.current.floorLoadData.GetLoad.SetMainLoad", (1, 2.0)) in [c for c in log if len(c) == 2]


def test_edificio_de_teste_sem_perda_para_a_rodada():
    """EST-TESTE-SEM-PERDA (`tools.edificio_teste_tqs --sem-perda`): os dados que a rodada do PB.1 confere no TQS."""
    import json
    from tools.edificio_teste_tqs import projeto_teste
    pj = projeto_teste(sem_perda=True)
    d = ida.pacote(pj.edificios[0], pj)
    ops, _ = mt.plano(json.loads(json.dumps(d)))
    assert mt.nome_do_edificio(d) == "EST-TESTE-SEM-PERDA"
    assert [op[2] for op in ops if op[0] == "caso"] == ["Paredes", "Jardim"]
    mat = next(op for op in ops if op[0] == "materiais")
    assert mat[2:4] == (30.0, ((40.0, 3),)) and mat[5] == "III"     # Fundação 0, Piso 1–3 = pisos 1–3
    assert mat[1] == 35.0                                            # vigas/lajes C35: CAA III no TQS (rodada PB.1)
    assert not [a for a in d["avisos"] if "recusa gravar" in a]
    c1 = next(op for op in ops if op[0] == "carga_concentrada")
    assert dict((comp, g) for comp, _, g, _ in c1[5]) == pytest.approx({"FX": 0.2, "FY": 0.3, "MX": 0.5, "MY": 0.4})
    # PB.2: as fundações do teste
    assert [op[2] for op in ops if op[0] == "fundacao"] == ["S1", "S2", "B1", "B2"]
    assert any(op[0] == "viga" and op[2] == "VA1" for op in ops)


def test_caa_iii_com_vigas_e_lajes_abaixo_de_c35_e_avisada():
    """Rodada PB.1 no TQS V26.8.42: CAA III com vigas e lajes em C30 → o SaveAs do TQS devolve erro."""
    e = _edificio()
    e.caa, e.fck = "III", 30.0
    assert any("recusa gravar" in a and "C35" in a for a in ida.pacote(e)["avisos"])
    e.fck = 35.0
    for p in e.pavimentos:
        p.fck = None
    assert not [a for a in ida.pacote(e)["avisos"] if "recusa gravar" in a]
