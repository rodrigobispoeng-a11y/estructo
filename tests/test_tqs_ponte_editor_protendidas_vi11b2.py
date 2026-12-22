"""VI.11b2: partes do roteiro do Editor de Lajes Protendidas do TQS que não dependem do Windows."""
import importlib.util
from pathlib import Path

import pytest

ARQ = Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte" / "editor_protendidas.py"
_esp = importlib.util.spec_from_file_location("editor_protendidas", ARQ)
ep = importlib.util.module_from_spec(_esp)
_esp.loader.exec_module(ep)


@pytest.mark.parametrize("pasta, pode", [
    (r"C:\TQS\EST-OP-PROTENDIDAS-5\Tipo", True),
    (r"c:\tqs\est-op-protendidas-5\Tipo", True),
    (r"C:\TQS\OBRA\Tipo", False),
    (r"C:\TQS\OBRA\EST-COPIA", False),
    (r"C:\TQS\EST-X\..\OBRA\Tipo", False),
    (r"D:\EST-X\Tipo", False),
])
def test_so_grava_em_edificio_de_teste(pasta, pode):
    assert ep.edificio_permitido(pasta) is pode


def test_recusa_obra_antes_de_abrir_o_editor():
    with pytest.raises(ValueError):
        ep.EditorProtendidas(r"C:\TQS\OBRA\Tipo", 1)


def test_eixo_da_rpu_em_centimetros():
    assert ep.pontos_do_eixo([(0.0, 4.0), (24.0, 4.0)]) == [(0.0, 400.0), (2400.0, 400.0)]


def _montar():
    esp = importlib.util.spec_from_file_location("montar_no_tqs_vi11b2", ARQ.with_name("montar_no_tqs.py"))
    m = importlib.util.module_from_spec(esp)
    esp.loader.exec_module(m)
    return m


def test_pacote_leva_as_rpus_e_marca_so_o_pavimento_protendido():
    """Oráculo: as faixas do modelo em `tools/obra_padrao_prot_tqs.py` (docstring: 3 principais e 5 secundárias,
    cabos de 2 cordoalhas ø12,7, perda de 15 %, cobrimento do centro do cabo 3,5 cm)."""
    from estructo.tqs import ida
    from tools.obra_padrao_prot_tqs import projeto_protendidas
    projeto = projeto_protendidas(5)
    dados = ida.pacote(projeto.edificios[0], projeto)
    por_nome = {p["nome"]: p for p in dados["plantas"]}
    tipo = next(p for p in por_nome.values() if p.get("rpus"))
    assert [n for n, p in por_nome.items() if p.get("protendido")] == [tipo["nome"]]
    assert [r["direcao"] for r in tipo["rpus"]] == ["Principal"] * 3 + ["Secundária"] * 5
    r = tipo["rpus"][0]
    assert r["pontos"][0] == [0.0, 400.0] and r["pontos"][-1] == [2400.0, 400.0]
    assert (r["largura"], r["cordoalhas_por_cabo"], r["bitola"], r["perda_estimada"], r["cp_superior"],
            r["cp_inferior"]) == (660.0, 2, 12.7, 15.0, 3.5, 3.5)
    ops, _ = _montar().plano(dados)
    i = [p["nome"] for p in dados["plantas"]].index(tipo["nome"])
    assert [op for op in ops if op[0] == "protendido"] == [("protendido", i, tipo["nome"])]


def test_rpu_ja_lancada_e_direcao():
    h = {"nome": "RPU 1", "pontos": [[0.0, 400.0], [2400.0, 400.0]]}
    v = {"nome": "RPU 4", "pontos": [[400.0, 0.0], [400.0, 1600.0]]}
    gravada = [((0.0, 70.0), (2400.0, 70.0), (2400.0, 730.0), (0.0, 730.0))]       # lida do TQS em 22/12/2026
    assert ep.ja_lancada(h, gravada) and not ep.ja_lancada(v, gravada)
    assert ep.vertical(v) and not ep.vertical(h)


def test_avisa_so_o_que_difere_do_padrao_do_editor():
    r = {"nome": "RPU 1", "cabos": 0, "cordoalhas_por_cabo": 4, "bitola": 12.7, "perda_estimada": 15.0}
    assert ep.fora_do_padrao(r) == ["RPU 1: cordoalhas_por_cabo 4 (o editor usa 2)"]


def test_toda_opcao_do_modelo_tem_botao_no_editor():
    from estructo.modelo import protensao_lajes as pl
    for campo, opcoes in (("borda_esquerda", pl.BORDAS), ("alinhamento", pl.ALINHAMENTOS),
                          ("ancoragem", pl.ANCORAGENS)):
        assert all((campo, o) in ep.BOTOES_RPU for o in opcoes)


def test_v6_e_v7_da_cobertura_vao_marcadas_para_o_vpro():
    from types import SimpleNamespace

    from estructo.tqs import ida
    from tools.obra_padrao_prot_tqs import projeto_protendidas
    projeto = projeto_protendidas(5)
    m = _montar()
    ops, _ = m.plano(ida.pacote(projeto.edificios[0], projeto))
    assert [(op[1], op[2]) for op in ops if op[0] == "viga_protendida"] == [("Cobertura", "V6"), ("Cobertura", "V7")]
    viga = SimpleNamespace(beamDetailing=SimpleNamespace(prestressed=0, vproInterface=0))
    montador = m.Montador(None, None)
    montador._viga_protendida(viga, ("viga_protendida", "Cobertura", "V6"))
    assert (viga.beamDetailing.prestressed, viga.beamDetailing.vproInterface) == (1, 1)


def test_modelo_vi_vai_ao_tqs_como_modelo_vi():
    from estructo.tqs import ida
    from tools.obra_padrao_prot_tqs import projeto_protendidas
    m = _montar()
    for vi in (False, True):
        projeto = projeto_protendidas(5, modelo_vi=vi)
        analise = m.analise_do_pacote(ida.pacote(projeto.edificios[0], projeto)) or {}
        assert bool(analise.get("modelo_vi")) is vi
