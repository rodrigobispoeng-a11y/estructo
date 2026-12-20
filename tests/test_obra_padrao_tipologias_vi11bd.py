"""VI.11b1 e VI.11d1: modelos-padrão de protendidas (tools/obra_padrao_prot_tqs.py) e de transição
(tools/obra_padrao_trans_tqs.py), na versão curta (5 tipos) e na alta (25 tipos), e a ida deles ao TQS.

Confere só a ENTRADA: que os modelos têm os casos pedidos pelo Eng. Rodrigo em 20/12/2026 («lajes protendidas, vigas
protendidas, vigas de transição, pilares com seção rotacionada em determinados pavimentos, pilar nascendo em laje no
modelo VI» e «uma versão de múltiplos pavimentos (25 pavimentos tipo)») e que o pacote de ida os leva ao TQS só com os
avisos esperados. A comparação dos resultados fica no placar (`tools/validar_obra.py`), contra o TQS."""
import math
import tempfile
from pathlib import Path

import pytest

from estructo.modelo import AVISO, validar
from estructo.modelo.elementos import viga_protendida
from estructo.modelo.protensao_lajes import posicao_das_rpus
from estructo.tqs import ida
from tools.obra_padrao_comum import argumentos, empilhar, grupos_tipo, lado_pela_carga, poligono_girado
from tools.obra_padrao_prot_tqs import projeto_protendidas
from tools.obra_padrao_trans_tqs import projeto_transicao


def _ida(proj):
    with tempfile.TemporaryDirectory() as d:
        return ida.gravar(proj.edificios[0], Path(d) / "ida.json", proj)


def _sem_erro(proj):
    return [p.mensagem for p in validar(proj) if p.severidade != AVISO]


# --- peças comuns ---------------------------------------------------------------------------------------------------

def test_grupos_tipo_somam_os_tipos_e_quebram_acima_de_10():
    assert grupos_tipo(5) == [("Tipo", 5)]
    assert grupos_tipo(25) == [("Tipo 1", 9), ("Tipo 2", 8), ("Tipo 3", 8)]
    assert sum(r for _, r in grupos_tipo(25)) == 25


def test_empilhar_cotas_pelas_repeticoes():
    pavs = empilhar([("Fundação", 1, "Fundação"), ("Tipo", 5, "Tipo"), ("Cobertura", 1, "Cobertura")])
    # Tipo de 3,00 a 15,00 (5 repetições a cada 3 m); Cobertura 3 m acima da última repetição
    assert [(p.cota, p.pe_direito, p.repeticoes) for p in pavs] == [(0.0, 0.0, 1), (3.0, 3.0, 5), (18.0, 3.0, 1)]


def test_lado_pela_carga_a_mao():
    # 300 tf, b = 30 cm, C30: σ = 0,85·30/1,4 + 0,015·420 = 18,2143 + 6,3 = 24,5143 MPa;
    # Ac = 1,2·1,4·300·9,80665/1000/24,5143 = 0,20162 m²; h = 0,20162/0,30 = 0,672 → 0,70 m
    assert lado_pela_carga(300.0, 0.30, 0.30, 30.0) == pytest.approx(0.70)
    assert lado_pela_carga(10.0, 0.30, 0.30, 30.0) == pytest.approx(0.30)       # o mínimo


def test_poligono_girado_e_retangulo_com_os_lados():
    pts = poligono_girado(0.30, 0.60, 90.0)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    assert max(xs) - min(xs) == pytest.approx(0.60) and max(ys) - min(ys) == pytest.approx(0.30)


def test_argumentos():
    assert argumentos(["x"]) == (5, [])
    assert argumentos(["x", "--tipos", "25", "saida.estr"]) == (25, ["saida.estr"])


# --- transição (VI.11d1) ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tipos", [5, 25])
def test_transicao_tem_os_casos_pedidos(tipos):
    proj = projeto_transicao(tipos)
    e = proj.edificios[0]
    assert _sem_erro(proj) == []
    assert e.modelo_estrutural == "VI"
    assert sum(p.repeticoes for p in e.pavimentos if p.nome.startswith("Tipo")) == tipos
    pav = {p.id: p for p in e.pavimentos}
    pil = {p.nome: p for p in e.pilares}
    # vigas de transição: P2 e P4 nascem na V1 da Transição
    for n in ("P2", "P4", "P20"):
        assert pil[n].nasce_em == "Viga" and pav[pil[n].nasce_pavimento_id].nome == "Transição"
    # D-2400: o P20 nasce no meio do vão x 18–24 da V5 (nó de uma viga só) e leva a V9 das plantas de cima
    assert (pil["P20"].x, pil["P20"].y) == (21.0, 6.0)
    for pv in e.pavimentos:
        if pv.nome not in ("Fundação", "Transição", "Ático"):
            v9 = next(v for v in pv.vigas if v.nome == "V9")
            assert [tuple(pt) for pt in v9.pontos] == [(21.0, 0.0), (21.0, 12.0)]
            assert not any(min(c[0] for c in lj.contorno) < 21.0 < max(c[0] for c in lj.contorno) for lj in pv.lajes)
    # pilar nascendo em laje: os 4 do Ático, na Cobertura
    atico = [p for p in e.pilares if p.nasce_em == "Laje"]
    assert len(atico) == 4 and {pav[p.nasce_pavimento_id].nome for p in atico} == {"Cobertura"}
    # seção girada só em algumas plantas
    def graus(p, lc):
        (x0, y0), (x1, y1) = lc.poligono[0], lc.poligono[1]
        return round(math.degrees(math.atan2(y1 - y0, x1 - x0))) % 180
    giros = {pav[lc.pavimento_id].nome: graus(pil["P8"], lc) for lc in pil["P8"].lances}
    assert giros["Transição"] == 0 and giros["Piso 2"] == 0 and giros["Cobertura"] == 45
    assert {g for n, g in giros.items() if n.startswith("Tipo")} == {90}


@pytest.mark.parametrize("tipos", [5, 25])
def test_transicao_ida_leva_tudo(tipos):
    proj = projeto_transicao(tipos)
    dados = _ida(proj)
    # só o aviso do bloco sob o pilar «Poligonal» (a caixa é a própria seção de 0° do 1º lance, D-1116)
    assert all("não alinhado com o elemento vai pela caixa" in a for a in dados["avisos"]), dados["avisos"]
    assert dados["edificio"]["modelo_estrutural"] == "VI"
    pil = {p["nome"]: p for p in dados["pilares"]}
    angulos = {lc["planta"]: lc["angulo"] for lc in pil["P3"]["lances"]}
    assert angulos["Piso 2"] % 180 == 0 and angulos["Cobertura"] == pytest.approx(30.0)
    assert {pil[f"P{k}"]["nasce_em"] for k in (16, 17, 18, 19)} == {"Laje"}
    assert pil["P2"]["nasce_em"] == "Viga"


# --- protendidas (VI.11b1) -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tipos", [5, 25])
def test_protendidas_tem_os_casos_pedidos(tipos):
    proj = projeto_protendidas(tipos)
    e = proj.edificios[0]
    assert _sem_erro(proj) == []
    tipos_pavs = [p for p in e.pavimentos if p.nome.startswith("Tipo")]
    assert sum(p.repeticoes for p in tipos_pavs) == tipos
    for pav in tipos_pavs:
        assert pav.protendido and len(pav.lajes) == 1 and pav.lajes[0].espessura == pytest.approx(0.20)
        assert {v.nome for v in pav.vigas} == {"V1", "V2", "V3", "V4"}          # laje lisa: só as bordas
        assert [r.direcao for r in pav.rpus].count("Principal") == 3
        assert [r.direcao for r in pav.rpus].count("Secundária") == 5
        assert posicao_das_rpus(pav, e) == []                  # dentro da laje e sem sobreposição (D-1275)
    cob = e.pavimentos[-1]
    assert sorted(v.nome for v in cob.vigas if viga_protendida(v)) == ["V6", "V7"]
    # salão sem pilares internos na Cobertura
    assert {p.nome for p in e.pilares if p.morre_pavimento_id != cob.id} == {"P6", "P7"}


@pytest.mark.parametrize("tipos", [5, 25])
def test_protendidas_ida_so_deixa_as_rpus(tipos):
    dados = _ida(projeto_protendidas(tipos))
    assert dados["avisos"] and all("rpus fora desta fatia da ida" in a for a in dados["avisos"]), dados["avisos"]


# --- ponte: modelo VI no edifício do TQS (VI.11d2) -------------------------------------------------------------------

def test_ponte_pede_o_modelo_vi_e_o_montador_grava(tmp_path):
    import sys
    from types import SimpleNamespace
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
    import montar_no_tqs as mt
    from tests.test_tqs_montar import _Gravador, _plano
    assert mt.analise_do_pacote(_ida(projeto_transicao(5)))["modelo_vi"] is True
    assert not (mt.analise_do_pacote(_ida(projeto_protendidas(5))) or {}).get("modelo_vi")
    for modelo_iv in (True, False):                       # vale com os critérios de comparação e com --limpos
        log: list = []
        raiz = tmp_path / f"TQS{modelo_iv}"
        raiz.mkdir()
        ed = _Gravador(log, "ed")
        B = SimpleNamespace(BuildingRoot=lambda r=raiz: str(r), Building=lambda nomodelo="": ed, PORTICO_HORVER=3)
        ops, _ = _plano()
        m = mt.Montador(B, SimpleNamespace(), log=lambda s: None, modelo_iv=modelo_iv)
        m.edificio("EST-VI", "", [op for op in ops if op[0] == "planta"], {"modelo_vi": True})
        assert ("ed.model.structuralModel", "=", mt.MODELO_VI) in log
        assert ("ed.model.structuralModel", "=", 3) not in log
