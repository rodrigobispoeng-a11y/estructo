"""TK.2: trazer do Tekla só o que mudou e reenviar sem dobrar peças. Oráculo: a mudança feita à mão nas peças lidas."""
import copy
from collections import Counter
from pathlib import Path

import pytest

from estructo.modelo import arquivo, comandos
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.marca import marca
from estructo.tekla.receber import tekla_para_edificio
from tekla_de_mentira import edificio_metalico, leitura

EXEMPLO = Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _ler(e, identificada=True):
    lido = leitura(edificio_para_tekla(e), identificada)
    for k, p in enumerate(lido["pecas"]):
        p["guid"] = f"g{k}"
    return lido


@pytest.fixture(scope="module")
def _exemplo():
    e = arquivo.abrir(EXEMPLO).edificios[0]
    return e, _ler(e), _ler(e, False)


@pytest.fixture
def exemplo(_exemplo):
    return copy.deepcopy(_exemplo)


@pytest.fixture
def aco():
    e = edificio_metalico()
    return e, _ler(e), _ler(e, False)


def _trocar_perfil(p, perfil, altura, largura):
    """Como no Tekla: a peça lançada pela linha de cima cresce para baixo."""
    d = (p["height"] - altura) / 2
    p.update(perfil=perfil, height=altura, width=largura, linha=[[q[0], q[1], q[2] + d] for q in p["linha"]])
    p["minimo"][2] += 2 * d


def _da(lido, nome, tipo):
    return [p for p in lido["pecas"] if p["nome"] == nome and p["tipo"] == tipo]


def _mover(p, *d):
    p["linha"] = [[a + b for a, b in zip(q, d)] for q in p["linha"]]
    for chave in ("inicio", "fim", "minimo", "maximo"):
        if chave in p:
            p[chave] = [a + b for a, b in zip(p[chave], d)]
    if "contorno" in p:
        p["contorno"] = [{**q, "p": [a + b for a, b in zip(q["p"], d)]} for q in p["contorno"]]


def _aplicar(e, lido):
    plano = planejar(e, lido)
    comandos.aplicar(e, plano.diferenca)
    return dict(Counter(r for r, _t in plano.linhas)), plano


@pytest.mark.parametrize("identificada", (0, 1))
def test_nada_mudou(exemplo, aco, identificada):
    for e, *leituras in (exemplo, aco):
        plano = planejar(e, leituras[identificada])
        assert plano.linhas == [("Resultado", "nada mudou no Tekla")] and plano.diferenca.vazia


@pytest.mark.parametrize("identificada", (0, 1))
def test_obra_importada_nao_muda_nem_dobra(exemplo, identificada):
    """O edifício importado do modelo, comparado e reenviado ao mesmo modelo (D-3211)."""
    lido = exemplo[1 + identificada]
    novo, _avisos = tekla_para_edificio(lido)
    assert planejar(novo, lido).diferenca.vazia
    envio = edificio_para_tekla(novo)
    pronto = casar(envio, envio, lido)
    if identificada == 1:                                        # feitas no Tekla: nenhuma é tocada
        assert not pronto["pecas"] and not pronto["secoes"] and pronto["reconhecidas"] == len(envio["pecas"])
    else:                                                        # de outra obra do Estructo: as mesmas peças mudam de dono
        com_guid = [d["guid"] for d in pronto["pecas"] if d.get("guid")]
        assert len(com_guid) == len(set(com_guid)) == len(envio["pecas"])


def test_perfil_trocado_no_tekla_vem(aco):
    e, lido, _ = aco
    p = _da(lido, "V1", "Viga")[0]
    _trocar_perfil(p, "HI349-5.8-8.5*127", 349.0, 127.0)                # W 360 × 32,9
    linhas, plano = _aplicar(e, lido)
    assert linhas == {"Resultado": 1, "Muda": 1} and "V1 (Mezanino): perfil" in plano.linhas[1][1]
    v = e.pavimentos[1].vigas[0]
    assert v.perfil == "W 360 × 32,9" and v.h == pytest.approx(0.349)
    assert v.pontos == [(0.0, 0.0), (6.0, 0.0)]


def test_mudanca_nos_dois_fica_a_do_estructo(aco):
    e, lido, _ = aco
    _trocar_perfil(_da(lido, "V1", "Viga")[0], "HI349-5.8-8.5*127", 349.0, 127.0)
    e.pavimentos[1].vigas[0].perfil = "W 410 × 38,8"
    plano = planejar(e, lido)
    assert plano.conflitos == 1 and plano.diferenca.vazia
    assert "fica o do Estructo" in dict(plano.linhas)["Conflito"]


def test_mudanca_so_no_estructo_nao_volta(aco):
    e, lido, _ = aco
    e.pavimentos[1].vigas[0].perfil = "W 410 × 38,8"
    assert planejar(e, lido).diferenca.vazia


def test_laje_e_viga_do_pavimento_repetido(exemplo):
    e, lido, _ = exemplo
    tipo = next(p for p in e.pavimentos if p.repeticoes > 1)
    laje = next(x for x in tipo.lajes if x.nome == "L1")
    pecas = [p for p in lido["pecas"] if p["id"].split(":")[0] == laje.id]
    assert len(pecas) == tipo.repeticoes
    antes = copy.deepcopy(laje)
    for k, p in enumerate(pecas):                                  # 2 cm a mais por baixo em todos; numa cópia, só no primeiro
        p["height"] += 20.0
        p["perfil"] = f"{p['height']:g}"
        p["minimo"][2] -= 20.0
        if k == 0:
            so_um = copy.deepcopy(lido)
    plano = planejar(e, so_um)
    assert plano.diferenca.vazia and "se repete" in dict(plano.linhas)["Não veio"]
    linhas, _plano = _aplicar(e, lido)
    laje = next(x for x in tipo.lajes if x.nome == "L1")
    assert linhas == {"Resultado": 1, "Muda": 1} and laje.espessura == pytest.approx(antes.espessura + 0.02)
    laje.espessura = antes.espessura
    laje.revisao = antes.revisao
    assert laje == antes                                          # cargas, tipo e critérios ficam


def test_pilar_movido_no_tekla(exemplo):
    e, lido, _ = exemplo
    pilar = e.pilares[5]
    x = pilar.x
    for p in lido["pecas"]:
        if p["id"].split(":")[0] == pilar.id:
            _mover(p, 100.0, 0.0, 0.0)
    linhas, plano = _aplicar(e, lido)
    assert linhas == {"Resultado": 1, "Muda": 1}, plano.linhas
    assert e.pilares[5].x == pytest.approx(x + 0.10)


def test_viga_e_barra_novas_no_tekla(aco):
    e, lido, _ = aco
    nova, barra = copy.deepcopy(_da(lido, "V1", "Viga")[0]), copy.deepcopy(_da(lido, "B1", "Barra:Banzo")[0])
    for p, d in ((nova, (0.0, 2500.0, 0.0)), (barra, (0.0, 2500.0, 0.0))):
        _mover(p, *d)
        p.update(id="", tipo="", pavimento="", base=None, nome="BEAM", guid="x" + p["guid"])
        lido["pecas"].append(p)
    linhas, _plano = _aplicar(e, lido)
    assert linhas == {"Resultado": 1, "Cria": 2}
    # começa no eixo da V3; termina onde a peça do Tekla termina (a cópia da V1 vai até a alma do pilar)
    assert [round(c, 2) for q in e.pavimentos[1].vigas[-1].pontos for c in q] == [0.0, 2.5, 6.0, 2.5]
    assert len({v.nome for v in e.pavimentos[1].vigas}) == 4 and len({b.nome for b in e.barras_metalicas}) == 6
    assert planejar(e, lido).diferenca.vazia                       # a segunda atualização reconhece as que entraram
    envio = edificio_para_tekla(e)
    assert casar(envio, envio, lido)["reconhecidas"] == 2           # e o reenvio não as cria de novo


def test_apagada_no_tekla_e_dita_e_fica(aco):
    e, lido, _ = aco
    lido["pecas"] = [p for p in lido["pecas"] if p["nome"] != "B5"]
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and dict(plano.linhas)["Não estão no Tekla"].startswith("B5.")


def test_furo_novo_na_laje(exemplo):
    e, lido, _ = exemplo
    pav = next(p for p in e.pavimentos if p.nome == "Cobertura")
    laje = pav.lajes[0]
    n = len(laje.furos)
    p = next(q for q in lido["pecas"] if q["id"].split(":")[0] == laje.id)
    xs, ys, z = [q["p"][0] for q in p["contorno"]], [q["p"][1] for q in p["contorno"]], p["contorno"][0]["p"][2]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    furo = [[cx + a, cy + b, z] for a, b in ((-300, -300), (300, -300), (300, 300), (-300, 300))]
    p["cortes"].append({"classe": "ContourPlate", "contorno": [{"p": q, "chanfro": "CHAMFER_NONE"} for q in furo], "cortes": []})
    linhas, plano = _aplicar(e, lido)
    assert linhas == {"Resultado": 1, "Muda": 1}, plano.linhas
    assert len(pav.lajes[0].furos) == n + 1


# --- reenvio --------------------------------------------------------------------------------------------------------
def test_reenvio_respeita_o_que_mudou_no_tekla(aco):
    e, lido, _ = aco
    envio = edificio_para_tekla(e)
    p = _da(lido, "V1", "Viga")[0]
    _trocar_perfil(p, "HI349-5.8-8.5*127", 349.0, 127.0)
    pronto = casar(envio, envio, lido)
    assert pronto["mudadas_no_tekla"] == ["V1"] and pronto["manter"] == [p["id"]] and len(pronto["pecas"]) == len(envio["pecas"]) - 1
    assert len(casar(envio, envio, lido, substituir=True)["pecas"]) == len(envio["pecas"])


def test_reenvio_leva_so_a_secao_as_pecas_feitas_no_tekla(aco, exemplo):
    e, _, lido = aco
    e.pavimentos[1].vigas[0].perfil = "W 410 × 38,8"
    envio = edificio_para_tekla(e)
    pronto = casar(envio, envio, lido)
    assert not pronto["pecas"] and [(s["nome"], s["perfil"], s["material"]) for s in pronto["secoes"]] == [
        ("V1", next(d["perfil"] for d in envio["pecas"] if d["nome"] == "V1"), "")]
    e, _, lido = exemplo
    pilar = next(p for p in e.pilares if p.forma == "Retangular")
    for q in pilar.lances:
        q.b, q.h = q.b + 0.05, q.h
    envio = edificio_para_tekla(e)
    pronto = casar(envio, envio, lido)
    assert not pronto["pecas"] and {s["nome"] for s in pronto["secoes"]} == {pilar.nome}


def test_marca_cabe_na_propriedade_do_tekla(exemplo):
    pecas = edificio_para_tekla(exemplo[0])["pecas"]
    assert all(len(t) < 80 for p in pecas for t in p["base"]) and pecas[0]["base"] == marca(pecas[0])
