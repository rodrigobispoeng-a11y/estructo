"""D-1625: pilar tirante do TQS na importação, na ida e na volta da ponte.

Achado da OBRA-9 (reconstrução pela ponte EST-OBRA9-R2 × original, 10/12/2026): o LDF da original tem, na planta em que
o pilar nasce e na de cima, «P201 4 NAS TIRANTE NDETALHAR» e «P201 3 MOR TIRANTE NDETALHAR», com a V201 apoiada no
P201 («4P201», sem o R de «recebe») e a V301 recebendo o P201 («3RP201»). A importação não lia o «TIRANTE»: o P201 virava
pilar comprimido, a ida o mandava ao TQS com `columnModel` 0, a V201 passava a receber o P201 («4RP201») e a V301 a se
apoiar nele («3P201»); a carga da V201 descia em vez de subir e o P206 perdia a tração (−132,8 → −5,8 kN).

Oráculos à mão:
- as palavras do LDF depois da situação → `Pilar.trabalho` (TIRANTE medido na OBRA-9; COMPAT da PB.8b, D-1252);
- «NDETALHAR» → `Pilar.detalhar` falso, salvo na escora e no tirante, em que o TQS grava a palavra sozinho (rodada
  EST-D1620-MODOS, 10/12/2026: modo 3 «ESCORA NDETALHAR», modo 4 «TIRANTE NDETALHAR», com a ida mandando detalhar);
- palavras dos 5 modos medidas na mesma rodada: nada, TRACAO, COMPAT, ESCORA, TIRANTE;
- a constante do TQSModel (tqs-3.0.23, lida no pacote em 10/12/2026): COMPRESSAO 0, TRACAO 1, COMPAT 2, ESCORA 3,
  TIRANTE 4; cada um dos 5 modos do Estructo vai para o seu número."""
import copy
import sys
from pathlib import Path

import pytest
from types import SimpleNamespace

from estructo.modelo import Criterio, Projeto
from estructo.modelo.elementos import TRABALHO_PILAR
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402

TF = 9.80665
# formato da OBRA-9 (sem nomes): o P201 nasce na V201 da planta de baixo e morre na V301 da de cima
BAIXO = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 800.0, 0.0
  V201 EIXO 1P1 2P201 3P3
  P1 1 NAS
  P3 3 NAS
  P201 2 NAS TIRANTE NDETALHAR
FIM
DIMENSOES
  V201 S1 14.0/40.0
  P1 R 20.000/20.000 BASE 10.000000,10.000000
  P3 R 20.000/20.000 BASE 10.000000,10.000000
  P201 R 14.000/30.000 ANG 90.000 BASE 7.000000,15.000000
FIM
"""
CIMA = (BAIXO.replace("V201 EIXO 1P1 2P201 3P3", "V301 EIXO 1P1 2RP201 3P3").replace("V201 S1", "V301 S1")
        .replace("P1 1 NAS", "P1 1 MOR").replace("P3 3 NAS", "P3 3 MOR")
        .replace("P201 2 NAS TIRANTE NDETALHAR", "P201 2 MOR TIRANTE NDETALHAR"))


def _edificio(baixo=BAIXO, cima=CIMA):
    e, _ = edificio_de_ldf("T", [PlantaTQS("Baixo", "Outro", 0.0, 3.0, ler_ldf(baixo, TF)),
                                 PlantaTQS("Cima", "Outro", 3.0, 3.0, ler_ldf(cima, TF))], 30.0)
    return e


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def test_importacao_le_tirante_e_nao_detalhar():
    e = _edificio()
    p201 = _pilar(e, "P201")
    assert p201.trabalho == "Só tração (tirante)"
    assert p201.detalhar is True            # NDETALHAR automático do TQS no tirante
    e = _edificio(BAIXO.replace("TIRANTE ", ""), CIMA.replace("TIRANTE ", ""))
    assert _pilar(e, "P201").trabalho == "Compressão" and _pilar(e, "P201").detalhar is False
    p1 = _pilar(e, "P1")
    assert p1.trabalho == "Compressão" and p1.detalhar is True


@pytest.mark.parametrize("palavra, trabalho", [("TIRANTE", "Só tração (tirante)"), ("COMPAT", "Compatibilização"),
                                               ("TRACAO", "Tração e compressão"), ("ESCORA", "Só compressão (escora)")])
def test_cada_palavra_do_ldf_vira_o_seu_trabalho(palavra, trabalho):
    e = _edificio(BAIXO.replace("TIRANTE NDETALHAR", palavra), CIMA.replace("TIRANTE NDETALHAR", palavra))
    assert _pilar(e, "P201").trabalho == trabalho
    assert _pilar(e, "P201").detalhar is True


def test_ida_e_plano_gravam_columnmodel_4():
    pac = ida.pacote(_edificio())
    p = next(p for p in pac["pilares"] if p["nome"] == "P201")
    assert p["trabalho"] == "Só tração (tirante)" and "detalhar" not in p
    ops, _ = mt.plano(pac)
    op = next(o for o in ops if o[0] == "pilar" and o[2] == "P201")
    assert op[12] == "Só tração (tirante)"


@pytest.mark.parametrize("trabalho, numero", [("Compressão", 0), ("Tração e compressão", 1), ("Compatibilização", 2),
                                              ("Só compressão (escora)", 3), ("Só tração (tirante)", 4)])
def test_cada_trabalho_vai_ao_numero_do_tqs(trabalho, numero):
    assert set(mt.COLUMNUSE_TQS) == set(TRABALHO_PILAR)
    assert mt.COLUMNUSE_NUMERO[mt.COLUMNUSE_TQS[trabalho]] == numero


def test_volta_traz_o_tirante_marcado_no_tqs():
    e = _edificio(BAIXO.replace(" TIRANTE", ""), CIMA.replace(" TIRANTE", ""))
    base = ida.pacote(e)
    assert ao.planejar(e, base, copy.deepcopy(base), e).vazia
    tqs = copy.deepcopy(base)
    next(p for p in tqs["pilares"] if p["nome"] == "P201")["trabalho"] = "Só tração (tirante)"
    at = ao.planejar(e, base, tqs, e)
    depois = {getattr(x.depois, "nome", ""): x.depois for x in at.diferenca.alterados}
    assert depois["P201"].trabalho == "Só tração (tirante)"


def test_tirante_ou_escora_liga_o_p_delta_na_montagem():
    """D-1626 (rodada EST-OBRA9-R3): o FXEXTME recusa tirante e escora sem P-Δ; com um deles a análise vai com P-Δ,
    mesmo com o critério do Estructo em γz. Sem tirante nem escora, a análise do pacote passa intacta."""
    pac = ida.pacote(_edificio())
    pac["analise"] = {"p_delta": "nunca"}
    assert mt.analise_do_pacote(pac) == {"p_delta": "nunca", "tirante_ou_escora": True}
    pac2 = ida.pacote(_edificio(BAIXO.replace("TIRANTE", "COMPAT"), CIMA.replace("TIRANTE", "COMPAT")))
    pac2["analise"] = {"p_delta": "nunca"}
    assert mt.analise_do_pacote(pac2) == {"p_delta": "nunca"}
    gravado = {}
    ed = type("Ed", (), {})()
    ed.model = type("Mo", (), {})()
    ed.loads = type("Lo", (), {})()
    vento = type("Ve", (), {"GetWindLoadParametersNBR": lambda self: (0, 0, 0, 0, 0, 0),
                            "SetWindLoadParametersNBR": lambda self, *a: gravado.setdefault("vento", a)})()
    ed.loads.windloads = vento
    m = mt.Montador.__new__(mt.Montador)
    m.log = lambda *_: None
    m._analise(ed, mt.analise_do_pacote(pac))
    assert ed.model.secondOrderEfect == 1
    m._analise(ed, mt.analise_do_pacote(pac2))
    assert ed.model.secondOrderEfect == 0


def test_viga_que_recebe_pilar_vai_ao_tqs_como_transicao_inteira():
    """D-1624 (rodada D-1623 na OBRA-9): o TQS V26 «pela geometria» só enrijece o vão em que o pilar nasce; o V22 da obra
    de origem enrijece a viga inteira. Com o critério «Viga inteira», que a importação de uma obra do V22 traz (D-2994),
    a ida marca `transicao` 1 na viga em que o pilar nasce; com «só o vão» (padrão) ela vai pela geometria. No
    tirante, na viga em que ele morre (a V301 que «recebe» o P201, «3RP201») e não na de baixo, pendurada (a original não
    a enrijecia, rodada EST-OBRA9-R3F); o plano grava em
    `BeamBond.transferGirder`; «Nunca» vai como 2. Planta «Fundo» embaixo para o P201 nascer na V201, não no solo."""
    fundo = """GEOMETRIA
 1 0.0, 0.0
 3 800.0, 0.0
  V101 EIXO 1P1 3P3
  P1 1 NAS
  P3 3 NAS
FIM
DIMENSOES
  V101 S1 14.0/40.0
  P1 R 20.000/20.000 BASE 10.000000,10.000000
  P3 R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""
    baixo = BAIXO.replace("P1 1 NAS", "P1 1 CON").replace("P3 3 NAS", "P3 3 CON")

    def ed(trab_baixo, trab_cima):
        e, _ = edificio_de_ldf("T", [PlantaTQS("Fundo", "Outro", -3.0, 3.0, ler_ldf(fundo, TF)),
                                     PlantaTQS("Baixo", "Outro", 0.0, 3.0, ler_ldf(trab_baixo, TF)),
                                     PlantaTQS("Cima", "Outro", 3.0, 3.0, ler_ldf(trab_cima, TF))], 30.0)
        return e
    e = ed(baixo.replace(" TIRANTE NDETALHAR", ""), CIMA.replace(" TIRANTE NDETALHAR", ""))
    assert _pilar(e, "P201").nasce_em == "Viga"
    assert all("transicao" not in v for pl in ida.pacote(e)["plantas"] for v in pl["vigas"])       # D-2994: só o vão
    v22 = Projeto(edificios=[e], criterios=[Criterio("portico_transicao_extensao", "Viga inteira", "edifício", e.id)])
    vigas = {v["nome"]: v for pl in ida.pacote(e, v22)["plantas"] for v in pl["vigas"]}
    assert vigas["V201"].get("transicao") == 1 and "transicao" not in vigas["V301"]
    assert "transicao" not in vigas["V101"]
    e = ed(baixo, CIMA)              # P201 tirante: a V301, que o segura, sim; a V201, pendurada, não (rodada R3F)
    pac = ida.pacote(e)
    vigas = {v["nome"]: v for pl in pac["plantas"] for v in pl["vigas"]}
    assert "transicao" not in vigas["V201"] and vigas["V301"].get("transicao") == 1
    ops, _ = mt.plano(pac)
    assert ("viga_transicao", "Cima", "V301", 1) in ops
    next(v for v in e.pavimentos[1].vigas if v.nome == "V201").transicao = "Sempre"
    assert {v["nome"]: v for pl in ida.pacote(e)["plantas"] for v in pl["vigas"]}["V201"].get("transicao") == 1
    next(v for v in e.pavimentos[1].vigas if v.nome == "V201").transicao = "Nunca"
    ops, _ = mt.plano(ida.pacote(e))
    assert ("viga_transicao", "Baixo", "V201", 2) in ops
    viga = SimpleNamespace(beamBond=SimpleNamespace(transferGirder=0))
    m = mt.Montador.__new__(mt.Montador)
    m.log = lambda *_: None
    m._viga_transicao(viga, ("viga_transicao", "Baixo", "V201", 1))
    assert viga.beamBond.transferGirder == 1
