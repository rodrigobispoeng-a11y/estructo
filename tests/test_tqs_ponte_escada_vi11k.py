"""VI.11k (D-3871): a escada inteira na ida ao TQS e no texto da planta.

Oráculo do formato: o LDF de uma escada em U do próprio TQS V26 (OBRA-4, material privado). Lido ali: no lance que chega à planta,
«INC comprimento_livre largura rebaixo_do_alto rebaixo_do_baixo planta 1 90» com o alto em y menor que o baixo; no que parte da de
baixo, na planta repetida, os rebaixos do meio ao pé-direito, ordem 0 e ângulo 270; o canto junto do pilar no nó dele; o outro num
nó «N» da viga; e o patamar com a borda da viga sem marca. Oráculo do conteúdo: `ler_ldf`, o leitor já conferido nas obras reais."""
import copy
import importlib
import json
import re
import sys
from pathlib import Path

import pytest

from estructo.tqs import ida
from estructo.tqs.ldf import ler_ldf
from tools.obra_padrao_escada_tqs import NOME, projeto_escada

PASTA = Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"
KN = 9.80665


def _modulo(nome):
    if str(PASTA) not in sys.path:
        sys.path.insert(0, str(PASTA))
    return importlib.import_module(nome)


@pytest.fixture(scope="module")
def dados():
    p = projeto_escada()
    return json.loads(json.dumps(ida.pacote(p.edificios[0], p, escada_inteira=True)))


def _tipo(dados):
    return next(p for p in dados["plantas"] if p["nome"] == "Tipo")


def _ldf_sem_escada(planta) -> str:
    """O LDF que o FXEXTME grava da planta sem a escada: os 15 pilares nos nós 1 a 15 e as vigas pelos pilares."""
    nos = {(x, y): i for i, (y, x) in enumerate(((y, x) for y in (0, 500, 900) for x in (0, 300, 800, 1300, 1600)), start=1)}
    eixos, secoes, lajes, dims = [], [], [], []
    for v in planta["vigas"]:
        (x0, y0), (x1, y1) = v["pontos"]
        passam = [n for (x, y), n in nos.items() if x0 <= x <= x1 and y0 <= y <= y1]
        eixos.append(f"  {v['nome']:<7s} EIXO" + "".join(f"  {f'{n}P{n}':<10s}" for n in passam))
        secoes.append(f"  {v['nome']:<6s} " + " ".join(f"S{k} 20.0/50.0" for k in range(1, len(passam))) + " VOL 1000.00 50000.00")
    for lj in planta["lajes"]:
        cantos = [nos[tuple(int(c) for c in q)] for q in lj["contorno"]]
        lajes.append(f"  {lj['nome']:<7s} GRE AREA 100000.00" + "".join(f"{n:6d}" for n in cantos) + " ANG 0.000")
        dims.append(f"  {lj['nome']:<6s} 12.000 LARM 2 2")
    cargas = "\n".join(f"CARGAS CASO {k}\n$\n$\tCargas em lajes\n$\n   L1      ADI    0.30\n$\n$\tCargas em pilares\n$\nFIM\n" for k in (1, 3, 4))
    return "\n".join([
        "DEFINE NLISTA", "PROJETO 0", "GEOMETRIA", "$", "$     Coordenadas de nós", "$",
        *(f"{n:10d} {x:23.6f},{y:14.6f}" for (x, y), n in nos.items()), "$", "$     Geometria de vigas", "$", *eixos, "$",
        "$     Geometria de pilares", "$", *(f"  P{n:<6d} {n}     CON" for n in nos.values()), "$", "$     Geometria de lajes", "$", *lajes, "FIM",
        "DIMENSOES", "$", "$     Dimensões de vigas", "$", *secoes, "$", "$     Dimensões de pilares", "$",
        *(f"  P{n:<6d} R 30.000/30.000  BASE 15.000000,15.000000" for n in nos.values()), "$", "$     Dimensões de lajes", "$", *dims, "FIM", "",
        cargas, "CAD/LAJES", "FIM", ""])


def _logicas(texto):
    return re.sub(r" -\n\s*", " ", texto).splitlines()


def _linha(texto, comeco):
    return " ".join(next(x for x in _logicas(texto) if x.split()[:len(comeco.split())] == comeco.split()).split())


def test_o_pacote_tira_o_piso_auxiliar_e_as_cargas_nas_pontas(dados):
    t = _tipo(dados)
    assert {v["nome"] for v in t["vigas"]} == {f"V{k}" for k in range(1, 9)}
    assert not [x for x in (*t["vigas"], *t["lajes"]) if x["nivel_auxiliar"]] and not t["cargas"]
    assert not [c for v in t["vigas"] for c in v["cargas"] if c.get("escada")]
    e = t["escadas_ldf"]
    assert [d["titulo"] for d in e["lances"]] == ["E1", "E2", "E3", "E4"] and [d["conjunto"] for d in e["lances"]] == [1, 1, 2, 2]
    # livre da face da V5 (y 5,10) ao patamar (7,60): 2,50 m; o do alto chega à planta e o do baixo parte da de baixo
    assert [(d["comprimento"], d["largura"], d["alto"], d["baixo"], d["angulo"]) for d in e["lances"][:2]] == [
        (250.0, 130.0, 170.0, 340.0, 270.0), (250.0, 130.0, 0.0, 170.0, 90.0)]
    assert [p["area"] for p in e["patamares"]] == [280 * 130, 280 * 120]
    assert {(n["viga"], *n["xy"]) for n in e["nos_em_viga"]} == {("V5", x, 500.0) for x in (140.0, 160.0, 1440.0, 1460.0)}


def test_sem_a_opcao_a_ida_continua_com_as_cargas_nas_pontas():
    p = projeto_escada()
    t = _tipo(ida.pacote(p.edificios[0], p))
    assert "escadas_ldf" not in t and [c for c in t["cargas"] if c.get("escada") == "E1"]


def test_o_texto_da_planta_segue_o_do_tqs(dados):
    en = _modulo("escadas_no_tqs")
    t = _tipo(dados)
    novo = en.completar_ldf(_ldf_sem_escada(t), t, 3)
    assert max(len(x) for x in novo.splitlines() if not x.startswith("$")) <= 78
    n = {(round(float(x)), round(float(y))): int(k) for k, x, y in re.findall(r"(?m)^\s*(\d+)\s+([\d.]+),\s*([\d.]+)$", novo)
         if (round(float(x)), round(float(y))) not in ((0, 900), (300, 900)) or int(k) > 15}         # as pontas da V901, no piso auxiliar
    assert _linha(novo, "V5 EIXO") == f"V5 EIXO 6P6 {n[140, 500]}N {n[160, 500]}N 7P7 8P8 9P9 {n[1440, 500]}N {n[1460, 500]}N 10P10"
    assert _linha(novo, "V5 S1") == "V5 " + " ".join(f"S{k} 20.0/50.0" for k in range(1, 9)) + " VOL 1000.00 50000.00"
    assert _linha(novo, "V901 EIXO") == f"V901 EIXO {n[0, 900]}P11 {n[300, 900]}P12" and _linha(novo, "V901 S1") == "V901 S1 20.0/40.0 PAX 1"
    assert _linha(novo, "L8002") .startswith(f"L8002 'E2' GRE LANCE 28.00 17.00 10 AREA 32500.00 INC 250.00 130.00 0.00 170.00 3 1 90.00 "
                                             f"{n[160, 500]} APO DFS 0.00 7 LIV DFS 0.00 ")
    baixo = _linha(novo, "L8001")
    assert "INC 250.00 130.00 170.00 340.00 3 0 270.00 6 APO DFS 340.00" in baixo and baixo.endswith("ANG 0.000 IDENTESC 'Escada-1'")
    patamar = _linha(novo, "L901 GRE")
    assert re.search(rf"PATAMAR AREA 36400.00 \d+ LIV \d+ LIV \d+ P12 {n[300, 900]} {n[0, 900]} P11 \d+ LIV ANG", patamar)
    # as lajes vizinhas da V5 recebem os nós; L1 é a do primeiro vão
    vizinha = next(lj for lj in ler_ldf(novo, KN).lajes if lj.nome == "L1")
    assert {n[140, 500], n[160, 500]} <= {v.no for v in vizinha.vertices}


def test_o_leitor_do_estructo_acha_a_escada_e_as_cargas(dados):
    en = _modulo("escadas_no_tqs")
    t = _tipo(dados)
    antes, depois = _ldf_sem_escada(t), en.completar_ldf(_ldf_sem_escada(t), t, 3)
    a, d = ler_ldf(antes, KN), ler_ldf(depois, KN)
    nomes = {lj.nome for lj in d.lajes} - {lj.nome for lj in a.lajes}
    assert nomes == {"L901", "L902", "L8001", "L8002", "L8003", "L8004"}
    # degraus (D-3872), à parte, nos casos com permanentes. São 9 pisos em 2,60 m: 8 de 28 cm e o último de 36. Degraus 0,17/2 × 2,60 = 0,2210 m²;
    # laje na inclinação de cada piso 0,15 × (8 × 0,32757 + 0,39812) = 0,4528; o TQS pesa 0,15 × 2,60 × 1,16989 = 0,4562. Falta 0,2176 m² (as dobras
    # da laje dão mais 0,0003) em 2,60 × 1,16989 = 3,0417 m: 0,0716 × 25 ÷ 9,80665 = 0,1826 tf/m²
    for k, valor, degraus in ((1, 0.4, 0.1826), (3, 0.1, 0.1826), (4, 0.3, None)):
        bloco = depois[depois.index(f"CARGAS CASO {k}\n"):].split("\nFIM")[0]
        achadas: dict[str, list[float]] = {}
        for x in bloco.splitlines():
            if " ADI " in x:
                achadas.setdefault(x.split()[0], []).append(float(x.split()[2]))
        assert achadas == {"L1": [0.3], **{n: [valor, degraus] if degraus and n.startswith("L8") else [valor] for n in nomes}}


def test_texto_sem_o_que_a_escada_precisa_para(dados):
    en = _modulo("escadas_no_tqs")
    t = _tipo(dados)
    with pytest.raises(ValueError, match="viga V5 fora do LDF"):
        en.completar_ldf(_ldf_sem_escada(t).replace("  V5 ", "  V99 "), t, 3)
    with pytest.raises(ValueError, match="4 seções para 3 trechos"):
        en.completar_ldf(re.sub(r"  9P9\s+10P10", "  10P10", _ldf_sem_escada(t), count=1), t, 3)


@pytest.mark.parametrize("muda, motivo", (
    (lambda t: setattr(t, "repeticoes", 1), "planta repetida"),
    (lambda t: setattr(t.escadas[1], "desnivel_fim", 0.5), "nenhuma ponta na cota"),
    (lambda t: t.vigas[-1].pontos.__setitem__(1, (2.0, 9.0)), "não está num pilar|não está no pilar"),
    (lambda t: setattr(t.lajes[-1], "rebaixo", 0.1), "não é laje maciça sem furo")))
def test_escada_fora_do_alcance_para_com_o_motivo(muda, motivo):
    p = projeto_escada()
    e = copy.deepcopy(p.edificios[0])
    muda(next(x for x in e.pavimentos if x.nome == "Tipo"))
    with pytest.raises(ValueError, match=motivo):
        ida.pacote(e, p, escada_inteira=True)


def test_pisos_auxiliares_entram_depois_da_extracao_de_todas(tmp_path):
    aq = _modulo("aco_no_tqs")
    passos = []

    def rodar(programa, pasta, entrada=None, saida=None):
        passos.append((programa.stem, pasta.name))
        if saida is None:
            (pasta / f"{pasta.name}.LDF").write_bytes(b"x")
        else:
            assert entrada.read() == b"x" + pasta.name.encode()
        return 0
    for n in ("A", "B"):
        (tmp_path / n).mkdir()

    def pisos():                                   # gravar o edifício pela API apaga o LDF das plantas (rodada EST-OP-ESCADA)
        passos.append("pisos")
        for n in ("A", "B"):
            (tmp_path / n / f"{n}.LDF").unlink()
    assert aq.formas(tmp_path, ["A", "B"], lambda p, t: t + p, tmp_path, rodar, pisos) is None
    assert passos == [("FXEXTME", "A"), ("FXEXTME", "B"), "pisos", ("FXFORMAS", "A"), ("FXFORMAS", "B")]


def test_o_plano_nao_repete_os_pisos_auxiliares(dados):
    mt = _modulo("montar_no_tqs")
    ops, _ = mt.plano(dados)
    assert not [op for op in ops if op[0] in ("pisos_auxiliares", "pax")]
    assert mt.nome_do_edificio(dados).startswith("EST-") and dados["edificio"]["nome"] == NOME


def test_o_modelpavx_ganha_os_pisos_so_na_planta_da_escada():
    """Formato do arquivo que o Modelador grava numa planta com piso auxiliar (conferido no TQS V26)."""
    en = _modulo("escadas_no_tqs")

    def pav(nome, inclinado, rebaixos):
        itens = "".join(f"      <CEdifPax>\n       <m_dfspiso>{r}</m_dfspiso>\n       <m_idrevit>0</m_idrevit>\n      </CEdifPax>\n" for r in rebaixos)
        return (f"   <CModelPavDad>\n    <m_nompav>{nome}</m_nompav>\n    <m_edifpaxlis>\n     <m_inclinado>{inclinado}</m_inclinado>\n"
                f"     <m_numdfspiso>{len(rebaixos)}</m_numdfspiso>\n     <m_dfspiso>\n{itens}     </m_dfspiso>\n    </m_edifpaxlis>\n"
                "    <m_itipolaj>0</m_itipolaj>\n   </CModelPavDad>\n")
    zero = "0.00000000000000e+000"
    antes = pav("Piso 1", 0, [zero]) + pav("Tipo", 0, [zero])
    assert en.pisos_no_modelpavx(antes, {"Tipo": [1.7]}) == pav("Piso 1", 0, [zero]) + pav("Tipo", 1, [zero, "1.70000000000000e+000"])
    with pytest.raises(ValueError, match="sem a planta Ático"):
        en.pisos_no_modelpavx(antes, {"Ático": [1.7]})
