"""P.6d4 [validação]: caso comparativo da punção do Estructo com o CalcPunc (o app), nas tolerâncias da família.

Oráculo independente: o próprio CalcPunc (repositório rodrigobispoeng-a11y/calcpunc, commit fd8ae06), com cada pilar
digitado no app como o engenheiro faria (cm, tf, altura útil «pelo cobrimento e pelas bitolas», a regra do app) e
rodado à parte pelo `tools/puncao/comparativo_calcpunc.py` (29/11/2026). O que o app devolveu (entrada, resultado,
memorial em texto, detalhamento e o DXF do botão «DXF do pilar», 1:25) está em `tests/dados/puncao_calcpunc/` e não se
ajusta para o Estructo passar. Os casos C1 a C9 são a calculadora isolada do Estructo (m, kN) digitada à parte; M1 a
M3 são pilares da laje lisa 3 × 3 do modelo (`test_puncao_do_modelo.caso`, 3 kN/m²) com a `Entrada` que o modelo
montou.

Tolerâncias (seção 10 de `docs/desenho/REFERENCIA-SAPATACALC.md`, D-149, aceitas em 13/11/2026; D-494): números do
cálculo relativos 1e-9 (o mesmo código), posições, quantidades e comprimentos exatos, geometria ±0,1 cm, posição dos
textos, fonte, camadas e tabela de aço não comparadas. Camadas da comparação: ver `puncao.comparativo_calcpunc`.
"""
from __future__ import annotations

import gzip
import io
import json
from pathlib import Path

import ezdxf
import pytest

from estructo.aplicacoes import puncao_desenho as pd
from estructo.desenho import comparar_dxf as cmp
from estructo.desenho import dxf_documento as dx
from estructo.modelo import Criterio
from estructo.puncao import calculadora as cl
from estructo.puncao import comparativo_calcpunc as cc
from estructo.puncao import do_modelo as dm
from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import detalhamento as cdt
from estructo.puncao.calcpunc import exportar_dxf as cdx
from estructo.puncao.calcpunc import relatorio_texto as rl

# oráculos escritos com a altura útil da camada real (antes da D-3020)
pytestmark = pytest.mark.usefixtures("puncao_altura_util_camadas")

DADOS = Path(__file__).parent / "dados" / "puncao_calcpunc"
ORACULO = json.loads(gzip.decompress((DADOS / "calcpunc.json.gz").read_bytes()).decode("utf-8"))
CASOS = {c["id"]: c for c in ORACULO["casos"]}
ESCALA = ORACULO["escala"]
CALCULADORA = [k for k in CASOS if "estructo" in CASOS[k]]
TODOS = list(CASOS)


def _dxf_do_app(id_):
    return ezdxf.read(io.StringIO(gzip.decompress((DADOS / f"{id_}.dxf.gz").read_bytes()).decode("utf-8")))


def _dados(c) -> cl.DadosPuncaoIsolada:
    k = dict(c["estructo"])
    k["carregamentos"] = [cl.CarregamentoPuncao(**x) for x in k["carregamentos"]]
    k["furos"] = [tuple(f) for f in k.get("furos", [])]
    return cl.DadosPuncaoIsolada(**k)


@pytest.fixture(scope="module")
def pilares():
    """O pilar de cada caso como o Estructo calcula: a calculadora isolada (C*) ou a `Entrada` do modelo (M*)."""
    saida = {}
    for id_, c in CASOS.items():
        if "estructo" in c:
            pp = cl.calcular(_dados(c))
        else:
            e = cc.entrada_de_json(c["calcpunc"]["entrada"])
            pp = dm.PuncaoPilar(id_, e.pilar.nome, "", "", c["modelo"]["posicao"], (0.0, 0.0), e, [])
            pp.resultado = calc.calcular(e)
            pp.detalhamento = cdt.detalhar(pp.resultado)
        saida[id_] = pp
    return saida


def test_origem_e_casos():
    assert ORACULO["origem"] == "calcpunc fd8ae06" and ESCALA == 25
    assert len(CALCULADORA) == 9 and len(TODOS) == 12
    # todos pedem armadura: o comparativo cobre o detalhamento (fechado, pente, stud; L, circular, abertura; modelo)
    estilos = {CASOS[k]["calcpunc"]["detalhamento"]["estilo"] for k in TODOS}
    assert estilos == {"fechado", "pente", "studs"}
    # o colapso progressivo (19.5.4) verificado no C9, com a positiva informada
    assert CASOS["C9-colapso"]["calcpunc"]["resultado"]["colapso"]["as_det"] is not None


@pytest.mark.parametrize("id_", CALCULADORA)
def test_calculadora_monta_a_mesma_entrada_que_o_app(id_, pilares):
    """Pilar, laje (d pela regra do app), cargas em tf (Fk, Mxk, Myk), armadura e critérios iguais aos que o app montou
    com o pilar digitado nele."""
    app = CASOS[id_]["calcpunc"]["entrada"]
    nosso = cc.para_json(pilares[id_].entrada)
    assert cc.diferencas_numericas(app, nosso) == []


@pytest.mark.parametrize("id_", TODOS)
def test_motor_da_o_mesmo_resultado_e_memorial(id_, pilares):
    """Camada A: contornos, tensões, τRd1/τRd2/τRd3, armadura, colapso e o memorial em texto do app."""
    app = CASOS[id_]["calcpunc"]
    pp = pilares[id_]
    assert cc.diferencas_numericas(app["resultado"], cc.resultado_json(pp.resultado)) == []
    assert rl.relatorio(pp.resultado) == app["relatorio"]


@pytest.mark.parametrize("id_", TODOS)
def test_detalhamento_igual_ao_do_app(id_, pilares):
    """Camada A: linhas, s0, sr, alinhamentos, peças e posições (marca, bitola, quantidade, trechos) do app."""
    app = CASOS[id_]["calcpunc"]["detalhamento"]
    det = pilares[id_].detalhamento
    assert cc.diferencas_numericas(app, cc.para_json(det)) == []
    # a relação de ferros do documento: as posições do app, exatas
    oraculo = [(int(p["nome"][1:]), p["phi"],
                p["quantidade"] * p["n_pernas"] if p["forma"] == cdt.F_TRILHO else p["quantidade"],
                round(p["segmentos"][0] if p["forma"] == cdt.F_TRILHO else _comprimento(p)))
               for p in app["posicoes"]]
    assert pd.posicoes(det) == oraculo


def _comprimento(p) -> float:
    """O C de uma posição (cm), como `detalhamento.Posicao.comprimento` do app, pelos trechos gravados."""
    return cdt.Posicao(p["nome"], p["forma"], p["phi"], p["quantidade"], p["n_pernas"], p["segmentos"],
                       p["rotulo"]).comprimento


@pytest.mark.parametrize("id_", TODOS)
def test_dxf_do_motor_sem_as_opcoes_e_o_dxf_do_app(id_, pilares):
    """Camada A: o desenho do motor portado, com as opções do Estructo desligadas, gravado pelo exportador portado, é o
    DXF do app entidade a entidade (coordenadas a 0,001 cm). Única diferença: o título com 4 mm no papel (regra de
    todo detalhe de armadura, Eng. Rodrigo, 27/11/2026); no app ele tem 1,6 × 2 mm = 3,2 mm."""
    pp = pilares[id_]
    nosso = ezdxf.read(io.StringIO(cdx.dxf_bytes([cdt.desenho(pp.resultado, pp.detalhamento, ESCALA, False)])
                                   .decode("utf-8")))
    so_app, so_nosso = cc.diferencas_dxf(_dxf_do_app(id_), nosso)
    titulo = f"ARMADURA DE PUNÇÃO – {pp.entrada.pilar.nome}"
    t = 0.2 * ESCALA                                                    # 2 mm no papel, em cm
    assert [(x[2], x[5]) for x in so_app] == [(titulo, 1.6 * t)]
    assert [(x[2], x[5]) for x in so_nosso] == [(titulo, 2.0 * t)]
    assert so_app[0][:5] + so_app[0][6:] == so_nosso[0][:5] + so_nosso[0][6:]       # mesmo lugar e alinhamento


def _documento_em_dxf(pp, tmp_path):
    doc = pd.documento(pp, ESCALA)
    caminho = tmp_path / "puncao.dxf"
    dx.exportar(doc, caminho, unidade="cm")
    return doc, ezdxf.readfile(caminho)


@pytest.mark.parametrize("id_", TODOS)
def test_documento_guarda_o_desenho_sem_perda(id_, pilares, tmp_path):
    """Camada B: o documento do editor exportado (cm) é o desenho do motor com as opções do Estructo, ±0,1 cm:
    mesma geometria (os traços do estribo tracejado juntados de volta), mesmos textos e mesmas cotas."""
    pp = pilares[id_]
    res, det = pp.resultado, pp.detalhamento
    des = pd._separar_titulo_e_notas(pd.desenho_do_app(res, det, ESCALA), res, det)
    ref = ezdxf.read(io.StringIO(cdx.dxf_bytes([des]).decode("utf-8")))
    for e in ref.modelspace().query("TEXT"):           # a Romans não tem o travessão: o documento grava «-»
        e.dxf.text = pd._romans(e.dxf.text)
    doc, nosso = _documento_em_dxf(pp, tmp_path)
    for e in nosso.modelspace().query("TEXT"):         # o Estructo grava «Ø», o exportador do app «%%c»
        e.dxf.text = e.dxf.text.replace("Ø", "%%c")
    t = 0.2 * ESCALA
    camadas_ferro = {dx.nome_da_camada(doc, n) for n in (2, 3)}
    cc.juntar_tracos(nosso.modelspace(), camadas_ferro, t)
    cc.juntar_tracos(ref.modelspace(), {cdt.ARMADURA, cdt.PORTA}, t)
    camadas = tuple(c for c in pd.NIVEL_DA_CAMADA if c != pd.CAMADA_NOTAS)
    niveis = tuple(sorted({n for c, (n, _, _) in pd.NIVEL_DA_CAMADA.items() if c != pd.CAMADA_NOTAS}))
    r = cmp.comparar(ref, nosso, camadas_app=camadas, niveis=niveis)
    assert r.ok, r.texto()


@pytest.mark.parametrize("id_", TODOS)
def test_detalhe_do_estructo_e_o_do_app_nas_regras_do_escritorio(id_, pilares, tmp_path):
    """Camada C: o detalhe que o Estructo emite contra o DXF do app. Ferros da planta, pilar e croquis iguais (±0,1
    cm); a mesma quantidade de cada posição nas chamadas; cotas iguais tirando a largura do estribo em planta (fica no
    croqui) e as cotas de espaçamento a mais nas faixas de canto (regras do Eng. Rodrigo, 22/11/2026)."""
    pp = pilares[id_]
    doc, nosso = _documento_em_dxf(pp, tmp_path)
    camadas = _camadas(doc)
    r = cc.comparar_detalhe(_dxf_do_app(id_), nosso, camadas, pp.detalhamento, 0.2 * ESCALA)
    assert r.ok, r.texto()


# ---------------------------------------------------------------- a comparação pega o que deveria pegar


def test_comparacao_acusa_numero_e_texto_diferentes():
    assert cc.diferencas_numericas({"a": 1.0, "b": [1, 2]}, {"a": 1.0 + 1e-12, "b": [1, 2]}) == []
    assert cc.diferencas_numericas({"a": 1.0}, {"a": 1.0001}) == [".a: app 1.0, Estructo 1.0001"]
    assert cc.diferencas_numericas({"a": "x"}, {"a": "y"}) == [".a: app 'x', Estructo 'y'"]
    assert cc.diferencas_numericas({"a": [1]}, {"a": [1, 2]}) == [".a: 1 itens no app, 2 no Estructo"]
    assert cc.diferencas_numericas({"a": 1}, {}) == [".a: só no app"]
    # campo só do Estructo (U e T) não conta, a não ser que se peça
    assert cc.diferencas_numericas({}, {"secao": None}) == []
    assert cc.diferencas_numericas({}, {"secao": None}, so_do_app=False) == [".secao: só no Estructo"]


def test_juntar_tracos_refaz_a_linha_e_nao_junta_linhas_afastadas():
    d = ezdxf.new()
    m = d.modelspace()
    for x0, x1 in ((0, 3), (4.5, 7.5), (9, 12)):                 # tracejado de 0 a 12 com vão de 1,5
        m.add_line((x0, 5), (x1, 5), dxfattribs={"layer": "F"})
    m.add_line((40, 5), (52, 5), dxfattribs={"layer": "F"})       # outra peça na mesma reta, 28 cm adiante
    m.add_line((0, 0), (0, 12), dxfattribs={"layer": "F"})        # perpendicular: fica
    assert cc.juntar_tracos(m, {"F"}, 5.0) == 3
    linhas = sorted((round(e.dxf.start[0], 6), round(e.dxf.end[0], 6), round(e.dxf.start[1], 6))
                    for e in m.query("LINE"))
    assert linhas == [(0.0, 0.0, 0.0), (0.0, 12.0, 5.0), (40.0, 52.0, 5.0)]


def test_forma_do_croqui_nao_depende_da_posicao_nem_do_giro():
    u = [(0, 10), (0, 0), (30, 0), (30, 10)]
    girado = [(100 + 0.7071 * x - 0.7071 * y, 50 + 0.7071 * x + 0.7071 * y) for x, y in u]
    espelhado = [(-x, y) for x, y in u]
    for outra in (girado, u[::-1], espelhado):
        assert cc.mesma_forma(cc.forma(u), cc.forma(outra))
    assert not cc.mesma_forma(cc.forma(u), cc.forma([(0, 10), (0, 0), (30.2, 0), (30.2, 10)]))
    assert not cc.mesma_forma(cc.forma(u), cc.forma([(0, 10), (0, 0), (30, 0), (32, 10)]))


def test_chamadas_somam_a_mesma_posicao_e_juntam_a_segunda_linha():
    app = ["6x8 N1 %%c8 C/11 C=60", "6x8 N1 %%c8 C/11 C=60", "4x6 N2 %%c8 C/11 C=106", "(porta-estribo)", "29"]
    nosso = ["12x8 N1 Ø8 C/11", "C=60", "4x6 N2 Ø8 C/11", "C=106", "N1", "N1"]
    assert cc.chamadas(app) == cc.chamadas(nosso) == {"N1 Ø8 C/11 C=60": 96, "N2 Ø8 C/11 C=106": 24}
    assert cc.chamadas(["24 T1 - 4 conectores Ø10 h=13"]) == {"T1 - 4 conectores Ø10 h=13": 24}


def test_detalhe_com_um_ferro_mexido_reprova(pilares, tmp_path):
    """A camada C não é cega: um estribo deslocado 0,5 cm no documento do Estructo aparece nos dois lados."""
    pp = pilares["C1-interno-fechado"]
    doc, nosso = _documento_em_dxf(pp, tmp_path)
    camadas = _camadas(doc)
    cc.juntar_tracos(nosso.modelspace(), set(camadas["ferro"][1]), 0.2 * ESCALA)
    linha = next(e for e in nosso.modelspace().query("LINE") if e.dxf.layer == camadas["ferro"][1][1])
    linha.dxf.start = (linha.dxf.start[0] + 0.5, linha.dxf.start[1])
    linha.dxf.end = (linha.dxf.end[0] + 0.5, linha.dxf.end[1])
    r = cc.comparar_detalhe(_dxf_do_app("C1-interno-fechado"), nosso, camadas, pp.detalhamento, 0.2 * ESCALA)
    assert not r.ok and len(r.ferros_so_app) == 1 and len(r.ferros_so_estructo) == 1


def test_detalhe_com_chamada_trocada_reprova(pilares, tmp_path):
    """Uma chamada com a quantidade errada (12x8 → 11x8) também aparece."""
    pp = pilares["C1-interno-fechado"]
    doc, nosso = _documento_em_dxf(pp, tmp_path)
    camadas = _camadas(doc)
    texto = next(e for e in nosso.modelspace().query("TEXT") if e.dxf.text.startswith("12x8 N1"))
    texto.dxf.text = texto.dxf.text.replace("12x8", "11x8")
    r = cc.comparar_detalhe(_dxf_do_app("C1-interno-fechado"), nosso, camadas, pp.detalhamento, 0.2 * ESCALA)
    assert r.chamadas == ["N1 Ø8 C/11 C=60: app 96, Estructo 88"]


def _camadas(doc):
    nome = lambda *ns: [dx.nome_da_camada(doc, n) for n in ns]             # noqa: E731
    return {"ferro": ([cdt.ARMADURA, cdt.PORTA], nome(2, 3)), "pilar": ([cdt.PILAR, cdt.FUROS], nome(1, 8)),
            "borda": ([cdt.BORDA], nome(7)), "textos": ([cdt.TEXTOS], nome(5)), "cotas": ([cdt.COTAS], nome(4))}


@pytest.mark.parametrize("id_, camada, tipo", [
    ("C4-interno-pente", 2, "LWPOLYLINE"),       # o croqui do pente (na camada de textos do app)
    ("C7-circular", 1, "CIRCLE"),                # o pilar circular
    ("C8-abertura", 8, "LWPOLYLINE"),            # a abertura
    ("C2-borda-fechado", 7, "LINE"),             # a indicação da borda livre
])
def test_detalhe_sem_uma_peca_reprova(id_, camada, tipo, pilares, tmp_path):
    """Tirar do documento do Estructo o croqui, o pilar, a abertura ou a borda livre aparece na comparação."""
    pp = pilares[id_]
    doc, nosso = _documento_em_dxf(pp, tmp_path)
    m = nosso.modelspace()
    alvo = [e for e in m if e.dxf.layer == dx.nome_da_camada(doc, camada) and e.dxftype() == tipo]
    assert alvo
    for e in alvo:
        m.delete_entity(e)
    r = cc.comparar_detalhe(_dxf_do_app(id_), nosso, _camadas(doc), pp.detalhamento, 0.2 * ESCALA)
    assert not r.ok


def test_cota_mudada_de_lugar_reprova(pilares, tmp_path):
    """Cota com o valor certo no lugar errado (uma cota de sr da cadeia deslocada 2 cm) aparece: comparação pelas
    pontas, não só pelo valor."""
    pp = pilares["C1-interno-fechado"]
    doc, nosso = _documento_em_dxf(pp, tmp_path)
    cota = next(e for e in nosso.modelspace().query("DIMENSION") if abs(e.get_measurement() - 11.0) < 0.01)
    for k in ("defpoint", "defpoint2", "defpoint3"):
        p = cota.dxf.get(k)
        cota.dxf.set(k, (p[0] + 2.0, p[1] + 2.0, 0.0))
    r = cc.comparar_detalhe(_dxf_do_app("C1-interno-fechado"), nosso, _camadas(doc), pp.detalhamento, 0.2 * ESCALA)
    assert not r.ok and r.cotas_so_app and r.cotas_so_estructo


@pytest.mark.usefixtures("area_de_carga_nos_eixos")    # D-378: a entrada gravada no app é da área nos eixos
@pytest.mark.usefixtures("secao_laje_antes_d2337")      # D-2337: entrada gravada com a seção cortada no pilar
@pytest.mark.usefixtures("malha_no_pilar_antes_d2367")  # D-2367: entrada gravada com o G11 nas faces do pilar
@pytest.mark.usefixtures("elo_rigido_antes_d2419")     # D-2419: entrada gravada com os elos de corpo rígido
@pytest.mark.usefixtures("bordo_livre_antes_d2739")  # D-2739: entrada gravada com a malha anterior no bordo livre
def test_modelo_ainda_monta_a_entrada_gravada():
    """M1 a M3: a laje lisa do modelo, processada hoje, monta a mesma `Entrada` que foi ao app (seção, posição, laje,
    d, ρ, armadura e critérios iguais; forças e momentos a 1e-6, em tf e tf·m: a ordem de montagem da grelha muda os
    momentos nulos em ±1e-9). Mudou o modelo (grelha, critérios)? Regerar o oráculo com o app."""
    from test_puncao_do_modelo import caso
    proj, ed, tipo = caso(carga=3.0)
    proj.criterios.append(Criterio("puncao_momento_no_contorno_c", True, "edifício", ed.id))       # D-2737: o app põe o momento no C
    # K.3d5b2 (30/11/2026, ok do Eng. Rodrigo): oráculo M1–M3 regravado com o CalcPunc fd8ae06 na grelha nova do P5
    # central sem viga (nó no centroide e malha como o TQS, D-1070 e D-1071); a área de carga nos eixos (D-378) segue
    res, _ = dm.processar_pavimento(proj, ed, tipo.id)
    por_nome = {r.nome: r for r in res}
    for id_ in ("M1-modelo-P5", "M2-modelo-P2", "M3-modelo-P1"):
        c = CASOS[id_]
        nosso = cc.para_json(por_nome[c["modelo"]["pilar"]].entrada)
        assert cc.diferencas_numericas(c["calcpunc"]["entrada"], nosso, rel=1e-6, abs_=1e-6) == [], id_
